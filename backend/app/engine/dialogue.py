"""backend/app/engine/dialogue.py

Customer dialogue slot-filling engine per SPEC section 9:
- Multi-turn slot filling for bakery and kitchen businesses
- Asks ONE missing slot at a time in customer's language
- Mandatory order read-back confirmation
- Fourth failed clarification turn transitions to NEEDS_HUMAN
- Idempotent deduplication on provider message ID
- Order persistence and order_events audit logging
"""

import json
import re
from datetime import datetime
from typing import Any

from backend.app.db.models import Message, Order, OrderEvent, utc_now
from backend.app.engine.lexicon_loader import get_lexicon
from backend.app.engine.parse.order_parser import parse_order_text
from backend.app.engine.reminders import schedule_awaiting_owner_reminders
from backend.app.engine.state_machine import OrderState, transition_order
from sqlalchemy import select
from sqlalchemy.orm import Session

AFFIRMATIVE_WORDS = {
    "yes",
    "haan",
    "ha",
    "yup",
    "yeah",
    "ok",
    "okay",
    "confirm",
    "theek",
    "theek hai",
    "bhej do",
    "sahi hai",
    "bilkul",
    "correct",
    "done",
    "হাঁ",
    "হ্যাঁ",
    "ঠিক আছে",
}

NEGATIVE_WORDS = {
    "no",
    "nahi",
    "na",
    "cancel",
    "wrong",
    "change",
    "galat",
    "না",
}


class DialogueSession:
    """Manages the in-memory or persisted slot-filling state for an active dialogue."""

    def __init__(self, business_id: int, customer_id: int, lang: str = "hinglish"):
        self.business_id = business_id
        self.customer_id = customer_id
        self.lang = lang
        self.category: str = "bakery"
        self.slots: dict[str, Any] = {
            "item_name": None,
            "variant": None,
            "weight_kg": None,
            "weight_gram": None,
            "quantity": None,
            "items": [],
            "target_datetime": None,
            "mode": None,
            "address": None,
            "message_on_cake": None,
            "modifiers": [],
        }
        self.clarification_count: int = 0
        self.state: str = "COLLECTING"  # 'COLLECTING' | 'AWAITING_CONFIRMATION' | 'CUSTOMER_CONFIRMED' | 'NEEDS_HUMAN'
        self.created_order_id: int | None = None


# Global in-memory dialogue sessions for simulator
_SESSIONS: dict[tuple[int, int], DialogueSession] = {}
_PROCESSED_IDEMPOTENCY: dict[str, dict[str, Any]] = {}

DIALOGUE_STOP_WORDS = {
    "ek",
    "do",
    "teen",
    "chaar",
    "paanch",
    "one",
    "two",
    "three",
    "four",
    "five",
    "kilo",
    "kg",
    "gram",
    "gm",
    "plate",
    "plates",
    "piece",
    "pieces",
    "chahiye",
    "order",
    "bhejo",
    "bhejna",
    "pack",
    "kar",
    "karo",
    "do",
    "please",
    "kripya",
    "aaj",
    "kal",
    "parson",
    "shaam",
    "subah",
    "dopahar",
    "raat",
    "baje",
    "tak",
    "pickup",
    "delivery",
    "aur",
    "and",
    "mein",
    "par",
    "ko",
    "ke",
    "ki",
    "ka",
    "se",
    "humko",
    "mujhe",
    "lagbe",
    "dokan",
    "store",
    "home",
    "ghar",
    "ghore",
}


def _finish_response(res: dict[str, Any], provider_msg_id: str | None = None) -> dict[str, Any]:
    """Helper to register idempotency cache before returning response."""
    if provider_msg_id:
        _PROCESSED_IDEMPOTENCY[provider_msg_id] = dict(res)
    return res


def get_or_create_session(
    business_id: int, customer_id: int, lang: str = "hinglish"
) -> DialogueSession:
    key = (business_id, customer_id)
    if key not in _SESSIONS:
        _SESSIONS[key] = DialogueSession(business_id, customer_id, lang)
    return _SESSIONS[key]


def reset_session(business_id: int, customer_id: int) -> None:
    key = (business_id, customer_id)
    if key in _SESSIONS:
        del _SESSIONS[key]


