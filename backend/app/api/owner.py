"""backend/app/api/owner.py

Owner API endpoints for order management, tap actions, voice/text commands,
outbox approvals, menu management, and business settings.
"""

import base64
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from backend.app.db.models import Business, Customer, MenuItem, Order, OrderEvent, Outbox
from backend.app.db.session import get_db
from backend.app.engine.outbox import (
    approve_outbox_item,
    cancel_outbox_item,
    check_auto_send,
    create_outbox_item,
    get_order_voice_urls,
    render_template,
)
from backend.app.engine.owner_parser import parse_owner_command
from backend.app.engine.reminders import cancel_order_reminders, process_due_reminders
from backend.app.engine.state_machine import (
    OrderState,
    atomic_ready_and_dispatch,
    transition_order,
)
from backend.app.gnani import stt, tts
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

router = APIRouter()


class OrderActionRequest(BaseModel):
    action: str  # accept, reject, unavailable, ready, out_for_delivery, delay, ready_and_dispatch
    ready_at: datetime | None = None
    eta_minutes: int | None = None
    rider: str | None = None
    reason: str | None = None
    item: str | None = None
    minutes: int | None = None


class OwnerTextRequest(BaseModel):
    business_id: int = 1
    text: str
    lang: str = "hinglish"


class OwnerCommandResponse(BaseModel):
    reply_text: str
    reply_audio_base64: str | None = None
    intent: str
    order_id: int | None = None
    outbox_id: int | None = None
    state: str | None = None
    tracking_token: str | None = None
    tracking_url: str | None = None
    voice_message_urls: list[str] = []


class DraftOutboxOut(BaseModel):
    id: int
    template_key: str
    rendered_text: str
    state: str


class OwnerOrderSummary(BaseModel):
    id: int
    status: str
    customer_name: str
    customer_lang: str
    items: list[dict[str, Any]]
    mode: str
    address: str | None = None
    eta_ready_at: datetime | None = None
    delivery_eta_minutes: int | None = None
    tracking_token: str | None = None
    tracking_url: str | None = None
    voice_message_urls: list[str]
    created_at: datetime
    draft_outbox: list[DraftOutboxOut]


class OwnerOrdersListResponse(BaseModel):
    orders: list[OwnerOrderSummary]


class OwnerOrderDetailCustomer(BaseModel):
    id: int | None = None
    name: str
    lang: str


class OwnerOrderEventOut(BaseModel):
    id: int
    type: str
    payload: str
    at: datetime


class OwnerOrderOutboxOut(BaseModel):
    id: int
    to_party: str
    template_key: str
    rendered_text: str
    state: str
    created_at: datetime


class OwnerOrderDetailResponse(BaseModel):
    id: int
    business_id: int
    status: str
    customer: OwnerOrderDetailCustomer
    items: list[dict[str, Any]]
    mode: str
    address: str | None = None
    eta_ready_at: datetime | None = None
    delivery_eta_minutes: int | None = None
    rider_name: str | None = None
    tracking_token: str | None = None
    tracking_url: str | None = None
    voice_message_urls: list[str]
    created_at: datetime
    events: list[OwnerOrderEventOut]
    outbox: list[OwnerOrderOutboxOut]


class MenuItemOut(BaseModel):
    id: int
    name: str
    category: str
    unit: str
    prep_minutes: int
    available: bool
    price: float | None = None


class OwnerMenuResponse(BaseModel):
    menu: list[MenuItemOut]


class OutboxApproveResponse(BaseModel):
    status: str
    outbox_id: int
    state: str
    order_id: int | None = None
    tracking_token: str | None = None
    tracking_url: str | None = None
    voice_message_urls: list[str] = []


class MenuUpdateRequest(BaseModel):
    name: str
    category: str = "general"
    unit: str = "piece"
    prep_minutes: int = 30
    available: bool = True
    price_optional: float | None = None
    aliases: list[str] = []


class SettingsUpdateRequest(BaseModel):
    auto_send_json: str | None = None
    tz: str | None = None


