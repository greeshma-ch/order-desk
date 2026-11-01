import base64
import hashlib
import io
import time
import wave
from typing import Callable

import httpx
from backend.app.config import Settings, get_settings
from backend.app.db.models import AudioCache, utc_now
from backend.app.gnani.exceptions import (
    GnaniAuthError,
    GnaniClientError,
    GnaniRateLimitError,
    GnaniServerError,
    GnaniTimeoutError,
)
from backend.app.gnani.ledger import calculate_tts_cost, check_budget_guard, record_usage
from backend.app.gnani.rate_limiter import (
    TokenBucket,
    compute_backoff,
    get_tts_rate_limiter,
)
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

# Candidate voices based on docs/SPEC.md section 5 and docs.gnani.ai Timbre catalog
DEFAULT_VOICES = {
    "hi": "Poorvi",
    "bn": "Kirra",
    "en": "Kaveri",
    "hinglish": "Poorvi",
    "benglish": "Kirra",
}

DEFAULT_MODEL = "timbre-v2.5"

LANGUAGE_MAP = {
    "hi": "hi-IN",
    "hi-in": "hi-IN",
    "bn": "bn-IN",
    "bn-in": "bn-IN",
    "en": "en-IN",
    "en-in": "en-IN",
    "hinglish": "hi-IN",
    "benglish": "bn-IN",
}


def ensure_wav_container(
    audio_bytes: bytes,
    sample_rate: int = 16000,
    channels: int = 1,
    sampwidth: int = 2,
) -> bytes:
    """Ensures audio has a valid RIFF/WAV header with accurate chunk sizes.

    If Gnani Timbre returns headerless LINEAR16 PCM bytes, wraps them in a valid WAV container.
    If Gnani Timbre returns streaming WAV with 0xFFFFFFFF chunk sizes, patches them with real sizes.
    """
    if audio_bytes.startswith(b"RIFF") and len(audio_bytes) >= 44:
        b = bytearray(audio_bytes)
        modified = False
        if b[4:8] == b"\xff\xff\xff\xff":
            riff_len = len(b) - 8
            b[4:8] = riff_len.to_bytes(4, "little")
            modified = True
        data_idx = b.find(b"data", 12, 64)
        if data_idx != -1 and len(b) >= data_idx + 8:
            if b[data_idx + 4 : data_idx + 8] == b"\xff\xff\xff\xff":
                data_len = len(b) - (data_idx + 8)
                b[data_idx + 4 : data_idx + 8] = data_len.to_bytes(4, "little")
                modified = True
        return bytes(b) if modified else audio_bytes

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_bytes)
    return buf.getvalue()


def get_cache_key(text: str, lang: str, voice: str, model: str) -> str:
    payload = f"{text.strip()}|{lang.strip().lower()}|{voice.strip()}|{model.strip()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def enforce_cache_limit(db: Session, max_mb: int) -> None:
    """Evicts oldest audio_cache entries when total size exceeds max_mb."""
    if max_mb <= 0:
        return

    max_bytes = max_mb * 1024 * 1024
    total_size_query = select(func.coalesce(func.sum(AudioCache.size), 0))
    total_size: int = int(db.execute(total_size_query).scalar_one())

    if total_size <= max_bytes:
        return

    target_size = int(max_bytes * 0.85)  # Evict to 85% capacity
    bytes_to_remove = total_size - target_size

    # Fetch oldest cache keys
    oldest_entries = db.execute(
        select(AudioCache.key, AudioCache.size).order_by(AudioCache.last_used_at.asc())
    ).all()

    keys_to_delete = []
    removed = 0
    for key, size in oldest_entries:
        keys_to_delete.append(key)
        removed += size
        if removed >= bytes_to_remove:
            break

    if keys_to_delete:
        db.execute(delete(AudioCache).where(AudioCache.key.in_(keys_to_delete)))
        db.commit()