def format_order_summary(slots: dict[str, Any]) -> str:
    """Formats a concise readable summary of current order slots for read-back."""
    parts = []
    items = slots.get("items") or []
    top_weight = slots.get("weight_kg")
    top_gram = slots.get("weight_gram")

    if items:
        item_strs = []
        for it in items:
            w_val = it.get("weight_kg") or top_weight
            g_val = it.get("weight_gram") or top_gram
            w_str = f"{w_val} kg " if w_val else (f"{g_val} g " if g_val else "")
            q_str = f"{it.get('quantity', 1)}x " if it.get("quantity") and not w_str else ""
            item_strs.append(f"{q_str}{w_str}{it['name']}".strip())
        parts.append(", ".join(item_strs))
    elif slots.get("item_name"):
        w = f"{slots['weight_kg']} kg " if slots.get("weight_kg") else ""
        v = f"{slots['variant']} " if slots.get("variant") else ""
        parts.append(f"{w}{v}{slots['item_name']}".strip())

    if slots.get("modifiers"):
        parts.append(f"({', '.join(slots['modifiers'])})")

    if slots.get("target_datetime"):
        dt = slots["target_datetime"]
        if isinstance(dt, datetime):
            parts.append(f"for {dt.strftime('%b %d at %I:%M %p')}")

    if slots.get("mode") == "delivery":
        addr = f" to {slots['address']}" if slots.get("address") else ""
        parts.append(f"delivery{addr}")
    elif slots.get("mode") == "pickup":
        parts.append("pickup")

    if slots.get("message_on_cake"):
        parts.append(f"with message '{slots['message_on_cake']}'")

    return " ".join(parts)


