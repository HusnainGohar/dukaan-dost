import hashlib
import json
import logging
import re
import secrets
import time
from collections.abc import Callable
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator
from sqlalchemy import Engine, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from dukaan_api.config import Settings
from dukaan_api.models import LookupFailure, Order, OrderEvent, OrderItem, Product, Variant
from dukaan_api.schemas import Envelope, InputModel, Money
from dukaan_api.worker import write_lock

logger = logging.getLogger("dukaan_api.orders")

OrderStatus = Literal["placed", "confirmed", "shipped", "delivered", "cancelled"]
TRANSITIONS: dict[str, frozenset[str]] = {
    "placed": frozenset({"confirmed", "cancelled"}),
    "confirmed": frozenset({"shipped", "cancelled"}),
    "shipped": frozenset({"delivered"}),
    "delivered": frozenset(),
    "cancelled": frozenset(),
}
ORDER_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ORDER_NUMBER = re.compile(r"^DD-[A-Z0-9]{8}$")
MOBILE = re.compile(r"^03\d{9}$")


def bounded(minimum: int, maximum: int):
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)
    ]


def mobile(value: str) -> str:
    """Normalize a Pakistani mobile number to 03XXXXXXXXX."""
    digits = re.sub(r"[\s-]", "", value)
    if digits.startswith("+92"):
        digits = "0" + digits[3:]
    elif digits.startswith("92") and len(digits) == 12:
        digits = "0" + digits[2:]
    if not MOBILE.fullmatch(digits):
        raise ValueError("Enter a Pakistani mobile number such as 03001234567")
    return digits


class CartLine(InputModel):
    variant_id: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    quantity: Annotated[int, Field(strict=True, ge=1, le=10)]


class CartInput(InputModel):
    items: Annotated[list[CartLine], Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def unique_variants(self):
        if len({item.variant_id for item in self.items}) != len(self.items):
            raise ValueError("Each variant may appear once")
        return self


class CustomerInput(InputModel):
    name: bounded(2, 80)
    phone: Annotated[str, StringConstraints(max_length=20)]
    address: bounded(10, 300)
    city: bounded(2, 60)
    notes: bounded(0, 300) = ""

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        return mobile(value)


class OrderInput(CartInput):
    request_id: UUID
    customer: CustomerInput
    accepted_total_minor: Money
    accept_cod: Literal[True]


class TrackInput(InputModel):
    order_number: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]
    phone: Annotated[str, StringConstraints(max_length=20)]

    @field_validator("order_number")
    @classmethod
    def normalize_number(cls, value: str) -> str:
        return value.upper()

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        return mobile(value)


class StatusInput(InputModel):
    from_status: OrderStatus
    status: OrderStatus


class QuoteLine(BaseModel):
    variant_id: str
    product_id: str | None
    title: str | None
    size: str | None
    color: str | None
    unit_price_minor: int | None
    quantity: int
    line_total_minor: int
    status: Literal["available", "insufficient_stock", "unavailable"]


class QuoteView(BaseModel):
    lines: list[QuoteLine]
    subtotal_minor: int
    delivery_fee_minor: int
    total_minor: int
    orderable: bool
    payment_method: Literal["cod"] = "cod"


class ItemView(BaseModel):
    variant_id: str
    product_id: str
    title: str
    size: str
    color: str
    unit_price_minor: int
    quantity: int
    line_total_minor: int


class EventView(BaseModel):
    status: str
    created_at: int


class ReceiptView(BaseModel):
    order_number: str
    status: str
    payment_method: str
    items: list[ItemView]
    subtotal_minor: int
    delivery_fee_minor: int
    total_minor: int
    created_at: int


class TrackingView(ReceiptView):
    city: str
    events: list[EventView]
    tracking_source: Literal["seller_updates"] = "seller_updates"


class OrderSummary(BaseModel):
    id: str
    order_number: str
    status: str
    customer_name: str
    city: str
    item_count: int
    total_minor: int
    created_at: int
    updated_at: int


class OrderPage(BaseModel):
    items: list[OrderSummary]


class SellerOrderView(TrackingView):
    id: str
    customer_name: str
    phone: str
    address: str
    notes: str
    updated_at: int
    next_statuses: list[str]


