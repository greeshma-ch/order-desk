"""backend/tests/integration/test_deadline_fixes_regression.py

Regression test suite for final deadline requirements:
1. Mode and Address flow:
   - Asks pickup/delivery if not stated; never defaults to pickup.
   - Asks address if delivery.
   - Receives address and completes readback.
2. Distinct dialogue state vs real order_status:
   - Responses include 'order_status' separate from dialogue 'state'.
   - Dialogue state is 'CUSTOMER_CONFIRMED' (never confused with OrderState.CONFIRMED).
   - 'order_status' is 'AWAITING_OWNER' after customer confirmation.
3. End-to-end availability loop:
   - Customer places order -> confirms.
   - Owner says 'chocolate khatam hai order {id}'.
   - Customer offered alternatives -> picks an alternative.
   - Order returns to 'AWAITING_OWNER'.
   - Owner accepts order -> transitions to 'CONFIRMED'.
4. GET /api/owner/orders readiness:
   - No startup hang or 500 error on fresh database or existing database.
"""

import pytest
from backend.app.db.init_db import init_db
from backend.app.db.models import Order
from backend.app.db.session import engine
from backend.app.engine.dialogue import reset_session
from backend.app.engine.state_machine import OrderState
from sqlalchemy.orm import Session
from starlette.testclient import TestClient


@pytest.mark.integration
def test_item1_mode_and_address_dialogue_flow(client: TestClient, db_session: Session):
    """(1) If customer hasn't said pickup or delivery, dialogue must ask it; never default to pickup.

    Ask for address if delivery.
    """
    reset_session(1, 101)

    # Turn 1: Item + weight + time, NO mode
    r1 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 101,
            "text": "1 kg chocolate cake kal shaam 6 baje",
            "lang_pref": "en",
        },
    )
    assert r1.status_code == 200
    res1 = r1.json()
    assert res1["state"] == "COLLECTING"
    assert res1["missing_slot"] == "mode"
    assert "pickup or delivery" in res1["reply_text"].lower()

    # Turn 2: Customer specifies delivery
    r2 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 101,
            "text": "home delivery please",
            "lang_pref": "en",
        },
    )
    assert r2.status_code == 200
    res2 = r2.json()
    assert res2["state"] == "COLLECTING"
    assert res2["missing_slot"] == "address"
    assert "address" in res2["reply_text"].lower()

    # Turn 3: Customer provides address
    r3 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 101,
            "text": "Flat 302, Green Valley Apartments, MG Road",
            "lang_pref": "en",
        },
    )
    assert r3.status_code == 200
    res3 = r3.json()
    assert res3["state"] == "AWAITING_CONFIRMATION"
    assert "delivery to flat 302, green valley apartments, mg road" in res3["summary"].lower()


@pytest.mark.integration
def test_item2_order_status_and_dialogue_state_separation(client: TestClient, db_session: Session):
    """(2) Simulator and customer responses must include 'order_status' separate from dialogue state.

    Rename dialogue state to CUSTOMER_CONFIRMED so it cannot be confused with OrderState.CONFIRMED.
    """
    reset_session(1, 102)

    # Initial order placement turn
    r1 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 102,
            "text": "1 kg chocolate cake kal 5 baje pickup",
            "lang_pref": "hinglish",
        },
    )
    assert r1.status_code == 200
    res1 = r1.json()
    assert res1["state"] == "AWAITING_CONFIRMATION"
    assert res1.get("order_status") is None  # Order not yet created

    # Customer confirms
    r2 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 102,
            "text": "haan confirm kar do",
            "lang_pref": "hinglish",
        },
    )
    assert r2.status_code == 200
    res2 = r2.json()
    assert res2["state"] == "CUSTOMER_CONFIRMED"
    assert res2["order_status"] == OrderState.AWAITING_OWNER.value
    assert res2["order_id"] is not None

    # Check database record matches
    db_order = db_session.get(Order, res2["order_id"])
    assert db_order.status == OrderState.AWAITING_OWNER.value


