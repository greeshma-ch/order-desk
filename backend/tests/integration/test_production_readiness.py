"""backend/tests/integration/test_production_readiness.py

Integration tests for production readiness:
1. Non-null list fields on /api/owner/orders, /api/owner/menu, /api/track/{token}.
2. Full delivery address preservation (no truncation).
3. tracking_token / tracking_url in customer and owner responses.
4. Voice updates: outbox approval synthesizes & stores audio, retrievable via GET /api/audio/{id},
   and included in voice_message_urls on /api/track/{token} and owner/customer responses.
5. Restart-persistence: order and reminders survive engine disposal & app restart against the same DB.
"""

import json
import os
import time

import pytest
from backend.app.db.base import Base
from backend.app.db.init_db import init_db
from backend.app.db.models import Business, Customer, Order, Outbox, Reminder
from backend.app.db.session import get_db
from backend.app.engine.dialogue import reset_session
from backend.app.engine.outbox import create_outbox_item
from backend.app.main import app
from backend.tests.conftest import generate_test_wav
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker


@pytest.mark.integration
def test_non_null_list_fields_and_tracking_token(client: TestClient, db_session: Session):
    """Ensure list fields never return null and tracking_token/tracking_url are exposed."""
    biz = db_session.get(Business, 1)
    if not biz:
        db_session.add(Business(id=1, name="Bakery", type="bakery"))
        db_session.commit()
    cust = db_session.get(Customer, 501)
    if not cust:
        db_session.add(Customer(id=501, business_id=1, wa_id_enc_or_hash="c501", display_name="C"))
        db_session.commit()

    # Empty menu returns []
    menu_resp = client.get("/api/owner/menu?business_id=999")
    assert menu_resp.status_code == 200
    assert menu_resp.json()["menu"] == []

    # Empty orders returns []
    orders_resp = client.get("/api/owner/orders?business_id=999")
    assert orders_resp.status_code == 200
    assert orders_resp.json()["orders"] == []

    # Order with items_json="null" still returns items=[]
    order = Order(
        business_id=1,
        customer_id=501,
        channel="simulator",
        status="AWAITING_OWNER",
        items_json="null",
        mode="pickup",
        lang="hinglish",
        tracking_token="tok_null_check",
    )
    db_session.add(order)
    db_session.commit()
    db_session.refresh(order)

    orders_resp2 = client.get("/api/owner/orders?business_id=1")
    assert orders_resp2.status_code == 200
    matched = [o for o in orders_resp2.json()["orders"] if o["id"] == order.id][0]
    assert matched["items"] == []
    assert matched["voice_message_urls"] == []
    assert matched["draft_outbox"] == []
    assert matched["tracking_token"] == "tok_null_check"
    assert matched["tracking_url"] == "/api/track/tok_null_check"


@pytest.mark.integration
def test_full_delivery_address_preserved(client: TestClient, db_session: Session):
    """Ensure multi-part delivery addresses like 'Flat 401, Lotus Apartments, MG Road' are not truncated."""
    reset_session(1, 502)

    r1 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 502,
            "text": "1 kg chocolate cake kal shaam 6 baje",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["missing_slot"] == "mode"

    r2 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 502,
            "text": "home delivery please",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["missing_slot"] == "address"

    full_addr = "Flat 401, Lotus Apartments, MG Road"
    r3 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 502,
            "text": full_addr,
        },
    )
    assert r3.status_code == 200
    assert full_addr in r3.json()["summary"]

    r4 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 502,
            "text": "haan",
        },
    )
    assert r4.status_code == 200
    d4 = r4.json()
    order_id = d4["order_id"]
    assert d4["tracking_token"] is not None
    assert d4["tracking_url"] == f"/api/track/{d4['tracking_token']}"

    # Check owner orders & tracking endpoint
    owner_orders = client.get("/api/owner/orders?business_id=1").json()["orders"]
    found = [o for o in owner_orders if o["id"] == order_id][0]
    assert found["address"] == full_addr

    track_resp = client.get(d4["tracking_url"])
    assert track_resp.status_code == 200
    assert track_resp.json()["address_text"] == full_addr


