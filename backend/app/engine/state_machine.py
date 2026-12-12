"""backend/app/engine/state_machine.py

Deterministic order state machine per SPEC section 8:
- Validates all legal transitions between order states
- Raises InvalidStateTransitionError on illegal transitions
- Implements atomic READY_AND_DISPATCH transition
- Appends audit events to order_events table
"""

import json
from datetime import datetime
from enum import Enum
from typing import Any

from backend.app.db.models import Order, OrderEvent, utc_now
from sqlalchemy.orm import Session


class InvalidStateTransitionError(ValueError):
    """Raised when an illegal transition is attempted on an order."""

    pass


# Legal states
class OrderState(str, Enum):
    AWAITING_OWNER = "AWAITING_OWNER"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    CUSTOMER_CHOICE = "CUSTOMER_CHOICE"
    PREPARING = "PREPARING"
    ALMOST_READY = "ALMOST_READY"
    READY = "READY"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


# Map of {current_state: set of allowed next_states}
LEGAL_TRANSITIONS: dict[str, set[str]] = {
    OrderState.AWAITING_OWNER: {
        OrderState.CONFIRMED,
        OrderState.REJECTED,
        OrderState.CUSTOMER_CHOICE,
        OrderState.CANCELLED,
    },
    OrderState.CUSTOMER_CHOICE: {
        OrderState.AWAITING_OWNER,
        OrderState.CANCELLED,
    },
    OrderState.CONFIRMED: {
        OrderState.PREPARING,
        OrderState.READY,
        OrderState.OUT_FOR_DELIVERY,
        OrderState.CANCELLED,
    },
    OrderState.PREPARING: {
        OrderState.ALMOST_READY,
        OrderState.READY,
        OrderState.OUT_FOR_DELIVERY,
        OrderState.CANCELLED,
    },
    OrderState.ALMOST_READY: {
        OrderState.READY,
        OrderState.OUT_FOR_DELIVERY,
        OrderState.CANCELLED,
    },
    OrderState.READY: {
        OrderState.OUT_FOR_DELIVERY,
        OrderState.COMPLETED,
        OrderState.CANCELLED,
    },
    OrderState.OUT_FOR_DELIVERY: {
        OrderState.COMPLETED,
        OrderState.CANCELLED,
    },
    OrderState.COMPLETED: set(),
    OrderState.CANCELLED: set(),
    OrderState.REJECTED: set(),
}

EVENT_TO_TARGET_STATE: dict[str, str] = {
    "ACCEPT": OrderState.CONFIRMED,
    "REJECT": OrderState.REJECTED,
    "UNAVAILABLE": OrderState.CUSTOMER_CHOICE,
    "START": OrderState.PREPARING,
    "ALMOST_READY": OrderState.ALMOST_READY,
    "READY": OrderState.READY,
    "OUT_FOR_DELIVERY": OrderState.OUT_FOR_DELIVERY,
    "COMPLETE": OrderState.COMPLETED,
    "CANCEL": OrderState.CANCELLED,
}


