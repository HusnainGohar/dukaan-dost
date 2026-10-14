import hashlib
import hmac
import json
import logging
import time
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dukaan_api.config import Settings
from dukaan_api.models import (
    Conversation,
    Customer,
    DeliveryEvent,
    Message,
    Store,
    WhatsAppJob,
)

logger = logging.getLogger("dukaan_api.whatsapp")
ProviderId = Annotated[str, StringConstraints(min_length=1, max_length=255)]
Phone = Annotated[str, StringConstraints(pattern=r"^\d{1,32}$")]


class TextContent(BaseModel):
    body: str = Field(min_length=1, max_length=4096)


class Incoming(BaseModel):
    sender: Phone = Field(alias="from")
    id: ProviderId
    timestamp: Annotated[str, StringConstraints(pattern=r"^\d{1,10}$")]
    type: str = Field(min_length=1, max_length=20)
    text: TextContent | None = None


class StatusError(BaseModel):
    code: int


class Status(BaseModel):
    id: ProviderId
    status: Literal["sent", "delivered", "read", "failed"]
    timestamp: Annotated[str, StringConstraints(pattern=r"^\d{1,10}$")]
    recipient_id: Phone
    errors: list[StatusError] = Field(default_factory=list, max_length=10)


class Metadata(BaseModel):
    phone_number_id: Phone


class Value(BaseModel):
    messaging_product: Literal["whatsapp"]
    metadata: Metadata
    messages: list[Incoming] = Field(default_factory=list, max_length=100)
    statuses: list[Status] = Field(default_factory=list, max_length=100)
    errors: list[StatusError] = Field(default_factory=list, max_length=10)


class Change(BaseModel):
    field: str
    value: Value


class Entry(BaseModel):
    id: Phone
    changes: list[Change] = Field(max_length=100)


class Webhook(BaseModel):
    object: Literal["whatsapp_business_account"]
    entry: list[Entry] = Field(max_length=100)


def stable_id(value: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"dukaan-dost:{value}"))


def ingest(db: Session, config: Settings, payload: Webhook, now: int) -> dict[str, int]:
    counts = {"messages": 0, "statuses": 0, "duplicates": 0, "ignored": 0}
    if db.get(Store, config.whatsapp_store_id) is None:
        raise HTTPException(503, "WHATSAPP_STORE_NOT_CONFIGURED")
    for entry in payload.entry:
        if entry.id != config.whatsapp_business_account_id:
            raise HTTPException(403, "WHATSAPP_ACCOUNT_MISMATCH")
        for change in entry.changes:
            value = change.value
            if value.metadata.phone_number_id != config.whatsapp_phone_number_id:
                raise HTTPException(403, "WHATSAPP_NUMBER_MISMATCH")
            if change.field != "messages":
                counts["ignored"] += 1
                continue
            for error in value.errors:
                logger.error("whatsapp_account_error code=%s", error.code)
            for incoming in value.messages:
                if int(incoming.timestamp) > now + 300:
                    raise HTTPException(422, "WHATSAPP_FUTURE_TIMESTAMP")
                if incoming.type == "text" and incoming.text is None:
                    raise HTTPException(422, "WHATSAPP_TEXT_REQUIRED")
                message_id = stable_id(f"message:{config.whatsapp_store_id}:{incoming.id}")
                if db.get(Message, message_id) is not None:
                    counts["duplicates"] += 1
                    continue
                customer_id = stable_id(f"customer:{config.whatsapp_store_id}:{incoming.sender}")
                conversation_id = stable_id(
                    f"conversation:{config.whatsapp_store_id}:"
                    f"{value.metadata.phone_number_id}:{incoming.sender}"
                )
                if db.get(Customer, customer_id) is None:
                    db.add(
                        Customer(
                            id=customer_id,
                            store_id=config.whatsapp_store_id,
                            channel="whatsapp",
                            channel_identity=incoming.sender,
                        )
                    )
                    db.flush()
                conversation = db.get(Conversation, conversation_id)
                if conversation is None:
                    conversation = Conversation(
                        id=conversation_id,
                        store_id=config.whatsapp_store_id,
                        customer_id=customer_id,
                        channel="whatsapp",
                        mode="bot",
                        state="browsing",
                    )
                    db.add(conversation)
                    db.flush()
                supported = incoming.type == "text"
                db.add(
                    Message(
                        id=message_id,
                        store_id=config.whatsapp_store_id,
                        conversation_id=conversation_id,
                        channel="whatsapp",
                        provider_message_id=incoming.id,
                        direction="inbound",
                        message_type=incoming.type,
                        text=incoming.text.body if supported else "[Unsupported message type]",
                        received_at=datetime.fromtimestamp(int(incoming.timestamp), UTC),
                    )
                )
                db.flush()
                if not supported:
                    conversation.mode = "human"
                    conversation.state = "human_mode"
                db.add(
                    WhatsAppJob(
                        store_id=config.whatsapp_store_id,
                        conversation_id=conversation_id,
                        inbound_message_id=message_id,
                        phone_number_id=value.metadata.phone_number_id,
                        state="pending" if supported and conversation.mode == "bot" else "blocked",
                        error_code=None
                        if supported and conversation.mode == "bot"
                        else "UNSUPPORTED_MESSAGE"
                        if not supported
                        else "HUMAN_MODE",
                        attempts=0,
                        available_at=now,
                        updated_at=now,
                        evidence_json="[]",
                    )
                )
                counts["messages"] += 1
            for status in value.statuses:
                if int(status.timestamp) > now + 300:
                    raise HTTPException(422, "WHATSAPP_FUTURE_TIMESTAMP")
                event_id = stable_id(
                    f"status:{config.whatsapp_store_id}:{status.id}:"
                    f"{status.status}:{status.timestamp}"
                )
                if db.get(DeliveryEvent, event_id) is not None:
                    counts["duplicates"] += 1
                    continue
                db.add(
                    DeliveryEvent(
                        id=event_id,
                        store_id=config.whatsapp_store_id,
                        provider_message_id=status.id,
                        phone_number_id=value.metadata.phone_number_id,
                        recipient=status.recipient_id,
                        status=status.status,
                        occurred_at=int(status.timestamp),
                        error_code=f"META_{status.errors[0].code}" if status.errors else None,
                    )
                )
                counts["statuses"] += 1
            db.flush()
            for status in value.statuses:
                job = db.scalar(
                    select(WhatsAppJob)
                    .join(Message, Message.id == WhatsAppJob.outbound_message_id)
                    .where(
                        WhatsAppJob.store_id == config.whatsapp_store_id,
                        WhatsAppJob.phone_number_id == value.metadata.phone_number_id,
                        Message.provider_message_id == status.id,
                        WhatsAppJob.state == "accepted",
                    )
                )
                if job is not None:
                    reconcile_delivery(db, job)
    return counts


