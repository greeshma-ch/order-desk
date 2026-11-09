"""backend/app/engine/outbox.py

Outbox module for managing customer and owner communications.
Supports draft, approve, auto-send, and template rendering.
"""

import json
from datetime import datetime, timezone
from typing import Any

from backend.app.db.models import Business, Message, Outbox
from backend.app.engine.lexicon_loader import load_lexicon
from sqlalchemy.orm import Session


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def render_template(lang: str, template_key: str, slots: dict[str, Any]) -> str:
    """Renders a template message in the target language with given slot values."""
    lexicon = load_lexicon("templates", lang)
    templates = lexicon.get("templates", {})

    tmpl_str = templates.get(template_key)
    if not tmpl_str:
        # Fallback to hinglish or en
        fallback_lex = load_lexicon("templates", "hinglish")
        tmpl_str = fallback_lex.get("templates", {}).get(template_key)
        if not tmpl_str:
            en_lex = load_lexicon("templates", "en")
            tmpl_str = en_lex.get("templates", {}).get(template_key, "")

    if not tmpl_str:
        return f"[{template_key}] " + " ".join(f"{k}={v}" for k, v in slots.items())

    # Format slots safely (ignore extra keys or format errors)
    formatted = tmpl_str
    for k, v in slots.items():
        placeholder = "{" + str(k) + "}"
        formatted = formatted.replace(placeholder, str(v))

    # Clean up any leftover unfilled optional slots like {reason_clause}
    import re

    formatted = re.sub(r"\{[a-zA-Z0-9_]+\}", "", formatted)
    return formatted.strip()


def check_auto_send(business: Business | None, template_key: str) -> bool:
    """Checks whether the template should auto-send for this business.

    Per SPEC: RELAY free text is never auto-sent.
    """
    if template_key in ("relay", "owner_readback_relay"):
        return False
    if not business:
        return False
    try:
        cfg = json.loads(business.auto_send_json or "{}")
        return bool(cfg.get(template_key, False))
    except Exception:
        return False


def create_outbox_item(
    db: Session,
    order_id: int,
    to_party: str,
    template_key: str,
    slots: dict[str, Any],
    lang: str = "hinglish",
    auto_send: bool = False,
    needs_template: bool = False,
) -> Outbox:
    """Creates a new Outbox record and immediately dispatches if auto_send is True."""
    rendered = render_template(lang, template_key, slots)

    state = "sent" if auto_send else "draft"
    sent_at = utc_now() if auto_send else None

    outbox = Outbox(
        order_id=order_id,
        to_party=to_party,
        template_key=template_key,
        slots_json=json.dumps(slots, ensure_ascii=False),
        rendered_text=rendered,
        lang=lang,
        state=state,
        needs_template_bool=needs_template,
        created_at=utc_now(),
        sent_at=sent_at,
    )
    db.add(outbox)
    db.flush()

    if auto_send:
        # Record into Message table as outbound message
        msg = Message(
            business_id=1,  # resolved or mapped from order
            order_id=order_id,
            party=to_party,
            direction="out",
            channel="simulator",
            text=rendered,
            lang=lang,
            at=utc_now(),
        )
        db.add(msg)

    db.commit()
    db.refresh(outbox)
    return outbox


def approve_outbox_item(db: Session, outbox_id: int) -> Outbox:
    """Approves a draft Outbox item and transitions it to sent."""
    outbox = db.query(Outbox).filter(Outbox.id == outbox_id).first()
    if not outbox:
        raise ValueError(f"Outbox message {outbox_id} not found")

    outbox.state = "sent"
    outbox.sent_at = utc_now()

    msg = Message(
        business_id=1,
        order_id=outbox.order_id,
        party=outbox.to_party,
        direction="out",
        channel="simulator",
        text=outbox.rendered_text,
        lang=outbox.lang,
        at=utc_now(),
    )
    db.add(msg)
    db.commit()
    db.refresh(outbox)
    return outbox


def cancel_outbox_item(db: Session, outbox_id: int) -> Outbox:
    """Cancels a draft Outbox item."""
    outbox = db.query(Outbox).filter(Outbox.id == outbox_id).first()
    if not outbox:
        raise ValueError(f"Outbox message {outbox_id} not found")

    outbox.state = "cancelled"
    db.commit()
    db.refresh(outbox)
    return outbox
