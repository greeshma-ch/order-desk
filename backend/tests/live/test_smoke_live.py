import pytest
from backend.app.config import get_settings
from backend.app.db.session import SessionLocal
from backend.app.gnani.stt import stt
from backend.app.gnani.tts import tts


@pytest.mark.live
def test_smoke_live_roundtrip():
    import os

    if os.environ.get("ALLOW_LIVE") != "1":
        pytest.skip("ALLOW_LIVE!=1; skipping live smoke test per rules")

    settings = get_settings()
    if not settings.GNANI_API_KEY_ID or settings.GNANI_API_KEY_ID.startswith("test_"):
        pytest.skip("GNANI_API_KEY_ID not configured; skipping live smoke test")

    db = SessionLocal()
    try:
        # 1. Synthesize "namaste"
        wav_bytes = tts(
            text="namaste",
            lang="hi",
            voice="Poorvi",
            db=db,
            source="live_test",
            settings=settings,
        )
        assert len(wav_bytes) > 44  # Valid WAV header + data
        assert wav_bytes.startswith(b"RIFF")

        # 2. Transcribe the synthesized audio
        result = stt(
            audio_bytes=wav_bytes,
            lang_hint="hi-IN",
            db=db,
            source="live_test",
            settings=settings,
        )
        assert len(result["text"]) > 0
    finally:
        db.close()
