"""backend/app/engine/owner_parser.py

Deterministic owner command parser supporting Hinglish, English, Hindi, and Bengali.
Handles intent recognition, entity extraction, order_ref resolution, and ambiguity detection.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.app.engine.normalizer import normalize_text
from backend.app.engine.parse.number_parser import parse_number
from backend.app.engine.parse.time_parser import parse_datetime


@dataclass
class OwnerCommand:
    intent: str  # ACCEPT, REJECT, UNAVAILABLE, READY, OUT_FOR_DELIVERY, READY_AND_DISPATCH, DELAY, RELAY, LIST, SUMMARY, CONFIRM_ACTION, UNKNOWN
    order_id: int | None = None
    order_ref_raw: str | None = None
    ambiguous: bool = False
    candidate_order_ids: list[int] = field(default_factory=list)
    eta_minutes: int | None = None
    ready_at: datetime | None = None
    item: str | None = None
    reason: str | None = None
    mode: str | None = None
    rider: str | None = None
    minutes: int | None = None
    text: str | None = None
    filter: str | None = None
    decision: bool | None = None


def _has_word(text: str, word: str) -> bool:
    """Checks for whole-word occurrence supporting both ASCII and Unicode scripts."""
    pattern = rf"(?:^|\s|[.,!?:;]){re.escape(word)}(?:$|\s|[.,!?:;])"
    return bool(re.search(pattern, text, re.IGNORECASE))


def _extract_minutes(text: str) -> int | None:
    """Extracts duration in minutes from text (digits or words)."""
    patterns = [
        r"(?:in\s+|mein\s+|me\s+|tak\s+|moddhe\s+)?([a-zA-Z\u0900-\u097F\u0980-\u09FF\d]+)\s*(?:mins?|minutes?|min|मिनट|মিনিট)",
        r"(?:late\s+hoga|deri\s+hobe|delay)\s*(?:by\s+)?([a-zA-Z\u0900-\u097F\u0980-\u09FF\d]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            token = m.group(1).strip()
            num = parse_number(token)
            if num is not None:
                return int(num)

    if any(
        _has_word(text, k)
        for k in ["late", "delay", "minute", "mins", "min", "deri", "मिनट", "মিনিট"]
    ):
        for token in text.split():
            num = parse_number(token)
            if num is not None and 1 <= num <= 240:
                return int(num)

    return None


def _resolve_order_ref(
    raw_text: str, active_orders: list[dict[str, Any]]
) -> tuple[int | None, str | None, bool, list[int]]:
    """Resolves order reference from explicit number, customer name, item name, or active orders count.

    Returns: (order_id, order_ref_raw, is_ambiguous, candidate_order_ids)
    """
    lower = raw_text.lower()

    # 1. Explicit numeric reference like "order 12", "order #12", "order no 12", "ऑर्डर 8", "অর্ডার 10"
    m_num = re.search(r"(?:order|#|no\.?|ऑर्डर|অর্ডার)\s*#?\s*(\d+)", lower)
    if m_num:
        order_num = int(m_num.group(1))
        return order_num, str(order_num), False, []

    # Check "order twelve", "order barah", etc.
    m_word = re.search(r"(?:order|ऑर्डर|অর্ডার)\s+([a-zA-Z\u0900-\u097F\u0980-\u09FF]+)", lower)
    if m_word:
        val = parse_number(m_word.group(1))
        if val is not None:
            order_num = int(val)
            return order_num, str(order_num), False, []

    # Check isolated number followed by "mein" or "ko" or "wala"
    m_iso = re.search(r"\b(\d+)\s*(?:mein|me|ko|wala|te|er)\b", lower)
    if m_iso:
        order_num = int(m_iso.group(1))
        return order_num, str(order_num), False, []

    # 2. Check customer name in active orders (whole word match, min len 2)
    matches_by_name = []
    for order in active_orders:
        c_name = (order.get("customer_name") or "").strip()
        if len(c_name) >= 2 and _has_word(lower, c_name.lower()):
            matches_by_name.append(order["id"])

    if len(matches_by_name) == 1:
        for order in active_orders:
            if order["id"] == matches_by_name[0]:
                return order["id"], order.get("customer_name"), False, []
    elif len(matches_by_name) > 1:
        return None, None, True, matches_by_name

    # 3. Check item keyword in active orders (scored by distinctive token matches)
    order_item_scores: dict[int, int] = {}
    for order in active_orders:
        items = order.get("items") or []
        score = 0
        for item in items:
            item_name = item.get("name", "").lower()
            variant = (item.get("variant") or "").lower()
            tokens = [t for t in item_name.split() if len(t) >= 4]
            for tok in tokens:
                if _has_word(lower, tok):
                    # Generic tokens like 'cake' or 'roti' get 1 point, distinctive ones get 2 points
                    score += 1 if tok in ("cake", "roti", "curry") else 2
            if variant and _has_word(lower, variant):
                score += 2
        if score > 0:
            order_item_scores[order["id"]] = score

    if order_item_scores:
        max_score = max(order_item_scores.values())
        top_orders = [oid for oid, s in order_item_scores.items() if s == max_score]
        if len(top_orders) == 1:
            return top_orders[0], "item_ref", False, []
        elif len(top_orders) > 1:
            return None, None, True, top_orders

    # 4. Implicit order ref:
    if len(active_orders) == 1:
        return active_orders[0]["id"], "implicit", False, []
    elif len(active_orders) > 1:
        return None, None, True, [o["id"] for o in active_orders]

    return None, None, False, []


def parse_owner_command(
    text: str, active_orders: list[dict[str, Any]] | None = None
) -> OwnerCommand:
    """Parses owner text into a structured OwnerCommand."""
    if active_orders is None:
        active_orders = []

    norm = normalize_text(text)
    lower = norm.lower()

    # 1. Check for Confirmation / Decision responses (e.g. yes/no to read-back)
    has_order_noun = bool(re.search(r"\b(order|#|ऑर्डर|অর্ডার)\b", lower))

    negation_phrases = [
        "dont send",
        "don't send",
        "don t send",
        "mat bhejo",
        "ruk jao",
        "nahi bhejna",
        "do not send",
        "nahi",
        "no",
        "na",
        "गलत",
        "না",
        "नहीं",
    ]
    yes_keywords = [
        "bhej do",
        "bhej doon",
        "bhej dijiye",
        "theek hai",
        "thik hai",
        "sahi hai",
        "pathiye dao",
        "পাঠিয়ে দাও",
        "yes",
        "ha",
        "haan",
        "haa",
        "ok",
        "okay",
        "sure",
        "send",
        "confirm",
        "हाँ",
        "হ্যাঁ",
    ]

    # Evaluate NO before YES
    if not has_order_noun:
        if any(_has_word(lower, k) for k in negation_phrases):
            return OwnerCommand(intent="CONFIRM_ACTION", decision=False)
        if lower.strip() in ("no", "nahi", "na", "नहीं", "না", "cancel", "cancel karo"):
            return OwnerCommand(intent="CONFIRM_ACTION", decision=False)

        # Check YES keywords
        for k in yes_keywords:
            if _has_word(lower, k):
                return OwnerCommand(intent="CONFIRM_ACTION", decision=True)

    # 2. Check LIST intent
    list_keywords = [
        "kitne order",
        "kitna order",
        "list",
        "pending orders",
        "pending order",
        "pending",
        "today orders",
        "active orders",
        "कितने ऑर्डर",
        "कटा অর্ডার",
    ]
    if any(k in lower for k in list_keywords):
        f = "pending" if "pending" in lower else "today"
        return OwnerCommand(intent="LIST", filter=f)

    # 3. Check SUMMARY intent
    summary_keywords = [
        "summary",
        "aaj ka summary",
        "today summary",
        "report",
        "aaj ki report",
        "आज का समरी",
        "আজকের সামারি",
    ]
    if any(k in lower for k in summary_keywords):
        return OwnerCommand(intent="SUMMARY")

    # Resolve order reference
    order_id, order_ref_raw, ambiguous, candidates = _resolve_order_ref(text, active_orders)

    # 4. Check READY_AND_DISPATCH intent
    has_ready = any(
        _has_word(lower, k) for k in ["ready", "tayyar", "तैयार", "रेडी", "রেডি", "toiri"]
    )
    has_dispatch = any(
        k in lower
        for k in [
            "delivery boy",
            "dispatch",
            "delivery kar dega",
            "pahunch jayega",
            "पहुँच जाएगा",
            "পৌঁছে যাবে",
            "डिलीवरी",
            "ডেলিভারি",
            "deliver",
        ]
    )

    if has_ready and has_dispatch:
        eta = _extract_minutes(text) or 20
        return OwnerCommand(
            intent="READY_AND_DISPATCH",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            eta_minutes=eta,
        )

    # 5. Check UNAVAILABLE intent
    unavail_keywords = [
        "unavailable",
        "khatam hai",
        "khatam",
        "finish",
        "sesh",
        "nahi hai",
        "उपलब्ध नहीं",
        "खत्म",
        "শেষ",
    ]
    if any(k in lower for k in unavail_keywords):
        m_item = re.search(
            r"([a-zA-Z\u0900-\u097F\u0980-\u09FF\s]+?)\s*(?:khatam|unavailable|finish|sesh|nahi hai|खत्म|শেষ)",
            lower,
        )
        item_found = None
        if m_item:
            item_raw = m_item.group(1).strip()
            clean_item = re.sub(
                r"\b(hai|mein|me|order|ka|ki|ke|aaj|ab|abhi|এ|এর)\b", "", item_raw
            ).strip()
            if clean_item:
                item_found = clean_item

        return OwnerCommand(
            intent="UNAVAILABLE",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            item=item_found or "item",
        )

    # 6. Check ACCEPT intent (takes precedence over generic ready if ready_at / accept verb present)
    accept_keywords = [
        "accept",
        "confirm",
        "ho jayega",
        "ho jaega",
        "kar denge",
        "ho jabe",
        "ready ho jayega",
        "स्वीकार",
        "हो जाएगा",
    ]
    has_accept = any(_has_word(lower, k) for k in accept_keywords)
    t_res = parse_datetime(text)
    ready_at = t_res.get("target_datetime")

    if has_accept or (has_ready and ready_at is not None):
        eta_mins = _extract_minutes(text)
        if ready_at is None and eta_mins is not None:
            ready_at = datetime.now(timezone.utc) + timedelta(minutes=eta_mins)
        return OwnerCommand(
            intent="ACCEPT",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            eta_minutes=eta_mins,
            ready_at=ready_at,
        )

    # 7. Check DELAY intent
    delay_keywords = [
        "delay",
        "late hoga",
        "late",
        "deri hobe",
        "deri",
        "time lagega",
        "देर होगी",
        "দেরি হবে",
        "देरी",
    ]
    if any(_has_word(lower, k) for k in delay_keywords):
        mins = _extract_minutes(text) or 10
        return OwnerCommand(
            intent="DELAY",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            minutes=mins,
        )

    # 8. Check READY intent (without delivery boy and without future ready_at)
    if has_ready:
        mode = "pickup" if any(_has_word(lower, k) for k in ["pickup", "पिकअप", "পিকআপ"]) else None
        return OwnerCommand(
            intent="READY",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            mode=mode,
        )

    # 9. Check OUT_FOR_DELIVERY / DISPATCH intent
    if has_dispatch or any(
        k in lower
        for k in ["nikal gaya", "nikal chuka", "bhej diya", "pathiyechi", "निकाल दिया", "পাঠিয়ে"]
    ):
        eta = _extract_minutes(text)
        return OwnerCommand(
            intent="OUT_FOR_DELIVERY",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            eta_minutes=eta,
        )

    # 10. Check REJECT intent
    reject_keywords = [
        "reject",
        "cancel",
        "nahi ho payega",
        "parbo na",
        "nahi hoga",
        "मना कर दो",
        "रद्द",
    ]
    if any(k in lower for k in reject_keywords):
        return OwnerCommand(
            intent="REJECT",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            reason=None,
        )

    # 11. Check RELAY intent ("customer ko bolo ...")
    relay_match = re.search(
        r"(?:customer\s+ko\s+bolo|bolo|bol\s+do|tell\s+customer|বলুন|বলো|कहो)\s*[:,-]?\s*(.+)",
        lower,
    )
    if relay_match:
        relay_text = relay_match.group(1).strip()
        return OwnerCommand(
            intent="RELAY",
            order_id=order_id,
            order_ref_raw=order_ref_raw,
            ambiguous=ambiguous,
            candidate_order_ids=candidates,
            text=relay_text,
        )

    # If unrecognized
    return OwnerCommand(
        intent="UNKNOWN",
        order_id=order_id,
        order_ref_raw=order_ref_raw,
        ambiguous=ambiguous,
        candidate_order_ids=candidates,
    )