@pytest.mark.integration
def test_approved_outbox_produces_retrievable_voice_audio(
    client: TestClient, db_session: Session, monkeypatch
):
    """Approved outbox update synthesizes Timbre WAV, stores in DB, and serves GET /api/audio/{id}."""
    sample_wav = generate_test_wav(0.5)

    def fake_tts(text, lang="hinglish", db=None, source="pilot", **kwargs):
        return sample_wav

    monkeypatch.setattr("backend.app.engine.outbox.tts", fake_tts)

    reset_session(1, 503)
    client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 503,
            "text": "1 kg chocolate cake kal 5 baje pickup",
        },
    )
    conf = client.post(
        "/api/customer/text",
        json={"business_id": 1, "customer_id": 503, "text": "haan"},
    ).json()
    order_id = conf["order_id"]
    tracking_url = conf["tracking_url"]

    # Create a draft outbox item (e.g. order_confirmed) and approve it
    draft = create_outbox_item(
        db=db_session,
        order_id=order_id,
        to_party="customer",
        template_key="order_confirmed",
        slots={"eta": "30 mins", "order_no": order_id},
        lang="hinglish",
        auto_send=False,
    )
    assert isinstance(draft, Outbox)

    approve_resp = client.post(f"/api/outbox/{draft.id}/approve")
    assert approve_resp.status_code == 200
    approve_data = approve_resp.json()
    assert len(approve_data["voice_message_urls"]) >= 1

    audio_url = approve_data["voice_message_urls"][-1]
    assert audio_url.startswith("/api/audio/")

    # Fetch audio file
    audio_resp = client.get(audio_url)
    assert audio_resp.status_code == 200
    assert audio_resp.headers["content-type"].startswith("audio/wav")
    assert audio_resp.content == sample_wav

    # Verify track endpoint exposes the same URL
    track_data = client.get(tracking_url).json()
    assert audio_url in track_data["voice_message_urls"]

    # Verify owner order list & detail expose the same URL
    owner_orders = client.get("/api/owner/orders?business_id=1").json()["orders"]
    matched = [o for o in owner_orders if o["id"] == order_id][0]
    assert audio_url in matched["voice_message_urls"]

    detail = client.get(f"/api/owner/orders/{order_id}").json()
    assert audio_url in detail["voice_message_urls"]