@pytest.mark.integration
def test_item3_availability_loop_end_to_end(client: TestClient, db_session: Session, respx_mock):
    """(3) End-to-end availability loop:

    Customer order -> customer confirms ->
    Owner says 'chocolate khatam hai order {id}' ->
    Customer is offered menu alternatives -> customer picks one ->
    Order returns to AWAITING_OWNER -> owner accepts.
    """

    # Mock Gnani TTS calls for owner voice command
    respx_mock.post(url__regex=r".*vachana\.ai.*").respond(
        status_code=200,
        content=b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x80>\x00\x00\x00}\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00",
        headers={"Content-Type": "audio/wav"},
    )

    reset_session(1, 103)

    # 1. Customer places order
    r1 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 103,
            "text": "1 kg chocolate cake kal shaam 6 baje pickup",
            "lang_pref": "hinglish",
        },
    )
    assert r1.status_code == 200
    # Customer confirms readback
    r2 = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 103,
            "text": "haan theek hai",
            "lang_pref": "hinglish",
        },
    )
    assert r2.status_code == 200
    order_id = r2.json()["order_id"]
    assert order_id is not None

    order = db_session.get(Order, order_id)
    assert order.status == OrderState.AWAITING_OWNER.value

    # 2. Owner says "chocolate khatam hai order {order_id}"
    r_owner = client.post(
        "/api/owner/command",
        json={
            "business_id": 1,
            "text": f"chocolate khatam hai order {order_id}",
            "lang": "hinglish",
        },
    )
    assert r_owner.status_code == 200
    owner_data = r_owner.json()
    assert owner_data["intent"] == "UNAVAILABLE"

    # If owner command creates draft readback, owner approves it
    r_confirm = client.post(
        "/api/owner/command",
        json={
            "business_id": 1,
            "text": "haan bhej do",
            "lang": "hinglish",
        },
    )
    assert r_confirm.status_code == 200

    # Verify order transitioned to CUSTOMER_CHOICE
    db_session.refresh(order)
    assert order.status == OrderState.CUSTOMER_CHOICE.value

    # 3. Customer is offered alternatives and picks one (e.g. "Vanilla Cake")
    r_cust_alt = client.post(
        "/api/simulator/send",
        json={
            "business_id": 1,
            "customer_id": 103,
            "text": "Vanilla Cake chalega",
            "lang_pref": "hinglish",
        },
    )
    assert r_cust_alt.status_code == 200
    cust_alt_data = r_cust_alt.json()
    assert cust_alt_data["state"] == "CUSTOMER_CONFIRMED"
    assert cust_alt_data["order_status"] == OrderState.AWAITING_OWNER.value
    assert "vanilla cake" in cust_alt_data["summary"].lower()

    # Verify order in DB returned to AWAITING_OWNER with updated items
    db_session.refresh(order)
    assert order.status == OrderState.AWAITING_OWNER.value
    assert "Vanilla Cake" in order.items_json

    # 4. Owner accepts updated order
    r_accept = client.post(
        "/api/owner/command",
        json={
            "business_id": 1,
            "text": f"order {order_id} accept kar lo, 30 minute mein",
            "lang": "hinglish",
        },
    )
    assert r_accept.status_code == 200

    # If readback prompted, owner says yes
    client.post(
        "/api/owner/command",
        json={
            "business_id": 1,
            "text": "haan",
            "lang": "hinglish",
        },
    )

    # 5. Order successfully transitions to CONFIRMED
    db_session.refresh(order)
    assert order.status == OrderState.CONFIRMED.value


@pytest.mark.integration
def test_item4_owner_orders_no_hang_or_500(client: TestClient, db_session: Session):
    """(4) Fix any startup hang or HTTP 500 on GET /api/owner/orders on a fresh database

    and on an existing one.
    """
    # 1. Test on current active database
    resp = client.get("/api/owner/orders?business_id=1")
    assert resp.status_code == 200
    data = resp.json()
    assert "orders" in data
    assert isinstance(data["orders"], list)

    # 2. Test init_db on fresh engine and ensure GET /api/owner/orders succeeds
    init_db(engine)
    resp2 = client.get("/api/owner/orders?business_id=1")
    assert resp2.status_code == 200


@pytest.mark.integration
def test_customer_text_api_e2e_flow(client: TestClient, db_session: Session):
    """End-to-end customer text order flow via /api/customer/text:

    Customer text order -> mode -> address if delivery -> 'haan' -> GET /api/owner/orders
    """
    reset_session(1, 9991)

    # 1. Customer text order
    r1 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 9991,
            "text": "1 kg chocolate cake kal shaam 6 baje",
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["state"] == "COLLECTING"
    assert d1["missing_slot"] == "mode"
    assert d1["order_status"] is None

    # 2. Mode
    r2 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 9991,
            "text": "home delivery please",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["state"] == "COLLECTING"
    assert d2["missing_slot"] == "address"

    # 3. Address
    r3 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 9991,
            "text": "Flat 401, Lotus Apartments, MG Road",
        },
    )
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["state"] == "AWAITING_CONFIRMATION"
    assert d3["missing_slot"] is None
    assert "delivery to Flat 401, Lotus Apartments, MG Road" in d3["summary"]

    # 4. haan (confirm)
    r4 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 9991,
            "text": "haan",
        },
    )
    assert r4.status_code == 200
    d4 = r4.json()
    assert d4["state"] == "CUSTOMER_CONFIRMED"
    assert d4["order_status"] == OrderState.AWAITING_OWNER.value
    order_id = d4["order_id"]
    assert order_id is not None

    # 5. GET /api/owner/orders
    r5 = client.get("/api/owner/orders?business_id=1")
    assert r5.status_code == 200
    orders = r5.json()["orders"]
    matching = [o for o in orders if o["id"] == order_id]
    assert len(matching) == 1
    ord_data = matching[0]
    assert ord_data["status"] == OrderState.AWAITING_OWNER.value
    assert ord_data["mode"] == "delivery"
    assert ord_data["address"] == "Flat 401, Lotus Apartments, MG Road"
