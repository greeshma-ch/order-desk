"""backend/app/engine/parse/order_parser.py

Full deterministic order parser combining normalisation, fuzzy item matching,
quantity & fraction parsing, date/time extraction, and modifier detection.
"""

import re
from datetime import datetime
from typing import Any

from backend.app.engine.normalizer import normalize_text
from backend.app.engine.parse.modifier_parser import parse_modifiers
from backend.app.engine.parse.number_parser import parse_quantity_and_unit
from backend.app.engine.parse.time_parser import parse_datetime
from rapidfuzz import fuzz


def extract_cake_message(text: str) -> str | None:
    """Extracts custom message to be written on cake if present."""
    patterns = [
        r"(?:upar|cake par|cake pe|ऊपर|केके)\s+(?:likhna|likh do|likh dena|लिखना|लिख दो|লিখবেন)?\s*[\"']?([A-Za-z0-9\s!]+?)[\"']?\s*(?:likhna|likh do|likh dena|लिखना|लिख दो|লিখবেন|chahiye|$)",
        r"write\s+[\"']?([A-Za-z0-9\s!]+?)[\"']?\s+(?:on the cake|on it)",
        r"(?:likhna|likh do|लिखना)\s+[\"']?([A-Za-z0-9\s!]+?)[\"']?$",
    ]

    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            msg = m.group(1).strip()
            # Clean non-message words
            msg = re.sub(
                r"\b(?:chahiye|kripya|please|upar|likhna|likh|do|dena|cake|par|pe|ऊपर|लिखना)\b",
                "",
                msg,
                flags=re.IGNORECASE,
            ).strip()
            if len(msg) >= 3:
                return msg

    return None


def extract_mode_and_address(text: str) -> tuple[str | None, str | None]:
    """Extracts fulfillment mode ('pickup' or 'delivery') and address if delivery.

    Does not infer mode if not stated. Does not infer delivery or address from time phrases.
    """
    s = text.lower()
    mode = None
    address = None

    if re.search(r"\b(?:delivery|deliver|bhej do|bhejna|home delivery|डिलीवरी|ডেলিভারি)\b", s):
        mode = "delivery"
    elif re.search(r"\b(?:pickup|pick up|store|shop se|dukaan se|पिकअप|পিকআপ)\b", s):
        mode = "pickup"

    # Address extraction patterns: require explicit address/delivery cue
    addr_patterns = [
        r"(?:delivery to|delivery at|deliver to|address\s+hai|address\s+is|address|pata\s+hai|pata|thikana)\s*[:,-]?\s*([A-Za-z0-9\s,.-]+?)(?:\s+(?:par|chahiye|please|mein)|$)",
        r"\b(House\s+\d+\s+Road\s+\d+)",
        r"\b((?:Flat|House|Plot|Door|Room|Block|Building|Apt|Apartment|H\.?\s*No\.?)\s+[A-Za-z0-9\s,./-]+)",
        r"\b(Sector\s+\d+[^,\n]+)",
        r"\b([A-Za-z0-9\s]+\s+Road\b[^,\n]*)",
        r"\b(\d+,\s+[A-Za-z0-9\s]+(?:Nagar|Colony|Lane|Street|Para|Chowk))",
    ]

    time_stop_words = {
        "baje",
        "tak",
        "shaam",
        "subah",
        "dopahar",
        "raat",
        "aaj",
        "kal",
        "parson",
        "today",
        "tomorrow",
        "tonight",
        "morning",
        "evening",
        "night",
        "am",
        "pm",
        "minute",
        "minutes",
        "mins",
        "hours",
        "hour",
        "home",
        "store",
        "pickup",
        "delivery",
        "chahiye",
        "please",
    }

    for pat in addr_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            cand = m.group(1).strip()
            cand_words = set(re.findall(r"\w+", cand.lower()))
            # If candidate consists solely of time/status stop words or digits, reject
            if cand_words and not cand_words.issubset(time_stop_words):
                # Ensure it doesn't end with or consist of time markers like '8 baje tak'
                if not re.search(r"\b(?:\d+\s*baje|\d+:\d+|\d+\s*pm|\d+\s*am)\b", cand.lower()):
                    address = cand
                    mode = "delivery"
                    break

    return mode, address


