from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import UserDefinedType

from dukaan_api.db import Base


class PgVector(UserDefinedType):
    """Unsized pgvector column; rows of different models are filtered, never compared."""

    cache_ok = True

    def get_col_spec(self, **_kw) -> str:
        return "vector"


# Lets schema reflection (migration/model comparison) recognize pgvector columns.
ischema_names.setdefault("vector", PgVector)


class Embedding(TypeDecorator):
    """pgvector on PostgreSQL, JSON text elsewhere; both use the '[x,y,...]' literal."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PgVector())
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return "[" + ",".join(repr(float(item)) for item in value) + "]"

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return [float(item) for item in json.loads(value)]


class Store(Base):
    __tablename__ = "stores"
    __table_args__ = (CheckConstraint("currency = 'PKR'", name="ck_store_currency"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    currency: Mapped[str] = mapped_column(String(3), default="PKR")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("store_id", "id", name="uq_product_store_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(60))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    variants: Mapped[list[Variant]] = relationship(
        back_populates="product", order_by="Variant.sku", lazy="selectin"
    )


class Variant(Base):
    __tablename__ = "variants"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "product_id"],
            ["products.store_id", "products.id"],
            name="fk_variant_store_product",
        ),
        UniqueConstraint("store_id", "sku", name="uq_variant_store_sku"),
        CheckConstraint("unit_price_minor >= 0", name="ck_variant_price"),
        CheckConstraint("stock >= 0", name="ck_variant_stock"),
        CheckConstraint("length(sku) > 0", name="ck_variant_sku"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64), index=True)
    product_id: Mapped[str] = mapped_column(String(64), index=True)
    sku: Mapped[str] = mapped_column(String(64))
    size: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(40))
    unit_price_minor: Mapped[int] = mapped_column(Integer)
    stock: Mapped[int] = mapped_column(Integer)
    product: Mapped[Product] = relationship(back_populates="variants")


class Policy(Base):
    __tablename__ = "policies"
    __table_args__ = (
        UniqueConstraint("store_id", "topic", name="uq_policy_store_topic"),
        CheckConstraint("version >= 1", name="ck_policy_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"), index=True)
    topic: Mapped[str] = mapped_column(String(60))
    content: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("store_id", "id", name="uq_customer_store_id"),
        UniqueConstraint("store_id", "channel", "channel_identity", name="uq_customer_identity"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"), index=True)
    channel: Mapped[str] = mapped_column(String(20))
    channel_identity: Mapped[str] = mapped_column(String(160))


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "customer_id"],
            ["customers.store_id", "customers.id"],
            name="fk_conversation_store_customer",
        ),
        UniqueConstraint("store_id", "id", name="uq_conversation_store_id"),
        CheckConstraint("mode IN ('bot', 'human')", name="ck_conversation_mode"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64), index=True)
    customer_id: Mapped[str] = mapped_column(String(64))
    channel: Mapped[str] = mapped_column(String(20))
    mode: Mapped[str] = mapped_column(String(20), default="bot")
    state: Mapped[str] = mapped_column(String(40), default="browsing")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_message_store_conversation",
        ),
        UniqueConstraint("store_id", "channel", "provider_message_id", name="uq_provider_message"),
        CheckConstraint("direction IN ('inbound', 'outbound')", name="ck_message_direction"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64), index=True)
    conversation_id: Mapped[str] = mapped_column(String(64), index=True)
    channel: Mapped[str] = mapped_column(String(20))
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    reply_to_message_id: Mapped[str | None] = mapped_column(ForeignKey("messages.id"))
    direction: Mapped[str] = mapped_column(String(20))
    message_type: Mapped[str] = mapped_column(String(20), default="text")
    text: Mapped[str] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class WhatsAppJob(Base):
    __tablename__ = "whatsapp_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_job_store_conversation",
        ),
        CheckConstraint(
            "state IN ('pending','processing','ready','sending','accepted','failed',"
            "'uncertain','cancelled','blocked')",
            name="ck_whatsapp_job_state",
        ),
        CheckConstraint("attempts >= 0", name="ck_whatsapp_job_attempts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(String(64), index=True)
    conversation_id: Mapped[str] = mapped_column(String(64), index=True)
    inbound_message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"), unique=True)
    outbound_message_id: Mapped[str | None] = mapped_column(ForeignKey("messages.id"), unique=True)
    phone_number_id: Mapped[str] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(20), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[int] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(80))
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")


class DeliveryEvent(Base):
    __tablename__ = "delivery_events"
    __table_args__ = (
        UniqueConstraint(
            "store_id",
            "provider_message_id",
            "status",
            "occurred_at",
            name="uq_delivery_event",
        ),
        CheckConstraint(
            "status IN ('sent','delivered','read','failed')", name="ck_delivery_event_status"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"), index=True)
    provider_message_id: Mapped[str] = mapped_column(String(255), index=True)
    phone_number_id: Mapped[str] = mapped_column(String(32))
    recipient: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(20))
    occurred_at: Mapped[int] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(80))


class WorkerLease(Base):
    __tablename__ = "worker_leases"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[int] = mapped_column(Integer)


class WebSession(Base):
    __tablename__ = "web_sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_web_session_conversation",
        ),
    )

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64))
    conversation_id: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[int] = mapped_column(Integer)
    busy_until: Mapped[int] = mapped_column(Integer, default=0)


ORDER_STATUSES = ("placed", "confirmed", "shipped", "delivered", "cancelled")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("store_id", "id", name="uq_order_store_id"),
        UniqueConstraint("store_id", "order_number", name="uq_order_number"),
        UniqueConstraint("store_id", "request_id", name="uq_order_request"),
        CheckConstraint(
            "status IN ('placed','confirmed','shipped','delivered','cancelled')",
            name="ck_order_status",
        ),
        CheckConstraint("payment_method = 'cod'", name="ck_order_payment"),
        CheckConstraint(
            "subtotal_minor >= 0 AND delivery_fee_minor >= 0 "
            "AND total_minor = subtotal_minor + delivery_fee_minor",
            name="ck_order_totals",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"), index=True)
    order_number: Mapped[str] = mapped_column(String(20))
    request_id: Mapped[str] = mapped_column(String(36))
    request_hash: Mapped[str] = mapped_column(String(64))
    customer_name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(11))
    address: Mapped[str] = mapped_column(String(300))
    city: Mapped[str] = mapped_column(String(60))
    notes: Mapped[str] = mapped_column(String(300), default="")
    payment_method: Mapped[str] = mapped_column(String(10), default="cod")
    status: Mapped[str] = mapped_column(String(20), default="placed")
    subtotal_minor: Mapped[int] = mapped_column(Integer)
    delivery_fee_minor: Mapped[int] = mapped_column(Integer)
    total_minor: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[int] = mapped_column(Integer, index=True)
    updated_at: Mapped[int] = mapped_column(Integer)
    items: Mapped[list[OrderItem]] = relationship(order_by="OrderItem.id", lazy="selectin")
    events: Mapped[list[OrderEvent]] = relationship(order_by="OrderEvent.id", lazy="selectin")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "order_id"],
            ["orders.store_id", "orders.id"],
            name="fk_order_item_order",
        ),
        CheckConstraint("quantity BETWEEN 1 AND 10", name="ck_order_item_quantity"),
        CheckConstraint(
            "unit_price_minor >= 0 AND line_total_minor = unit_price_minor * quantity",
            name="ck_order_item_total",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(String(64))
    order_id: Mapped[str] = mapped_column(String(64), index=True)
    # Snapshot of what the customer accepted; later catalog edits never rewrite orders.
    variant_id: Mapped[str] = mapped_column(String(64))
    product_id: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(160))
    sku: Mapped[str] = mapped_column(String(64))
    size: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(40))
    unit_price_minor: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)
    line_total_minor: Mapped[int] = mapped_column(Integer)


class OrderEvent(Base):
    __tablename__ = "order_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "order_id"],
            ["orders.store_id", "orders.id"],
            name="fk_order_event_order",
        ),
        CheckConstraint(
            "status IN ('placed','confirmed','shipped','delivered','cancelled')",
            name="ck_order_event_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(String(64))
    order_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[int] = mapped_column(Integer)


class WebTurn(Base):
    __tablename__ = "web_turns"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "conversation_id"],
            ["conversations.store_id", "conversations.id"],
            name="fk_web_turn_conversation",
        ),
        UniqueConstraint("conversation_id", "request_id", name="uq_web_turn_request"),
        CheckConstraint(
            "state IN ('processing','complete','failed','cancelled')", name="ck_web_turn_state"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64))
    conversation_id: Mapped[str] = mapped_column(String(64), index=True)
    request_id: Mapped[str] = mapped_column(String(36))
    inbound_message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"))
    state: Mapped[str] = mapped_column(String(20))
    error_code: Mapped[str | None] = mapped_column(String(80))
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    model_name: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(60))


class LookupFailure(Base):
    """Hashed failed order-lookup keys; rows older than the limiter window are pruned."""

    __tablename__ = "lookup_failures"
    __table_args__ = (
        Index("ix_lookup_failures_key_time", "key_hash", "created_at"),
        Index("ix_lookup_failures_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[float] = mapped_column(Float)


class KnowledgeChunk(Base):
    """One embedded product or policy text per store, source and embedding model."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint(
            "store_id", "source_type", "source_id", "embedding_model", name="uq_knowledge_source"
        ),
        CheckConstraint("source_type IN ('product','policy')", name="ck_knowledge_source_type"),
        Index("ix_knowledge_store_model", "store_id", "embedding_model"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"))
    source_type: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[str] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    embedding_model: Mapped[str] = mapped_column(String(100))
    dimensions: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(Embedding)
    updated_at: Mapped[int] = mapped_column(Integer)