def tts(
    text: str,
    lang: str = "en",
    voice: str | None = None,
    model: str | None = None,
    speed: float = 1.0,
    db: Session | None = None,
    source: str = "live_test",
    settings: Settings | None = None,
    rate_limiter: TokenBucket | None = None,
    _sleep_func: Callable[[float], None] | None = None,
) -> bytes:
    """Synthesizes speech using Gnani Timbre TTS.

    Checks the database audio_cache first. On cache miss, enforces token-bucket
    rate limiting (default 50 RPM) and retries HTTP 429 with exponential backoff
    and jitter. Returns binary WAV bytes.
    """
    if settings is None:
        settings = get_settings()

    clean_text = text.strip()
    voice_name = voice or DEFAULT_VOICES.get(lang.lower(), "Poorvi")
    model_name = model or DEFAULT_MODEL
    cache_key = get_cache_key(clean_text, lang, voice_name, model_name)

    # 1. Check cache (cache hits bypass rate limit and network)
    if db is not None:
        cached = db.execute(
            select(AudioCache).where(AudioCache.key == cache_key)
        ).scalar_one_or_none()
        if cached is not None:
            cached.last_used_at = utc_now()
            db.commit()
            record_usage(
                db=db,
                kind="tts",
                units=0.0,
                est_credits=0.0,
                source=source,
                cache_hit=True,
            )
            return ensure_wav_container(bytes(cached.wav_bytes))

    # 2. Check Auth & Budget guard
    if not settings.GNANI_API_KEY_ID:
        raise GnaniAuthError("GNANI_API_KEY_ID is missing or not configured")

    char_count = len(clean_text)
    cost = calculate_tts_cost(char_count, settings)

    if db is not None:
        check_budget_guard(db, planned_credits=cost, settings=settings)

    # Enforce token bucket rate limiting on network calls
    limiter = rate_limiter or get_tts_rate_limiter(settings)
    limiter.acquire()

    # 3. Call Gnani TTS API
    url = f"{settings.GNANI_BASE_URL.rstrip('/')}/api/v1/tts/inference"
    headers = {
        "X-API-Key-ID": settings.GNANI_API_KEY_ID,
        "Content-Type": "application/json",
    }
    lang_code = LANGUAGE_MAP.get(lang.lower(), lang)
    payload = {
        "text": clean_text,
        "voice": voice_name,
        "model": model_name,
        "language": lang_code,
        "speed": speed,
        "audio_config": {
            "sample_rate": 16000,
            "num_channels": 1,
            "sample_width": 2,
            "encoding": "linear_pcm",
            "container": "wav",
        },
    }

    sleep_fn = _sleep_func or time.sleep
    max_429_retries = 2
    max_5xx_retries = 1
    max_timeout_retries = 1

    retries_429 = 0
    retries_5xx = 0
    retries_timeout = 0
    response = None

    while True:
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(url, headers=headers, json=payload)

            if response.status_code == 429:
                if retries_429 < max_429_retries:
                    delay = compute_backoff(
                        retries_429,
                        base_delay=0.5,
                        retry_after=response.headers.get("Retry-After"),
                    )
                    sleep_fn(delay)
                    retries_429 += 1
                    continue
                raise GnaniRateLimitError(
                    f"Gnani TTS rate limit exceeded (429): {response.text[:200]}"
                )

            if response.status_code >= 500:
                if retries_5xx < max_5xx_retries:
                    retries_5xx += 1
                    continue
                raise GnaniServerError(
                    f"Gnani TTS 5xx server error ({response.status_code}): {response.text[:200]}"
                )

            break
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            if retries_timeout < max_timeout_retries:
                retries_timeout += 1
                continue
            if isinstance(exc, httpx.TimeoutException):
                raise GnaniTimeoutError(f"Gnani TTS request timed out: {exc}") from exc
            raise GnaniServerError(f"Gnani TTS connection failed: {exc}") from exc

    if response is None:
        raise GnaniServerError("Gnani TTS returned no response")

    if response.status_code in (401, 403):
        raise GnaniAuthError(f"Gnani TTS authentication failed ({response.status_code})")

    if response.status_code >= 400:
        raise GnaniClientError(
            f"Gnani TTS client error ({response.status_code}): {response.text[:200]}"
        )

    # Extract audio bytes
    wav_bytes: bytes
    content_type = response.headers.get("content-type", "").lower()
    if "json" in content_type:
        try:
            data = response.json()
            if "audio_content" in data:
                wav_bytes = base64.b64decode(data["audio_content"])
            elif "data" in data:
                wav_bytes = base64.b64decode(data["data"])
            elif "audio" in data:
                wav_bytes = base64.b64decode(data["audio"])
            else:
                raise ValueError("No recognizable audio data field in JSON response")
        except Exception as exc:
            raise GnaniServerError(f"Failed to parse audio from JSON TTS response: {exc}")
    else:
        wav_bytes = response.content

    wav_bytes = ensure_wav_container(wav_bytes)

    # 4. Save to Cache & Ledger
    if db is not None:
        try:
            cache_entry = AudioCache(
                key=cache_key,
                wav_bytes=wav_bytes,
                size=len(wav_bytes),
                last_used_at=utc_now(),
            )
            db.merge(cache_entry)
            enforce_cache_limit(db, settings.TTS_CACHE_MAX_MB)
            record_usage(
                db=db,
                kind="tts",
                units=float(char_count),
                est_credits=cost,
                source=source,
                cache_hit=False,
            )
        except Exception:
            db.rollback()
            raise

    return wav_bytes
