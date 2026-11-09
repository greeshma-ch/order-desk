from backend.app.config import Settings, get_settings
from backend.app.db.session import get_db
from backend.app.gnani.ledger import get_credit_summary
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

router = APIRouter()


class AdminCreditsResponse(BaseModel):
    budget_total: float
    credit_reserve: float
    daily_cap: float | None = None
    total_spent: float
    remaining: float
    dashboard_balance: float | None = None
    dashboard_variance_pct: float | None = None
    cache_hits: int
    spent_by_source: dict[str, float]


@router.get("/admin/credits", response_model=AdminCreditsResponse)
def get_credits(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return get_credit_summary(db=db, settings=settings)
