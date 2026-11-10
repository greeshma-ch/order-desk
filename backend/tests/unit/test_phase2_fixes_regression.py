"""backend/tests/unit/test_phase2_fixes_regression.py

Regression test suite for Phase 2 fixes:
1. Parser bugs:
   - 'Dhai sau gram chocolate cake aaj shaam 6 baje' -> 250 g, today, 18:00
   - unit gram/kg respected for any item
   - item matching below fuzzy threshold never falls back to menu item (offers alternatives)
   - do not infer delivery or address from time phrases ('8 baje tak')
   - ask pickup or delivery if not stated
   - duplicate provider_msg_id returns original full response, provider_msg_id is optional
2. CodeRabbit:
   - validate hour and minute in time_parser
   - fix TypeError merging duplicate items in order_parser
   - no weight_kg for unit-less numbers on non-kg items
   - homograph check: 'no onion' does not parse 'no' as quantity 9
   - remove bare 'spicy' alias from extra_spicy
   - apply top-level weights only when the turn parsed no items
3. Order tracking:
   - GET /api/track/{token}: HMAC-signed expiring token, timeline, ETA, voice URLs
   - token expiration and signature tampering rejection
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from backend.app.config import get_settings
from backend.app.db.models import Business, Customer, Order
from backend.app.engine.dialogue import (
    process_customer_message,
    reset_session,
)
from backend.app.engine.parse.order_parser import (
    extract_mode_and_address,
    parse_order_text,
)
from backend.app.engine.parse.time_parser import parse_datetime
from backend.app.engine.tracking import mint_tracking_token
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

IST = ZoneInfo("Asia/Kolkata")
FIXED_NOW = datetime(2026, 11, 9, 10, 0, 0, tzinfo=IST)

TEST_MENU = [
    {
        "name": "Chocolate Cake",
        "category": "bakery",
        "unit": "kg",
        "variants": ["chocolate", "eggless"],
        "aliases": ["chocolate cake", "choco cake"],
    },
    {
        "name": "Vanilla Cake",
        "category": "bakery",
        "unit": "kg",
        "variants": ["vanilla", "eggless"],
        "aliases": ["vanilla cake"],
    },
    {
        "name": "Samosa",
        "category": "kitchen",
        "unit": "piece",
        "variants": [],
        "aliases": ["samosa", "singara"],
    },
    {
        "name": "Roti",
        "category": "kitchen",
        "unit": "piece",
        "variants": [],
        "aliases": ["roti", "chapati"],
    },
]


@pytest.mark.unit
def test_dhai_sau_gram_chocolate_cake_today_evening():
    """'Dhai sau gram chocolate cake aaj shaam 6 baje' must parse as 250 g, today, 18:00."""
    res = parse_order_text(
        "Dhai sau gram chocolate cake aaj shaam 6 baje",
        menu=TEST_MENU,
        base_now=FIXED_NOW,
    )
    assert len(res["items"]) == 1
    item = res["items"][0]
    assert item["name"] == "Chocolate Cake"
    assert item["weight_gram"] == 250
    assert item["weight_kg"] is None

    dt = res["target_datetime"]
    assert dt is not None
    assert dt.year == 2026 and dt.month == 11 and dt.day == 9
    assert dt.hour == 18
    assert dt.minute == 0


@pytest.mark.unit
def test_unit_gram_and_kg_respected_for_any_item():
    """Explicit gram/kg units are respected even on non-kg items."""
    # Gram on piece item
    res_g = parse_order_text("250 gram samosa", menu=TEST_MENU, base_now=FIXED_NOW)
    assert len(res_g["items"]) == 1
    assert res_g["items"][0]["weight_gram"] == 250

    # Kg on piece item
    res_kg = parse_order_text("1 kg samosa", menu=TEST_MENU, base_now=FIXED_NOW)
    assert len(res_kg["items"]) == 1
    assert res_kg["items"][0]["weight_kg"] == 1.0


@pytest.mark.unit
def test_no_weight_kg_for_unitless_numbers_on_non_kg_items():
    """Unit-less numbers on non-kg items must populate quantity, not weight_kg."""
    res = parse_order_text("4 samosa", menu=TEST_MENU, base_now=FIXED_NOW)
    assert len(res["items"]) == 1
    assert res["items"][0]["quantity"] == 4
    assert res["items"][0]["weight_kg"] is None
    assert res["items"][0]["weight_gram"] is None


@pytest.mark.unit
def test_duplicate_item_merging_no_type_error():
    """Merging duplicate items with mixed or None quantity must not raise TypeError."""
    res = parse_order_text("samosa aur do samosa", menu=TEST_MENU, base_now=FIXED_NOW)
    assert len(res["items"]) == 1
    # First samosa had quantity None or 1, second had 2 -> safely merged
    assert res["items"][0]["quantity"] in (2, 3)


@pytest.mark.unit
def test_time_parser_bounds_validation():
    """Validate hour and minute ranges in time parser."""
    # Out of range 25:99
    res = parse_datetime("25:99", base_now=FIXED_NOW)
    assert res["target_datetime"] is None

    # Invalid hour marker 99 baje
    res2 = parse_datetime("99 baje", base_now=FIXED_NOW)
    assert res2["target_datetime"] is None


@pytest.mark.unit
def test_homograph_no_not_parsed_as_nine():
    """Homograph check: 'no onion' should not parse 'no' as quantity 9."""
    res = parse_order_text("samosa no onion", menu=TEST_MENU, base_now=FIXED_NOW)
    assert len(res["items"]) == 1
    assert res["items"][0]["quantity"] != 9


@pytest.mark.unit
def test_extra_spicy_does_not_match_bare_spicy():
    """Bare 'spicy' must not trigger 'extra_spicy' modifier."""
    from backend.app.engine.parse.modifier_parser import parse_modifiers

    mods = parse_modifiers("make it spicy")
    assert "extra_spicy" not in mods


@pytest.mark.unit
def test_do_not_infer_delivery_from_time_phrases():
    """Phrases like '8 baje tak' must not infer delivery or an address."""
    mode, addr = extract_mode_and_address("1 kg chocolate cake 8 baje tak")
    assert mode is None
    assert addr is None


@pytest.mark.integration
def test_unrecognized_item_offers_alternatives(db_session: Session):
    """An item below the fuzzy threshold must not match a menu item and must offer alternatives."""
    reset_session(1, 999)
    res = process_customer_message(
        db=db_session,
        business_id=1,
        customer_id=999,
        text="mujhe sushi order karna hai",
        menu=TEST_MENU,
        lang_pref="en",
    )
    assert res["state"] == "COLLECTING"
    assert res["missing_slot"] == "item"
    # Should say sushi is not on the menu / unavailable and suggest menu items
    reply = res["reply_text"].lower()
    assert "sushi" in reply
    assert (
        "chocolate cake" in reply
        or "samosa" in reply
        or "not on our menu" in reply
        or "unavailable" in reply
    )


@pytest.mark.integration
def test_ask_mode_if_not_stated(db_session: Session):
    """If mode (pickup or delivery) is not stated, dialogue must ask for it."""
    reset_session(1, 998)
    # Give item, weight, time but no mode
    res = process_customer_message(
        db=db_session,
        business_id=1,
        customer_id=998,
        text="1 kg chocolate cake kal shaam 6 baje",
        menu=TEST_MENU,
        lang_pref="en",
    )
    assert res["state"] == "COLLECTING"
    assert res["missing_slot"] == "mode"
    assert "pickup or delivery" in res["reply_text"].lower()


@pytest.mark.integration
def test_duplicate_provider_msg_id_returns_original_full_response(db_session: Session):
    """Duplicate provider_msg_id returns original full response, and provider_msg_id is optional."""
    reset_session(1, 997)
    # First turn with provider_msg_id
    res1 = process_customer_message(
        db=db_session,
        business_id=1,
        customer_id=997,
        text="1 kg chocolate cake kal shaam 6 baje pickup",
        menu=TEST_MENU,
        lang_pref="hinglish",
        provider_msg_id="prov_uniq_test_997",
    )
    # Second turn with identical provider_msg_id
    res2 = process_customer_message(
        db=db_session,
        business_id=1,
        customer_id=997,
        text="1 kg chocolate cake kal shaam 6 baje pickup",
        menu=TEST_MENU,
        lang_pref="hinglish",
        provider_msg_id="prov_uniq_test_997",
    )
    assert res2 == res1

    # Call with provider_msg_id=None must work without error
    res3 = process_customer_message(
        db=db_session,
        business_id=1,
        customer_id=997,
        text="haan",
        menu=TEST_MENU,
        lang_pref="hinglish",
        provider_msg_id=None,
    )
    assert res3["state"] == "CUSTOMER_CONFIRMED"
    assert res3["order_status"] == "AWAITING_OWNER"
    assert res3["order_id"] is not None


@pytest.mark.integration
def test_tracking_token_lifecycle_and_endpoint(client: TestClient, db_session: Session):
    """Test HMAC tracking token minting, expiry, endpoint response, and tampering rejection."""
    settings = get_settings()

    # Setup business & customer
    biz = db_session.get(Business, 1)
    if not biz:
        biz = Business(id=1, name="Test Bakery", type="bakery")
        db_session.add(biz)
        db_session.commit()

    cust = db_session.get(Customer, 1)
    if not cust:
        cust = Customer(
            id=1, business_id=1, wa_id_enc_or_hash="cust_test_hash", display_name="Test"
        )
        db_session.add(cust)
        db_session.commit()

    # Place order via dialogue to mint tracking token
    reset_session(1, 1)
    process_customer_message(
        db=db_session,
        business_id=1,
        customer_id=1,
        text="1 kg chocolate cake kal 5 baje pickup",
        menu=TEST_MENU,
        lang_pref="hinglish",
    )
    conf_res = process_customer_message(
        db=db_session,
        business_id=1,
        customer_id=1,
        text="haan",
        menu=TEST_MENU,
        lang_pref="hinglish",
    )
    order_id = conf_res["order_id"]
    order = db_session.get(Order, order_id)
    assert order.tracking_token is not None

    token = order.tracking_token

    # Verify token through endpoint
    resp = client.get(f"/api/track/{token}")
    assert resp.status_code == 200
    track_data = resp.json()
    assert track_data["order_id"] == order_id
    assert track_data["status"] == "AWAITING_OWNER"
    assert track_data["mode"] == "pickup"
    assert len(track_data["timeline"]) >= 1
    assert "voice_message_urls" in track_data

    # Tampered token
    tampered = token[:-4] + "xxxx"
    tampered_resp = client.get(f"/api/track/{tampered}")
    assert tampered_resp.status_code in (400, 401)

    # Expired token
    expired_token = mint_tracking_token(order_id, settings.SIGNING_SECRET, expires_in_hours=-1)
    exp_resp = client.get(f"/api/track/{expired_token}")
    assert exp_resp.status_code == 410