@pytest.mark.integration
def test_restart_persistence_order_and_reminders(tmp_path):
    """Create an order, restart the app/engine against the same DB, confirm order & reminders persist."""
    pg_url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if pg_url.startswith("postgres://"):
        pg_url = pg_url.replace("postgres://", "postgresql://", 1)

    if pg_url.startswith("postgresql"):
        db_url = pg_url
        connect_args = {}
    else:
        db_file = tmp_path / "restart_test.db"
        db_url = f"sqlite:///{db_file.as_posix()}"
        connect_args = {"check_same_thread": False}

    # --- Boot 1 ---
    engine1 = create_engine(db_url, connect_args=connect_args)
    if pg_url.startswith("postgresql"):
        Base.metadata.drop_all(bind=engine1)
    init_db(engine1)
    Session1 = sessionmaker(autocommit=False, autoflush=False, bind=engine1)

    def override_db1():
        db = Session1()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db1
    reset_session(1, 601)
    with TestClient(app) as c1:
        r1 = c1.post(
            "/api/customer/text",
            json={
                "business_id": 1,
                "customer_id": 601,
                "text": "1 kg chocolate cake kal shaam 6 baje",
            },
        )
        assert r1.status_code == 200
        c1.post(
            "/api/customer/text",
            json={"business_id": 1, "customer_id": 601, "text": "home delivery"},
        )
        c1.post(
            "/api/customer/text",
            json={
                "business_id": 1,
                "customer_id": 601,
                "text": "Flat 401, Lotus Apartments, MG Road",
            },
        )
        r4 = c1.post(
            "/api/customer/text",
            json={"business_id": 1, "customer_id": 601, "text": "haan"},
        )
        assert r4.status_code == 200
        order_id = r4.json()["order_id"]
        assert order_id is not None

    app.dependency_overrides.clear()
    engine1.dispose()

    # --- Boot 2 (simulated app restart against the same DB) ---
    engine2 = create_engine(db_url, connect_args=connect_args)
    init_db(engine2)
    Session2 = sessionmaker(autocommit=False, autoflush=False, bind=engine2)

    def override_db2():
        db = Session2()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db2
    try:
        with TestClient(app) as c2:
            orders_resp = c2.get("/api/owner/orders?business_id=1")
            assert orders_resp.status_code == 200
            matched = [o for o in orders_resp.json()["orders"] if o["id"] == order_id]
            assert len(matched) == 1
            assert matched[0]["status"] == "AWAITING_OWNER"
            assert matched[0]["address"] == "Flat 401, Lotus Apartments, MG Road"
            assert json.loads(json.dumps(matched[0]["items"]))[0]["name"] == "Chocolate Cake"

        with Session2() as db2:
            reminders = (
                db2.execute(select(Reminder).where(Reminder.order_id == order_id)).scalars().all()
            )
            assert len(reminders) >= 2
            assert all(r.state == "pending" for r in reminders)
    finally:
        app.dependency_overrides.clear()
        engine2.dispose()


@pytest.mark.integration
def test_real_lifespan_startup_fresh_and_premigrated_sqlite(tmp_path, monkeypatch):
    """Starts the app via the real lifespan on a fresh and pre-migrated SQLite file within 10s."""
    import backend.app.db.session as db_session_mod
    import backend.app.main as main_mod

    db_file = tmp_path / "lifespan_startup.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    for phase in ("fresh", "pre-migrated"):
        test_engine = create_engine(db_url, connect_args={"check_same_thread": False})
        monkeypatch.setattr(db_session_mod, "engine", test_engine)
        monkeypatch.setattr(main_mod, "engine", test_engine)
        TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

        def _override_db():
            db = TestSession()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_db
        try:
            t0 = time.monotonic()
            with TestClient(app) as client:
                resp = client.get("/api/health")
                assert resp.status_code == 200, f"{phase} health check failed: {resp.text}"
                assert resp.json() == {"status": "ok", "database": "ok"}
            elapsed = time.monotonic() - t0
            assert elapsed < 10.0, f"{phase} lifespan startup took {elapsed:.2f}s (>= 10s)"
        finally:
            app.dependency_overrides.clear()
            test_engine.dispose()


