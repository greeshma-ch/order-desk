"""backend/app/engine/reminders.py

Reminders engine for order timers, owner nudges, and customer busy notices.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from backend.app.db.models import Order, OrderEvent, Reminder
from backend.app.engine.outbox import create_outbox_item
from backend.app.engine.state_machine import OrderState
from sqlalchemy.orm import Session


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def schedule_awaiting_owner_reminders(db: Session, order: Order) -> list[Reminder]:
    """Schedules 3-minute owner nudge and 10-minute customer busy notice for an order awaiting owner approval."""
    base_time = order.created_at or utc_now()

    nudge = Reminder(
        order_id=order.id,
        type="owner_nudge",
        due_at=base_time + timedelta(minutes=3),
        state="pending",
    )
    notice = Reminder(
        order_id=order.id,
        type="owner_silence_customer_notice",
        due_at=base_time + timedelta(minutes=10),
        state="pending",
    )

    db.add_all([nudge, notice])
    db.commit()
    db.refresh(nudge)
    db.refresh(notice)
    return [nudge, notice]


def cancel_order_reminders(db: Session, order_id: int) -> int:
    """Cancels all active pending reminders for an order."""
    reminders = (
        db.query(Reminder).filter(Reminder.order_id == order_id, Reminder.state == "pending").all()
    )
    for r in reminders:
        r.state = "cancelled"
    db.commit()
    return len(reminders)


def process_due_reminders(db: Session, now: datetime | None = None) -> list[dict[str, Any]]:
    """Polls and triggers due reminders. Supports custom 'now' for testing with fake clocks."""
    if now is None:
        now = utc_now()
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    due = db.query(Reminder).filter(Reminder.state == "pending", Reminder.due_at <= now).all()

    results = []
    for r in due:
        order = db.query(Order).filter(Order.id == r.order_id).first()
        if not order or order.status != OrderState.AWAITING_OWNER.value:
            r.state = "cancelled"
            results.append({"reminder_id": r.id, "type": r.type, "action": "cancelled"})
            continue

        if r.type == "owner_nudge":
            r.state = "done"
            evt = OrderEvent(
                order_id=order.id,
                type="owner_nudge_triggered",
                payload_json="{}",
                at=now,
            )
            db.add(evt)
            results.append(
                {
                    "reminder_id": r.id,
                    "type": r.type,
                    "order_id": order.id,
                    "action": "owner_nudge",
                }
            )

        elif r.type == "owner_silence_customer_notice":
            r.state = "done"
            # Send customer busy notice template
            create_outbox_item(
                db=db,
                order_id=order.id,
                to_party="customer",
                template_key="owner_busy_notice",
                slots={"order_no": order.id},
                lang=order.lang,
                auto_send=True,
            )
            evt = OrderEvent(
                order_id=order.id,
                type="customer_busy_notice_sent",
                payload_json="{}",
                at=now,
            )
            db.add(evt)
            results.append(
                {
                    "reminder_id": r.id,
                    "type": r.type,
                    "order_id": order.id,
                    "action": "sent_busy_notice",
                }
            )

    db.commit()
    return results
