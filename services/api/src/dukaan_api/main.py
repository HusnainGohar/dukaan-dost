import json
import logging
import secrets
import time
from collections.abc import Generator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from dukaan_api.assistant import Ollama
from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.knowledge import OllamaEmbedder, Retriever
from dukaan_api.models import (
    Conversation,
    Customer,
    Message,
    Policy,
    Product,
    Store,
    Variant,
    WebTurn,
    WhatsAppJob,
)
from dukaan_api.n8n_engine import N8nEngine, step_router
from dukaan_api.orders import Limiter
from dukaan_api.orders import router as orders_router
from dukaan_api.schemas import (
    AiReplyView,
    CatalogPage,
    ConversationMode,
    ConversationView,
    Envelope,
    HealthView,
    InboxView,
    JobAction,
    MessageView,
    PolicyView,
    ProductCreate,
    ProductPatch,
    ProductView,
    ShopCatalogPage,
    ShopProductView,
    ShopVariantView,
    StoreView,
    VariantPatch,
    VariantView,
)
from dukaan_api.web_chat import SellerReply
from dukaan_api.web_chat import router as chat_router
from dukaan_api.whatsapp import delivery_status
from dukaan_api.whatsapp import router as whatsapp_router
from dukaan_api.worker import write_lock

logger = logging.getLogger("dukaan_api")
bearer = HTTPBearer(auto_error=False)