def transition_order(*args: Any, **kwargs: Any) -> Order:
    """Transitions an order with validation and audit logging.

    Supports multiple calling conventions:
      - transition_order(db, order, new_status, ...)
      - transition_order(order, event, db=db, payload=...)
    """
    db: Session | None = None
    order: Order | None = None
    new_status: str | None = None
    event: str | None = None
    payload: dict[str, Any] = kwargs.get("payload") or {}

    for a in args:
        if isinstance(a, Session):
            db = a
        elif isinstance(a, Order):
            order = a
        elif isinstance(a, str):
            if not new_status and not event:
                # First string could be event or new_status
                if a in EVENT_TO_TARGET_STATE:
                    event = a
                    new_status = EVENT_TO_TARGET_STATE[a]
                else:
                    new_status = a
            else:
                new_status = a

    if "db" in kwargs:
        db = kwargs["db"]
    if "order" in kwargs:
        order = kwargs["order"]
    if "event" in kwargs:
        event = kwargs["event"]
    if "new_status" in kwargs:
        new_status = kwargs["new_status"]
    if "event_type" in kwargs and not event:
        event = kwargs["event_type"]

    if db is None or order is None:
        raise ValueError("Both db and order are required for transition_order")

    current_status = order.status

    # Handle DELAY event: DELAY is an event, not a state (SPEC section 8)
    if event == "DELAY":
        mins = payload.get("minutes", 10)
        if order.delivery_eta_minutes:
            order.delivery_eta_minutes += mins
        evt = OrderEvent(
            order_id=order.id,
            type="DELAY",
            payload_json=json.dumps({"added_minutes": mins, "extra": payload}, default=str),
            at=utc_now(),
        )
        db.add(evt)
        db.commit()
        db.refresh(order)
        return order

    # Resolve target state from event
    if not new_status and event:
        new_status = EVENT_TO_TARGET_STATE.get(event.upper(), event)

    if not new_status:
        raise ValueError("Either event or new_status must be provided")

    # Check legality
    allowed = LEGAL_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        raise InvalidStateTransitionError(
            f"Illegal order transition from '{current_status}' to '{new_status}'. Allowed transitions: {sorted(list(allowed))}"
        )

    order.status = new_status
    order.updated_at = utc_now()

    if new_status == OrderState.OUT_FOR_DELIVERY:
        if "eta_minutes" in payload:
            order.delivery_eta_minutes = int(payload["eta_minutes"])
        if "rider" in payload:
            order.rider_name = str(payload["rider"])

    if new_status == OrderState.CONFIRMED:
        if "ready_at" in payload and payload["ready_at"] is not None:
            ready_val = payload["ready_at"]
            if isinstance(ready_val, str):
                ready_val = datetime.fromisoformat(ready_val)
            order.eta_ready_at = ready_val
        if "eta_minutes" in payload and payload["eta_minutes"] is not None:
            order.delivery_eta_minutes = int(payload["eta_minutes"])

    # Append audit log event
    evt_type = event or kwargs.get("event_type") or "STATUS_CHANGE"
    evt = OrderEvent(
        order_id=order.id,
        type=evt_type,
        payload_json=json.dumps(
            {
                "from_status": current_status,
                "to_status": new_status,
                "extra": payload,
            },
            default=str,
        ),
        at=utc_now(),
    )
    db.add(evt)
    db.commit()
    db.refresh(order)
    return order


def atomic_ready_and_dispatch(*args: Any, **kwargs: Any) -> Order:
    """Executes READY then OUT_FOR_DELIVERY in a single atomic database transaction."""
    db: Session | None = None
    order: Order | None = None
    eta_minutes: int = kwargs.get("eta_minutes", 20)
    rider: str = kwargs.get("rider") or kwargs.get("rider_name") or "delivery boy"

    for a in args:
        if isinstance(a, Session):
            db = a
        elif isinstance(a, Order):
            order = a
        elif isinstance(a, int):
            eta_minutes = a
        elif isinstance(a, str):
            rider = a

    if "db" in kwargs:
        db = kwargs["db"]
    if "order" in kwargs:
        order = kwargs["order"]

    if db is None or order is None:
        raise ValueError("Both db and order are required for atomic_ready_and_dispatch")

    current_status = order.status
    if current_status not in (
        OrderState.CONFIRMED,
        OrderState.PREPARING,
        OrderState.ALMOST_READY,
        OrderState.READY,
    ):
        raise InvalidStateTransitionError(
            f"Cannot execute READY_AND_DISPATCH from status '{current_status}'"
        )

    # 1. Step to READY if not already
    if current_status != OrderState.READY:
        order.status = OrderState.READY
        order.updated_at = utc_now()
        event_ready = OrderEvent(
            order_id=order.id,
            type="ORDER_READY",
            payload_json=json.dumps(
                {
                    "from_status": current_status,
                    "to_status": OrderState.READY,
                    "note": "atomic part 1",
                }
            ),
            at=utc_now(),
        )
        db.add(event_ready)
        db.flush()

    # 2. Step to OUT_FOR_DELIVERY
    order.status = OrderState.OUT_FOR_DELIVERY
    order.delivery_eta_minutes = eta_minutes
    order.rider_name = rider
    order.updated_at = utc_now()

    event_dispatch = OrderEvent(
        order_id=order.id,
        type="ORDER_DISPATCHED",
        payload_json=json.dumps(
            {
                "from_status": OrderState.READY,
                "to_status": OrderState.OUT_FOR_DELIVERY,
                "eta_minutes": eta_minutes,
                "rider": rider,
                "note": "atomic part 2",
            }
        ),
        at=utc_now(),
    )
    db.add(event_dispatch)
    db.commit()
    db.refresh(order)
    return order