def match_item_in_segment(
    seg: str, menu: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, float]:
    """Finds the best matching menu item in a segment, preferring longer specific aliases."""
    norm_seg = normalize_text(seg)
    seg_words = set(norm_seg.split())

    best_item = None
    best_tuple = (False, 0, 0.0)  # (exact_containment, alias_len, score)

    for menu_item in menu:
        canonical_name = menu_item["name"]
        aliases = menu_item.get("aliases", []) + [canonical_name]

        for alias in aliases:
            norm_alias = normalize_text(alias)
            alias_words = set(norm_alias.split())

            # Whole-word containment
            is_contained = alias_words.issubset(seg_words)
            alias_len = len(norm_alias)
            score = fuzz.partial_ratio(norm_alias, norm_seg)

            cand_tuple = (is_contained, alias_len if is_contained else 0, score)

            if is_contained:
                if not best_tuple[0] or alias_len > best_tuple[1]:
                    best_tuple = cand_tuple
                    best_item = menu_item
            elif not best_tuple[0] and score >= 75 and score > best_tuple[2]:
                best_tuple = cand_tuple
                best_item = menu_item

    return best_item, best_tuple[2]


def parse_order_text(
    text: str,
    menu: list[dict[str, Any]],
    base_now: datetime | None = None,
) -> dict[str, Any]:
    """Parses customer order text against a menu catalog."""
    norm_text = normalize_text(text)

    # 1. Parse date/time
    time_info = parse_datetime(norm_text, base_now=base_now)

    # 2. Parse modifiers
    modifiers = parse_modifiers(norm_text)

    # 3. Parse message on cake
    cake_msg = extract_cake_message(text)

    # 4. Parse mode and address
    mode, address = extract_mode_and_address(text)

    # 5. Extract item matches
    # Protect compound phrases containing 'and' / 'aur' / 'ar' from splitting
    protected_text = re.sub(
        r"\b(one|two|three|four)\s+and\s+a\s+half\b",
        r"\1__AND_A_HALF__",
        norm_text,
        flags=re.IGNORECASE,
    )
    protected_text = re.sub(
        r"\b(?:without|bina)\s+([a-z]+)\s+(?:and|or|aur)\s+([a-z]+)\b",
        r"without \1 \2",
        protected_text,
        flags=re.IGNORECASE,
    )

    # Split text by conjunctions ('and', 'aur', 'ar', 'আর', 'और', commas) to separate multi-item orders
    segments = re.split(r"[\n,]|(?:\b(?:and|aur|ar|আর|और)\b)", protected_text)
    items_parsed: list[dict[str, Any]] = []

    for seg in segments:
        seg = seg.replace("__AND_A_HALF__", " and a half").strip()
        if not seg:
            continue

        best_match, score = match_item_in_segment(seg, menu)

        if best_match is not None:
            # Parse quantity & weight specific to this segment
            qty_info = parse_quantity_and_unit(seg)

            item_unit = best_match.get("unit", "piece")
            w_kg = qty_info.get("weight_kg")
            w_gram = qty_info.get("weight_gram")
            qty = qty_info.get("quantity")

            # Respect unit gram/kg for any item if explicitly stated
            if qty_info.get("unit") in ("kg", "gram"):
                pass
            elif item_unit != "kg":
                # No weight_kg for unit-less numbers on non-kg items
                w_kg = None

            # Check if variant mentioned (e.g. chocolate, vanilla, eggless)
            detected_variant = None
            for var in best_match.get("variants", []):
                if var.lower() in seg:
                    detected_variant = var
                    break
            if not detected_variant:
                if "chocolate" in seg or "চকলেট" in seg:
                    detected_variant = "chocolate"
                elif "vanilla" in seg or "वनीला" in seg:
                    detected_variant = "vanilla"

            items_parsed.append(
                {
                    "name": best_match["name"],
                    "category": best_match.get("category", "general"),
                    "unit": item_unit,
                    "quantity": qty,
                    "weight_kg": w_kg,
                    "weight_gram": w_gram,
                    "variant": detected_variant,
                }
            )

    # Fallback to whole text matching if no segment matched
    if not items_parsed:
        best_match, _ = match_item_in_segment(norm_text, menu)
        if best_match is not None:
            qty_info = parse_quantity_and_unit(norm_text)
            item_unit = best_match.get("unit", "piece")
            w_kg = qty_info.get("weight_kg")
            w_gram = qty_info.get("weight_gram")
            qty = qty_info.get("quantity")

            if qty_info.get("unit") in ("kg", "gram"):
                pass
            elif item_unit != "kg":
                w_kg = None

            detected_variant = None
            for var in best_match.get("variants", []):
                if var.lower() in norm_text:
                    detected_variant = var
                    break
            if not detected_variant:
                if "chocolate" in norm_text or "চকলেট" in norm_text:
                    detected_variant = "chocolate"
                elif "vanilla" in norm_text or "वनीला" in norm_text:
                    detected_variant = "vanilla"

            items_parsed.append(
                {
                    "name": best_match["name"],
                    "category": best_match.get("category", "general"),
                    "unit": item_unit,
                    "quantity": qty,
                    "weight_kg": w_kg,
                    "weight_gram": w_gram,
                    "variant": detected_variant,
                }
            )

    # Consolidate duplicate items if any without TypeError
    consolidated_items: list[dict[str, Any]] = []
    seen_names: dict[str, int] = {}
    for it in items_parsed:
        name = it["name"]
        if name in seen_names:
            idx = seen_names[name]
            if it.get("quantity") is not None:
                cur_q = consolidated_items[idx].get("quantity") or 0
                consolidated_items[idx]["quantity"] = cur_q + it["quantity"]
            if it.get("weight_kg") is not None:
                cur_w = consolidated_items[idx].get("weight_kg") or 0.0
                consolidated_items[idx]["weight_kg"] = cur_w + it["weight_kg"]
            if it.get("weight_gram") is not None:
                cur_g = consolidated_items[idx].get("weight_gram") or 0
                consolidated_items[idx]["weight_gram"] = cur_g + it["weight_gram"]
        else:
            seen_names[name] = len(consolidated_items)
            consolidated_items.append(it)

    # Top-level quantity/weight: apply only when the turn parsed no items and is not an address-only turn
    if not consolidated_items:
        qty_text = norm_text
        if address:
            norm_addr = normalize_text(address).lower()
            if norm_addr:
                qty_text = re.sub(re.escape(norm_addr), " ", qty_text).strip()
        overall_qty = parse_quantity_and_unit(qty_text) if qty_text else {}
        top_weight_kg = overall_qty.get("weight_kg")
        top_weight_gram = overall_qty.get("weight_gram")
        top_quantity = overall_qty.get("quantity")
    else:
        top_weight_kg = None
        top_weight_gram = None
        top_quantity = None

    order_category = consolidated_items[0]["category"] if consolidated_items else "bakery"

    return {
        "raw_text": text,
        "category": order_category,
        "items": consolidated_items,
        "weight_kg": top_weight_kg,
        "weight_gram": top_weight_gram,
        "quantity": top_quantity,
        "modifiers": modifiers,
        "target_datetime": time_info.get("target_datetime"),
        "date_offset_days": time_info.get("date_offset_days"),
        "mode": mode,
        "address_text": address,
        "message_on_cake": cake_msg,
    }