def success[T](request: Request, data: T) -> Envelope[T]:
    return Envelope(status="success", data=data, request_id=request.state.request_id)


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()
    database = engine if engine is not None else make_engine(config.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        if engine is None:
            database.dispose()

    app = FastAPI(title="Dukaan Dost", version="0.1.0-dev", lifespan=lifespan)
    app.include_router(whatsapp_router(config, database))
    app.state.chat_model = Ollama(config)
    app.state.chat_retrieval = (
        Retriever(OllamaEmbedder(config)) if config.chat_retrieval == "vector" else None
    )
    app.include_router(chat_router(config, database))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "X-Chat-Token"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    def error_response(request: Request, status: int, code: str) -> JSONResponse:
        logger.warning(
            "request_failed request_id=%s status=%s code=%s",
            request.state.request_id,
            status,
            code,
        )
        return JSONResponse(
            status_code=status,
            content=Envelope(
                status="error", error_code=code, request_id=request.state.request_id
            ).model_dump(),
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code = exc.detail if isinstance(exc.detail, str) else "HTTP_ERROR"
        return error_response(request, exc.status_code, code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, _exc: RequestValidationError):
        # Never echo request values: future requests can contain private customer data.
        return error_response(request, 422, "INVALID_INPUT")

    @app.exception_handler(IntegrityError)
    async def integrity_error(request: Request, _exc: IntegrityError):
        return error_response(request, 409, "CONSTRAINT_CONFLICT")

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.error(
            "database_failure request_id=%s type=%s",
            request.state.request_id,
            type(exc).__name__,
        )
        return error_response(request, 503, "DATABASE_UNAVAILABLE")

    def session() -> Generator[Session]:
        with Session(database) as db:
            yield db

    def authorized_store(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> str:
        if not config.dev_admin_enabled:
            raise HTTPException(503, "SELLER_AUTH_NOT_CONFIGURED")
        if credentials is None or not secrets.compare_digest(
            credentials.credentials, config.dev_admin_token.get_secret_value()
        ):
            raise HTTPException(401, "UNAUTHORIZED")
        return config.dev_store_id

    Db = Annotated[Session, Depends(session)]
    StoreId = Annotated[str, Depends(authorized_store)]

    def storefront_store() -> str:
        if not config.storefront_enabled:
            raise HTTPException(503, "STOREFRONT_DISABLED")
        return config.storefront_store_id

    ShopId = Annotated[str, Depends(storefront_store)]
    app.state.order_limiter = Limiter(database, attempts=5, window=15 * 60)
    app.include_router(
        orders_router(config, database, authorized_store, storefront_store, app.state.order_limiter)
    )
    if config.chat_engine == "n8n":
        app.state.chat_n8n = N8nEngine(config)
        app.include_router(
            step_router(config, database, app.state.order_limiter, app.state.chat_retrieval)
        )

    def product_for_store(db: Session, store_id: str, product_id: str) -> Product:
        product = db.scalar(
            select(Product).where(Product.store_id == store_id, Product.id == product_id)
        )
        if product is None:
            raise HTTPException(404, "PRODUCT_NOT_FOUND")
        return product

    @app.get("/health", response_model=Envelope[HealthView])
    def health(request: Request, db: Db):
        db.execute(text("SELECT 1"))
        # Readiness checks migration presence as well as database connectivity.
        revision = db.scalar(text("SELECT version_num FROM alembic_version"))
        if revision != "0008_knowledge_chunks":
            raise HTTPException(503, "MIGRATION_REQUIRED")
        vector = "not_applicable"
        if database.dialect.name == "postgresql":
            enabled = db.scalar(
                text("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector')")
            )
            if not enabled:
                raise HTTPException(503, "VECTOR_EXTENSION_REQUIRED")
            vector = "ready"
        return success(
            request,
            HealthView(database="ready", dialect=database.dialect.name, vector_extension=vector),
        )

    @app.get("/api/store", response_model=Envelope[StoreView])
    def store(request: Request, store_id: StoreId, db: Db):
        record = db.get(Store, store_id)
        if record is None:
            raise HTTPException(404, "STORE_NOT_FOUND")
        return success(request, StoreView.model_validate(record))

    def catalog_rows(
        db: Session,
        store_id: str,
        q: str,
        include_archived: bool,
        limit: int,
        offset: int,
        match_words: bool = False,
    ) -> tuple[list[Product], int]:
        filters = [Product.store_id == store_id]
        if not include_archived:
            filters.append(Product.active.is_(True))
        if q.strip():
            terms = list(dict.fromkeys(q.split())) if match_words else [q.strip()]
            for query in terms:
                filters.append(
                    or_(
                        Product.title.icontains(query, autoescape=True),
                        Product.description.icontains(query, autoescape=True),
                        Product.variants.any(Variant.sku.icontains(query, autoescape=True)),
                    )
                )
        total = db.scalar(select(func.count()).select_from(Product).where(*filters)) or 0
        rows = db.scalars(
            select(Product)
            .where(*filters)
            .order_by(Product.title, Product.id)
            .offset(offset)
            .limit(limit)
        ).all()
        return list(rows), total

    @app.get("/api/catalog/products", response_model=Envelope[CatalogPage])
    def products(
        request: Request,
        store_id: StoreId,
        db: Db,
        q: str = Query(default="", max_length=200),
        include_archived: bool = False,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        rows, total = catalog_rows(db, store_id, q, include_archived, limit, offset)
        return success(
            request,
            CatalogPage(
                items=[ProductView.model_validate(row) for row in rows],
                total=total,
                limit=limit,
                offset=offset,
            ),
        )

    def shop_product_view(record: Product) -> ShopProductView:
        return ShopProductView(
            id=record.id,
            title=record.title,
            description=record.description,
            category=record.category,
            variants=[
                ShopVariantView(
                    id=variant.id,
                    size=variant.size,
                    color=variant.color,
                    unit_price_minor=variant.unit_price_minor,
                    available=variant.stock > 0,
                )
                for variant in record.variants
            ],
        )

    @app.get("/api/shop/store", response_model=Envelope[StoreView])
    def shop_store(request: Request, store_id: ShopId, db: Db):
        record = db.get(Store, store_id)
        if record is None:
            raise HTTPException(404, "STORE_NOT_FOUND")
        return success(request, StoreView.model_validate(record))

    @app.get("/api/shop/products", response_model=Envelope[ShopCatalogPage])
    def shop_products(
        request: Request,
        store_id: ShopId,
        db: Db,
        q: str = Query(default="", max_length=200),
        limit: int = Query(default=9, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        rows, total = catalog_rows(db, store_id, q, False, limit, offset, match_words=True)
        return success(
            request,
            ShopCatalogPage(
                items=[shop_product_view(row) for row in rows],
                total=total,
                limit=limit,
                offset=offset,
            ),
        )

    @app.get("/api/shop/products/{product_id}", response_model=Envelope[ShopProductView])
    def shop_product(request: Request, product_id: str, store_id: ShopId, db: Db):
        record = product_for_store(db, store_id, product_id)
        if not record.active:
            raise HTTPException(404, "PRODUCT_NOT_FOUND")
        return success(request, shop_product_view(record))

    @app.get("/api/shop/policies", response_model=Envelope[list[PolicyView]])
    def shop_policies(request: Request, store_id: ShopId, db: Db):
        rows = db.scalars(select(Policy).where(Policy.store_id == store_id).order_by(Policy.id))
        return success(request, [PolicyView.model_validate(row) for row in rows])

    @app.get("/api/catalog/products/{product_id}", response_model=Envelope[ProductView])
    def product(request: Request, product_id: str, store_id: StoreId, db: Db):
        return success(
            request, ProductView.model_validate(product_for_store(db, store_id, product_id))
        )

    @app.post("/api/catalog/products", status_code=201, response_model=Envelope[ProductView])
    def create_product(request: Request, payload: ProductCreate, store_id: StoreId, db: Db):
        if db.get(Store, store_id) is None:
            raise HTTPException(404, "STORE_NOT_FOUND")
        record = Product(
            id=str(uuid4()),
            store_id=store_id,
            **payload.model_dump(exclude={"variants"}),
        )
        record.variants = [
            Variant(id=str(uuid4()), store_id=store_id, **variant.model_dump())
            for variant in payload.variants
        ]
        db.add(record)
        db.commit()
        return success(request, ProductView.model_validate(record))

    @app.patch("/api/catalog/products/{product_id}", response_model=Envelope[ProductView])
    def edit_product(
        request: Request, product_id: str, payload: ProductPatch, store_id: StoreId, db: Db
    ):
        record = product_for_store(db, store_id, product_id)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(record, key, value)
        db.commit()
        return success(request, ProductView.model_validate(record))

    @app.get("/api/catalog/variants/{variant_id}", response_model=Envelope[VariantView])
    def variant(request: Request, variant_id: str, store_id: StoreId, db: Db):
        record = db.scalar(
            select(Variant)
            .join(Variant.product)
            .where(
                Variant.id == variant_id,
                Variant.store_id == store_id,
                Product.active.is_(True),
            )
        )
        if record is None:
            raise HTTPException(404, "VARIANT_NOT_FOUND")
        return success(request, VariantView.model_validate(record))

    @app.patch("/api/catalog/variants/{variant_id}", response_model=Envelope[VariantView])
    def edit_variant(
        request: Request, variant_id: str, payload: VariantPatch, store_id: StoreId, db: Db
    ):
        record = db.scalar(
            select(Variant).where(Variant.id == variant_id, Variant.store_id == store_id)
        )
        if record is None:
            raise HTTPException(404, "VARIANT_NOT_FOUND")
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(record, key, value)
        db.commit()
        return success(request, VariantView.model_validate(record))

    @app.get("/api/policies", response_model=Envelope[list[PolicyView]])
    def policies(request: Request, store_id: StoreId, db: Db):
        rows = db.scalars(select(Policy).where(Policy.store_id == store_id).order_by(Policy.topic))
        return success(request, [PolicyView.model_validate(row) for row in rows])

    @app.get("/api/conversations", response_model=Envelope[list[ConversationView]])
    def conversations(request: Request, store_id: StoreId, db: Db):
        rows = db.scalars(
            select(Conversation)
            .where(Conversation.store_id == store_id)
            .order_by(Conversation.id)
            .limit(100)
        )
        return success(request, [ConversationView.model_validate(row) for row in rows])

    def scoped_conversation(
        db: Session, store_id: str, conversation_id: str, *, lock: bool = False
    ) -> Conversation:
        query = select(Conversation).where(
            Conversation.id == conversation_id, Conversation.store_id == store_id
        )
        record = db.scalar(query.with_for_update() if lock else query)
        if record is None:
            raise HTTPException(404, "CONVERSATION_NOT_FOUND")
        return record

    @app.get("/api/conversations/{conversation_id}", response_model=Envelope[InboxView])
    def inbox(request: Request, conversation_id: str, store_id: StoreId, db: Db):
        conversation = scoped_conversation(db, store_id, conversation_id)
        customer = db.get(Customer, conversation.customer_id)
        rows = db.scalars(
            select(Message)
            .where(Message.store_id == store_id, Message.conversation_id == conversation_id)
            .order_by(Message.received_at.desc(), Message.id.desc())
            .limit(101)
        ).all()
        jobs = db.scalars(
            select(WhatsAppJob).where(
                WhatsAppJob.store_id == store_id,
                WhatsAppJob.conversation_id == conversation_id,
                WhatsAppJob.inbound_message_id.in_(
                    {row.reply_to_message_id or row.id for row in rows[:100]}
                ),
            )
        ).all()
        by_message = {job.inbound_message_id: job for job in jobs}
        turns = {
            turn.inbound_message_id: turn
            for turn in db.scalars(
                select(WebTurn).where(
                    WebTurn.store_id == store_id,
                    WebTurn.conversation_id == conversation_id,
                    WebTurn.inbound_message_id.in_(
                        {row.reply_to_message_id or row.id for row in rows[:100]}
                    ),
                )
            )
        }
        messages = []
        for row in reversed(rows[:100]):
            job = by_message.get(row.reply_to_message_id or row.id)
            turn = turns.get(row.reply_to_message_id or row.id)
            delivery = None
            if row.direction == "outbound" and job is not None and row.provider_message_id:
                delivery = delivery_status(db, row, customer.channel_identity, job.phone_number_id)
            ai = None
            if (
                turn is not None
                and row.direction == "outbound"
                and row.reply_to_message_id == turn.inbound_message_id
                and not (row.provider_message_id or "").startswith("seller.")
            ):
                ai = AiReplyView(
                    model_name=turn.model_name,
                    prompt_version=turn.prompt_version,
                    evidence=json.loads(turn.evidence_json),
                )
            # Web chat failures live on the turn, not a WhatsApp job.
            web_failure = turn is not None and row.direction == "inbound" and turn.state == "failed"
            messages.append(
                MessageView(
                    id=row.id,
                    direction=row.direction,
                    message_type=row.message_type,
                    text=row.text,
                    received_at=row.received_at,
                    provider_message_id=row.provider_message_id,
                    job_id=job.id if job is not None else None,
                    processing_state=(
                        job.state if job is not None else "failed" if web_failure else None
                    ),
                    delivery_state=delivery,
                    error_code=(
                        job.error_code
                        if job is not None
                        else turn.error_code
                        if web_failure
                        else None
                    ),
                    attempts=job.attempts if job is not None else 0,
                    ai=ai,
                )
            )
        return success(
            request,
            InboxView(
                conversation=ConversationView.model_validate(conversation),
                messages=messages,
                truncated=len(rows) > 100,
            ),
        )

    @app.patch(
        "/api/conversations/{conversation_id}/mode", response_model=Envelope[ConversationView]
    )
    def conversation_mode(
        request: Request, conversation_id: str, payload: ConversationMode, store_id: StoreId, db: Db
    ):
        write_lock(db)
        record = scoped_conversation(db, store_id, conversation_id, lock=True)
        record.mode = payload.mode
        record.state = "human_mode" if payload.mode == "human" else "browsing"
        if record.channel == "web" and payload.mode == "human":
            db.execute(
                update(WebTurn)
                .where(
                    WebTurn.store_id == store_id,
                    WebTurn.conversation_id == conversation_id,
                    WebTurn.state.in_(["processing", "failed"]),
                )
                .values(state="cancelled", error_code=None)
            )
        db.commit()
        return success(request, ConversationView.model_validate(record))

    @app.post("/api/conversations/{conversation_id}/reply", response_model=Envelope[dict[str, str]])
    def seller_reply(
        request: Request, conversation_id: str, payload: SellerReply, store_id: StoreId, db: Db
    ):
        write_lock(db)
        conversation = scoped_conversation(db, store_id, conversation_id, lock=True)
        if conversation.channel != "web":
            raise HTTPException(409, "WEB_REPLY_ONLY")
        if conversation.mode != "human":
            raise HTTPException(409, "TAKE_OVER_FIRST")
        identifier = f"seller.{conversation.id}.{payload.request_id}"
        existing = db.scalar(
            select(Message).where(
                Message.store_id == store_id,
                Message.channel == "web",
                Message.provider_message_id == identifier,
            )
        )
        if existing is not None:
            if existing.text != payload.text:
                raise HTTPException(409, "CHAT_REQUEST_CONFLICT")
            return success(request, {"message_id": existing.id})
        reply = Message(
            id=str(uuid4()),
            store_id=store_id,
            conversation_id=conversation_id,
            channel="web",
            provider_message_id=identifier,
            direction="outbound",
            text=payload.text,
            received_at=datetime.now(UTC),
        )
        db.add(reply)
        db.commit()
        return success(request, {"message_id": reply.id})

    @app.post("/api/whatsapp/jobs/{job_id}/action", response_model=Envelope[dict[str, str]])
    def job_action(request: Request, job_id: int, payload: JobAction, store_id: StoreId, db: Db):
        write_lock(db)
        job = db.scalar(
            select(WhatsAppJob).where(WhatsAppJob.id == job_id, WhatsAppJob.store_id == store_id)
        )
        if job is None:
            raise HTTPException(404, "JOB_NOT_FOUND")
        conversation = scoped_conversation(db, store_id, job.conversation_id, lock=True)
        db.refresh(job, with_for_update=True)
        if job.state not in {"failed", "blocked", "uncertain"}:
            raise HTTPException(409, "JOB_NOT_RECOVERABLE")
        if payload.action == "retry":
            if job.state != "failed":
                raise HTTPException(409, "JOB_RETRY_NOT_SAFE")
            if conversation.mode != "bot":
                raise HTTPException(409, "RESUME_BOT_FIRST")
            if job.outbound_message_id:
                previous_reply = db.get(Message, job.outbound_message_id)
                if previous_reply.provider_message_id:
                    customer = db.get(Customer, conversation.customer_id)
                    if delivery_status(
                        db, previous_reply, customer.channel_identity, job.phone_number_id
                    ) in {"delivered", "read"}:
                        raise HTTPException(409, "JOB_ALREADY_DELIVERED")
                    # Preserve accepted attempt IDs so later callbacks remain attributable.
                    job.outbound_message_id = None
            job.state = "ready" if job.outbound_message_id else "pending"
            job.attempts = 0
            job.error_code = None
            job.available_at = int(time.time())
        else:
            if job.state == "uncertain" and not payload.acknowledge_unknown_outcome:
                raise HTTPException(409, "ACKNOWLEDGE_UNKNOWN_OUTCOME")
            if job.state == "uncertain":
                job.error_code = "MANUALLY_CLOSED_UNKNOWN_OUTCOME"
            job.state = "cancelled"
        job.updated_at = int(time.time())
        db.commit()
        logger.info(
            "job_manual_action request_id=%s job_id=%s action=%s",
            request.state.request_id,
            job.id,
            payload.action,
        )
        return success(request, {"state": job.state})

    return app
