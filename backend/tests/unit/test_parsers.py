"""backend/tests/unit/test_parsers.py

Unit tests for deterministic normalizer, number_parser, time_parser, and modifier_parser.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from backend.app.engine.normalizer import normalize_digits, normalize_text
from backend.app.engine.parse.modifier_parser import parse_modifiers
from backend.app.engine.parse.number_parser import parse_quantity_and_unit
from backend.app.engine.parse.time_parser import parse_datetime

IST = ZoneInfo("Asia/Kolkata")
BASE_NOW = datetime(2026, 11, 1, 14, 0, 0, tzinfo=IST)


@pytest.mark.unit
def test_normalize_digits():
    # Devanagari digits to ASCII
    assert normalize_digits("०१२३४५६७८९") == "0123456789"
    # Bengali digits to ASCII
    assert normalize_digits("০১২৩৪৫৬৭৮৯") == "0123456789"
    # Mixed
    assert normalize_digits("order ५ items") == "order 5 items"


@pytest.mark.unit
def test_normalize_text():
    # NFC, lowercase, preserve colon and period in numbers
    raw = "  Order: 1.5 KG Cake at 5:00 PM!!  "
    norm = normalize_text(raw)
    assert "1.5" in norm
    assert "5:00" in norm
    assert "pm" in norm
    assert "!" not in norm
    assert ":" not in norm.replace("5:00", "")

    # STT observed error replacement
    assert "तीखा" in normalize_text("थोड़ा कम ठीका")


@pytest.mark.unit
def test_number_parser_fractions():
    # Standalone fractions
    assert parse_quantity_and_unit("aadha kilo")["weight_kg"] == 0.5
    assert parse_quantity_and_unit("dedh kilo")["weight_kg"] == 1.5
    assert parse_quantity_and_unit("dhai kilo")["weight_kg"] == 2.5
    assert parse_quantity_and_unit("dhai sau gram")["weight_gram"] == 250

    # Prefix modifiers
    assert parse_quantity_and_unit("sawa kilo")["weight_kg"] == 1.25
    assert parse_quantity_and_unit("sava do kilo")["weight_kg"] == 2.25
    assert parse_quantity_and_unit("paune do kilo")["weight_kg"] == 1.75
    assert parse_quantity_and_unit("sade teen kilo")["weight_kg"] == 3.5

    # English phrases
    assert parse_quantity_and_unit("one and a half kg")["weight_kg"] == 1.5
    assert parse_quantity_and_unit("two and a half kg")["weight_kg"] == 2.5


@pytest.mark.unit
def test_time_parser():
    # Today, tomorrow, day after tomorrow
    t_today = parse_datetime("aaj shaam 5 baje", base_now=BASE_NOW)
    assert t_today["date_offset_days"] == 0
    assert t_today["hour"] == 17

    t_kal = parse_datetime("kal subah 11 am", base_now=BASE_NOW)
    assert t_kal["date_offset_days"] == 1
    assert t_kal["hour"] == 11

    t_parson = parse_datetime("parson dopahar 2 baje", base_now=BASE_NOW)
    assert t_parson["date_offset_days"] == 2
    assert t_parson["hour"] == 14

    # Devanagari time
    t_dev = parse_datetime("कल शाम 5:00 बजे", base_now=BASE_NOW)
    assert t_dev["date_offset_days"] == 1
    assert t_dev["hour"] == 17
    assert t_dev["minute"] == 0


@pytest.mark.unit
def test_modifier_parser():
    assert parse_modifiers("thoda kam teekha") == ["less_spicy"]
    assert parse_modifiers("थोड़ा कम ठीका") == ["less_spicy"]
    assert parse_modifiers("ঝাল কম") == ["less_spicy"]
    assert "no_onion" in parse_modifiers("bina pyaz aur lehsun")
    assert "no_garlic" in parse_modifiers("without onion or garlic")
    assert parse_modifiers("extra cheese please") == ["extra_cheese"]