def get_active_orders_summary(db: Session, business_id: int) -> list[dict[str, Any]]:
    """Fetches non-terminal orders for owner context resolution."""
    terminal_statuses = [
        OrderState.COMPLETED.value,
        OrderState.CANCELLED.value,
        OrderState.REJECTED.value,
    ]
    orders = (
        db.query(Order)
        .filter(Order.business_id == business_id, Order.status.notin_(terminal_statuses))
        .all()
    )
    result = []
    for o in orders:
        c = db.query(Customer).filter(Customer.id == o.customer_id).first()
        items = []
        try:
            items = json.loads(o.items_json or "[]")
        except Exception:
            pass
        result.append(
            {
                "id": o.id,
                "customer_name": c.display_name if c else f"Customer #{o.customer_id}",
                "items": items,
                "status": o.status,
            }
        )
    return result


@router.get("/owner/orders", response_model=OwnerOrdersListResponse)
def list_orders(
    status: str | None = None,
    business_id: int = 1,
    db: Session = Depends(get_db),
):
    """Lists orders for business, optionally filtered by status."""
    query = db.query(Order).filter(Order.business_id == business_id)
    if status:
        query = query.filter(Order.status == status)
    orders = query.order_by(Order.created_at.desc()).all()

    items_out = []
    for o in orders:
        c = db.query(Customer).filter(Customer.id == o.customer_id).first()
        drafts = db.query(Outbox).filter(Outbox.order_id == o.id, Outbox.state == "draft").all()
        try:
            items_list = json.loads(o.items_json or "[]")
            if not isinstance(items_list, list):
                items_list = []
        except Exception:
            items_list = []
        items_out.append(
            {
                "id": o.id,
                "status": o.status,
                "customer_name": c.display_name if c else "Unknown",
                "customer_lang": c.lang_pref if c else o.lang,
                "items": items_list,
                "mode": o.mode,
                "address": o.address_text,
                "eta_ready_at": o.eta_ready_at,
                "delivery_eta_minutes": o.delivery_eta_minutes,
                "tracking_token": o.tracking_token,
                "tracking_url": f"/api/track/{o.tracking_token}" if o.tracking_token else None,
                "voice_message_urls": get_order_voice_urls(db, o.id),
                "created_at": o.created_at,
                "draft_outbox": [
                    {
                        "id": d.id,
                        "template_key": d.template_key,
                        "rendered_text": d.rendered_text,
                        "state": d.state,
                    }
                    for d in drafts
                ],
            }
        )
    return {"orders": items_out}


