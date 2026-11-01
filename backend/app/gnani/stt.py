import io
import time
import wave
from typing import Callable

import httpx
from backend.app.config import Settings, get_settings
from backend.app.gnani.exceptions import (
    GnaniAuthError,
    GnaniClientError,
    GnaniRateLimitError,
    GnaniServerError,
    GnaniTimeoutError,
)
from backend.app.gnani.ledger import calculate_stt_cost, check_budget_guard, record_usage
from backend.app.gnani.rate_limiter import (
    TokenBucket,
    compute_backoff,
    get_stt_rate_limiter,
)
from sqlalchemy.orm import Session


def get_audio_duration(audio_bytes: bytes) -> float:
    """Calculates audio duration in seconds from WAV header, with fallback."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            nchannels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            frame_size = nchannels * sampwidth
            if frame_size > 0 and rate > 0:
                # Guard against streaming / unfinalized 0xFFFFFFFF chunk size
                max_frames = len(audio_bytes) // frame_size
                actual_frames = min(frames, max_frames)
                return max(0.1, round(actual_frames / float(rate), 2))
    except Exception:
        pass
    # Fallback assuming 16kHz, 16-bit mono PCM (32000 bytes/sec)
    return max(0.5, round(len(audio_bytes) / 32000.0, 2))


def stt(
    audio_bytes: bytes,
    lang_hint: str | None = None,
    db: Session | None = None,
    source: str = "live_test",
    settings: Settings | None = None,
    rate_limiter: TokenBucket | None = None,
    _sleep_func: Callable[[float], None] | None = None,
) -> dict[str, str]:
    """Transcribes audio using Gnani Prisma STT (prisma-v3.0).

    Enforces token-bucket rate limiting (default 50 RPM) and retries HTTP 429
    with exponential backoff and jitter. Returns a dict with 'text' and 'detected_lang'.
    """
    if settings is None:
        settings = get_settings()

    if not settings.GNANI_API_KEY_ID:
        raise GnaniAuthError("GNANI_API_KEY_ID is missing or not configured")

    duration = get_audio_duration(audio_bytes)
    cost = calculate_stt_cost(duration, settings)

    if db is not None:
        check_budget_guard(db, planned_credits=cost, settings=settings)

    # Enforce token bucket rate limiting
    limiter = rate_limiter or get_stt_rate_limiter(settings)
    limiter.acquire()

    url = f"{settings.GNANI_BASE_URL.rstrip('/')}/stt/v3"
    headers = {
        "X-API-Key-ID": settings.GNANI_API_KEY_ID,
    }
    lang_code = lang_hint if lang_hint else "indic-auto"
    data = {
        "model": "prisma-v3.0",
        "language_code": lang_code,
    }
    files = {
        "audio_file": ("audio.wav", audio_bytes, "audio/wav"),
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
                response = client.post(url, headers=headers, data=data, files=files)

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
                    f"Gnani STT rate limit exceeded (429): {response.text[:200]}"
                )

            if response.status_code >= 500:
                if retries_5xx < max_5xx_retries:
                    retries_5xx += 1
                    continue
                raise GnaniServerError(
                    f"Gnani STT 5xx server error ({response.status_code}): {response.text[:200]}"
                )

            break
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            if retries_timeout < max_timeout_retries:
                retries_timeout += 1
                continue
            if isinstance(exc, httpx.TimeoutException):
                raise GnaniTimeoutError(f"Gnani STT request timed out: {exc}") from exc
            raise GnaniServerError(f"Gnani STT connection failed: {exc}") from exc

    if response is None:
        raise GnaniServerError("Gnani STT returned no response")

    if response.status_code in (401, 403):
        raise GnaniAuthError(f"Gnani STT authentication failed ({response.status_code})")

    if response.status_code >= 400:
        raise GnaniClientError(
            f"Gnani STT client error ({response.status_code}): {response.text[:200]}"
        )

    # Success: record ledger
    if db is not None:
        record_usage(
            db=db,
            kind="stt",
            units=duration,
            est_credits=cost,
            source=source,
            cache_hit=False,
        )

    try:
        res_data = response.json()
    except Exception as exc:
        raise GnaniServerError(f"Invalid JSON returned from Gnani STT: {exc}")

    # Standardize output text and detected language
    transcript = (
        res_data.get("transcript")
        or res_data.get("asr_result")
        or res_data.get("text")
        or res_data.get("result", "")
    )
    detected_lang = (
        res_data.get("detected_language")
        or res_data.get("language_code")
        or res_data.get("language")
        or lang_code
    )

    return {
        "text": str(transcript).strip(),
        "detected_lang": str(detected_lang).strip(),
    }
