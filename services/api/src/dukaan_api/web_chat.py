import hashlib
import json
import logging
import secrets
import time
from datetime import UTC, datetime
from threading import BoundedSemaphore
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, Request
from pydantic import StringConstraints
from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from dukaan_api.assistant import PROMPT_VERSION, AssistantFailure, respond
from dukaan_api.config import Settings
from dukaan_api.models import Conversation, Customer, Message, Store, WebSession, WebTurn
from dukaan_api.schemas import Envelope, InputModel
from dukaan_api.worker import write_lock

logger = logging.getLogger("dukaan_api.web_chat")


class ChatInput(InputModel):
    request_id: UUID
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class SellerReply(InputModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    request_id: UUID


class ChatStart(InputModel):
    token: str
    expires_at: int


class ChatMessage(InputModel):
    id: str
    direction: str
    text: str
    author: Literal["customer", "assistant", "seller"]


class TurnView(InputModel):
    request_id: str
    inbound_message_id: str
    state: str
    error_code: str | None
    evidence: list[dict[str, str]]
    model_name: str
    prompt_version: str


class ChatView(InputModel):
    conversation_id: str
    mode: str
    messages: list[ChatMessage]
    turns: list[TurnView]
    truncated: bool
    prompt_version: str = PROMPT_VERSION
    model: str


def router(config: Settings, engine: Engine) -> APIRouter:
    routes = APIRouter(prefix="/api/shop/chat")
    capacity = BoundedSemaphore(1)
    Token = Annotated[str | None, Header(alias="X-Chat-Token", max_length=100)]

    def enabled():
        if not config.chat_enabled:
            raise HTTPException(503, "CHAT_DISABLED")

    def owned(db: Session, token: str | None) -> WebSession:
        enabled()
        if not token:
            raise HTTPException(401, "CHAT_SESSION_INVALID")
        session = db.get(WebSession, hashlib.sha256(token.encode()).hexdigest())
        if (
            session is None
            or session.store_id != config.storefront_store_id
            or session.expires_at <= int(time.time())
        ):
            raise HTTPException(401, "CHAT_SESSION_INVALID")
        return session

    def view(db: Session, session: WebSession) -> ChatView:
        conversation = db.get(Conversation, session.conversation_id)
        rows = db.scalars(
            select(Message)
            .where(
                Message.store_id == session.store_id,
                Message.conversation_id == session.conversation_id,
            )
            .order_by(Message.received_at.desc(), Message.id.desc())
            .limit(101)
        ).all()
        turns = db.scalars(
            select(WebTurn)
            .join(Message, WebTurn.inbound_message_id == Message.id)
            .where(
                WebTurn.conversation_id == session.conversation_id,
                WebTurn.store_id == session.store_id,
            )
            .order_by(Message.received_at, Message.id)
        ).all()
        return ChatView(
            conversation_id=session.conversation_id,
            mode=conversation.mode,
            messages=[
                ChatMessage(
                    id=m.id,
                    direction=m.direction,
                    text=m.text,
                    author=(
                        "customer"
                        if m.direction == "inbound"
                        else "seller"
                        if (m.provider_message_id or "").startswith("seller.")
                        else "assistant"
                    ),
                )
                for m in reversed(rows[:100])
            ],
            turns=[
                TurnView(
                    request_id=t.request_id,
                    inbound_message_id=t.inbound_message_id,
                    state=t.state,
                    error_code=t.error_code,
                    evidence=json.loads(t.evidence_json),
                    model_name=t.model_name,
                    prompt_version=t.prompt_version,
                )
                for t in turns
            ],
            truncated=len(rows) > 100,
            model=config.ollama_model,
        )

    def ok(request: Request, data):
        return Envelope(status="success", data=data, request_id=request.state.request_id)

    @routes.get("/status", response_model=Envelope[dict[str, str | bool]])
    def status(request: Request):
        return ok(
            request,
            {
                "enabled": config.chat_enabled,
                "model": config.ollama_model,
                "runtime": "local_ollama",
            },
        )

    @routes.post("/sessions", status_code=201, response_model=Envelope[ChatStart])
    def start(request: Request):
        enabled()
        with Session(engine) as db:
            if db.get(Store, config.storefront_store_id) is None:
                raise HTTPException(404, "STORE_NOT_FOUND")
            token = secrets.token_urlsafe(32)
            customer_id, conversation_id = str(uuid4()), str(uuid4())
            db.add(
                Customer(
                    id=customer_id,
                    store_id=config.storefront_store_id,
                    channel="web",
                    channel_identity=str(uuid4()),
                )
            )
            db.flush()
            db.add(
                Conversation(
                    id=conversation_id,
                    store_id=config.storefront_store_id,
                    customer_id=customer_id,
                    channel="web",
                    mode="bot",
                    state="browsing",
                )
            )
            db.flush()
            expires = int(time.time()) + 86400
            db.add(
                WebSession(
                    token_hash=hashlib.sha256(token.encode()).hexdigest(),
                    store_id=config.storefront_store_id,
                    conversation_id=conversation_id,
                    expires_at=expires,
                    busy_until=0,
                )
            )
            db.commit()
            return ok(request, ChatStart(token=token, expires_at=expires))

    @routes.get("", response_model=Envelope[ChatView])
    def read(request: Request, token: Token = None):
        with Session(engine) as db:
            return ok(request, view(db, owned(db, token)))

    @routes.post("/messages", response_model=Envelope[ChatView])
    def send(request: Request, payload: ChatInput, token: Token = None):
        enabled()
        if not capacity.acquire(blocking=False):
            raise HTTPException(409, "CHAT_MODEL_BUSY")
        try:
            with Session(engine) as db:
                session = owned(db, token)
                token_hash = session.token_hash
                conversation_id, store_id = session.conversation_id, session.store_id
                request_id = str(payload.request_id)
                write_lock(db)
                claimed = db.execute(
                    update(WebSession)
                    .where(
                        WebSession.token_hash == token_hash,
                        WebSession.busy_until <= int(time.time()),
                    )
                    .values(busy_until=int(time.time()) + 600)
                )
                if claimed.rowcount != 1:
                    raise HTTPException(409, "CHAT_CONVERSATION_BUSY")
                conversation = db.scalar(
                    select(Conversation)
                    .where(
                        Conversation.id == conversation_id,
                        Conversation.store_id == store_id,
                    )
                    .with_for_update()
                )
                turn = db.scalar(
                    select(WebTurn).where(
                        WebTurn.conversation_id == conversation_id,
                        WebTurn.request_id == request_id,
                    )
                )
                if turn:
                    inbound = db.get(Message, turn.inbound_message_id)
                    if inbound.text != payload.text:
                        raise HTTPException(409, "CHAT_REQUEST_CONFLICT")
                    if turn.state in {"complete", "cancelled"}:
                        session.busy_until = 0
                        db.commit()
                        return ok(request, view(db, session))
                    turn.state, turn.error_code = "processing", None
                    turn.model_name = config.ollama_model
                    turn.prompt_version = PROMPT_VERSION
                else:
                    unfinished = db.scalar(
                        select(WebTurn.id)
                        .where(
                            WebTurn.conversation_id == conversation_id,
                            WebTurn.state.in_(["processing", "failed"]),
                        )
                        .limit(1)
                    )
                    if unfinished:
                        raise HTTPException(409, "CHAT_REPLY_PENDING")
                    count = (
                        db.scalar(
                            select(func.count())
                            .select_from(WebTurn)
                            .where(
                                WebTurn.conversation_id == conversation_id,
                            )
                        )
                        or 0
                    )
                    if count >= 40:
                        raise HTTPException(409, "CHAT_SESSION_LIMIT")
                    inbound = Message(
                        id=str(uuid4()),
                        store_id=store_id,
                        conversation_id=conversation_id,
                        channel="web",
                        direction="inbound",
                        text=payload.text,
                        received_at=datetime.now(UTC),
                    )
                    db.add(inbound)
                    db.flush()
                    turn = WebTurn(
                        id=str(uuid4()),
                        store_id=store_id,
                        conversation_id=conversation_id,
                        request_id=request_id,
                        inbound_message_id=inbound.id,
                        state="processing",
                        evidence_json="[]",
                        model_name=config.ollama_model,
                        prompt_version=PROMPT_VERSION,
                    )
                    db.add(turn)
                inbound_id, turn_id = inbound.id, turn.id
                human = conversation.mode == "human"
                if human:
                    turn.state = "complete"
                    session.busy_until = 0
                db.commit()
                if human:
                    return ok(request, view(db, session))
                history_rows = db.scalars(
                    select(Message)
                    .where(
                        Message.conversation_id == conversation_id,
                        Message.store_id == store_id,
                    )
                    .order_by(Message.received_at.desc(), Message.id.desc())
                    .limit(8)
                ).all()
                history = [
                    {"role": "user" if m.direction == "inbound" else "assistant", "content": m.text}
                    for m in reversed(history_rows)
                ]
            failure = None
            client = request.client.host if request.client else "unknown"
            try:
                with Session(engine) as db:
                    reply, evidence, handover = respond(
                        db,
                        store_id,
                        history,
                        request.app.state.chat_model,
                        request.app.state.order_limiter,
                        f"ip:{client}",
                    )
            except AssistantFailure as exc:
                failure = exc.code
                logger.warning(
                    "assistant_failed request_id=%s code=%s", request.state.request_id, failure
                )
            with Session(engine) as db:
                write_lock(db)
                session = db.get(WebSession, token_hash)
                conversation = db.scalar(
                    select(Conversation)
                    .where(
                        Conversation.id == conversation_id,
                        Conversation.store_id == store_id,
                    )
                    .with_for_update()
                )
                turn = db.get(WebTurn, turn_id)
                session.busy_until = 0
                if turn.state == "cancelled":
                    failure = None
                elif failure:
                    turn.state, turn.error_code = "failed", failure
                elif conversation.mode == "human":
                    turn.state = "complete"
                else:
                    db.add(
                        Message(
                            id=str(uuid4()),
                            store_id=store_id,
                            conversation_id=conversation_id,
                            channel="web",
                            direction="outbound",
                            text=reply,
                            reply_to_message_id=inbound_id,
                            received_at=datetime.now(UTC),
                        )
                    )
                    turn.state = "complete"
                    turn.evidence_json = json.dumps(evidence)
                    if handover:
                        conversation.mode, conversation.state = "human", "human_mode"
                db.commit()
                if failure:
                    raise HTTPException(503, failure)
                return ok(request, view(db, session))
        finally:
            capacity.release()

    return routes
