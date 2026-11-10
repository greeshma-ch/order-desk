"""backend/tests/integration/test_customer_dialogue.py

Integration tests for customer multi-turn dialogue simulation:
- Incomplete order: missing slot asked one at a time
- Complete order: read-back required
- Affirmation creates Order row with AWAITING_OWNER status and OrderEvent log
- Fourth failed clarification transitions to NEEDS_HUMAN
- Idempotent re-send with same provider_msg_id does not duplicate order
"""

import pytest
from backend.app.db.models import Business, Customer, Order, OrderEvent
from backend.app.engine.dialogue import reset_session
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


@pytest.fixture(autouse=True)
def setup_dialogue_db(db_session: Session):
    # Ensure test business and customer exist
    biz = Business(
        id=1,
        name="Agartala Sweets & Bakery",
        type="bakery",
        config_json="{}",
        auto_send_json="{}",
        tz="Asia/Kolkata",
    )
    cust = Customer(
        id=1,
        business_id=1,
        wa_id_enc_or_hash="test_wa_hash",
        display_name="Rina",
        lang_pref="hinglish",
    )
    db_session.add(biz)
    db_session.add(cust)
    db_session.commit()
    reset_session(1, 1)
    yield
    reset_session(1, 1)


@pytest.mark.integration
def test_customer_dialogue_flow_and_order_creation(client: TestClient, db_session: Session):
    """Full dialogue flow: incomplete order -> asks one slot -> readback -> confirmation -> order row created."""
    # Turn 1: Incomplete order (missing weight/quantity and time)
    r1 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 1,
            "text": "chocolate cake chahiye",
            "lang_pref": "hinglish",
        },
    )
    assert r1.status_code == 200
    data1 = r1.json()
    assert data1["state"] == "COLLECTING"
    assert data1["missing_slot"] in ("weight_or_qty", "time")
    assert "kitna chahiye" in data1["reply_text"].lower() or "weight" in data1["reply_text"].lower()

    # Turn 2: Customer provides weight
    r2 = client.post(
        "/api/simulator/send",
        json={"business_id": 1, "customer_id": 1, "text": "1 kg", "lang_pref": "hinglish"},
    )
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["state"] == "COLLECTING"
    assert data2["missing_slot"] == "time"
    assert "kitne baje" in data2["reply_text"].lower() or "time" in data2["reply_text"].lower()

    # Turn 3: Customer provides pickup time -> All required slots present -> Read-back
    r3 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 1,
            "text": "kal shaam 5 baje pickup karunga",
            "lang_pref": "hinglish",
        },
    )
    assert r3.status_code == 200
    data3 = r3.json()
    assert data3["state"] == "AWAITING_CONFIRMATION"
    assert (
        "confirm" in data3["reply_text"].lower() or "note kar liya" in data3["reply_text"].lower()
    )
    assert "1.0 kg" in data3["summary"] or "1 kg" in data3["summary"]

    # No order row should exist yet
    orders_pre = db_session.execute(select(Order)).scalars().all()
    assert len(orders_pre) == 0

    # Turn 4: Customer confirms ("haan confirm kar do")
    r4 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 1,
            "text": "haan confirm kar do",
            "lang_pref": "hinglish",
        },
    )
    assert r4.status_code == 200
    data4 = r4.json()
    assert data4["state"] == "CUSTOMER_CONFIRMED"
    assert data4["order_status"] == "AWAITING_OWNER"
    assert data4["order_id"] is not None

    # Verify Order row created in DB
    order = db_session.execute(select(Order).where(Order.id == data4["order_id"])).scalar_one()
    assert order.status == "AWAITING_OWNER"
    assert order.mode == "pickup"
    assert "Chocolate Cake" in order.items_json

    # Verify OrderEvent created
    events = (
        db_session.execute(select(OrderEvent).where(OrderEvent.order_id == order.id))
        .scalars()
        .all()
    )
    assert len(events) == 1
    assert events[0].type == "ORDER_CREATED"


@pytest.mark.integration
def test_customer_dialogue_fourth_failed_clarification_needs_human(
    client: TestClient, db_session: Session
):
    """Fourth failed clarification turn transitions to NEEDS_HUMAN."""
    # 4 meaningless messages
    for i in range(1, 4):
        r = client.post(
            "/api/simulator/send",
            json={
                "business_id": 1,
                "customer_id": 1,
                "text": f"random meaningless text {i}",
                "lang_pref": "en",
            },
        )
        assert r.status_code == 200
        assert r.json()["state"] == "COLLECTING"

    # 4th failure
    r4 = client.post(
        "/api/simulator/send",
        json={"business_id": 1, "customer_id": 1, "text": "still confused", "lang_pref": "en"},
    )
    assert r4.status_code == 200
    data = r4.json()
    assert data["state"] == "NEEDS_HUMAN"
    assert (
        "team member will assist" in data["reply_text"].lower()
        or "trouble" in data["reply_text"].lower()
    )


@pytest.mark.integration
def test_customer_dialogue_idempotent_resend(client: TestClient, db_session: Session):
    """Re-sending identical provider_msg_id does not duplicate or re-advance state."""
    msg_id = "msg_unique_12345"

    r1 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 1,
            "text": "1 kg chocolate cake kal shaam 5 baje pickup",
            "lang_pref": "hinglish",
            "provider_msg_id": msg_id,
        },
    )
    assert r1.status_code == 200
    res1 = r1.json()

    # Re-send with same provider_msg_id
    r2 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 1,
            "text": "1 kg chocolate cake kal shaam 5 baje pickup",
            "lang_pref": "hinglish",
            "provider_msg_id": msg_id,
        },
    )
    assert r2.status_code == 200
    res2 = r2.json()
    assert res2["state"] == res1["state"]
    assert res2["reply_text"] == res1["reply_text"]
    assert res2["order_id"] == res1["order_id"]
