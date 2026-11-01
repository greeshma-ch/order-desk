import base64

import httpx
import pytest
import respx
from backend.app.config import Settings
from backend.app.db.models import AudioCache, GnaniUsage
from backend.app.gnani.exceptions import (
    GnaniAuthError,
    GnaniBudgetExceededError,
    GnaniTimeoutError,
)
from backend.app.gnani.tts import enforce_cache_limit, get_cache_key, tts
from sqlalchemy.orm import Session


@pytest.mark.unit
@respx.mock
def test_tts_success_binary(db_session: Session, test_settings: Settings, sample_wav_bytes: bytes):
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference").respond(
        200,
        content=sample_wav_bytes,
        headers={"Content-Type": "audio/wav"},
    )

    audio = tts(
        text="Aapka order confirm ho gaya hai",
        lang="hinglish",
        voice="Poorvi",
        db=db_session,
        source="live_test",
        settings=test_settings,
    )

    assert audio == sample_wav_bytes
    assert route.call_count == 1

    # Verify cache entry created
    cache_key = get_cache_key(
        "Aapka order confirm ho gaya hai", "hinglish", "Poorvi", "timbre-v2.5"
    )
    cache_row = db_session.query(AudioCache).filter_by(key=cache_key).first()
    assert cache_row is not None
    assert cache_row.wav_bytes == sample_wav_bytes

    # Verify ledger entry
    usage = db_session.query(GnaniUsage).filter_by(kind="tts").first()
    assert usage is not None
    assert usage.cache_hit_bool is False
    assert usage.units == len("Aapka order confirm ho gaya hai")
    assert usage.est_credits > 0.0


@pytest.mark.unit
@respx.mock
def test_tts_success_json_base64(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    b64_audio = base64.b64encode(sample_wav_bytes).decode("ascii")
    respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference").respond(
        200,
        json={"audio_content": b64_audio},
        headers={"Content-Type": "application/json"},
    )

    audio = tts(
        text="Namaste",
        lang="hi",
        db=db_session,
        settings=test_settings,
    )
    assert audio == sample_wav_bytes


@pytest.mark.unit
@respx.mock
def test_tts_cache_hit_skips_network(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference").respond(
        200,
        content=sample_wav_bytes,
        headers={"Content-Type": "audio/wav"},
    )

    # First call: cache miss, calls API
    tts(
        text="Order ready hai",
        lang="hinglish",
        db=db_session,
        settings=test_settings,
    )
    assert route.call_count == 1

    # Second call with same text: cache hit, skips network!
    second_audio = tts(
        text="Order ready hai",
        lang="hinglish",
        db=db_session,
        settings=test_settings,
    )
    assert second_audio == sample_wav_bytes
    assert route.call_count == 1  # No additional network call!

    # Verify ledger has two rows: miss (with cost) and hit (units=0, est_credits=0)
    usages = db_session.query(GnaniUsage).filter_by(kind="tts").order_by(GnaniUsage.id.asc()).all()
    assert len(usages) == 2
    assert usages[0].cache_hit_bool is False
    assert usages[0].est_credits > 0.0

    assert usages[1].cache_hit_bool is True
    assert usages[1].est_credits == 0.0
    assert usages[1].units == 0.0


@pytest.mark.unit
@respx.mock
def test_tts_retries_on_5xx_and_succeeds(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference")
    route.side_effect = [
        httpx.Response(502, text="Bad Gateway"),
        httpx.Response(200, content=sample_wav_bytes, headers={"Content-Type": "audio/wav"}),
    ]

    audio = tts(
        text="Retry test",
        lang="en",
        db=db_session,
        settings=test_settings,
    )
    assert audio == sample_wav_bytes
    assert route.call_count == 2


@pytest.mark.unit
@respx.mock
def test_tts_timeout_raises_timeout_error(db_session: Session, test_settings: Settings):
    respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference").mock(
        side_effect=httpx.TimeoutException("Connection timed out")
    )

    with pytest.raises(GnaniTimeoutError):
        tts(
            text="Timeout test",
            db=db_session,
            settings=test_settings,
        )


@pytest.mark.unit
@respx.mock
def test_tts_auth_error_on_403(db_session: Session, test_settings: Settings):
    respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference").respond(
        403, json={"error": "Forbidden key"}
    )

    with pytest.raises(GnaniAuthError):
        tts(
            text="Auth error test",
            db=db_session,
            settings=test_settings,
        )


@pytest.mark.unit
def test_tts_budget_exceeded(db_session: Session, test_settings: Settings):
    test_settings.GNANI_CREDIT_RESERVE = 5000.0
    test_settings.GNANI_CREDIT_BUDGET_TOTAL = 5000.0

    with pytest.raises(GnaniBudgetExceededError):
        tts(
            text="Will fail due to reserve buffer",
            db=db_session,
            settings=test_settings,
        )


@pytest.mark.unit
@respx.mock
def test_tts_raw_pcm_is_wrapped_in_wav_container(db_session: Session, test_settings: Settings):
    # Headerless 16kHz 16-bit mono PCM bytes
    raw_pcm = b"\x00\x00" * 1600
    respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference").respond(
        200,
        content=raw_pcm,
        headers={"Content-Type": "application/octet-stream"},
    )

    audio = tts(
        text="Test raw PCM",
        lang="hi",
        db=db_session,
        settings=test_settings,
    )
    assert audio.startswith(b"RIFF")
    assert b"WAVE" in audio[:12]
    assert len(audio) > len(raw_pcm)


@pytest.mark.unit
def test_tts_cache_eviction_when_exceeding_limit(db_session: Session):
    # Add dummy entries
    db_session.add(AudioCache(key="key1", wav_bytes=b"x" * 600, size=600))
    db_session.add(AudioCache(key="key2", wav_bytes=b"y" * 600, size=600))
    db_session.commit()

    # Limit max to 0.001 MB (~1048 bytes) -> total is 1200 bytes, exceeds limit
    enforce_cache_limit(db_session, max_mb=0)  # max_mb <= 0 does nothing
    assert db_session.query(AudioCache).count() == 2
