from datetime import datetime, timezone

from backend.app.db.base import Base
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class GnaniUsage(Base):
    __tablename__ = "gnani_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # 'stt' | 'tts'
    units: Mapped[float] = mapped_column(Float, nullable=False)  # audio_seconds or char_count
    est_credits: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(
        String(32), default="live_test", nullable=False
    )  # 'live_test'|'eval'|'pilot'|'prod'|'demo'|'spike'
    cache_hit_bool: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        Index("ix_gnani_usage_at", "at"),
        Index("ix_gnani_usage_source", "source"),
    )


class AudioCache(Base):
    __tablename__ = "audio_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)  # sha256 hash
    wav_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    __table_args__ = (Index("ix_audio_cache_last_used", "last_used_at"),)


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)  # 'bakery' | 'kitchen'
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    auto_send_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    tz: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)

    owners: Mapped[list["Owner"]] = relationship("Owner", back_populates="business")
    menu_items: Mapped[list["MenuItem"]] = relationship("MenuItem", back_populates="business")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="business")


class Owner(Base):
    __tablename__ = "owners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    passcode_hash: Mapped[str] = mapped_column(String(128), nullable=False)

    business: Mapped["Business"] = relationship("Business", back_populates="owners")


class MenuItem(Base):
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    aliases_json: Mapped[str] = mapped_column(
        Text, default="{}", nullable=False
    )  # e.g. {"hi": [...], "bn": [...]}
    category: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    variants_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    unit: Mapped[str] = mapped_column(
        String(32), default="piece", nullable=False
    )  # 'piece' | 'kg' | 'plate'
    prep_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    price_optional: Mapped[float | None] = mapped_column(Float, nullable=True)

    business: Mapped["Business"] = relationship("Business", back_populates="menu_items")


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    wa_id_enc_or_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), default="Customer", nullable=False)
    lang_pref: Mapped[str] = mapped_column(String(16), default="hinglish", nullable=False)
    last_inbound_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    channel: Mapped[str] = mapped_column(
        String(32), default="simulator", nullable=False
    )  # 'simulator'|'dashboard'|'whatsapp'|'call'
    status: Mapped[str] = mapped_column(
        String(32), default="AWAITING_OWNER", nullable=False
    )  # from state machine
    items_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    mode: Mapped[str] = mapped_column(
        String(16), default="pickup", nullable=False
    )  # 'pickup' | 'delivery'
    address_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    eta_ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_eta_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rider_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tracking_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lang: Mapped[str] = mapped_column(String(16), default="hinglish", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    business: Mapped["Business"] = relationship("Business", back_populates="orders")
    events: Mapped[list["OrderEvent"]] = relationship(
        "OrderEvent", back_populates="order", cascade="all, delete-orphan"
    )
    outbox_items: Mapped[list["Outbox"]] = relationship(
        "Outbox", back_populates="order", cascade="all, delete-orphan"
    )
    reminders: Mapped[list["Reminder"]] = relationship(
        "Reminder", back_populates="order", cascade="all, delete-orphan"
    )


class OrderEvent(Base):
    __tablename__ = "order_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="events")

    __table_args__ = (Index("ix_order_events_order_id", "order_id"),)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    party: Mapped[str] = mapped_column(String(16), nullable=False)  # 'customer' | 'owner'
    direction: Mapped[str] = mapped_column(String(8), nullable=False)  # 'in' | 'out'
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    audio_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    lang: Mapped[str] = mapped_column(String(16), default="hinglish", nullable=False)
    provider_msg_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )  # for dedupe
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Outbox(Base):
    __tablename__ = "outbox"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    to_party: Mapped[str] = mapped_column(String(16), nullable=False)  # 'customer' | 'owner'
    template_key: Mapped[str] = mapped_column(String(64), nullable=False)
    slots_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    rendered_text: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(String(16), nullable=False)
    state: Mapped[str] = mapped_column(
        String(16), default="draft", nullable=False
    )  # 'draft'|'approved'|'sent'|'failed'|'cancelled'
    needs_template_bool: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    order: Mapped["Order"] = relationship("Order", back_populates="outbox_items")


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # 'owner_nudge' | 'almost_ready' | 'delay_check'
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(
        String(16), default="pending", nullable=False
    )  # 'pending' | 'done' | 'cancelled'

    order: Mapped["Order"] = relationship("Order", back_populates="reminders")

    __table_args__ = (Index("ix_reminders_due_state", "due_at", "state"),)


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    git_sha: Mapped[str] = mapped_column(String(64), default="", nullable=False)

    results: Mapped[list["EvalResult"]] = relationship(
        "EvalResult", back_populates="run", cascade="all, delete-orphan"
    )


class EvalResult(Base):
    __tablename__ = "eval_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("eval_runs.id"), nullable=False)
    lang: Mapped[str] = mapped_column(String(16), nullable=False)
    snr_db: Mapped[float | None] = mapped_column(Float, nullable=True)
    metric: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    n: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    run: Mapped["EvalRun"] = relationship("EvalRun", back_populates="results")
