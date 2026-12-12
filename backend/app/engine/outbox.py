"""backend/app/engine/outbox.py

Outbox module for managing customer and owner communications.
Supports draft, approve, auto-send, and template rendering.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from backend.app.db.models import AudioCache, Business, Message, Order, Outbox
from backend.app.engine.lexicon_loader import load_lexicon
from backend.app.gnani.tts import DEFAULT_MODEL, DEFAULT_VOICES, get_cache_key, tts
from sqlalchemy import select
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _synthesize_and_store_audio(
    db: Session, text: str, lang: str, source: str = "pilot"
) -> str | None:
    """Synthesizes TTS audio for an outbound message and stores it in AudioCache.

    Returns the AudioCache key if successful, or None if TTS fails/is unconfigured.
    """
    clean_text = text.strip()
    if not clean_text:
        return None
    voice_name = DEFAULT_VOICES.get(lang.lower(), "Poorvi")
    cache_key = get_cache_key(clean_text, lang, voice_name, DEFAULT_MODEL)
    try:
        wav_bytes = tts(clean_text, lang=lang, db=db, source=source)
    except Exception as exc:
        logger.warning("Outbox TTS synthesis skipped/failed: %s", exc)
        return None

    if not wav_bytes:
        return None

    # Ensure AudioCache has the entry even if tts() was mocked in a test
    existing = db.execute(
        select(AudioCache).where(AudioCache.key == cache_key)
    ).scalar_one_or_none()
    if existing is None:
        entry = AudioCache(
            key=cache_key,
            wav_bytes=wav_bytes,
            size=len(wav_bytes),
            last_used_at=utc_now(),
        )
        db.add(entry)
        db.flush()
    return cache_key


def get_order_voice_urls(db: Session, order_id: int) -> list[str]:
    """Returns playable /api/audio/{id} URLs for outbound voice updates of an order."""
    msgs = (
        db.execute(
            select(Message)
            .where(Message.order_id == order_id, Message.direction == "out")
            .order_by(Message.at.asc())
        )
        .scalars()
        .all()
    )
    urls: list[str] = []
    for msg in msgs:
        if msg.audio_ref:
            if (
                msg.audio_ref.startswith("http://")
                or msg.audio_ref.startswith("https://")
                or msg.audio_ref.startswith("/")
            ):
                urls.append(msg.audio_ref)
            else:
                urls.append(f"/api/audio/{msg.audio_ref}")
    return urls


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
        order = db.get(Order, order_id)
        business_id = order.business_id if order else 1
        audio_key = _synthesize_and_store_audio(db, rendered, lang, source="pilot")
        # Record into Message table as outbound message
        msg = Message(
            business_id=business_id,
            order_id=order_id,
            party=to_party,
            direction="out",
            channel="simulator",
            text=rendered,
            audio_ref=audio_key,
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

    order = db.get(Order, outbox.order_id)
    business_id = order.business_id if order else 1
    audio_key = _synthesize_and_store_audio(db, outbox.rendered_text, outbox.lang, source="pilot")

    msg = Message(
        business_id=business_id,
        order_id=outbox.order_id,
        party=outbox.to_party,
        direction="out",
        channel="simulator",
        text=outbox.rendered_text,
        audio_ref=audio_key,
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
