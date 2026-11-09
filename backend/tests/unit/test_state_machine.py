"""backend/tests/unit/test_state_machine.py

Unit tests for order state machine:
- Confirms all legal transitions succeed.
- Confirms illegal transitions raise InvalidStateTransitionError.
- Confirms atomic READY_AND_DISPATCH transition.
"""

import pytest
from backend.app.db.models import Business, Customer, Order, OrderEvent
from backend.app.engine.state_machine import (
    InvalidStateTransitionError,
    OrderState,
    atomic_ready_and_dispatch,
    transition_order,
)
from sqlalchemy import select
from sqlalchemy.orm import Session


@pytest.fixture
def sample_order(db_session: Session) -> Order:
    biz = Business(
        id=10,
        name="Test Bakery",
        type="bakery",
        config_json="{}",
        auto_send_json="{}",
        tz="Asia/Kolkata",
    )
    cust = Customer(
        id=10,
        business_id=10,
        wa_id_enc_or_hash="cust_hash_10",
        display_name="Rina",
        lang_pref="hinglish",
    )
    db_session.add(biz)
    db_session.add(cust)
    db_session.commit()

    order = Order(
        id=100,
        business_id=10,
        customer_id=10,
        channel="simulator",
        status=OrderState.AWAITING_OWNER,
        items_json='[{"name": "Chocolate Cake", "quantity": 1}]',
        mode="pickup",
        lang="hinglish",
    )
    db_session.add(order)
    db_session.commit()
    db_session.refresh(order)
    return order


@pytest.mark.unit
def test_legal_transitions_lifecycle(db_session: Session, sample_order: Order):
    # AWAITING_OWNER -> CONFIRMED
    transition_order(db_session, sample_order, OrderState.CONFIRMED)
    assert sample_order.status == OrderState.CONFIRMED

    # CONFIRMED -> PREPARING
    transition_order(db_session, sample_order, OrderState.PREPARING)
    assert sample_order.status == OrderState.PREPARING

    # PREPARING -> ALMOST_READY
    transition_order(db_session, sample_order, OrderState.ALMOST_READY)
    assert sample_order.status == OrderState.ALMOST_READY

    # ALMOST_READY -> READY
    transition_order(db_session, sample_order, OrderState.READY)
    assert sample_order.status == OrderState.READY

    # READY -> OUT_FOR_DELIVERY
    transition_order(db_session, sample_order, OrderState.OUT_FOR_DELIVERY)
    assert sample_order.status == OrderState.OUT_FOR_DELIVERY

    # OUT_FOR_DELIVERY -> COMPLETED
    transition_order(db_session, sample_order, OrderState.COMPLETED)
    assert sample_order.status == OrderState.COMPLETED

    # Verify audit events
    events = (
        db_session.execute(
            select(OrderEvent)
            .where(OrderEvent.order_id == sample_order.id)
            .order_by(OrderEvent.id.asc())
        )
        .scalars()
        .all()
    )
    assert len(events) == 6


@pytest.mark.unit
def test_illegal_transitions_raise(db_session: Session, sample_order: Order):
    # Cannot jump from AWAITING_OWNER directly to COMPLETED
    with pytest.raises(InvalidStateTransitionError) as exc1:
        transition_order(db_session, sample_order, OrderState.COMPLETED)
    assert "Illegal order transition" in str(exc1.value)

    # Move to COMPLETED (terminal)
    sample_order.status = OrderState.COMPLETED
    db_session.commit()

    # Terminal state cannot transition to anything
    with pytest.raises(InvalidStateTransitionError):
        transition_order(db_session, sample_order, OrderState.PREPARING)


@pytest.mark.unit
def test_atomic_ready_and_dispatch(db_session: Session, sample_order: Order):
    sample_order.status = OrderState.CONFIRMED
    db_session.commit()

    updated = atomic_ready_and_dispatch(
        db_session, sample_order, eta_minutes=20, rider_name="Rahul"
    )
    assert updated.status == OrderState.OUT_FOR_DELIVERY
    assert updated.delivery_eta_minutes == 20
    assert updated.rider_name == "Rahul"

    # Both events recorded in transaction
    events = (
        db_session.execute(
            select(OrderEvent)
            .where(OrderEvent.order_id == sample_order.id)
            .order_by(OrderEvent.id.asc())
        )
        .scalars()
        .all()
    )
    types = [e.type for e in events]
    assert "ORDER_READY" in types
    assert "ORDER_DISPATCHED" in types
