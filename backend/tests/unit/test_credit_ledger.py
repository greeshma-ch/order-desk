import pytest
from backend.app.config import Settings
from backend.app.gnani.exceptions import GnaniBudgetExceededError
from backend.app.gnani.ledger import (
    calculate_stt_cost,
    calculate_tts_cost,
    check_budget_guard,
    get_credit_summary,
    record_usage,
)
from sqlalchemy.orm import Session


@pytest.mark.unit
def test_budget_math_calculations():
    settings = Settings(
        GNANI_COST_STT_PER_MIN=0.45,
        GNANI_COST_TTS_PER_1K_CHARS=2.70,
    )
    # STT: 60 seconds = 0.45 credits; 30 seconds = 0.225 credits; 6 seconds = 0.045 credits
    assert calculate_stt_cost(60.0, settings) == 0.45
    assert calculate_stt_cost(30.0, settings) == 0.225
    assert calculate_stt_cost(6.0, settings) == 0.045

    # SPEC sec 17: Dashboard rounds usage up slightly; tests tolerate +/-0.02
    assert calculate_stt_cost(6.0, settings) == pytest.approx(0.05, abs=0.02)

    # TTS: 1000 chars = 2.70; 100 chars = 0.27
    assert calculate_tts_cost(1000, settings) == 2.70
    assert calculate_tts_cost(100, settings) == 0.27


@pytest.mark.unit
def test_record_usage_and_cache_hit(db_session: Session):
    # Regular call writes usage
    u1 = record_usage(
        db=db_session,
        kind="stt",
        units=12.0,
        est_credits=0.10,
        source="eval",
        cache_hit=False,
    )
    assert u1.id is not None
    assert u1.units == 12.0
    assert u1.est_credits == 0.10
    assert u1.cache_hit_bool is False

    # Cache hit writes 0 units and 0 credits
    u2 = record_usage(
        db=db_session,
        kind="tts",
        units=50.0,
        est_credits=0.135,
        source="eval",
        cache_hit=True,
    )
    assert u2.id is not None
    assert u2.units == 0.0
    assert u2.est_credits == 0.0
    assert u2.cache_hit_bool is True


@pytest.mark.unit
def test_check_budget_guard_total_and_reserve(db_session: Session):
    settings = Settings(
        GNANI_CREDIT_BUDGET_TOTAL=500.0,
        GNANI_CREDIT_RESERVE=50.0,
        GNANI_DAILY_CREDIT_CAP=None,
    )

    # Initial check should pass with 0 spent
    check_budget_guard(db_session, planned_credits=1.0, settings=settings)

    # Record 440 credits spent: remaining = 60 > reserve 50 -> OK
    record_usage(db_session, kind="tts", units=1000, est_credits=440.0, source="live_test")
    check_budget_guard(db_session, planned_credits=5.0, settings=settings)

    # Planned 15 credits: remaining = 45 < reserve 50 -> raises reserve error
    with pytest.raises(GnaniBudgetExceededError) as exc_reserve:
        check_budget_guard(db_session, planned_credits=15.0, settings=settings)
    assert "reserve threshold reached" in str(exc_reserve.value).lower()

    # Record 60 more credits spent: total spent = 500
    record_usage(db_session, kind="tts", units=1000, est_credits=60.0, source="live_test")
    with pytest.raises(GnaniBudgetExceededError) as exc_total:
        check_budget_guard(db_session, planned_credits=1.0, settings=settings)
    assert "budget exceeded" in str(exc_total.value).lower()


@pytest.mark.unit
def test_check_budget_guard_daily_cap(db_session: Session):
    settings = Settings(
        GNANI_CREDIT_BUDGET_TOTAL=5000.0,
        GNANI_CREDIT_RESERVE=50.0,
        GNANI_DAILY_CREDIT_CAP=10.0,
    )

    # Record 9.5 credits today
    record_usage(db_session, kind="stt", units=100, est_credits=9.5, source="demo")

    # Planned 0.4 credits -> total today 9.9 <= 10.0 -> OK
    check_budget_guard(db_session, planned_credits=0.4, settings=settings)

    # Planned 1.0 credit -> total today 10.5 > 10.0 -> raises daily cap error
    with pytest.raises(GnaniBudgetExceededError) as exc_daily:
        check_budget_guard(db_session, planned_credits=1.0, settings=settings)
    assert "daily credit cap reached" in str(exc_daily.value).lower()


@pytest.mark.unit
def test_get_credit_summary(db_session: Session):
    settings = Settings(
        GNANI_CREDIT_BUDGET_TOTAL=1000.0,
        GNANI_CREDIT_RESERVE=100.0,
        GNANI_DAILY_CREDIT_CAP=50.0,
    )

    record_usage(db_session, kind="stt", units=60.0, est_credits=0.50, source="spike")
    record_usage(db_session, kind="tts", units=100.0, est_credits=0.27, source="spike")
    record_usage(db_session, kind="tts", units=0.0, est_credits=0.0, source="spike", cache_hit=True)

    summary = get_credit_summary(db_session, settings)
    assert summary["budget_total"] == 1000.0
    assert summary["credit_reserve"] == 100.0
    assert summary["daily_cap"] == 50.0
    assert summary["total_spent"] == 0.77
    assert summary["remaining"] == 999.23
    assert summary["cache_hits"] == 1
    assert summary["spent_by_source"] == {"spike": 0.77}