@router.get("/owner/orders/{order_id}", response_model=OwnerOrderDetailResponse)
def get_order_detail(order_id: int, db: Session = Depends(get_db)):
    """Retrieves full details for an order including audit events and outbox messages."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    customer = db.query(Customer).filter(Customer.id == order.customer_id).first()
    events = (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id == order.id)
        .order_by(OrderEvent.at.asc())
        .all()
    )
    outbox = (
        db.query(Outbox).filter(Outbox.order_id == order.id).order_by(Outbox.created_at.asc()).all()
    )
    try:
        items_list = json.loads(order.items_json or "[]")
        if not isinstance(items_list, list):
            items_list = []
    except Exception:
        items_list = []

    return {
        "id": order.id,
        "business_id": order.business_id,
        "status": order.status,
        "customer": {
            "id": customer.id if customer else None,
            "name": customer.display_name if customer else "Unknown",
            "lang": customer.lang_pref if customer else order.lang,
        },
        "items": items_list,
        "mode": order.mode,
        "address": order.address_text,
        "eta_ready_at": order.eta_ready_at,
        "delivery_eta_minutes": order.delivery_eta_minutes,
        "rider_name": order.rider_name,
        "tracking_token": order.tracking_token,
        "tracking_url": f"/api/track/{order.tracking_token}" if order.tracking_token else None,
        "voice_message_urls": get_order_voice_urls(db, order.id),
        "created_at": order.created_at,
        "events": [
            {"id": e.id, "type": e.type, "payload": e.payload_json, "at": e.at} for e in events
        ],
        "outbox": [
            {
                "id": m.id,
                "to_party": m.to_party,
                "template_key": m.template_key,
                "rendered_text": m.rendered_text,
                "state": m.state,
                "created_at": m.created_at,
            }
            for m in outbox
        ],
    }


@router.post("/owner/orders/{order_id}/action")
def execute_order_action(order_id: int, req: OrderActionRequest, db: Session = Depends(get_db)):
    """Executes a tap action from owner UI buttons."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    business = db.query(Business).filter(Business.id == order.business_id).first()
    act = req.action.lower()

    if act == "accept":
        ready_at = req.ready_at or (
            datetime.now(timezone.utc) + timedelta(minutes=req.eta_minutes or 30)
        )
        transition_order(
            order=order,
            event="ACCEPT",
            db=db,
            payload={"ready_at": ready_at},
        )
        cancel_order_reminders(db, order.id)
        auto_send = check_auto_send(business, "order_confirmed")
        ready_str = ready_at.strftime("%I:%M %p")
        create_outbox_item(
            db=db,
            order_id=order.id,
            to_party="customer",
            template_key="order_confirmed",
            slots={"ready_time": ready_str, "order_no": order.id},
            lang=order.lang,
            auto_send=auto_send,
        )

    elif act == "reject":
        transition_order(
            order=order,
            event="REJECT",
            db=db,
            payload={"reason": req.reason},
        )
        cancel_order_reminders(db, order.id)
        auto_send = check_auto_send(business, "order_rejected")
        create_outbox_item(
            db=db,
            order_id=order.id,
            to_party="customer",
            template_key="order_rejected",
            slots={"reason_clause": f": {req.reason}" if req.reason else ""},
            lang=order.lang,
            auto_send=auto_send,
        )

    elif act == "unavailable":
        item_name = req.item or "item"
        transition_order(
            order=order,
            event="UNAVAILABLE",
            db=db,
            payload={"item": item_name},
        )
        cancel_order_reminders(db, order.id)
        auto_send = check_auto_send(business, "item_unavailable")
        create_outbox_item(
            db=db,
            order_id=order.id,
            to_party="customer",
            template_key="item_unavailable",
            slots={"item": item_name, "alternatives": "other menu items"},
            lang=order.lang,
            auto_send=auto_send,
        )

    elif act == "ready":
        transition_order(order=order, event="READY", db=db)
        auto_send = check_auto_send(business, "order_ready_pickup")
        create_outbox_item(
            db=db,
            order_id=order.id,
            to_party="customer",
            template_key="order_ready_pickup",
            slots={"order_no": order.id},
            lang=order.lang,
            auto_send=auto_send,
        )

    elif act == "out_for_delivery":
        transition_order(
            order=order,
            event="OUT_FOR_DELIVERY",
            db=db,
            payload={"eta_minutes": req.eta_minutes or 20, "rider": req.rider or "delivery boy"},
        )
        auto_send = check_auto_send(business, "order_dispatched")
        create_outbox_item(
            db=db,
            order_id=order.id,
            to_party="customer",
            template_key="order_dispatched",
            slots={
                "rider": req.rider or "delivery boy",
                "eta_minutes": req.eta_minutes or 20,
                "order_no": order.id,
            },
            lang=order.lang,
            auto_send=auto_send,
        )

    elif act == "ready_and_dispatch":
        atomic_ready_and_dispatch(
            order=order,
            eta_minutes=req.eta_minutes or 20,
            rider=req.rider or "delivery boy",
            db=db,
        )
        auto_send = check_auto_send(business, "order_dispatched")
        create_outbox_item(
            db=db,
            order_id=order.id,
            to_party="customer",
            template_key="order_dispatched",
            slots={
                "rider": req.rider or "delivery boy",
                "eta_minutes": req.eta_minutes or 20,
                "order_no": order.id,
            },
            lang=order.lang,
            auto_send=auto_send,
        )

    elif act == "delay":
        mins = req.minutes or 10
        transition_order(
            order=order,
            event="DELAY",
            db=db,
            payload={"minutes": mins},
        )
        auto_send = check_auto_send(business, "order_delayed")
        create_outbox_item(
            db=db,
            order_id=order.id,
            to_party="customer",
            template_key="order_delayed",
            slots={"eta_minutes": mins, "order_no": order.id},
            lang=order.lang,
            auto_send=auto_send,
        )
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported action: {req.action}")

    db.commit()
    db.refresh(order)
    return {
        "status": "ok",
        "order_status": order.status,
        "tracking_token": order.tracking_token,
        "tracking_url": f"/api/track/{order.tracking_token}" if order.tracking_token else None,
        "voice_message_urls": get_order_voice_urls(db, order.id),
    }


