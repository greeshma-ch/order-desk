import pytest
from backend.app.api.admin import get_credits
from backend.app.api.health import get_health
from backend.app.config import Settings
from backend.app.main import root
from sqlalchemy.orm import Session


@pytest.mark.unit
def test_health_endpoint_ok(db_session: Session):
    data = get_health(db=db_session)
    assert data["status"] == "ok"
    assert data["database"] == "ok"


@pytest.mark.unit
def test_root_endpoint_ok():
    data = root()
    assert data["service"] == "Order Desk API"
    assert data["status"] == "running"


@pytest.mark.unit
def test_admin_credits_endpoint(db_session: Session, test_settings: Settings):
    test_settings.GNANI_DASHBOARD_BALANCE = 4999.29
    data = get_credits(db=db_session, settings=test_settings)
    assert "budget_total" in data
    assert "remaining" in data
    assert "dashboard_balance" in data
    assert data["dashboard_balance"] == 4999.29
    assert data["remaining"] == test_settings.GNANI_CREDIT_BUDGET_TOTAL
