from backend.app.db.session import get_db
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

router = APIRouter()


@router.get("/health")
def get_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={"status": "error", "database": f"unhealthy: {exc}"},
        )

    return {
        "status": "ok",
        "database": db_status,
    }