@router.post("/owner/command", response_model=OwnerCommandResponse)
@router.post("/owner/text", response_model=OwnerCommandResponse)
def handle_owner_text(req: OwnerTextRequest, db: Session = Depends(get_db)):
    """Handles owner text command with parsing, read-back or auto-send, and TTS reply."""
    active_orders = get_active_orders_summary(db, req.business_id)
    cmd = parse_owner_command(req.text, active_orders=active_orders)
    business = db.query(Business).filter(Business.id == req.business_id).first()

    # 1. Check CONFIRM_ACTION (yes / no to previous read-back)
    if cmd.intent == "CONFIRM_ACTION":
        # Look for most recent draft outbox item
        draft = (
            db.query(Outbox)
            .join(Order)
            .filter(Order.business_id == req.business_id, Outbox.state == "draft")
            .order_by(Outbox.created_at.desc())
            .first()
        )
        if not draft:
            reply_text = "Koi pending message nahi hai jise confirm karna ho."
            audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
            return OwnerCommandResponse(
                reply_text=reply_text,
                reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
                intent=cmd.intent,
            )

        order = db.query(Order).filter(Order.id == draft.order_id).first()
        if cmd.decision:
            # Owner said YES: approve outbox and apply transition
            approve_outbox_item(db, draft.id)
            # Apply state transition if not already applied
            if (
                draft.template_key == "order_confirmed"
                and order.status == OrderState.AWAITING_OWNER.value
            ):
                try:
                    draft_slots = json.loads(draft.slots_json or "{}")
                except Exception:
                    draft_slots = {}
                accept_payload: dict[str, Any] = {}
                if draft_slots.get("ready_at"):
                    accept_payload["ready_at"] = draft_slots["ready_at"]
                if draft_slots.get("eta_minutes") is not None:
                    accept_payload["eta_minutes"] = draft_slots["eta_minutes"]
                transition_order(order, "ACCEPT", db=db, payload=accept_payload)
                cancel_order_reminders(db, order.id)
            elif draft.template_key == "order_rejected":
                transition_order(order, "REJECT", db=db)
                cancel_order_reminders(db, order.id)
            elif draft.template_key == "item_unavailable":
                transition_order(order, "UNAVAILABLE", db=db)
                cancel_order_reminders(db, order.id)
            elif draft.template_key == "order_ready_pickup":
                transition_order(order, "READY", db=db)
            elif draft.template_key == "order_dispatched":
                if order.status in (OrderState.PREPARING.value, OrderState.CONFIRMED.value):
                    atomic_ready_and_dispatch(order, eta_minutes=20, db=db)
                else:
                    transition_order(order, "OUT_FOR_DELIVERY", db=db)

            reply_text = "Bhej diya!"
        else:
            # Owner said NO: cancel draft
            cancel_outbox_item(db, draft.id)
            reply_text = "Cancel kar diya."

        db.commit()
        audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
        return OwnerCommandResponse(
            reply_text=reply_text,
            reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
            intent=cmd.intent,
            order_id=draft.order_id,
            outbox_id=draft.id,
            state="sent" if cmd.decision else "cancelled",
        )

    # 2. Check LIST
    if cmd.intent == "LIST":
        orders = (
            db.query(Order)
            .filter(
                Order.business_id == req.business_id,
                Order.status.in_(
                    [
                        OrderState.AWAITING_OWNER.value,
                        OrderState.CONFIRMED.value,
                        OrderState.PREPARING.value,
                    ]
                ),
            )
            .all()
        )
        if not orders:
            reply_text = "Abhi koi active orders nahi hain."
        else:
            lines = [f"Order {o.id}" for o in orders]
            reply_text = f"Abhi {len(orders)} active orders hain: " + ", ".join(lines)
        audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
        return OwnerCommandResponse(
            reply_text=reply_text,
            reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
            intent="LIST",
        )

    # 3. Check SUMMARY
    if cmd.intent == "SUMMARY":
        total_orders = db.query(Order).filter(Order.business_id == req.business_id).count()
        reply_text = f"Aaj kul {total_orders} orders receive hue hain."
        audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
        return OwnerCommandResponse(
            reply_text=reply_text,
            reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
            intent="SUMMARY",
        )

    # 4. Check Ambiguity
    if cmd.ambiguous:
        cands_str = " ya ".join(f"Order {cid}" for cid in cmd.candidate_order_ids)
        reply_text = f"Kaun sa order? {cands_str}?"
        audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
        return OwnerCommandResponse(
            reply_text=reply_text,
            reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
            intent=cmd.intent,
        )

    # 5. Check order resolution
    if not cmd.order_id:
        reply_text = "Order nahi mila."
        audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
        return OwnerCommandResponse(
            reply_text=reply_text,
            reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
            intent=cmd.intent,
        )

    order = db.query(Order).filter(Order.id == cmd.order_id).first()
    if not order:
        reply_text = f"Order {cmd.order_id} nahi mila."
        audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
        return OwnerCommandResponse(
            reply_text=reply_text,
            reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
            intent=cmd.intent,
        )

    customer = db.query(Customer).filter(Customer.id == order.customer_id).first()
    c_name = customer.display_name if customer else f"Customer #{order.customer_id}"

    # Determine template and slots based on intent
    tmpl_key = ""
    readback_tmpl_key = ""
    slots: dict[str, Any] = {"customer": c_name, "order_no": order.id}
    trans_event = ""
    trans_payload: dict[str, Any] = {}

    if cmd.intent == "READY_AND_DISPATCH":
        tmpl_key = "order_dispatched"
        readback_tmpl_key = "owner_readback_dispatch"
        eta = cmd.eta_minutes or 20
        slots.update({"rider": "delivery boy", "eta_minutes": eta})
        trans_event = "READY_AND_DISPATCH"
        trans_payload = {"eta_minutes": eta, "rider": "delivery boy"}

    elif cmd.intent == "ACCEPT":
        tmpl_key = "order_confirmed"
        readback_tmpl_key = "owner_readback_accept"
        eta_mins = cmd.eta_minutes
        now_utc = datetime.now(timezone.utc)
        ready_at = cmd.ready_at or (now_utc + timedelta(minutes=eta_mins or 30))
        if ready_at.tzinfo is None:
            ready_at = ready_at.replace(tzinfo=timezone.utc)
        if eta_mins is None:
            eta_mins = max(1, round((ready_at - now_utc).total_seconds() / 60))
        tz_name = business.tz if business and business.tz else "Asia/Kolkata"
        ready_str = ready_at.astimezone(ZoneInfo(tz_name)).strftime("%I:%M %p")
        slots.update(
            {
                "ready_time": ready_str,
                "ready_at": ready_at.isoformat(),
                "eta_minutes": eta_mins,
            }
        )
        trans_event = "ACCEPT"
        trans_payload = {"ready_at": ready_at, "eta_minutes": eta_mins}

    elif cmd.intent == "UNAVAILABLE":
        tmpl_key = "item_unavailable"
        readback_tmpl_key = "owner_readback_unavailable"
        item_name = cmd.item or "item"
        from backend.app.api.simulator import get_business_menu

        cat = get_business_menu(db, order.business_id)
        alts = ", ".join([m["name"] for m in cat if item_name.lower() not in m["name"].lower()][:3])
        slots.update({"item": item_name, "alternatives": alts or "other menu items"})
        trans_event = "UNAVAILABLE"
        trans_payload = {"item": item_name, "alternatives": alts}

    elif cmd.intent == "READY":
        tmpl_key = "order_ready_pickup"
        readback_tmpl_key = "owner_readback_ready"
        trans_event = "READY"

    elif cmd.intent == "OUT_FOR_DELIVERY":
        tmpl_key = "order_dispatched"
        readback_tmpl_key = "owner_readback_dispatch"
        eta = cmd.eta_minutes or 20
        slots.update({"rider": "delivery boy", "eta_minutes": eta})
        trans_event = "OUT_FOR_DELIVERY"
        trans_payload = {"eta_minutes": eta, "rider": "delivery boy"}

    elif cmd.intent == "DELAY":
        tmpl_key = "order_delayed"
        readback_tmpl_key = "owner_readback_delay"
        mins = cmd.minutes or 10
        slots.update({"eta_minutes": mins, "minutes": mins})
        trans_event = "DELAY"
        trans_payload = {"minutes": mins}

    elif cmd.intent == "REJECT":
        tmpl_key = "order_rejected"
        readback_tmpl_key = "owner_readback_reject"
        slots.update({"reason_clause": ""})
        trans_event = "REJECT"

    elif cmd.intent == "RELAY":
        tmpl_key = "relay"
        readback_tmpl_key = "owner_readback_relay"
        slots.update({"text": cmd.text or ""})

    else:
        reply_text = "Samajh nahi aaya, kripya dobara bolein."
        audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")
        return OwnerCommandResponse(
            reply_text=reply_text,
            reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
            intent="UNKNOWN",
            order_id=order.id,
        )

    # Check auto_send
    auto_send = check_auto_send(business, tmpl_key)
    outbox_item = create_outbox_item(
        db=db,
        order_id=order.id,
        to_party="customer",
        template_key=tmpl_key,
        slots=slots,
        lang=order.lang,
        auto_send=auto_send,
    )

    if auto_send:
        # State transition executes immediately
        if trans_event == "READY_AND_DISPATCH":
            atomic_ready_and_dispatch(
                order, eta_minutes=trans_payload.get("eta_minutes", 20), db=db
            )
        elif trans_event:
            transition_order(order, trans_event, db=db, payload=trans_payload)
            if trans_event in ("ACCEPT", "REJECT", "UNAVAILABLE"):
                cancel_order_reminders(db, order.id)

        reply_text = f"Theek hai, {c_name} ko message bhej diya hai."
        state = "sent"
    else:
        # Prompt read-back
        reply_text = render_template(req.lang, readback_tmpl_key, slots)
        state = "draft"

    db.commit()
    audio_bytes = tts(reply_text, lang=req.lang, db=db, source="live_test")

    return OwnerCommandResponse(
        reply_text=reply_text,
        reply_audio_base64=base64.b64encode(audio_bytes).decode("ascii"),
        intent=cmd.intent,
        order_id=order.id,
        outbox_id=outbox_item.id,
        state=state,
    )