@pytest.mark.integration
def test_owner_accept_with_eta_sets_eta_ready_at_event_and_voice(
    client: TestClient, db_session: Session, monkeypatch
):
    """Owner 'order X accept kar lo, 30 minute mein' stores eta_ready_at, ACCEPT payload, and voice."""
    from datetime import datetime, timezone

    from backend.app.db.models import OrderEvent

    sample_wav = generate_test_wav(0.3)
    monkeypatch.setattr("backend.app.engine.outbox.tts", lambda *a, **kw: sample_wav)

    reset_session(1, 701)
    client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 701,
            "text": "1 kg chocolate cake kal 5 baje pickup",
        },
    )
    conf = client.post(
        "/api/customer/text",
        json={"business_id": 1, "customer_id": 701, "text": "haan"},
    ).json()
    order_id = conf["order_id"]
    tracking_url = conf["tracking_url"]

    before_accept = datetime.now(timezone.utc)
    r_cmd = client.post(
        "/api/owner/command",
        json={
            "business_id": 1,
            "text": f"order {order_id} accept kar lo, 30 minute mein",
            "lang": "hinglish",
        },
    )
    assert r_cmd.status_code == 200
    assert r_cmd.json()["intent"] == "ACCEPT"

    r_yes = client.post(
        "/api/owner/command",
        json={"business_id": 1, "text": "haan", "lang": "hinglish"},
    )
    assert r_yes.status_code == 200

    order = db_session.get(Order, order_id)
    db_session.refresh(order)
    assert order.status == "CONFIRMED"
    assert order.eta_ready_at is not None
    assert order.delivery_eta_minutes == 30

    eta_utc = order.eta_ready_at
    if eta_utc.tzinfo is None:
        eta_utc = eta_utc.replace(tzinfo=timezone.utc)
    delta_mins = (eta_utc - before_accept).total_seconds() / 60.0
    assert 29.0 <= delta_mins <= 31.5

    # ACCEPT event payload includes ETA
    accept_ev = (
        db_session.execute(
            select(OrderEvent).where(OrderEvent.order_id == order_id, OrderEvent.type == "ACCEPT")
        )
        .scalars()
        .first()
    )
    assert accept_ev is not None
    ev_payload = json.loads(accept_ev.payload_json)
    assert ev_payload["extra"]["eta_minutes"] == 30
    assert ev_payload["extra"]["ready_at"] is not None

    # /api/owner/orders & /api/track/{token} expose eta_ready_at, delivery_eta_minutes, and voice URL
    owner_orders = client.get("/api/owner/orders?business_id=1").json()["orders"]
    matched = [o for o in owner_orders if o["id"] == order_id][0]
    assert matched["eta_ready_at"] is not None
    assert matched["delivery_eta_minutes"] == 30
    assert len(matched["voice_message_urls"]) >= 1

    track_data = client.get(tracking_url).json()
    assert track_data["eta_ready_at"] is not None
    assert track_data["delivery_eta_minutes"] == 30
    assert len(track_data["voice_message_urls"]) >= 1
    audio_resp = client.get(track_data["voice_message_urls"][-1])
    assert audio_resp.status_code == 200
    assert audio_resp.content == sample_wav


@pytest.mark.integration
def test_address_number_never_populates_quantity_or_weight(client: TestClient, db_session: Session):
    """Numbers inside an address ('Flat 401, Lotus Apartments, MG Road') must not set quantity=401."""
    from backend.app.engine.dialogue import get_or_create_session
    from backend.app.engine.parse.order_parser import parse_order_text

    parsed_addr = parse_order_text("Flat 401, Lotus Apartments, MG Road", menu=[])
    assert parsed_addr["quantity"] is None
    assert parsed_addr["weight_kg"] is None
    assert parsed_addr["weight_gram"] is None
    assert parsed_addr["address_text"] == "Flat 401, Lotus Apartments, MG Road"

    reset_session(1, 702)
    client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 702,
            "text": "1 kg chocolate cake kal shaam 6 baje",
        },
    )
    client.post(
        "/api/customer/text",
        json={"business_id": 1, "customer_id": 702, "text": "home delivery"},
    )
    r3 = client.post(
        "/api/customer/text",
        json={
            "business_id": 1,
            "customer_id": 702,
            "text": "Flat 401, Lotus Apartments, MG Road",
        },
    )
    assert r3.status_code == 200
    session = get_or_create_session(1, 702)
    assert session.slots.get("quantity") is None
    assert session.slots.get("weight_kg") == 1.0
    assert session.slots.get("address") == "Flat 401, Lotus Apartments, MG Road"

    r4 = client.post(
        "/api/customer/text",
        json={"business_id": 1, "customer_id": 702, "text": "haan"},
    )
    assert r4.status_code == 200
    order = db_session.get(Order, r4.json()["order_id"])
    items = json.loads(order.items_json)
    assert items[0]["weight_kg"] == 1.0
    assert items[0].get("quantity") is None