class Limiter:
    """Failed-lookup limiter stored in the database, so all API workers share it.

    Keys (client IP, order number) are stored only as SHA-256 hashes and rows are
    deleted once they leave the window.
    """

    def __init__(self, engine: Engine, attempts: int, window: int):
        self.engine, self.attempts, self.window = engine, attempts, window

    @staticmethod
    def _hash(key: str) -> str:
        return hashlib.sha256(f"dukaan-lookup:{key}".encode()).hexdigest()

    def blocked(self, *keys: str) -> bool:
        since = time.time() - self.window
        with Session(self.engine) as db:
            counts = db.execute(
                select(LookupFailure.key_hash, func.count())
                .where(
                    LookupFailure.key_hash.in_([self._hash(k) for k in keys]),
                    LookupFailure.created_at > since,
                )
                .group_by(LookupFailure.key_hash)
            ).all()
        return any(count >= self.attempts for _, count in counts)

    def fail(self, *keys: str) -> None:
        now = time.time()
        with Session(self.engine) as db:
            write_lock(db)
            db.execute(delete(LookupFailure).where(LookupFailure.created_at <= now - self.window))
            db.add_all(LookupFailure(key_hash=self._hash(k), created_at=now) for k in keys)
            db.commit()

    def clear(self) -> None:
        with Session(self.engine) as db:
            write_lock(db)
            db.execute(delete(LookupFailure))
            db.commit()


def find_order(db: Session, store_id: str, number: str, phone: str) -> Order | None:
    """Return the store's order only when both the order number and mobile match."""
    if not ORDER_NUMBER.fullmatch(number):
        return None
    order = db.scalar(select(Order).where(Order.store_id == store_id, Order.order_number == number))
    if order is not None and secrets.compare_digest(order.phone, phone):
        return order
    return None


def items_view(order: Order) -> list[ItemView]:
    return [
        ItemView(
            variant_id=i.variant_id,
            product_id=i.product_id,
            title=i.title,
            size=i.size,
            color=i.color,
            unit_price_minor=i.unit_price_minor,
            quantity=i.quantity,
            line_total_minor=i.line_total_minor,
        )
        for i in order.items
    ]


def receipt(order: Order) -> ReceiptView:
    return ReceiptView(
        order_number=order.order_number,
        status=order.status,
        payment_method=order.payment_method,
        items=items_view(order),
        subtotal_minor=order.subtotal_minor,
        delivery_fee_minor=order.delivery_fee_minor,
        total_minor=order.total_minor,
        created_at=order.created_at,
    )


def tracking(order: Order) -> TrackingView:
    return TrackingView(
        **receipt(order).model_dump(),
        city=order.city,
        events=[EventView(status=e.status, created_at=e.created_at) for e in order.events],
    )


def seller_view(order: Order) -> SellerOrderView:
    return SellerOrderView(
        **tracking(order).model_dump(),
        id=order.id,
        customer_name=order.customer_name,
        phone=order.phone,
        address=order.address,
        notes=order.notes,
        updated_at=order.updated_at,
        next_statuses=sorted(TRANSITIONS[order.status]),
    )