@router.post("/owner/audio", response_model=OwnerCommandResponse)
async def handle_owner_audio(
    file: UploadFile = File(...),
    business_id: int = Query(1),
    lang: str = Query("hinglish"),
    db: Session = Depends(get_db),
):
    """Processes owner voice audio note via Prisma STT and routes to command handler."""
    audio_bytes = await file.read()
    stt_res = stt(audio_bytes, lang_hint="hi-IN", db=db, source="live_test")
    transcript = stt_res.get("transcript", "")

    req = OwnerTextRequest(business_id=business_id, text=transcript, lang=lang)
    return handle_owner_text(req, db=db)


@router.post("/outbox/{outbox_id}/approve", response_model=OutboxApproveResponse)
def approve_outbox_message(outbox_id: int, db: Session = Depends(get_db)):
    """Approves a draft outbox message and sends it."""
    outbox = approve_outbox_item(db, outbox_id)
    order = db.query(Order).filter(Order.id == outbox.order_id).first()

    # Advance state machine if needed
    if order:
        if (
            outbox.template_key == "order_confirmed"
            and order.status == OrderState.AWAITING_OWNER.value
        ):
            try:
                outbox_slots = json.loads(outbox.slots_json or "{}")
            except Exception:
                outbox_slots = {}
            accept_payload: dict[str, Any] = {}
            if outbox_slots.get("ready_at"):
                accept_payload["ready_at"] = outbox_slots["ready_at"]
            if outbox_slots.get("eta_minutes") is not None:
                accept_payload["eta_minutes"] = outbox_slots["eta_minutes"]
            transition_order(order, "ACCEPT", db=db, payload=accept_payload)
            cancel_order_reminders(db, order.id)
        elif outbox.template_key == "order_ready_pickup":
            transition_order(order, "READY", db=db)
        elif outbox.template_key == "order_dispatched":
            if order.status in (OrderState.PREPARING.value, OrderState.CONFIRMED.value):
                atomic_ready_and_dispatch(order, eta_minutes=20, db=db)
            else:
                transition_order(order, "OUT_FOR_DELIVERY", db=db)

    db.commit()
    voice_urls = get_order_voice_urls(db, order.id) if order else []
    tracking_token = order.tracking_token if order else None
    return {
        "status": "ok",
        "outbox_id": outbox.id,
        "state": outbox.state,
        "order_id": order.id if order else None,
        "tracking_token": tracking_token,
        "tracking_url": f"/api/track/{tracking_token}" if tracking_token else None,
        "voice_message_urls": voice_urls,
    }


