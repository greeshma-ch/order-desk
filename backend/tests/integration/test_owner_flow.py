"""backend/tests/integration/test_owner_flow.py

Comprehensive integration test suite for Owner Loop, Outbox, State Machine,
and Reminder Timers per Phase 2 specifications.
"""

import json
from datetime import datetime, timedelta, timezone

import pytest
from backend.app.config import get_settings
from backend.app.db.models import Business, Customer, MenuItem, Order, Outbox, Reminder
from backend.app.engine.reminders import process_due_reminders
from backend.app.engine.state_machine import OrderState


@pytest.fixture(autouse=True)
def mock_gnani_network(respx_mock, sample_wav_bytes):
    settings = get_settings()
    respx_mock.post(f"{settings.GNANI_BASE_URL.rstrip('/')}/api/v1/tts/inference").respond(
        200, content=sample_wav_bytes, headers={"Content-Type": "audio/wav"}
    )
    respx_mock.post(f"{settings.GNANI_BASE_URL.rstrip('/')}/stt/v3").respond(
        200, json={"transcript": "order confirm", "detected_language_code": "hi-IN"}
    )


@pytest.fixture(autouse=True)
def setup_seed_data(db_session):
    # Setup test business, owner, customer, and menu
    b = Business(
        id=1,
        name="Sweet Treats Bakery",
        type="bakery",
        auto_send_json="{}",
        tz="Asia/Kolkata",
    )
    db_session.add(b)

    c = Customer(
        id=1,
        business_id=1,
        wa_id_enc_or_hash="wa_test_123",
        display_name="Rina",
        lang_pref="hinglish",
    )
    db_session.add(c)

    items = [
        MenuItem(
            id=1,
            business_id=1,
            name="Chocolate Cake",
            aliases_json=json.dumps({"aliases": ["chocolate cake", "cake"]}),
            category="bakery",
            unit="kg",
            prep_minutes=60,
            available=True,
        ),
        MenuItem(
            id=2,
            business_id=1,
            name="Vanilla Cake",
            aliases_json=json.dumps({"aliases": ["vanilla cake", "cake"]}),
            category="bakery",
            unit="kg",
            prep_minutes=60,
            available=True,
        ),
    ]
    db_session.add_all(items)
    db_session.commit()