def process_customer_message(
    db: Session,
    business_id: int,
    customer_id: int,
    text: str,
    menu: list[dict[str, Any]],
    lang_pref: str = "hinglish",
    provider_msg_id: str | None = None,
    base_now: datetime | None = None,
) -> dict[str, Any]:
    """Processes an inbound customer message, tracks slot filling, and produces agent reply."""
    lex = get_lexicon()
    lang = lang_pref.lower()
    templates = lex.templates.get(lang) or lex.templates.get("hinglish") or {}

    # 1. Idempotency Check: if provider_msg_id already processed, return original full response
    if provider_msg_id:
        if provider_msg_id in _PROCESSED_IDEMPOTENCY:
            return dict(_PROCESSED_IDEMPOTENCY[provider_msg_id])

        existing_msg = db.execute(
            select(Message).where(Message.provider_msg_id == provider_msg_id)
        ).scalar_one_or_none()
        if existing_msg is not None:
            # Reconstruct original response
            session = get_or_create_session(business_id, customer_id, lang)
            outbound_msg = (
                db.execute(
                    select(Message)
                    .where(
                        Message.business_id == business_id,
                        Message.direction == "out",
                        Message.at >= existing_msg.at,
                    )
                    .order_by(Message.at.asc())
                )
                .scalars()
                .first()
            )
            reply = outbound_msg.text if outbound_msg else "Order received."
            oid = existing_msg.order_id or session.created_order_id
            existing_order = db.get(Order, oid) if oid else None
            orig_res = {
                "reply_text": reply,
                "lang": lang,
                "order_id": oid,
                "state": session.state,
                "order_status": existing_order.status if existing_order else None,
                "summary": format_order_summary(session.slots),
                "missing_slot": None,
                "clarification_count": session.clarification_count,
            }
            _PROCESSED_IDEMPOTENCY[provider_msg_id] = orig_res
            return dict(orig_res)

    # Record inbound customer message
    in_msg = Message(
        business_id=business_id,
        order_id=None,
        party="customer",
        direction="in",
        channel="simulator",
        text=text,
        lang=lang,
        provider_msg_id=provider_msg_id,
        at=utc_now(),
    )
    db.add(in_msg)
    db.commit()
    db.refresh(in_msg)

    session = get_or_create_session(business_id, customer_id, lang)
    clean_text = text.strip().lower()

    # Check if there is an active order awaiting customer choice (unavailable item loop)
    active_choice_order = None
    if session.created_order_id:
        active_choice_order = db.get(Order, session.created_order_id)
    if not active_choice_order or active_choice_order.status != OrderState.CUSTOMER_CHOICE.value:
        active_choice_order = (
            db.execute(
                select(Order)
                .where(
                    Order.customer_id == customer_id,
                    Order.business_id == business_id,
                    Order.status == OrderState.CUSTOMER_CHOICE.value,
                )
                .order_by(Order.created_at.desc())
            )
            .scalars()
            .first()
        )

    if active_choice_order and active_choice_order.status == OrderState.CUSTOMER_CHOICE.value:
        alt_parsed = parse_order_text(text, menu=menu, base_now=base_now)
        if alt_parsed.get("items"):
            chosen_item = alt_parsed["items"][0]
            existing_items = json.loads(active_choice_order.items_json or "[]")
            if existing_items:
                prev_item = existing_items[0]
                if (
                    chosen_item.get("weight_kg") is None
                    and chosen_item.get("quantity") is None
                    and chosen_item.get("weight_gram") is None
                ):
                    chosen_item["weight_kg"] = prev_item.get("weight_kg")
                    chosen_item["weight_gram"] = prev_item.get("weight_gram")
                    chosen_item["quantity"] = prev_item.get("quantity")

            new_items = [chosen_item]
            active_choice_order.items_json = json.dumps(new_items)
            session.slots["items"] = new_items
            session.slots["item_name"] = chosen_item["name"]
            if chosen_item.get("variant"):
                session.slots["variant"] = chosen_item["variant"]
            if chosen_item.get("weight_kg"):
                session.slots["weight_kg"] = chosen_item["weight_kg"]
            if chosen_item.get("weight_gram"):
                session.slots["weight_gram"] = chosen_item["weight_gram"]
            if chosen_item.get("quantity"):
                session.slots["quantity"] = chosen_item["quantity"]

            transition_order(
                active_choice_order,
                "AWAITING_OWNER",
                db=db,
                payload={"chosen_alternative": chosen_item["name"]},
            )
            schedule_awaiting_owner_reminders(db, active_choice_order)

            session.state = "CUSTOMER_CONFIRMED"
            session.created_order_id = active_choice_order.id
            in_msg.order_id = active_choice_order.id

            summary_str = format_order_summary(session.slots)
            reply_text = (
                f"Thank you! We have updated your order to {chosen_item['name']} "
                f"and sent it to the owner for confirmation."
            )
            out_msg = Message(
                business_id=business_id,
                order_id=active_choice_order.id,
                party="agent",
                direction="out",
                channel="simulator",
                text=reply_text,
                lang=lang,
                at=utc_now(),
            )
            db.add(out_msg)
            db.commit()

            res = {
                "reply_text": reply_text,
                "lang": lang,
                "order_id": active_choice_order.id,
                "state": "CUSTOMER_CONFIRMED",
                "order_status": active_choice_order.status,
                "summary": summary_str,
                "tracking_token": active_choice_order.tracking_token,
            }
            return _finish_response(res, provider_msg_id)

    # 2. Check Confirmation State
    if session.state == "AWAITING_CONFIRMATION":
        words = set(re.findall(r"\w+", clean_text))
        is_aff = bool(words.intersection(AFFIRMATIVE_WORDS)) or clean_text in AFFIRMATIVE_WORDS
        is_neg = bool(words.intersection(NEGATIVE_WORDS)) or clean_text in NEGATIVE_WORDS

        if is_aff:
            session.state = "CUSTOMER_CONFIRMED"
            # Create Order row in database
            order_row = Order(
                business_id=business_id,
                customer_id=customer_id,
                channel="simulator",
                status="AWAITING_OWNER",
                items_json=json.dumps(
                    session.slots.get("items")
                    or [
                        {
                            "name": session.slots.get("item_name", "Order"),
                            "weight_kg": session.slots.get("weight_kg"),
                            "quantity": session.slots.get("quantity", 1),
                            "variant": session.slots.get("variant"),
                        }
                    ]
                ),
                mode=session.slots.get("mode") or "pickup",
                address_text=session.slots.get("address"),
                requested_at=session.slots.get("target_datetime"),
                lang=lang,
                created_at=utc_now(),
                updated_at=utc_now(),
            )
            db.add(order_row)
            db.commit()
            db.refresh(order_row)

            # Mint tracking token
            from backend.app.config import get_settings
            from backend.app.engine.tracking import mint_tracking_token

            app_settings = get_settings()
            order_row.tracking_token = mint_tracking_token(
                order_row.id, app_settings.SIGNING_SECRET
            )
            db.commit()
            db.refresh(order_row)

            # Schedule owner silence reminders (3 min nudge, 10 min busy notice)
            schedule_awaiting_owner_reminders(db, order_row)

            session.created_order_id = order_row.id
            in_msg.order_id = order_row.id

            # Add OrderEvent audit log
            event = OrderEvent(
                order_id=order_row.id,
                type="ORDER_CREATED",
                payload_json=json.dumps(
                    {"slots": session.slots, "summary": format_order_summary(session.slots)},
                    default=str,
                ),
                at=utc_now(),
            )
            db.add(event)
            db.commit()

            reply_text = templates.get(
                "confirmed_awaiting_owner",
                "Thank you! Your order has been placed with the owner for confirmation.",
            )

            # Record outbound message
            out_msg = Message(
                business_id=business_id,
                order_id=order_row.id,
                party="agent",
                direction="out",
                channel="simulator",
                text=reply_text,
                lang=lang,
                at=utc_now(),
            )
            db.add(out_msg)
            db.commit()

            res = {
                "reply_text": reply_text,
                "lang": lang,
                "order_id": order_row.id,
                "state": "CUSTOMER_CONFIRMED",
                "order_status": order_row.status,
                "summary": format_order_summary(session.slots),
                "tracking_token": order_row.tracking_token,
            }
            return _finish_response(res, provider_msg_id)

        elif is_neg:
            session.state = "COLLECTING"
            session.clarification_count = 0
            reply_text = templates.get("ask_item", "What would you like to change in the order?")
            out_msg = Message(
                business_id=business_id,
                order_id=None,
                party="agent",
                direction="out",
                channel="simulator",
                text=reply_text,
                lang=lang,
                at=utc_now(),
            )
            db.add(out_msg)
            db.commit()
            res = {
                "reply_text": reply_text,
                "lang": lang,
                "order_id": None,
                "state": "COLLECTING",
                "order_status": None,
            }
            return _finish_response(res, provider_msg_id)

    # 3. Parse and accumulate slots from utterance
    parsed = parse_order_text(text, menu=menu, base_now=base_now)

    # Accumulate parsed slots into session
    if parsed.get("category"):
        session.category = parsed["category"]

    if parsed.get("items"):
        session.slots["items"] = parsed["items"]
        primary = parsed["items"][0]
        session.slots["item_name"] = primary["name"]
        if primary.get("variant"):
            session.slots["variant"] = primary["variant"]
        if primary.get("weight_kg"):
            session.slots["weight_kg"] = primary["weight_kg"]
        if primary.get("weight_gram"):
            session.slots["weight_gram"] = primary["weight_gram"]
        if primary.get("quantity"):
            session.slots["quantity"] = primary["quantity"]

    # Determine if this turn is an address reply (must not populate quantity/weight from address numbers)
    is_address_turn = False
    if parsed.get("address_text"):
        clean = text.strip()
        has_cue = bool(re.search(r"\b(?:delivery|deliver|address|pata|thikana)\b", clean.lower()))
        if (
            not parsed.get("items")
            and not has_cue
            and session.slots.get("mode") == "delivery"
            and not session.slots.get("address")
            and len(clean) > len(parsed["address_text"])
            and parsed["address_text"] in clean
        ):
            session.slots["address"] = clean
        else:
            session.slots["address"] = parsed["address_text"]
        if not parsed.get("items"):
            is_address_turn = True
    elif session.slots.get("mode") == "delivery" and not session.slots.get("address"):
        clean = text.strip()
        is_mode_utterance = bool(
            re.search(
                r"\b(?:delivery|deliver|bhej do|bhejna|home delivery|home|ghar|store|pickup)\b",
                clean.lower(),
            )
        )
        words = set(re.findall(r"\w+", clean.lower()))
        if (
            not is_mode_utterance
            and not words.intersection(AFFIRMATIVE_WORDS)
            and not words.intersection(NEGATIVE_WORDS)
            and not words.issubset(DIALOGUE_STOP_WORDS)
            and len(clean) >= 3
        ):
            session.slots["address"] = clean
            is_address_turn = True

    if not is_address_turn:
        if parsed.get("weight_kg"):
            session.slots["weight_kg"] = parsed["weight_kg"]
            if session.slots.get("items"):
                session.slots["items"][0]["weight_kg"] = parsed["weight_kg"]
        if parsed.get("weight_gram"):
            session.slots["weight_gram"] = parsed["weight_gram"]
            if session.slots.get("items"):
                session.slots["items"][0]["weight_gram"] = parsed["weight_gram"]
        if parsed.get("quantity") and not session.slots.get("quantity"):
            session.slots["quantity"] = parsed["quantity"]
    if parsed.get("target_datetime"):
        session.slots["target_datetime"] = parsed["target_datetime"]
    if parsed.get("mode"):
        session.slots["mode"] = parsed["mode"]
    if parsed.get("message_on_cake"):
        session.slots["message_on_cake"] = parsed["message_on_cake"]
    if parsed.get("modifiers"):
        for mod in parsed["modifiers"]:
            if mod not in session.slots["modifiers"]:
                session.slots["modifiers"].append(mod)

    # 4. Check for Missing Required Slots
    missing_slot = None

    if not session.slots.get("items") and not session.slots.get("item_name"):
        missing_slot = "item"
    elif session.category == "bakery":
        if (
            not session.slots.get("weight_kg")
            and not session.slots.get("weight_gram")
            and not session.slots.get("quantity")
        ):
            missing_slot = "weight_or_qty"
        elif not session.slots.get("target_datetime"):
            missing_slot = "time"
        elif not session.slots.get("mode"):
            missing_slot = "mode"
        elif session.slots.get("mode") == "delivery" and not session.slots.get("address"):
            missing_slot = "address"
    else:
        if not session.slots.get("mode"):
            missing_slot = "mode"
        elif session.slots.get("mode") == "delivery" and not session.slots.get("address"):
            missing_slot = "address"

    # 5. Handle Clarifications / Completion
    if missing_slot is not None:
        session.clarification_count += 1
        # 4th failed turn -> transition to NEEDS_HUMAN
        if session.clarification_count >= 4:
            session.state = "NEEDS_HUMAN"
            reply_text = templates.get(
                "needs_human",
                "I am having trouble noting down your order details. A team member will assist you shortly.",
            )
            out_msg = Message(
                business_id=business_id,
                order_id=None,
                party="agent",
                direction="out",
                channel="simulator",
                text=reply_text,
                lang=lang,
                at=utc_now(),
            )
            db.add(out_msg)
            db.commit()
            res = {
                "reply_text": reply_text,
                "lang": lang,
                "order_id": None,
                "state": "NEEDS_HUMAN",
                "order_status": None,
                "clarification_count": session.clarification_count,
            }
            return _finish_response(res, provider_msg_id)

        if missing_slot == "item":
            cand_words = [w for w in re.findall(r"\w+", clean_text) if w not in DIALOGUE_STOP_WORDS]
            if cand_words:
                unknown_item = " ".join(cand_words[:3])
                alts = ", ".join([m["name"] for m in menu[:3]])
                raw_unavail = templates.get("item_not_on_menu") or templates.get(
                    "item_unavailable",
                    "{item} is not on our menu. Would you like to try {alternatives}?",
                )
                reply_text = raw_unavail.format(item=unknown_item, alternatives=alts)
            else:
                raw_prompt = templates.get("ask_item", "What item would you like to order?")
                reply_text = raw_prompt.format(item="item")
        elif missing_slot == "mode":
            reply_text = templates.get(
                "ask_mode",
                "Will this order be for pickup or delivery?",
            )
        elif missing_slot == "address":
            reply_text = templates.get(
                "ask_address",
                "Please provide your delivery address.",
            )
        else:
            slot_prompt_key = f"ask_{missing_slot}"
            raw_prompt = templates.get(slot_prompt_key, f"Please specify the {missing_slot}.")
            reply_text = raw_prompt.format(item=session.slots.get("item_name") or "item")

        out_msg = Message(
            business_id=business_id,
            order_id=None,
            party="agent",
            direction="out",
            channel="simulator",
            text=reply_text,
            lang=lang,
            at=utc_now(),
        )
        db.add(out_msg)
        db.commit()

        res = {
            "reply_text": reply_text,
            "lang": lang,
            "order_id": None,
            "state": "COLLECTING",
            "order_status": None,
            "missing_slot": missing_slot,
            "clarification_count": session.clarification_count,
        }
        return _finish_response(res, provider_msg_id)

    # All required slots filled: prepare Read-back confirmation
    session.state = "AWAITING_CONFIRMATION"
    summary = format_order_summary(session.slots)
    raw_readback = templates.get(
        "read_back",
        "Please confirm your order: {summary}. Shall I confirm this with the owner?",
    )
    reply_text = raw_readback.format(summary=summary)

    out_msg = Message(
        business_id=business_id,
        order_id=None,
        party="agent",
        direction="out",
        channel="simulator",
        text=reply_text,
        lang=lang,
        at=utc_now(),
    )
    db.add(out_msg)
    db.commit()

    res = {
        "reply_text": reply_text,
        "lang": lang,
        "order_id": None,
        "state": "AWAITING_CONFIRMATION",
        "order_status": None,
        "summary": summary,
        "slots": session.slots,
    }
    return _finish_response(res, provider_msg_id)