@router.get("/owner/menu", response_model=OwnerMenuResponse)
def get_menu(business_id: int = 1, db: Session = Depends(get_db)):
    """Retrieves menu items for the business."""
    items = db.query(MenuItem).filter(MenuItem.business_id == business_id).all()
    return {
        "menu": [
            {
                "id": m.id,
                "name": m.name,
                "category": m.category,
                "unit": m.unit,
                "prep_minutes": m.prep_minutes,
                "available": m.available,
                "price": m.price_optional,
            }
            for m in items
        ]
    }


@router.put("/owner/menu")
def update_menu(req: MenuUpdateRequest, business_id: int = 1, db: Session = Depends(get_db)):
    """Adds or updates a menu item."""
    item = (
        db.query(MenuItem)
        .filter(MenuItem.business_id == business_id, MenuItem.name == req.name)
        .first()
    )
    if not item:
        item = MenuItem(
            business_id=business_id,
            name=req.name,
            category=req.category,
            unit=req.unit,
            prep_minutes=req.prep_minutes,
            available=req.available,
            price_optional=req.price_optional,
            aliases_json=json.dumps({"aliases": req.aliases}),
        )
        db.add(item)
    else:
        item.category = req.category
        item.unit = req.unit
        item.prep_minutes = req.prep_minutes
        item.available = req.available
        item.price_optional = req.price_optional
        if req.aliases:
            item.aliases_json = json.dumps({"aliases": req.aliases})

    db.commit()
    db.refresh(item)
    return {"status": "ok", "item_id": item.id}


