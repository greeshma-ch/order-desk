from backend.app.config import Settings, get_settings
from backend.app.db.session import get_db
from backend.app.gnani.ledger import get_credit_summary
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

router = APIRouter()


@router.get("/admin/credits")
def get_credits(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return get_credit_summary(db=db, settings=settings)