def request_hash(payload: OrderInput) -> str:
    content = {
        "items": sorted((i.variant_id, i.quantity) for i in payload.items),
        "customer": payload.customer.model_dump(),
        "accepted_total_minor": payload.accepted_total_minor,
    }
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def router(
    config: Settings,
    engine: Engine,
    seller_store: Callable[..., str],
    shop_store: Callable[[], str],
    limiter: Limiter,
) -> APIRouter:
    routes = APIRouter()
    SellerId = Annotated[str, Depends(seller_store)]
    ShopId = Annotated[str, Depends(shop_store)]

    def ok[T](request: Request, data: T) -> Envelope[T]:
        return Envelope(status="success", data=data, request_id=request.state.request_id)

    def quote(db: Session, store_id: str, lines: list[CartLine]) -> tuple[QuoteView, dict]:
        ids = [line.variant_id for line in lines]
        rows = db.execute(
            select(Variant, Product)
            .join(
                Product,
                (Product.store_id == Variant.store_id) & (Product.id == Variant.product_id),
            )
            .where(Variant.store_id == store_id, Variant.id.in_(ids), Product.active.is_(True))
        ).all()
        found = {variant.id: (variant, product) for variant, product in rows}
        result: list[QuoteLine] = []
        for line in lines:
            match = found.get(line.variant_id)
            if match is None:
                result.append(
                    QuoteLine(
                        variant_id=line.variant_id,
                        product_id=None,
                        title=None,
                        size=None,
                        color=None,
                        unit_price_minor=None,
                        quantity=line.quantity,
                        line_total_minor=0,
                        status="unavailable",
                    )
                )
                continue
            variant, product = match
            result.append(
                QuoteLine(
                    variant_id=variant.id,
                    product_id=product.id,
                    title=product.title,
                    size=variant.size,
                    color=variant.color,
                    unit_price_minor=variant.unit_price_minor,
                    quantity=line.quantity,
                    line_total_minor=variant.unit_price_minor * line.quantity,
                    status="available" if variant.stock >= line.quantity else "insufficient_stock",
                )
            )
        subtotal = sum(line.line_total_minor for line in result)
        orderable = all(line.status == "available" for line in result)
        fee = config.delivery_fee_minor
        view = QuoteView(
            lines=result,
            subtotal_minor=subtotal,
            delivery_fee_minor=fee,
            total_minor=subtotal + fee,
            orderable=orderable,
        )
        return view, found

    def by_request(db: Session, store_id: str, request_id: str) -> Order | None:
        return db.scalar(
            select(Order).where(Order.store_id == store_id, Order.request_id == request_id)
        )

    def replay(order: Order, digest: str) -> ReceiptView:
        if not secrets.compare_digest(order.request_hash, digest):
            raise HTTPException(409, "ORDER_REQUEST_CONFLICT")
        return receipt(order)

    def new_number(db: Session, store_id: str) -> str:
        while True:
            number = "DD-" + "".join(secrets.choice(ORDER_ALPHABET) for _ in range(8))
            exists = db.scalar(
                select(Order.id).where(Order.store_id == store_id, Order.order_number == number)
            )
            if exists is None:
                return number

    @routes.post("/api/shop/cart/quote", response_model=Envelope[QuoteView])
    def cart_quote(request: Request, payload: CartInput, store_id: ShopId):
        with Session(engine) as db:
            return ok(request, quote(db, store_id, payload.items)[0])

    @routes.post("/api/shop/orders", response_model=Envelope[ReceiptView], status_code=201)
    def place_order(request: Request, payload: OrderInput, store_id: ShopId):
        digest = request_hash(payload)
        request_id = str(payload.request_id)
        with Session(engine) as db:
            write_lock(db)
            existing = by_request(db, store_id, request_id)
            if existing is not None:
                return ok(request, replay(existing, digest))
            view, found = quote(db, store_id, payload.items)
            if any(line.status == "unavailable" for line in view.lines):
                raise HTTPException(409, "ITEM_UNAVAILABLE")
            if not view.orderable:
                raise HTTPException(409, "OUT_OF_STOCK")
            if view.total_minor != payload.accepted_total_minor:
                raise HTTPException(409, "QUOTE_CHANGED")
            for line in view.lines:
                # Price and stock are rechecked in the write itself so concurrent edits fail closed.
                changed = db.execute(
                    update(Variant)
                    .where(
                        Variant.store_id == store_id,
                        Variant.id == line.variant_id,
                        Variant.unit_price_minor == line.unit_price_minor,
                        Variant.stock >= line.quantity,
                    )
                    .values(stock=Variant.stock - line.quantity)
                ).rowcount
                if changed != 1:
                    db.rollback()
                    raise HTTPException(409, "OUT_OF_STOCK")
            now = int(time.time())
            customer = payload.customer
            order = Order(
                id=str(uuid4()),
                store_id=store_id,
                order_number=new_number(db, store_id),
                request_id=request_id,
                request_hash=digest,
                customer_name=customer.name,
                phone=customer.phone,
                address=customer.address,
                city=customer.city,
                notes=customer.notes,
                payment_method="cod",
                status="placed",
                subtotal_minor=view.subtotal_minor,
                delivery_fee_minor=view.delivery_fee_minor,
                total_minor=view.total_minor,
                created_at=now,
                updated_at=now,
            )
            try:
                db.add(order)
                # PostgreSQL reports a concurrent duplicate request_id here, before commit.
                db.flush()
                for line in view.lines:
                    variant, _product = found[line.variant_id]
                    db.add(
                        OrderItem(
                            store_id=store_id,
                            order_id=order.id,
                            variant_id=line.variant_id,
                            product_id=line.product_id,
                            title=line.title,
                            sku=variant.sku,
                            size=line.size,
                            color=line.color,
                            unit_price_minor=line.unit_price_minor,
                            quantity=line.quantity,
                            line_total_minor=line.line_total_minor,
                        )
                    )
                db.add(
                    OrderEvent(
                        store_id=store_id, order_id=order.id, status="placed", created_at=now
                    )
                )
                db.commit()
            except IntegrityError:
                # A concurrent duplicate request on PostgreSQL loses the unique-key race.
                db.rollback()
                existing = by_request(db, store_id, request_id)
                if existing is None:
                    raise
                return ok(request, replay(existing, digest))
            logger.info("order_placed order_id=%s items=%s", order.id, len(view.lines))
            return ok(request, receipt(order))

    @routes.post("/api/shop/orders/track", response_model=Envelope[TrackingView])
    def track(request: Request, payload: TrackInput, store_id: ShopId):
        client = request.client.host if request.client else "unknown"
        keys = (f"ip:{client}", f"order:{payload.order_number}")
        if limiter.blocked(*keys):
            raise HTTPException(429, "TRACKING_RATE_LIMITED")
        with Session(engine) as db:
            order = find_order(db, store_id, payload.order_number, payload.phone)
            if order is not None:
                return ok(request, tracking(order))
        limiter.fail(*keys)
        # Unknown numbers and wrong phones are indistinguishable to callers.
        raise HTTPException(404, "ORDER_NOT_FOUND")

    @routes.get("/api/orders", response_model=Envelope[OrderPage])
    def list_orders(
        request: Request,
        store_id: SellerId,
        status: Annotated[OrderStatus | None, Query()] = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ):
        with Session(engine) as db:
            query = select(Order).where(Order.store_id == store_id)
            if status is not None:
                query = query.where(Order.status == status)
            orders = db.scalars(
                query.order_by(Order.created_at.desc(), Order.id.desc()).limit(limit)
            ).all()
            return ok(
                request,
                OrderPage(
                    items=[
                        OrderSummary(
                            id=o.id,
                            order_number=o.order_number,
                            status=o.status,
                            customer_name=o.customer_name,
                            city=o.city,
                            item_count=sum(i.quantity for i in o.items),
                            total_minor=o.total_minor,
                            created_at=o.created_at,
                            updated_at=o.updated_at,
                        )
                        for o in orders
                    ]
                ),
            )

    def owned(db: Session, store_id: str, order_id: str) -> Order:
        order = db.scalar(select(Order).where(Order.store_id == store_id, Order.id == order_id))
        if order is None:
            raise HTTPException(404, "ORDER_NOT_FOUND")
        return order

    @routes.get("/api/orders/{order_id}", response_model=Envelope[SellerOrderView])
    def order_detail(request: Request, order_id: str, store_id: SellerId):
        with Session(engine) as db:
            return ok(request, seller_view(owned(db, store_id, order_id)))

    @routes.patch("/api/orders/{order_id}/status", response_model=Envelope[SellerOrderView])
    def set_status(request: Request, order_id: str, payload: StatusInput, store_id: SellerId):
        if payload.status not in TRANSITIONS[payload.from_status]:
            raise HTTPException(409, "ORDER_TRANSITION_INVALID")
        with Session(engine) as db:
            write_lock(db)
            owned(db, store_id, order_id)
            now = int(time.time())
            changed = db.execute(
                update(Order)
                .where(
                    Order.store_id == store_id,
                    Order.id == order_id,
                    Order.status == payload.from_status,
                )
                .values(status=payload.status, updated_at=now)
            ).rowcount
            if changed != 1:
                db.rollback()
                raise HTTPException(409, "ORDER_STATUS_CHANGED")
            if payload.status == "cancelled":
                items = db.scalars(
                    select(OrderItem).where(
                        OrderItem.store_id == store_id, OrderItem.order_id == order_id
                    )
                ).all()
                for item in items:
                    db.execute(
                        update(Variant)
                        .where(Variant.store_id == store_id, Variant.id == item.variant_id)
                        .values(stock=Variant.stock + item.quantity)
                    )
            db.add(
                OrderEvent(
                    store_id=store_id, order_id=order_id, status=payload.status, created_at=now
                )
            )
            db.commit()
            db.expire_all()
            logger.info("order_status order_id=%s status=%s", order_id, payload.status)
            return ok(request, seller_view(owned(db, store_id, order_id)))

    return routes
