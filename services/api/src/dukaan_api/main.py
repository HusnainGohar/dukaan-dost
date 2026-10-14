import logging
import secrets
from collections.abc import Generator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine, func, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.models import Conversation, Policy, Product, Store, Variant
from dukaan_api.schemas import (
    CatalogPage,
    ConversationView,
    Envelope,
    HealthView,
    PolicyView,
    ProductCreate,
    ProductPatch,
    ProductView,
    StoreView,
    VariantPatch,
    VariantView,
)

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

    app = FastAPI(title="Dukaan Dost", version="0.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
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
        if revision != "0001_foundation":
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
        filters = [Product.store_id == store_id]
        if not include_archived:
            filters.append(Product.active.is_(True))
        if q.strip():
            query = q.strip()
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
        return success(
            request,
            CatalogPage(
                items=[ProductView.model_validate(row) for row in rows],
                total=total,
                limit=limit,
                offset=offset,
            ),
        )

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

    return app
