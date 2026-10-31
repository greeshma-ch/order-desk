import io
import wave

import httpx
from backend.app.config import Settings, get_settings
from backend.app.gnani.exceptions import (
    GnaniAuthError,
    GnaniClientError,
    GnaniServerError,
    GnaniTimeoutError,
)
from backend.app.gnani.ledger import calculate_stt_cost, check_budget_guard, record_usage
from sqlalchemy.orm import Session


def get_audio_duration(audio_bytes: bytes) -> float:
    """Calculates audio duration in seconds from WAV header, with fallback."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return round(frames / float(rate), 2)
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
) -> dict[str, str]:
    """Transcribes audio using Gnani Prisma STT (prisma-v3.0).

    Returns a dict with 'text' and 'detected_lang'.
    """
    if settings is None:
        settings = get_settings()

    if not settings.GNANI_API_KEY_ID:
        raise GnaniAuthError("GNANI_API_KEY_ID is missing or not configured")

    duration = get_audio_duration(audio_bytes)
    cost = calculate_stt_cost(duration, settings)

    if db is not None:
        check_budget_guard(db, planned_credits=cost, settings=settings)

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

    last_error: Exception | None = None
    response = None

    # Retry once on 5xx or timeout
    for attempt in range(2):
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(url, headers=headers, data=data, files=files)
            if response.status_code >= 500:
                last_error = GnaniServerError(
                    f"Gnani STT 5xx server error ({response.status_code}): {response.text[:200]}"
                )
                continue
            break
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            last_error = exc
            continue

    if response is None or response.status_code >= 500:
        if isinstance(last_error, httpx.TimeoutException):
            raise GnaniTimeoutError(f"Gnani STT request timed out: {last_error}")
        if isinstance(last_error, GnaniServerError):
            raise last_error
        raise GnaniServerError(f"Gnani STT connection failed: {last_error}")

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
