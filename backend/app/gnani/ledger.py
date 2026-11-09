from datetime import datetime, time, timezone

from backend.app.config import Settings, get_settings
from backend.app.db.models import GnaniUsage, utc_now
from backend.app.gnani.exceptions import EstimatorSanityError, GnaniBudgetExceededError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

# Mock and dryrun calls are synthetic and excluded from spent totals (live spike rows count)
EXCLUDED_FROM_SPENT = ("mock", "dryrun")
MAX_SINGLE_CALL_CREDITS = 50.0


def calculate_stt_cost(duration_seconds: float, settings: Settings | None = None) -> float:
    if settings is None:
        settings = get_settings()
    minutes = max(0.0, duration_seconds) / 60.0
    return round(minutes * settings.GNANI_COST_STT_PER_MIN, 4)


def calculate_tts_cost(char_count: int, settings: Settings | None = None) -> float:
    if settings is None:
        settings = get_settings()
    chars = max(0, char_count)
    return round((chars / 1000.0) * settings.GNANI_COST_TTS_PER_1K_CHARS, 4)


def check_budget_guard(
    db: Session,
    planned_credits: float = 0.0,
    settings: Settings | None = None,
) -> None:
    """Checks whether the planned call exceeds sanity limits, total budget, reserve buffer, or daily cap."""
    if settings is None:
        settings = get_settings()

    # 0. Sanity guard: single planned call exceeding 50 credits indicates corrupt duration/text
    if planned_credits > MAX_SINGLE_CALL_CREDITS:
        raise EstimatorSanityError(
            f"Planned Gnani call cost sanity check failed: {planned_credits:.2f} credits exceeds the "
            f"{MAX_SINGLE_CALL_CREDITS:.1f} max per-call sanity threshold. Check audio duration or character count."
        )

    # Total spent credits (mock and spike calls excluded)
    total_spent_query = select(func.coalesce(func.sum(GnaniUsage.est_credits), 0.0)).where(
        GnaniUsage.source.notin_(EXCLUDED_FROM_SPENT)
    )
    total_spent: float = float(db.execute(total_spent_query).scalar_one())

    # 1. Total budget exceeded
    if (total_spent + planned_credits) > settings.GNANI_CREDIT_BUDGET_TOTAL:
        raise GnaniBudgetExceededError(
            f"Gnani credit budget exceeded: spent {total_spent:.2f} + planned {planned_credits:.2f} "
            f"> total budget {settings.GNANI_CREDIT_BUDGET_TOTAL:.2f}"
        )

    # 2. Reserve reached
    remaining = settings.GNANI_CREDIT_BUDGET_TOTAL - (total_spent + planned_credits)
    if remaining < settings.GNANI_CREDIT_RESERVE:
        raise GnaniBudgetExceededError(
            f"Gnani credit reserve threshold reached: remaining {remaining:.2f} "
            f"< reserve {settings.GNANI_CREDIT_RESERVE:.2f}"
        )

    # 2b. Demo slice check (SPEC section 17: demo and judge traffic allocation = 2,000 credits)
    if settings.DEMO_MODE:
        demo_spent_q = select(func.coalesce(func.sum(GnaniUsage.est_credits), 0.0)).where(
            GnaniUsage.source == "demo"
        )
        demo_spent: float = float(db.execute(demo_spent_q).scalar_one())
        if (demo_spent + planned_credits) > 2000.0:
            raise GnaniBudgetExceededError(
                f"DEMO_MODE credit slice reached: spent {demo_spent:.2f} + planned {planned_credits:.2f} > 2000.00"
            )

    # 3. Daily cap check
    if settings.GNANI_DAILY_CREDIT_CAP is not None and settings.GNANI_DAILY_CREDIT_CAP > 0:
        tz = settings.get_tz()
        now_local = datetime.now(tz)
        today_start_local = datetime.combine(now_local.date(), time.min, tzinfo=tz)
        today_start_utc = today_start_local.astimezone(timezone.utc)

        today_spent_query = select(func.coalesce(func.sum(GnaniUsage.est_credits), 0.0)).where(
            GnaniUsage.at >= today_start_utc,
            GnaniUsage.source.notin_(EXCLUDED_FROM_SPENT),
        )
        today_spent: float = float(db.execute(today_spent_query).scalar_one())

        if (today_spent + planned_credits) > settings.GNANI_DAILY_CREDIT_CAP:
            raise GnaniBudgetExceededError(
                f"Gnani daily credit cap reached: today's spent {today_spent:.2f} + "
                f"planned {planned_credits:.2f} > cap {settings.GNANI_DAILY_CREDIT_CAP:.2f}"
            )


def record_usage(
    db: Session,
    kind: str,
    units: float,
    est_credits: float,
    source: str = "live_test",
    cache_hit: bool = False,
) -> GnaniUsage:
    """Records an entry in the gnani_usage ledger."""
    row = GnaniUsage(
        at=utc_now(),
        kind=kind,
        units=units if not cache_hit else 0.0,
        est_credits=est_credits if not cache_hit else 0.0,
        source=source,
        cache_hit_bool=cache_hit,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_credit_summary(db: Session, settings: Settings | None = None) -> dict:
    """Returns credit summary: spent, remaining, by source, total cache hits, and dashboard balance."""
    if settings is None:
        settings = get_settings()

    total_spent_q = select(func.coalesce(func.sum(GnaniUsage.est_credits), 0.0)).where(
        GnaniUsage.source.notin_(EXCLUDED_FROM_SPENT)
    )
    total_spent: float = float(db.execute(total_spent_q).scalar_one())

    # Spent by source (reports all sources including mock and spike for auditing)
    by_source_q = select(
        GnaniUsage.source, func.coalesce(func.sum(GnaniUsage.est_credits), 0.0)
    ).group_by(GnaniUsage.source)
    by_source = {source: round(float(credits), 4) for source, credits in db.execute(by_source_q)}

    # Total cache hits
    cache_hits_q = select(func.count(GnaniUsage.id)).where(GnaniUsage.cache_hit_bool.is_(True))
    cache_hits: int = int(db.execute(cache_hits_q).scalar_one())

    remaining = max(0.0, settings.GNANI_CREDIT_BUDGET_TOTAL - total_spent)

    dashboard_variance_pct: float | None = None
    if settings.GNANI_DASHBOARD_BALANCE is not None and settings.GNANI_DASHBOARD_BALANCE > 0:
        dashboard_variance_pct = round(
            ((remaining - settings.GNANI_DASHBOARD_BALANCE) / settings.GNANI_DASHBOARD_BALANCE)
            * 100.0,
            4,
        )

    return {
        "budget_total": settings.GNANI_CREDIT_BUDGET_TOTAL,
        "credit_reserve": settings.GNANI_CREDIT_RESERVE,
        "daily_cap": settings.GNANI_DAILY_CREDIT_CAP,
        "total_spent": round(total_spent, 4),
        "remaining": round(remaining, 4),
        "dashboard_balance": settings.GNANI_DASHBOARD_BALANCE,
        "dashboard_variance_pct": dashboard_variance_pct,
        "cache_hits": cache_hits,
        "spent_by_source": by_source,
    }
