import httpx
import pytest
import respx
from backend.app.config import Settings
from backend.app.db.models import GnaniUsage
from backend.app.gnani.exceptions import (
    GnaniAuthError,
    GnaniBudgetExceededError,
    GnaniServerError,
    GnaniTimeoutError,
)
from backend.app.gnani.stt import stt
from sqlalchemy.orm import Session


@pytest.mark.unit
@respx.mock
def test_stt_success(db_session: Session, test_settings: Settings, sample_wav_bytes: bytes):
    respx.post(f"{test_settings.GNANI_BASE_URL}/stt/v3").respond(
        200,
        json={"transcript": "ek kilo chocolate cake", "detected_language": "hinglish"},
    )

    result = stt(
        audio_bytes=sample_wav_bytes,
        lang_hint="indic-auto",
        db=db_session,
        source="live_test",
        settings=test_settings,
    )

    assert result["text"] == "ek kilo chocolate cake"
    assert result["detected_lang"] == "hinglish"

    # Check ledger
    usage = db_session.query(GnaniUsage).filter_by(kind="stt").first()
    assert usage is not None
    assert usage.cache_hit_bool is False
    assert usage.units > 0.0
    assert usage.est_credits > 0.0
    assert usage.source == "live_test"


@pytest.mark.unit
@respx.mock
def test_stt_retries_on_5xx_and_succeeds(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/stt/v3")
    route.side_effect = [
        httpx.Response(500, text="Internal Error"),
        httpx.Response(200, json={"transcript": "paanch samosa", "detected_language": "hi-IN"}),
    ]

    result = stt(
        audio_bytes=sample_wav_bytes,
        lang_hint="hi-IN",
        db=db_session,
        source="live_test",
        settings=test_settings,
    )

    assert result["text"] == "paanch samosa"
    assert result["detected_lang"] == "hi-IN"
    assert route.call_count == 2


@pytest.mark.unit
@respx.mock
def test_stt_fails_on_persistent_5xx(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    respx.post(f"{test_settings.GNANI_BASE_URL}/stt/v3").respond(503, text="Service Unavailable")

    with pytest.raises(GnaniServerError) as exc_info:
        stt(
            audio_bytes=sample_wav_bytes,
            db=db_session,
            settings=test_settings,
        )
    assert "5xx server error (503)" in str(exc_info.value)


@pytest.mark.unit
@respx.mock
def test_stt_timeout_raises_timeout_error(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    respx.post(f"{test_settings.GNANI_BASE_URL}/stt/v3").mock(
        side_effect=httpx.TimeoutException("Timed out")
    )

    with pytest.raises(GnaniTimeoutError):
        stt(
            audio_bytes=sample_wav_bytes,
            db=db_session,
            settings=test_settings,
        )


@pytest.mark.unit
@respx.mock
def test_stt_auth_error_on_401(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    respx.post(f"{test_settings.GNANI_BASE_URL}/stt/v3").respond(
        401, json={"error": "Invalid API Key"}
    )

    with pytest.raises(GnaniAuthError):
        stt(
            audio_bytes=sample_wav_bytes,
            db=db_session,
            settings=test_settings,
        )


@pytest.mark.unit
def test_stt_raises_auth_error_when_key_is_missing(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    test_settings.GNANI_API_KEY_ID = ""
    with pytest.raises(GnaniAuthError) as exc:
        stt(
            audio_bytes=sample_wav_bytes,
            db=db_session,
            settings=test_settings,
        )
    assert "missing" in str(exc.value).lower()


@pytest.mark.unit
def test_stt_budget_exceeded_blocks_call(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    test_settings.GNANI_CREDIT_RESERVE = 5000.0
    test_settings.GNANI_CREDIT_BUDGET_TOTAL = 5000.0

    with pytest.raises(GnaniBudgetExceededError):
        stt(
            audio_bytes=sample_wav_bytes,
            db=db_session,
            settings=test_settings,
        )
