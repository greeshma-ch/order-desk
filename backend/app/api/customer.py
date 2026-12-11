"""backend/app/api/customer.py

Customer API endpoints for text and voice order placement and dialogue.
"""

import base64

from backend.app.api.simulator import get_business_menu
from backend.app.db.session import get_db
from backend.app.engine.dialogue import process_customer_message
from backend.app.engine.language_router import route_stt
from backend.app.engine.outbox import get_order_voice_urls
from backend.app.gnani import tts
from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

router = APIRouter()


class CustomerTextRequest(BaseModel):
    business_id: int = 1
    customer_id: int = 1
    text: str
    lang_pref: str = "hinglish"
    provider_msg_id: str | None = None


class CustomerDialogueResponse(BaseModel):
    reply_text: str
    reply_audio_base64: str | None = None
    lang: str
    order_id: int | None = None
    state: str
    order_status: str | None = None
    summary: str | None = None
    missing_slot: str | None = None
    clarification_count: int | None = None
    tracking_token: str | None = None
    tracking_url: str | None = None
    voice_message_urls: list[str] = []


@router.post("/customer/text", response_model=CustomerDialogueResponse)
def handle_customer_text(req: CustomerTextRequest, db: Session = Depends(get_db)):
    """Processes customer text message, runs slot filling dialogue, and returns reply with TTS audio."""
    catalog = get_business_menu(db, req.business_id)
    diag_res = process_customer_message(
        db=db,
        business_id=req.business_id,
        customer_id=req.customer_id,
        text=req.text,
        menu=catalog,
        lang_pref=req.lang_pref,
        provider_msg_id=req.provider_msg_id,
    )

    reply_text = diag_res["reply_text"]
    lang = diag_res["lang"]
    try:
        audio_bytes = tts(reply_text, lang=lang, db=db, source="live_test")
    except Exception:
        audio_bytes = None
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii") if audio_bytes else None

    order_id = diag_res.get("order_id")
    tracking_token = diag_res.get("tracking_token")
    tracking_url = f"/api/track/{tracking_token}" if tracking_token else None
    voice_urls = get_order_voice_urls(db, order_id) if order_id else []

    return CustomerDialogueResponse(
        reply_text=reply_text,
        reply_audio_base64=audio_b64,
        lang=lang,
        order_id=order_id,
        state=diag_res.get("state", "COLLECTING"),
        order_status=diag_res.get("order_status"),
        summary=diag_res.get("summary"),
        missing_slot=diag_res.get("missing_slot"),
        clarification_count=diag_res.get("clarification_count"),
        tracking_token=tracking_token,
        tracking_url=tracking_url,
        voice_message_urls=voice_urls,
    )


@router.post("/customer/audio", response_model=CustomerDialogueResponse)
async def handle_customer_audio(
    file: UploadFile = File(...),
    business_id: int = Query(1),
    customer_id: int = Query(1),
    lang_pref: str = Query("hinglish"),
    db: Session = Depends(get_db),
):
    """Processes customer voice audio, detects language, runs STT, and returns dialogue reply."""
    audio_bytes = await file.read()
    catalog = get_business_menu(db, business_id)

    # Route language
    routing = route_stt(
        audio_bytes=audio_bytes,
        stored_lang_pref=lang_pref if lang_pref != "unknown" else None,
        menu_catalog=catalog,
        db=db,
    )

    diag_res = process_customer_message(
        db=db,
        business_id=business_id,
        customer_id=customer_id,
        text=routing["text"],
        menu=catalog,
        lang_pref=routing["lang"],
    )

    reply_text = diag_res["reply_text"]
    lang = diag_res["lang"]
    try:
        audio_bytes_out = tts(reply_text, lang=lang, db=db, source="live_test")
    except Exception:
        audio_bytes_out = None
    audio_b64 = base64.b64encode(audio_bytes_out).decode("ascii") if audio_bytes_out else None
    order_id_audio = diag_res.get("order_id")
    tracking_token_audio = diag_res.get("tracking_token")
    tracking_url_audio = f"/api/track/{tracking_token_audio}" if tracking_token_audio else None
    voice_urls_audio = get_order_voice_urls(db, order_id_audio) if order_id_audio else []

    return CustomerDialogueResponse(
        reply_text=reply_text,
        reply_audio_base64=audio_b64,
        lang=lang,
        order_id=order_id_audio,
        state=diag_res.get("state", "COLLECTING"),
        order_status=diag_res.get("order_status"),
        summary=diag_res.get("summary"),
        missing_slot=diag_res.get("missing_slot"),
        clarification_count=diag_res.get("clarification_count"),
        tracking_token=tracking_token_audio,
        tracking_url=tracking_url_audio,
        voice_message_urls=voice_urls_audio,
    )