def delivery_status(db: Session, message: Message, recipient: str, phone_id: str) -> str:
    events = db.scalars(
        select(DeliveryEvent).where(
            DeliveryEvent.store_id == message.store_id,
            DeliveryEvent.provider_message_id == message.provider_message_id,
            DeliveryEvent.recipient == recipient,
            DeliveryEvent.phone_number_id == phone_id,
        )
    ).all()
    states = {event.status for event in events}
    # Delivery/read evidence cannot be regressed by replayed or reordered callbacks.
    return next(
        (state for state in ("read", "delivered", "failed", "sent") if state in states), "accepted"
    )


def reconcile_delivery(db: Session, job: WhatsAppJob) -> None:
    conversation = db.get(Conversation, job.conversation_id)
    customer = db.get(Customer, conversation.customer_id)
    reply = db.get(Message, job.outbound_message_id)
    if delivery_status(db, reply, customer.channel_identity, job.phone_number_id) == "failed":
        job.state = "failed"
        job.error_code = "WHATSAPP_DELIVERY_FAILED"
        conversation.mode = "human"
        conversation.state = "human_mode"
        logger.warning("provider_delivery_failed job_id=%s", job.id)


def router(config: Settings, engine: Engine) -> APIRouter:
    routes = APIRouter()

    def require_enabled() -> None:
        if not config.whatsapp_enabled:
            raise HTTPException(503, "WHATSAPP_NOT_CONFIGURED")

    @routes.get("/webhooks/whatsapp", response_class=PlainTextResponse)
    def verify(
        mode: str = Query(alias="hub.mode"),
        token: str = Query(alias="hub.verify_token"),
        challenge: str = Query(alias="hub.challenge", min_length=1, max_length=256),
    ):
        require_enabled()
        if mode != "subscribe" or not hmac.compare_digest(
            token.encode(), config.whatsapp_verify_token.get_secret_value().encode()
        ):
            raise HTTPException(403, "WHATSAPP_VERIFICATION_FAILED")
        return challenge

    @routes.post("/webhooks/whatsapp")
    async def receive(request: Request):
        require_enabled()
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > config.webhook_max_bytes:
                raise HTTPException(413, "WEBHOOK_TOO_LARGE")
        signature = request.headers.get("x-hub-signature-256", "")
        expected = (
            "sha256="
            + hmac.new(
                config.whatsapp_app_secret.get_secret_value().encode(), body, hashlib.sha256
            ).hexdigest()
        )
        if not hmac.compare_digest(signature.encode(), expected.encode()):
            raise HTTPException(403, "WHATSAPP_SIGNATURE_INVALID")
        try:
            payload = Webhook.model_validate(json.loads(body))
        except (ValueError, ValidationError):
            raise HTTPException(422, "WHATSAPP_PAYLOAD_INVALID") from None
        # Concurrent duplicate callbacks can race on customer/message uniqueness.
        # Retry the whole transaction against the winning committed records.
        for attempt in range(3):
            try:
                with Session(engine) as db, db.begin():
                    counts = ingest(db, config, payload, int(time.time()))
                return {
                    "status": "success",
                    "data": counts,
                    "error_code": None,
                    "request_id": request.state.request_id,
                }
            except IntegrityError:
                if attempt == 2:
                    raise
        raise RuntimeError("Unreachable intake state")

    return routes
