"""backend/app/api/track.py

Customer order tracking API via HMAC-signed expiring tokens.
Endpoint: GET /api/track/{token}
"""

import json
from datetime import datetime
from typing import Any

from backend.app.config import get_settings
from backend.app.db.models import Message, Order, OrderEvent
from backend.app.db.session import get_db
from backend.app.engine.tracking import verify_tracking_token
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter()
settings = get_settings()


class TimelineEvent(BaseModel):
    event_type: str
    at: datetime
    description: str
    payload: dict[str, Any] | None = None


class OrderTrackResponse(BaseModel):
    order_id: int
    status: str
    mode: str
    address_text: str | None = None
    created_at: datetime
    eta_ready_at: datetime | None = None
    delivery_eta_minutes: int | None = None
    rider_name: str | None = None
    timeline: list[TimelineEvent]
    voice_message_urls: list[str]


@router.get("/track/{token}", response_model=OrderTrackResponse)
def get_order_tracking(
    token: str,
    db: Session = Depends(get_db),
):
    """Retrieves order tracking details, status timeline, ETA, and voice-message URLs

    using an HMAC-signed expiring token.
    """
    order_id = verify_tracking_token(token, settings.SIGNING_SECRET)

    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Load order events for timeline
    events_stmt = (
        select(OrderEvent).where(OrderEvent.order_id == order_id).order_by(OrderEvent.at.asc())
    )
    events = db.execute(events_stmt).scalars().all()

    timeline: list[TimelineEvent] = []
    for ev in events:
        try:
            payload = json.loads(ev.payload_json)
        except Exception:
            payload = {}

        desc = ev.type.replace("_", " ").title()
        if ev.type == "ORDER_CREATED":
            desc = "Order placed and awaiting owner confirmation"
        elif ev.type == "ORDER_CONFIRMED":
            desc = "Owner accepted and confirmed order"
        elif ev.type == "ORDER_PREPARING":
            desc = "Order is currently being prepared"
        elif ev.type == "ORDER_READY":
            desc = "Order is ready for pickup"
        elif ev.type == "ORDER_DISPATCHED":
            desc = "Order is out for delivery"
        elif ev.type == "ORDER_CANCELLED":
            desc = "Order was cancelled"
        elif ev.type == "ORDER_DELAYED":
            desc = "Order preparation delayed"

        timeline.append(
            TimelineEvent(
                event_type=ev.type,
                at=ev.at,
                description=desc,
                payload=payload if payload else None,
            )
        )

    # Load outbound messages for voice-message URLs
    msgs_stmt = (
        select(Message)
        .where(
            Message.order_id == order_id,
            Message.direction == "out",
        )
        .order_by(Message.at.asc())
    )
    messages = db.execute(msgs_stmt).scalars().all()

    voice_urls: list[str] = []
    for msg in messages:
        if msg.audio_ref:
            if (
                msg.audio_ref.startswith("http://")
                or msg.audio_ref.startswith("https://")
                or msg.audio_ref.startswith("/")
            ):
                voice_urls.append(msg.audio_ref)
            else:
                voice_urls.append(f"/api/audio/{msg.audio_ref}")
        else:
            voice_urls.append(f"/api/messages/{msg.id}/audio")

    return OrderTrackResponse(
        order_id=order.id,
        status=order.status,
        mode=order.mode,
        address_text=order.address_text,
        created_at=order.created_at,
        eta_ready_at=order.eta_ready_at,
        delivery_eta_minutes=order.delivery_eta_minutes,
        rider_name=order.rider_name,
        timeline=timeline,
        voice_message_urls=voice_urls,
    )