class TestOwnerFlowIntegration:
    def test_full_owner_acceptance_and_dispatch_flow(self, client, db_session):
        # 1. Customer places complete order
        r1 = client.post(
            "/api/simulator/send",
            json={
                "business_id": 1,
                "customer_id": 1,
                "text": "ek kilo chocolate cake kal shaam paanch baje pickup",
                "lang_pref": "hinglish",
            },
        )
        assert r1.status_code == 200
        # Say yes to read-back
        r2 = client.post(
            "/api/simulator/send",
            json={
                "business_id": 1,
                "customer_id": 1,
                "text": "haan bhej do",
                "lang_pref": "hinglish",
            },
        )
        assert r2.status_code == 200
        order_id = r2.json()["order_id"]
        assert order_id is not None

        # Verify order in DB is AWAITING_OWNER
        order = db_session.query(Order).filter(Order.id == order_id).first()
        assert order.status == OrderState.AWAITING_OWNER.value

        # Verify 3m and 10m reminders were scheduled
        reminders = db_session.query(Reminder).filter(Reminder.order_id == order_id).all()
        assert len(reminders) == 2
        r_types = {r.type for r in reminders}
        assert "owner_nudge" in r_types
        assert "owner_silence_customer_notice" in r_types

        # 2. Owner receives order on panel
        r_orders = client.get("/api/owner/orders?business_id=1")
        assert r_orders.status_code == 200
        orders_list = r_orders.json()["orders"]
        assert any(o["id"] == order_id for o in orders_list)

        # 3. Owner speaks/types acceptance command:
        # "Rina ka cake kal paanch baje tak ho jayega"
        r_cmd = client.post(
            "/api/owner/text",
            json={
                "business_id": 1,
                "text": "Rina ka cake kal paanch baje tak ho jayega",
                "lang": "hinglish",
            },
        )
        assert r_cmd.status_code == 200
        cmd_data = r_cmd.json()
        assert cmd_data["intent"] == "ACCEPT"
        assert cmd_data["state"] == "draft"
        # Read-back phrasing checked:
        assert "Rina ko bolunga" in cmd_data["reply_text"]
        assert "Bhej doon?" in cmd_data["reply_text"]
        assert cmd_data["reply_audio_base64"] is not None

        # Draft exists in outbox
        outbox_draft = (
            db_session.query(Outbox)
            .filter(Outbox.order_id == order_id, Outbox.state == "draft")
            .first()
        )
        assert outbox_draft is not None
        assert outbox_draft.template_key == "order_confirmed"

        # 4. Owner confirms: "ha bhej do"
        r_confirm = client.post(
            "/api/owner/text",
            json={
                "business_id": 1,
                "text": "ha bhej do",
                "lang": "hinglish",
            },
        )
        assert r_confirm.status_code == 200
        confirm_data = r_confirm.json()
        assert confirm_data["intent"] == "CONFIRM_ACTION"
        assert confirm_data["state"] == "sent"
        assert "Bhej diya" in confirm_data["reply_text"]

        # Order transitions to CONFIRMED
        db_session.refresh(order)
        assert order.status == OrderState.CONFIRMED.value

        # Reminders are cancelled
        for r in reminders:
            db_session.refresh(r)
            assert r.state == "cancelled"

        # 5. Owner dispatches: "order tayyar hai, customer ko bolo delivery boy 20 mins mein delivery kar dega"
        r_dispatch = client.post(
            "/api/owner/text",
            json={
                "business_id": 1,
                "text": "order tayyar hai, customer ko bolo delivery boy 20 mins mein delivery kar dega",
                "lang": "hinglish",
            },
        )
        assert r_dispatch.status_code == 200
        disp_data = r_dispatch.json()
        assert disp_data["intent"] == "READY_AND_DISPATCH"
        assert "20 mins" in disp_data["reply_text"]

        # Approve dispatch draft
        r_approve_disp = client.post(
            "/api/owner/text",
            json={
                "business_id": 1,
                "text": "yes",
                "lang": "hinglish",
            },
        )
        assert r_approve_disp.status_code == 200

        # Verify atomic transition in DB to OUT_FOR_DELIVERY
        db_session.refresh(order)
        assert order.status == OrderState.OUT_FOR_DELIVERY.value
        assert order.delivery_eta_minutes == 20

    def test_auto_send_configuration(self, client, db_session):
        # Configure business for auto_send on order_confirmed
        b = db_session.query(Business).filter(Business.id == 1).first()
        b.auto_send_json = json.dumps({"order_confirmed": True})
        db_session.commit()

        # Create active order
        order = Order(
            business_id=1,
            customer_id=1,
            status=OrderState.AWAITING_OWNER.value,
            items_json=json.dumps([{"name": "Chocolate Cake", "quantity": 1}]),
            lang="hinglish",
        )
        db_session.add(order)
        db_session.commit()
        db_session.refresh(order)

        # Owner accepts
        r_cmd = client.post(
            "/api/owner/text",
            json={
                "business_id": 1,
                "text": f"order {order.id} accept kar lo, kal 5 baje tak ho jayega",
                "lang": "hinglish",
            },
        )
        assert r_cmd.status_code == 200
        cmd_data = r_cmd.json()
        assert cmd_data["intent"] == "ACCEPT"
        # Since auto_send is True, it automatically sent
        assert cmd_data["state"] == "sent"
        assert "message bhej diya hai" in cmd_data["reply_text"]

        db_session.refresh(order)
        assert order.status == OrderState.CONFIRMED.value

    def test_item_unavailable_flow(self, client, db_session):
        order = Order(
            business_id=1,
            customer_id=1,
            status=OrderState.AWAITING_OWNER.value,
            items_json=json.dumps([{"name": "Chocolate Cake", "quantity": 1}]),
            lang="hinglish",
        )
        db_session.add(order)
        db_session.commit()
        db_session.refresh(order)

        # Owner reports item unavailable
        r_cmd = client.post(
            "/api/owner/text",
            json={
                "business_id": 1,
                "text": f"chocolate khatam hai order {order.id} mein",
                "lang": "hinglish",
            },
        )
        assert r_cmd.status_code == 200
        cmd_data = r_cmd.json()
        assert cmd_data["intent"] == "UNAVAILABLE"
        assert "Bhej doon?" in cmd_data["reply_text"]

        # Owner confirms read-back
        client.post(
            "/api/owner/text",
            json={"business_id": 1, "text": "ha bhej do", "lang": "hinglish"},
        )

        db_session.refresh(order)
        assert order.status == OrderState.CUSTOMER_CHOICE.value

    def test_ambiguity_when_multiple_orders_active(self, client, db_session):
        o1 = Order(
            business_id=1, customer_id=1, status=OrderState.AWAITING_OWNER.value, lang="hinglish"
        )
        o2 = Order(
            business_id=1, customer_id=1, status=OrderState.AWAITING_OWNER.value, lang="hinglish"
        )
        db_session.add_all([o1, o2])
        db_session.commit()

        # Owner says "ready hai" without ref
        r = client.post(
            "/api/owner/text",
            json={"business_id": 1, "text": "Ready hai", "lang": "hinglish"},
        )
        assert r.status_code == 200
        data = r.json()
        assert "Kaun sa order?" in data["reply_text"]
        assert f"Order {o1.id}" in data["reply_text"]
        assert f"Order {o2.id}" in data["reply_text"]

    def test_owner_silence_fake_clock_reminders(self, client, db_session):
        base_time = datetime(2026, 11, 8, 12, 0, 0, tzinfo=timezone.utc)
        order = Order(
            business_id=1,
            customer_id=1,
            status=OrderState.AWAITING_OWNER.value,
            items_json=json.dumps([{"name": "Vanilla Cake", "quantity": 1}]),
            lang="hinglish",
            created_at=base_time,
        )
        db_session.add(order)
        db_session.commit()
        db_session.refresh(order)

        rem_3m = Reminder(
            order_id=order.id,
            type="owner_nudge",
            due_at=base_time + timedelta(minutes=3),
            state="pending",
        )
        rem_10m = Reminder(
            order_id=order.id,
            type="owner_silence_customer_notice",
            due_at=base_time + timedelta(minutes=10),
            state="pending",
        )
        db_session.add_all([rem_3m, rem_10m])
        db_session.commit()

        # Advance fake clock by 4 minutes: 3-min owner nudge triggers
        t_plus_4 = base_time + timedelta(minutes=4)
        acts_4 = process_due_reminders(db_session, now=t_plus_4)
        assert len(acts_4) == 1
        assert acts_4[0]["action"] == "owner_nudge"

        db_session.refresh(rem_3m)
        db_session.refresh(rem_10m)
        assert rem_3m.state == "done"
        assert rem_10m.state == "pending"

        # Advance fake clock by 11 minutes: 10-min customer busy notice triggers
        t_plus_11 = base_time + timedelta(minutes=11)
        acts_11 = process_due_reminders(db_session, now=t_plus_11)
        assert len(acts_11) == 1
        assert acts_11[0]["action"] == "sent_busy_notice"

        db_session.refresh(rem_10m)
        assert rem_10m.state == "done"

        # Verify busy notice outbox message was sent to customer
        busy_outbox = (
            db_session.query(Outbox)
            .filter(Outbox.order_id == order.id, Outbox.template_key == "owner_busy_notice")
            .first()
        )
        assert busy_outbox is not None
        assert busy_outbox.state == "sent"
        assert "busy" in busy_outbox.rendered_text.lower()

    def test_tap_actions_fallback(self, client, db_session):
        order = Order(
            business_id=1,
            customer_id=1,
            status=OrderState.AWAITING_OWNER.value,
            items_json=json.dumps([{"name": "Chocolate Cake", "quantity": 1}]),
            lang="hinglish",
        )
        db_session.add(order)
        db_session.commit()
        db_session.refresh(order)

        # Tap Accept
        r_acc = client.post(
            f"/api/owner/orders/{order.id}/action",
            json={"action": "accept", "eta_minutes": 45},
        )
        assert r_acc.status_code == 200
        assert r_acc.json()["order_status"] == OrderState.CONFIRMED.value

        # Tap Ready
        r_ready = client.post(
            f"/api/owner/orders/{order.id}/action",
            json={"action": "ready"},
        )
        assert r_ready.status_code == 200
        assert r_ready.json()["order_status"] == OrderState.READY.value

        # Tap Out for delivery
        r_out = client.post(
            f"/api/owner/orders/{order.id}/action",
            json={"action": "out_for_delivery", "eta_minutes": 15, "rider": "Bikash"},
        )
        assert r_out.status_code == 200
        assert r_out.json()["order_status"] == OrderState.OUT_FOR_DELIVERY.value
