import pytest
from backend.app.config import Settings
from backend.app.gnani.exceptions import EstimatorSanityError, GnaniBudgetExceededError
from backend.app.gnani.ledger import (
    calculate_stt_cost,
    calculate_tts_cost,
    check_budget_guard,
    get_credit_summary,
    record_usage,
)
from scripts.reset_ledger import reset_ledger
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
        GNANI_DASHBOARD_BALANCE=4998.50,
    )

    # Spike rows tracked by source but excluded from live spent total
    record_usage(db_session, kind="stt", units=60.0, est_credits=0.50, source="spike")
    # Live row included in spent total
    record_usage(db_session, kind="tts", units=100.0, est_credits=0.27, source="live_test")
    record_usage(
        db_session, kind="tts", units=0.0, est_credits=0.0, source="live_test", cache_hit=True
    )

    summary = get_credit_summary(db_session, settings)
    assert summary["budget_total"] == 1000.0
    assert summary["credit_reserve"] == 100.0
    assert summary["daily_cap"] == 50.0
    # Spike rows now count toward spent (0.50 spike + 0.27 live_test = 0.77)
    assert summary["total_spent"] == 0.77
    assert summary["remaining"] == 999.23
    assert summary["dashboard_balance"] == 4998.50
    assert summary["dashboard_variance_pct"] == pytest.approx(
        ((999.23 - 4998.50) / 4998.50) * 100.0, abs=0.01
    )
    assert summary["cache_hits"] == 1
    assert summary["spent_by_source"] == {"spike": 0.50, "live_test": 0.27}


@pytest.mark.unit
def test_mock_and_dryrun_rows_excluded_from_spent_total(db_session: Session):
    """Confirms mock and dryrun usage records do not consume the budget guard, but spike rows count."""
    settings = Settings(
        GNANI_CREDIT_BUDGET_TOTAL=100.0,
        GNANI_CREDIT_RESERVE=10.0,
    )

    # Record 95 credits under 'mock' and 'dryrun'
    record_usage(db_session, kind="stt", units=1000, est_credits=50.0, source="mock")
    record_usage(db_session, kind="tts", units=10000, est_credits=45.0, source="dryrun")

    # Spent total should be 0.0, not 95.0
    summary = get_credit_summary(db_session, settings)
    assert summary["total_spent"] == 0.0
    assert summary["remaining"] == 100.0

    # Budget guard passes because mock/dryrun is excluded
    check_budget_guard(db_session, planned_credits=5.0, settings=settings)

    # Spike rows count towards spent
    record_usage(db_session, kind="tts", units=1000, est_credits=15.0, source="spike")
    summary_spike = get_credit_summary(db_session, settings)
    assert summary_spike["total_spent"] == 15.0

    # Now add 70 credits of real live usage: total spent = 85 (15 spike + 70 live_test)
    record_usage(db_session, kind="tts", units=1000, est_credits=70.0, source="live_test")
    summary2 = get_credit_summary(db_session, settings)
    assert summary2["total_spent"] == 85.0

    # Planned 10 credits -> remaining 5 < reserve 10 -> raises reserve error
    with pytest.raises(GnaniBudgetExceededError):
        check_budget_guard(db_session, planned_credits=10.0, settings=settings)


@pytest.mark.unit
def test_estimator_sanity_error_above_50_credits(db_session: Session):
    """EstimatorSanityError is raised whenever a single planned call exceeds 50 credits."""
    settings = Settings(
        GNANI_CREDIT_BUDGET_TOTAL=5000.0,
        GNANI_CREDIT_RESERVE=500.0,
    )

    # Planned 49.9 credits -> OK
    check_budget_guard(db_session, planned_credits=49.9, settings=settings)

    # Planned 50.1 credits -> EstimatorSanityError
    with pytest.raises(EstimatorSanityError) as exc:
        check_budget_guard(db_session, planned_credits=50.1, settings=settings)
    assert "sanity check failed" in str(exc.value).lower()
    assert "50.0" in str(exc.value)


@pytest.mark.unit
def test_reset_ledger_function(db_session: Session):
    """reset_ledger utility selectively purges usage records by source or entirely."""
    record_usage(db_session, kind="stt", units=10.0, est_credits=0.1, source="spike")
    record_usage(db_session, kind="stt", units=20.0, est_credits=0.2, source="live_test")

    assert get_credit_summary(db_session)["spent_by_source"] == {"spike": 0.1, "live_test": 0.2}

    # Reset only 'spike' rows
    counts = reset_ledger(db_session, source="spike")
    assert counts["deleted_usage"] == 1
    assert "spike" not in get_credit_summary(db_session)["spent_by_source"]
    assert get_credit_summary(db_session)["spent_by_source"] == {"live_test": 0.2}

    # Reset all remaining
    counts_all = reset_ledger(db_session)
    assert counts_all["deleted_usage"] == 1
    assert get_credit_summary(db_session)["spent_by_source"] == {}