@router.get("/owner/settings")
def get_settings_endpoint(business_id: int = 1, db: Session = Depends(get_db)):
    """Retrieves business configuration settings."""
    b = db.query(Business).filter(Business.id == business_id).first()
    if not b:
        return {"auto_send": {}, "tz": "Asia/Kolkata"}
    return {
        "auto_send": json.loads(b.auto_send_json or "{}"),
        "tz": b.tz,
    }


@router.put("/owner/settings")
def update_settings_endpoint(
    req: SettingsUpdateRequest, business_id: int = 1, db: Session = Depends(get_db)
):
    """Updates business configuration settings."""
    b = db.query(Business).filter(Business.id == business_id).first()
    if not b:
        b = Business(
            id=business_id, name="Store", type="bakery", auto_send_json="{}", tz="Asia/Kolkata"
        )
        db.add(b)

    if req.auto_send_json is not None:
        b.auto_send_json = req.auto_send_json
    if req.tz is not None:
        b.tz = req.tz

    db.commit()
    return {"status": "ok"}


@router.post("/reminders/tick")
def tick_reminders(fake_now: datetime | None = None, db: Session = Depends(get_db)):
    """Triggers due reminders. Supports custom fake_now timestamp for fast-clock testing."""
    actions = process_due_reminders(db, now=fake_now)
    return {"status": "ok", "processed_count": len(actions), "actions": actions}
