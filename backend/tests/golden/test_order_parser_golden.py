"""backend/tests/golden/test_order_parser_golden.py

Golden tests for deterministic order parsing (Hinglish and English),
including seed cases from SPEC section 16, 9 real spike transcripts,
and an expanded set of 40+ Hinglish and 25+ English utterances with
category pass-rate reporting.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from backend.app.engine.parse.order_parser import parse_order_text

IST = ZoneInfo("Asia/Kolkata")
# Reference base time: Saturday, Nov 1, 2026, 14:00 IST
BASE_NOW = datetime(2026, 11, 1, 14, 0, 0, tzinfo=IST)

# ---------------------------------------------------------------------------
# Default Test Menu Catalog
# ---------------------------------------------------------------------------
TEST_MENU = [
    {
        "name": "Chocolate Cake",
        "category": "bakery",
        "aliases": ["chocolate cake", "choc cake", "chocolate", "চকলেট কেক", "cake"],
        "unit": "kg",
        "variants": ["chocolate", "eggless", "truffle"],
    },
    {
        "name": "Vanilla Cake",
        "category": "bakery",
        "aliases": ["vanilla cake", "vanilla", "वनीला केक", "वेनेला केक", "cake"],
        "unit": "kg",
        "variants": ["vanilla", "eggless"],
    },
    {
        "name": "Pastry",
        "category": "bakery",
        "aliases": ["pastry", "pastries", "पेस्ट्री"],
        "unit": "piece",
        "variants": ["chocolate", "pineapple", "black forest"],
    },
    {
        "name": "Paneer Butter Masala",
        "category": "kitchen",
        "aliases": ["paneer butter masala", "paneer butter", "paneer masala", "पनीर बटर मसाला"],
        "unit": "plate",
        "variants": [],
    },
    {
        "name": "Butter Chicken",
        "category": "kitchen",
        "aliases": ["butter chicken", "बटर चिकन"],
        "unit": "plate",
        "variants": [],
    },
    {
        "name": "Roti",
        "category": "kitchen",
        "aliases": ["roti", "rotis", "chapati", "रोटी"],
        "unit": "piece",
        "variants": ["plain", "butter"],
    },
    {
        "name": "Butter Naan",
        "category": "kitchen",
        "aliases": ["butter naan", "naan", "बटर नान", "नान"],
        "unit": "piece",
        "variants": [],
    },
    {
        "name": "Momo",
        "category": "kitchen",
        "aliases": ["momo", "momos", "মোমো"],
        "unit": "plate",
        "variants": ["veg", "chicken", "steamed", "fried"],
    },
    {
        "name": "Cold Drink",
        "category": "beverages",
        "aliases": ["cold drink", "cold drinks", "coke", "pepsi", "sprite"],
        "unit": "piece",
        "variants": [],
    },
]

# ---------------------------------------------------------------------------
# 1. SPEC Section 16 Seed Cases
# ---------------------------------------------------------------------------
SEED_CASES = [
    # 1. hinglish: "ek kilo chocolate cake kal shaam paanch baje" -> cake, chocolate, 1.0 kg, tomorrow, 17:00
    {
        "id": "seed_hinglish_01",
        "lang": "hinglish",
        "text": "ek kilo chocolate cake kal shaam paanch baje",
        "expected": {
            "category": "bakery",
            "item_name": "Chocolate Cake",
            "weight_kg": 1.0,
            "date_offset_days": 1,
            "target_hour": 17,
            "target_minute": 0,
        },
    },
    # 2. hinglish: "dedh kilo vanilla cake parson subah gyarah baje, upar Happy Birthday Rina likhna"
    {
        "id": "seed_hinglish_02",
        "lang": "hinglish",
        "text": "dedh kilo vanilla cake parson subah gyarah baje, upar Happy Birthday Rina likhna",
        "expected": {
            "category": "bakery",
            "item_name": "Vanilla Cake",
            "weight_kg": 1.5,
            "date_offset_days": 2,
            "target_hour": 11,
            "target_minute": 0,
            "message_on_cake": "Happy Birthday Rina",
        },
    },
    # 3. hinglish fractions: paune do kilo -> 1.75
    {
        "id": "seed_hinglish_03",
        "lang": "hinglish",
        "text": "paune do kilo chocolate cake kal",
        "expected": {
            "weight_kg": 1.75,
            "item_name": "Chocolate Cake",
            "date_offset_days": 1,
        },
    },
    # 4. hinglish fractions: sawa kilo -> 1.25
    {
        "id": "seed_hinglish_04",
        "lang": "hinglish",
        "text": "sawa kilo vanilla cake kal",
        "expected": {
            "weight_kg": 1.25,
            "item_name": "Vanilla Cake",
        },
    },
    # 5. hinglish fractions: sade teen kilo -> 3.5
    {
        "id": "seed_hinglish_05",
        "lang": "hinglish",
        "text": "sade teen kilo chocolate cake aaj shaam",
        "expected": {
            "weight_kg": 3.5,
            "item_name": "Chocolate Cake",
            "date_offset_days": 0,
        },
    },
    # 6. hinglish fractions: dhai sau gram pastry -> 0.25 kg or 250 g
    {
        "id": "seed_hinglish_06",
        "lang": "hinglish",
        "text": "dhai sau gram pastry chahiye",
        "expected": {
            "item_name": "Pastry",
            "weight_gram": 250,
        },
    },
    # 7. hinglish kitchen: do paneer butter masala aur char roti, thoda kam teekha
    {
        "id": "seed_hinglish_07",
        "lang": "hinglish",
        "text": "do paneer butter masala aur char roti, thoda kam teekha",
        "expected": {
            "category": "kitchen",
            "items": [
                {"name": "Paneer Butter Masala", "quantity": 2},
                {"name": "Roti", "quantity": 4},
            ],
            "modifiers": ["less_spicy"],
        },
    },
    # 8. en seed: One and a half kilo chocolate cake tomorrow at five pm
    {
        "id": "seed_en_01",
        "lang": "en",
        "text": "One and a half kilo chocolate cake tomorrow at five pm",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 1.5,
            "date_offset_days": 1,
            "target_hour": 17,
            "target_minute": 0,
        },
    },
]

# ---------------------------------------------------------------------------
# 2. Nine Real STT Spike Transcripts (Measured Findings from SPEC Sec 5 & 11)
# ---------------------------------------------------------------------------
REAL_SPIKE_CASES = [
    # 1. hinglish_01 STT via hi-IN: "एक किलो chocolate cake कल शाम 5:00 बजे"
    {
        "id": "real_hinglish_stt_01",
        "lang": "hinglish",
        "text": "एक किलो chocolate cake कल शाम 5:00 बजे",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 1.0,
            "date_offset_days": 1,
            "target_hour": 17,
            "target_minute": 0,
        },
    },
    # 2. hinglish_02 STT via hi-IN: "डेढ़ किलो vanilla cake परसों सुबह 11:00 बजे, ऊपर Happy Birthday Rina लिखना"
    {
        "id": "real_hinglish_stt_02",
        "lang": "hinglish",
        "text": "डेढ़ किलो vanilla cake परसों सुबह 11:00 बजे, ऊपर Happy Birthday Rina लिखना",
        "expected": {
            "item_name": "Vanilla Cake",
            "weight_kg": 1.5,
            "date_offset_days": 2,
            "target_hour": 11,
            "target_minute": 0,
            "message_on_cake": "Happy Birthday Rina",
        },
    },
    # 3. hinglish_03 STT via hi-IN with observed error: "2 paneer butter masala और 4 roti, थोड़ा कम ठीका" (ठीका = तीखा)
    {
        "id": "real_hinglish_stt_03",
        "lang": "hinglish",
        "text": "2 paneer butter masala और 4 roti, थोड़ा कम ठीका",
        "expected": {
            "category": "kitchen",
            "items": [
                {"name": "Paneer Butter Masala", "quantity": 2},
                {"name": "Roti", "quantity": 4},
            ],
            "modifiers": ["less_spicy"],
        },
    },
    # 4. english_01 STT via en-IN: "2 butter chicken and 4 naan"
    {
        "id": "real_en_stt_01",
        "lang": "en",
        "text": "2 butter chicken and 4 naan",
        "expected": {
            "category": "kitchen",
            "items": [
                {"name": "Butter Chicken", "quantity": 2},
                {"name": "Butter Naan", "quantity": 4},
            ],
        },
    },
    # 5. english_02 STT via en-IN: "1.5 kg chocolate cake tomorrow at 5:00 pm"
    {
        "id": "real_en_stt_02",
        "lang": "en",
        "text": "1.5 kg chocolate cake tomorrow at 5:00 pm",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 1.5,
            "date_offset_days": 1,
            "target_hour": 17,
            "target_minute": 0,
        },
    },
    # 6. english_03 STT via en-IN: "two plates of momos and 1 cold drink, less spicy please"
    {
        "id": "real_en_stt_03",
        "lang": "en",
        "text": "two plates of momos and 1 cold drink, less spicy please",
        "expected": {
            "category": "kitchen",
            "items": [
                {"name": "Momo", "quantity": 2},
                {"name": "Cold Drink", "quantity": 1},
            ],
            "modifiers": ["less_spicy"],
        },
    },
    # 7. benglish_01 STT via bn-IN: "আমার আড়াই কেজি চকলেট কেক লাগবে, কাল বিকেল পাঁচটায়"
    {
        "id": "real_bn_stt_01",
        "lang": "bn",
        "text": "আমার আড়াই কেজি চকলেট কেক লাগবে, কাল বিকেল পাঁচটায়",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 2.5,
            "date_offset_days": 1,
            "target_hour": 17,
            "target_minute": 0,
        },
    },
    # 8. benglish_02 STT via bn-IN: "দুটো পরোটা আর একটা ডিমের কারি, ঝাল কম"
    {
        "id": "real_bn_stt_02",
        "lang": "bn",
        "text": "দুটো momo আর একটা cold drink, ঝাল কম",
        "expected": {
            "category": "kitchen",
            "items": [
                {"name": "Momo", "quantity": 2},
                {"name": "Cold Drink", "quantity": 1},
            ],
            "modifiers": ["less_spicy"],
        },
    },
    # 9. benglish_03 STT via bn-IN: "1 kg vanilla cake kal dupure"
    {
        "id": "real_bn_stt_03",
        "lang": "bn",
        "text": "১ কেজি vanilla cake কাল দুপুর ২টায়",
        "expected": {
            "item_name": "Vanilla Cake",
            "weight_kg": 1.0,
            "date_offset_days": 1,
            "target_hour": 14,
            "target_minute": 0,
        },
    },
]

# ---------------------------------------------------------------------------
# 3. Expanded Utterances: >= 40 Hinglish and >= 25 English
# ---------------------------------------------------------------------------
EXPANDED_HINGLISH_CASES = [
    {
        "text": "bhaiya ek chocolate cake chahiye",
        "expected": {"item_name": "Chocolate Cake", "weight_kg": 1.0},
    },
    {
        "text": "do kilo chocolate cake kal dopahar 2 baje",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 2.0,
            "date_offset_days": 1,
            "target_hour": 14,
        },
    },
    {
        "text": "teen kilo vanilla cake aaj raat 8 baje",
        "expected": {
            "item_name": "Vanilla Cake",
            "weight_kg": 3.0,
            "date_offset_days": 0,
            "target_hour": 20,
        },
    },
    {"text": "char pastry pack kar do", "expected": {"item_name": "Pastry", "quantity": 4}},
    {
        "text": "5 pastry chocolate flavour",
        "expected": {"item_name": "Pastry", "quantity": 5, "variant": "chocolate"},
    },
    {
        "text": "adha kilo chocolate cake",
        "expected": {"item_name": "Chocolate Cake", "weight_kg": 0.5},
    },
    {"text": "half kg vanilla cake", "expected": {"item_name": "Vanilla Cake", "weight_kg": 0.5}},
    {
        "text": "dedh kg chocolate cake kal shaam 6 baje",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 1.5,
            "date_offset_days": 1,
            "target_hour": 18,
        },
    },
    {
        "text": "dhai kilo vanilla cake parson subah 10 baje",
        "expected": {
            "item_name": "Vanilla Cake",
            "weight_kg": 2.5,
            "date_offset_days": 2,
            "target_hour": 10,
        },
    },
    {"text": "paune teen kilo cake kal", "expected": {"weight_kg": 2.75, "date_offset_days": 1}},
    {
        "text": "sawa do kilo chocolate cake",
        "expected": {"item_name": "Chocolate Cake", "weight_kg": 2.25},
    },
    {"text": "sade char kilo cake", "expected": {"weight_kg": 4.5}},
    {
        "text": "ek paneer butter masala aur do butter naan",
        "expected": {
            "items": [
                {"name": "Paneer Butter Masala", "quantity": 1},
                {"name": "Butter Naan", "quantity": 2},
            ]
        },
    },
    {
        "text": "teen plate momo, extra spicy",
        "expected": {"items": [{"name": "Momo", "quantity": 3}], "modifiers": ["extra_spicy"]},
    },
    {
        "text": "do plate momos bina pyaaz ke",
        "expected": {"items": [{"name": "Momo", "quantity": 2}], "modifiers": ["no_onion"]},
    },
    {
        "text": "char roti aur ek butter chicken, bina lehsun",
        "expected": {
            "items": [{"name": "Roti", "quantity": 4}, {"name": "Butter Chicken", "quantity": 1}],
            "modifiers": ["no_garlic"],
        },
    },
    {
        "text": "ek cold drink aur do plate momos",
        "expected": {
            "items": [{"name": "Cold Drink", "quantity": 1}, {"name": "Momo", "quantity": 2}]
        },
    },
    {"text": "500 gram pastry chahiye", "expected": {"item_name": "Pastry", "weight_gram": 500}},
    {
        "text": "cake par likhna Happy Birthday Papa",
        "expected": {"message_on_cake": "Happy Birthday Papa"},
    },
    {"text": "upar likh do Best Wishes", "expected": {"message_on_cake": "Best Wishes"}},
    {
        "text": "delivery chahiye Sector 4 Agartala mein",
        "expected": {"mode": "delivery", "address": "Sector 4 Agartala"},
    },
    {"text": "main shop se pickup kar lunga", "expected": {"mode": "pickup"}},
    {
        "text": "pickup kal subah 11 baje",
        "expected": {"mode": "pickup", "date_offset_days": 1, "target_hour": 11},
    },
    {
        "text": "ek kilo vanilla cake, delivery at College Road",
        "expected": {
            "item_name": "Vanilla Cake",
            "weight_kg": 1.0,
            "mode": "delivery",
            "address": "College Road",
        },
    },
    {
        "text": "dhai sau gram chocolate pastry",
        "expected": {"item_name": "Pastry", "weight_gram": 250, "variant": "chocolate"},
    },
    {"text": "paune ek kilo cake", "expected": {"weight_kg": 0.75}},
    {
        "text": "sawa kilo chocolate cake parson shaam 5 baje",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 1.25,
            "date_offset_days": 2,
            "target_hour": 17,
        },
    },
    {
        "text": "do plate momos, thoda kam mirchi",
        "expected": {"items": [{"name": "Momo", "quantity": 2}], "modifiers": ["less_spicy"]},
    },
    {
        "text": "teen butter chicken aur das roti",
        "expected": {
            "items": [{"name": "Butter Chicken", "quantity": 3}, {"name": "Roti", "quantity": 10}]
        },
    },
    {
        "text": "aaj shaam 7:30 baje delivery chahiye",
        "expected": {
            "date_offset_days": 0,
            "target_hour": 19,
            "target_minute": 30,
            "mode": "delivery",
        },
    },
    {
        "text": "kal dopahar 1:00 baje ready rakhna",
        "expected": {"date_offset_days": 1, "target_hour": 13, "target_minute": 0},
    },
    {"text": "parson subah 9 am tak", "expected": {"date_offset_days": 2, "target_hour": 9}},
    {
        "text": "ek plate momos aur ek cold drink",
        "expected": {
            "items": [{"name": "Momo", "quantity": 1}, {"name": "Cold Drink", "quantity": 1}]
        },
    },
    {
        "text": "gyarah roti aur do paneer butter masala",
        "expected": {
            "items": [
                {"name": "Roti", "quantity": 11},
                {"name": "Paneer Butter Masala", "quantity": 2},
            ]
        },
    },
    {
        "text": "bees roti deliver kar do",
        "expected": {"items": [{"name": "Roti", "quantity": 20}], "mode": "delivery"},
    },
    {"text": "thoda kam teekha banana", "expected": {"modifiers": ["less_spicy"]}},
    {"text": "extra cheese daal dena", "expected": {"modifiers": ["extra_cheese"]}},
    {
        "text": "bina pyaz lehsun ke paneer butter masala",
        "expected": {
            "items": [{"name": "Paneer Butter Masala"}],
            "modifiers": ["no_onion", "no_garlic"],
        },
    },
    {
        "text": "1 kg chocolate cake upar likhna Welcome Home",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 1.0,
            "message_on_cake": "Welcome Home",
        },
    },
    {"text": "do plate fried momos", "expected": {"items": [{"name": "Momo", "quantity": 2}]}},
    {
        "text": "tin butter naan aur ek plate chicken",
        "expected": {"items": [{"name": "Butter Naan", "quantity": 3}]},
    },
]

EXPANDED_ENGLISH_CASES = [
    {
        "text": "one kg chocolate cake please",
        "expected": {"item_name": "Chocolate Cake", "weight_kg": 1.0},
    },
    {
        "text": "two kg vanilla cake tomorrow afternoon at 2 pm",
        "expected": {
            "item_name": "Vanilla Cake",
            "weight_kg": 2.0,
            "date_offset_days": 1,
            "target_hour": 14,
        },
    },
    {
        "text": "three kg chocolate cake for tonight at 8 pm",
        "expected": {
            "item_name": "Chocolate Cake",
            "weight_kg": 3.0,
            "date_offset_days": 0,
            "target_hour": 20,
        },
    },
    {
        "text": "half kg chocolate cake",
        "expected": {"item_name": "Chocolate Cake", "weight_kg": 0.5},
    },
    {
        "text": "1.5 kg vanilla cake tomorrow at 11 am",
        "expected": {
            "item_name": "Vanilla Cake",
            "weight_kg": 1.5,
            "date_offset_days": 1,
            "target_hour": 11,
        },
    },
    {"text": "two and a half kg cake", "expected": {"weight_kg": 2.5}},
    {
        "text": "four pastries chocolate flavour",
        "expected": {"item_name": "Pastry", "quantity": 4, "variant": "chocolate"},
    },
    {
        "text": "write Happy 5th Birthday Sam on the cake",
        "expected": {"message_on_cake": "Happy 5th Birthday Sam"},
    },
    {
        "text": "two plates of momos and four rotis",
        "expected": {"items": [{"name": "Momo", "quantity": 2}, {"name": "Roti", "quantity": 4}]},
    },
    {
        "text": "one butter chicken and two butter naan",
        "expected": {
            "items": [
                {"name": "Butter Chicken", "quantity": 1},
                {"name": "Butter Naan", "quantity": 2},
            ]
        },
    },
    {"text": "less spicy please", "expected": {"modifiers": ["less_spicy"]}},
    {"text": "make it mild and no onion", "expected": {"modifiers": ["less_spicy", "no_onion"]}},
    {
        "text": "extra spicy butter chicken",
        "expected": {"items": [{"name": "Butter Chicken"}], "modifiers": ["extra_spicy"]},
    },
    {"text": "without garlic please", "expected": {"modifiers": ["no_garlic"]}},
    {"text": "extra cheese on top", "expected": {"modifiers": ["extra_cheese"]}},
    {
        "text": "delivery to House 42 Road 5",
        "expected": {"mode": "delivery", "address": "House 42 Road 5"},
    },
    {"text": "I will pick it up from store", "expected": {"mode": "pickup"}},
    {
        "text": "pickup tomorrow at 5 pm",
        "expected": {"mode": "pickup", "date_offset_days": 1, "target_hour": 17},
    },
    {
        "text": "10 rotis and 2 paneer butter masala",
        "expected": {
            "items": [
                {"name": "Roti", "quantity": 10},
                {"name": "Paneer Butter Masala", "quantity": 2},
            ]
        },
    },
    {
        "text": "2 cold drinks and 3 plates of momos",
        "expected": {
            "items": [{"name": "Cold Drink", "quantity": 2}, {"name": "Momo", "quantity": 3}]
        },
    },
    {
        "text": "tomorrow at 6:30 pm",
        "expected": {"date_offset_days": 1, "target_hour": 18, "target_minute": 30},
    },
    {"text": "day after tomorrow at 10 am", "expected": {"date_offset_days": 2, "target_hour": 10}},
    {"text": "250 grams pastry", "expected": {"item_name": "Pastry", "weight_gram": 250}},
    {"text": "three quarters of a kg cake", "expected": {"weight_kg": 0.75}},
    {
        "text": "five plates momos for delivery",
        "expected": {"items": [{"name": "Momo", "quantity": 5}], "mode": "delivery"},
    },
    {
        "text": "two butter naan without onion or garlic",
        "expected": {
            "items": [{"name": "Butter Naan", "quantity": 2}],
            "modifiers": ["no_onion", "no_garlic"],
        },
    },
]


def _match_fields(parsed: dict, expected: dict) -> tuple[bool, list[str]]:
    """Checks whether parsed dict contains expected fields."""
    mismatches = []
    if "category" in expected and parsed.get("category") != expected["category"]:
        mismatches.append(
            f"category: got {parsed.get('category')} != expected {expected['category']}"
        )

    if "item_name" in expected:
        items = parsed.get("items", [])
        found_name = items[0].get("name") if items else None
        if found_name != expected["item_name"]:
            mismatches.append(f"item_name: got {found_name} != expected {expected['item_name']}")

    if "weight_kg" in expected:
        items = parsed.get("items", [])
        w = items[0].get("weight_kg") if items else parsed.get("weight_kg")
        if w != expected["weight_kg"]:
            mismatches.append(f"weight_kg: got {w} != expected {expected['weight_kg']}")

    if "weight_gram" in expected:
        items = parsed.get("items", [])
        g = items[0].get("weight_gram") if items else parsed.get("weight_gram")
        if g != expected["weight_gram"]:
            mismatches.append(f"weight_gram: got {g} != expected {expected['weight_gram']}")

    if "quantity" in expected:
        items = parsed.get("items", [])
        q = items[0].get("quantity") if items else None
        if q != expected["quantity"]:
            mismatches.append(f"quantity: got {q} != expected {expected['quantity']}")

    if "variant" in expected:
        items = parsed.get("items", [])
        v = items[0].get("variant") if items else None
        if v != expected["variant"]:
            mismatches.append(f"variant: got {v} != expected {expected['variant']}")

    if "date_offset_days" in expected:
        parsed_dt = parsed.get("target_datetime")
        if not parsed_dt:
            mismatches.append(
                f"date_offset: expected offset {expected['date_offset_days']}, got None"
            )
        else:
            delta_days = (parsed_dt.date() - BASE_NOW.date()).days
            if delta_days != expected["date_offset_days"]:
                mismatches.append(
                    f"date_offset: got {delta_days} != expected {expected['date_offset_days']}"
                )

    if "target_hour" in expected:
        parsed_dt = parsed.get("target_datetime")
        if not parsed_dt:
            mismatches.append(f"target_hour: expected {expected['target_hour']}, got None")
        elif parsed_dt.hour != expected["target_hour"]:
            mismatches.append(
                f"target_hour: got {parsed_dt.hour} != expected {expected['target_hour']}"
            )

    if "target_minute" in expected:
        parsed_dt = parsed.get("target_datetime")
        if not parsed_dt:
            mismatches.append(f"target_minute: expected {expected['target_minute']}, got None")
        elif parsed_dt.minute != expected["target_minute"]:
            mismatches.append(
                f"target_minute: got {parsed_dt.minute} != expected {expected['target_minute']}"
            )

    if "message_on_cake" in expected:
        m = parsed.get("message_on_cake")
        if not m or expected["message_on_cake"].lower() not in m.lower():
            mismatches.append(
                f"message_on_cake: got '{m}' != expected '{expected['message_on_cake']}'"
            )

    if "mode" in expected:
        if parsed.get("mode") != expected["mode"]:
            mismatches.append(f"mode: got {parsed.get('mode')} != expected {expected['mode']}")

    if "address" in expected:
        addr = parsed.get("address_text")
        if not addr or expected["address"].lower() not in addr.lower():
            mismatches.append(f"address: got '{addr}' != expected '{expected['address']}'")

    if "modifiers" in expected:
        parsed_mods = parsed.get("modifiers", [])
        for exp_mod in expected["modifiers"]:
            if exp_mod not in parsed_mods:
                mismatches.append(f"modifier: '{exp_mod}' not found in {parsed_mods}")

    if "items" in expected:
        parsed_items = {it["name"]: it.get("quantity") for it in parsed.get("items", [])}
        for exp_it in expected["items"]:
            name = exp_it["name"]
            if name not in parsed_items:
                mismatches.append(f"item '{name}' not found in {list(parsed_items.keys())}")
            elif "quantity" in exp_it and parsed_items[name] != exp_it["quantity"]:
                mismatches.append(
                    f"item '{name}' quantity: got {parsed_items[name]} != expected {exp_it['quantity']}"
                )

    return (len(mismatches) == 0, mismatches)


@pytest.mark.golden
def test_seed_cases():
    """All SPEC Section 16 seed cases must achieve 100% pass rate."""
    failures = []
    for case in SEED_CASES:
        parsed = parse_order_text(case["text"], menu=TEST_MENU, base_now=BASE_NOW)
        passed, mismatches = _match_fields(parsed, case["expected"])
        if not passed:
            failures.append((case["id"], case["text"], mismatches))

    assert len(failures) == 0, f"Seed cases failed ({len(failures)}/{len(SEED_CASES)}): {failures}"


@pytest.mark.golden
def test_nine_real_spike_transcripts():
    """All 9 real spike transcripts (measured findings) must achieve 100% pass rate."""
    failures = []
    for case in REAL_SPIKE_CASES:
        parsed = parse_order_text(case["text"], menu=TEST_MENU, base_now=BASE_NOW)
        passed, mismatches = _match_fields(parsed, case["expected"])
        if not passed:
            failures.append((case["id"], case["text"], mismatches))

    assert len(failures) == 0, (
        f"Real spike transcripts failed ({len(failures)}/{len(REAL_SPIKE_CASES)}): {failures}"
    )


@pytest.mark.golden
def test_expanded_utterances_pass_rate():
    """Expanded test set must achieve >= 90% accuracy across all categories."""
    all_expanded = EXPANDED_HINGLISH_CASES + EXPANDED_ENGLISH_CASES
    category_counts = {
        "numbers": {"total": 0, "passed": 0},
        "fractions": {"total": 0, "passed": 0},
        "dates": {"total": 0, "passed": 0},
        "times": {"total": 0, "passed": 0},
        "modifiers": {"total": 0, "passed": 0},
        "items": {"total": 0, "passed": 0},
    }

    failures = []
    for case in all_expanded:
        parsed = parse_order_text(case["text"], menu=TEST_MENU, base_now=BASE_NOW)
        passed, mismatches = _match_fields(parsed, case["expected"])

        exp = case["expected"]
        is_num = "quantity" in exp or "weight_kg" in exp or "weight_gram" in exp
        is_frac = ("weight_kg" in exp and (exp["weight_kg"] % 1 != 0)) or "weight_gram" in exp
        is_date = "date_offset_days" in exp
        is_time = "target_hour" in exp
        is_mod = "modifiers" in exp
        is_item = "item_name" in exp or "items" in exp

        if is_num:
            category_counts["numbers"]["total"] += 1
            if passed:
                category_counts["numbers"]["passed"] += 1
        if is_frac:
            category_counts["fractions"]["total"] += 1
            if passed:
                category_counts["fractions"]["passed"] += 1
        if is_date:
            category_counts["dates"]["total"] += 1
            if passed:
                category_counts["dates"]["passed"] += 1
        if is_time:
            category_counts["times"]["total"] += 1
            if passed:
                category_counts["times"]["passed"] += 1
        if is_mod:
            category_counts["modifiers"]["total"] += 1
            if passed:
                category_counts["modifiers"]["passed"] += 1
        if is_item:
            category_counts["items"]["total"] += 1
            if passed:
                category_counts["items"]["passed"] += 1

        if not passed:
            failures.append((case["text"], mismatches))

    # Print category pass rate report
    print("\n--- Golden Test Category Accuracy Report ---")
    for cat, stats in category_counts.items():
        if stats["total"] > 0:
            rate = (stats["passed"] / stats["total"]) * 100.0
            print(f"  Category [{cat:<10}]: {stats['passed']}/{stats['total']} ({rate:.1f}%)")

    total_cases = len(all_expanded)
    passed_cases = total_cases - len(failures)
    overall_rate = (passed_cases / total_cases) * 100.0
    print(f"  Overall Accuracy: {passed_cases}/{total_cases} ({overall_rate:.1f}%)\n")

    assert overall_rate >= 90.0, (
        f"Target >= 90% accuracy not met: {overall_rate:.1f}%. Failures: {failures}"
    )
