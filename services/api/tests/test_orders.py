import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from conftest import TOKEN
from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.main import create_app
from dukaan_api.models import LookupFailure, Order, OrderEvent, Variant
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

KURTA = "classic-black-kurta-m-black"
TEE = "cotton-tee-m-black"
FEE = 25000
CUSTOMER = {
    "name": "Ayesha Khan",
    "phone": "+92 300-1234567",
    "address": "House 12, Street 4, Model Town",
    "city": "Lahore",
    "notes": "Call before delivery",
}


@pytest.fixture
def shop(database_url):
    config = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
        storefront_enabled=True,
    )
    app = create_app(config)
    with TestClient(app) as client:
        client.app_state = app.state
        yield client


def seller(client):
    return {"Authorization": f"Bearer {TOKEN}"}


def stock(database_url, variant_id):
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            return db.get(Variant, variant_id).stock
    finally:
        engine.dispose()


def order(client, items=None, total=None, request_id=None, customer=None):
    items = items or [{"variant_id": KURTA, "quantity": 2}]
    if total is None:
        quote = client.post("/api/shop/cart/quote", json={"items": items}).json()["data"]
        total = quote["total_minor"]
    return client.post(
        "/api/shop/orders",
        json={
            "request_id": request_id or str(uuid4()),
            "items": items,
            "customer": customer or CUSTOMER,
            "accepted_total_minor": total,
            "accept_cod": True,
        },
    )


def test_quote_prices_from_current_store_and_hides_stock_counts(shop):
    response = shop.post(
        "/api/shop/cart/quote",
        json={
            "items": [
                {"variant_id": KURTA, "quantity": 2},
                {"variant_id": "classic-black-kurta-l-black", "quantity": 1},
                {"variant_id": "isolation-only-shirt-m-red", "quantity": 1},
                {"variant_id": "archived-kurta-m-black", "quantity": 1},
            ]
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert [line["status"] for line in data["lines"]] == [
        "available",
        "insufficient_stock",
        "unavailable",
        "unavailable",
    ]
    assert data["lines"][0]["line_total_minor"] == 2 * 249950
    assert data["lines"][2]["title"] is None
    assert data["subtotal_minor"] == 2 * 249950 + 249950
    assert data["delivery_fee_minor"] == FEE
    assert data["total_minor"] == data["subtotal_minor"] + FEE
    assert data["orderable"] is False
    assert "stock" not in str(data["lines"][0].keys())


@pytest.mark.parametrize(
    "items",
    [
        [],
        [{"variant_id": KURTA, "quantity": 0}],
        [{"variant_id": KURTA, "quantity": 11}],
        [{"variant_id": KURTA, "quantity": 1}, {"variant_id": KURTA, "quantity": 2}],
        [{"variant_id": KURTA, "quantity": 1, "store_id": "isolation-store"}],
        [{"variant_id": f"v{i}", "quantity": 1} for i in range(21)],
    ],
)
def test_cart_input_is_bounded(shop, items):
    response = shop.post("/api/shop/cart/quote", json={"items": items})
    assert response.status_code == 422
    assert response.json()["error_code"] == "INVALID_INPUT"


def test_checkout_requires_storefront(database_url):
    config = Settings(_env_file=None, database_url=database_url, dev_admin_enabled=False)
    with TestClient(create_app(config)) as client:
        response = client.post(
            "/api/shop/cart/quote", json={"items": [{"variant_id": KURTA, "quantity": 1}]}
        )
        assert response.status_code == 503
        assert response.json()["error_code"] == "STOREFRONT_DISABLED"


def test_place_order_snapshots_lines_and_decrements_stock(shop, database_url):
    response = order(
        shop, items=[{"variant_id": KURTA, "quantity": 2}, {"variant_id": TEE, "quantity": 1}]
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["order_number"].startswith("DD-") and len(data["order_number"]) == 11
    assert data["status"] == "placed"
    assert data["payment_method"] == "cod"
    assert data["total_minor"] == 2 * 249950 + 99900 + FEE
    assert [(i["variant_id"], i["quantity"]) for i in data["items"]] == [(KURTA, 2), (TEE, 1)]
    assert "phone" not in data and "address" not in data
    assert stock(database_url, KURTA) == 10
    assert stock(database_url, TEE) == 24
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            saved = db.scalar(select(Order))
            assert saved.phone == "03001234567"
            assert saved.store_id == "demo-clothing"
            assert [e.status for e in saved.events] == ["placed"]
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "field,value",
    [
        ("phone", "0300123456"),
        ("phone", "04235761234"),
        ("phone", "+1 555 0100"),
        ("name", " "),
        ("address", "short"),
        ("city", ""),
        ("notes", "x" * 301),
    ],
)
def test_customer_details_are_validated(shop, database_url, field, value):
    response = order(shop, customer={**CUSTOMER, field: value})
    assert response.status_code == 422
    assert response.json()["error_code"] == "INVALID_INPUT"
    assert value.strip() == "" or value not in response.text
    assert stock(database_url, KURTA) == 12


def test_cod_acceptance_is_required(shop):
    quote = shop.post(
        "/api/shop/cart/quote", json={"items": [{"variant_id": KURTA, "quantity": 1}]}
    )
    payload = {
        "request_id": str(uuid4()),
        "items": [{"variant_id": KURTA, "quantity": 1}],
        "customer": CUSTOMER,
        "accepted_total_minor": quote.json()["data"]["total_minor"],
        "accept_cod": False,
    }
    assert shop.post("/api/shop/orders", json=payload).status_code == 422


def test_order_replay_is_idempotent_and_conflicting_reuse_is_rejected(shop, database_url):
    request_id = str(uuid4())
    first = order(shop, request_id=request_id)
    replay = order(shop, request_id=request_id)
    assert first.status_code == replay.status_code == 201
    assert first.json()["data"] == replay.json()["data"]
    assert stock(database_url, KURTA) == 10
    conflict = order(shop, request_id=request_id, items=[{"variant_id": KURTA, "quantity": 1}])
    assert conflict.status_code == 409
    assert conflict.json()["error_code"] == "ORDER_REQUEST_CONFLICT"
    assert stock(database_url, KURTA) == 10


def test_changed_quote_and_unavailable_items_fail_without_side_effects(shop, database_url):
    stale = order(shop, total=2 * 249950)
    assert stale.status_code == 409
    assert stale.json()["error_code"] == "QUOTE_CHANGED"
    for variant in ("isolation-only-shirt-m-red", "archived-kurta-m-black", "missing"):
        response = order(
            shop,
            items=[{"variant_id": KURTA, "quantity": 1}, {"variant_id": variant, "quantity": 1}],
            total=1,
        )
        assert response.status_code == 409
        assert response.json()["error_code"] == "ITEM_UNAVAILABLE"
    short = order(
        shop,
        items=[
            {"variant_id": KURTA, "quantity": 1},
            {"variant_id": "classic-black-kurta-l-black", "quantity": 1},
        ],
        total=1,
    )
    assert short.json()["error_code"] == "OUT_OF_STOCK"
    assert stock(database_url, KURTA) == 12
    assert stock(database_url, "isolation-only-shirt-m-red") == 3


def test_last_item_cannot_be_sold_twice(shop, database_url):
    variant = "festive-suit-s-emerald"
    assert order(shop, items=[{"variant_id": variant, "quantity": 3}]).status_code == 201
    total = 749900 + FEE

    def attempt(_):
        return order(shop, items=[{"variant_id": variant, "quantity": 1}], total=total)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(attempt, range(4)))
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409]
    assert stock(database_url, variant) == 0


def placed(shop):
    response = order(shop)
    assert response.status_code == 201
    data = response.json()["data"]
    listing = shop.get("/api/orders", headers=seller(shop)).json()["data"]["items"]
    match = next(o for o in listing if o["order_number"] == data["order_number"])
    return match["id"], data["order_number"]


def test_seller_orders_require_auth_and_show_private_details(shop):
    order_id, number = placed(shop)
    assert shop.get("/api/orders").status_code == 401
    assert shop.get(f"/api/orders/{order_id}").status_code == 401
    patch = shop.patch(
        f"/api/orders/{order_id}/status", json={"from_status": "placed", "status": "confirmed"}
    )
    assert patch.status_code == 401
    detail = shop.get(f"/api/orders/{order_id}", headers=seller(shop)).json()["data"]
    assert detail["order_number"] == number
    assert detail["phone"] == "03001234567"
    assert detail["address"] == CUSTOMER["address"]
    assert detail["next_statuses"] == ["cancelled", "confirmed"]
    listing = shop.get("/api/orders?status=placed", headers=seller(shop)).json()["data"]["items"]
    assert [o["item_count"] for o in listing] == [2]
    assert (
        shop.get("/api/orders?status=shipped", headers=seller(shop)).json()["data"]["items"] == []
    )
    assert shop.get("/api/orders?status=lost", headers=seller(shop)).status_code == 422


def test_seller_cannot_read_another_stores_order(shop, database_url):
    order_id, _ = placed(shop)
    config = Settings(
        _env_file=None,
        database_url=database_url,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
        dev_store_id="isolation-store",
    )
    with TestClient(create_app(config)) as other:
        headers = {"Authorization": f"Bearer {TOKEN}"}
        assert other.get(f"/api/orders/{order_id}", headers=headers).status_code == 404
        assert other.get("/api/orders", headers=headers).json()["data"]["items"] == []
        response = other.patch(
            f"/api/orders/{order_id}/status",
            headers=headers,
            json={"from_status": "placed", "status": "cancelled"},
        )
        assert response.status_code == 404


def test_status_transitions_are_ordered_and_stale_updates_fail(shop, database_url):
    order_id, _ = placed(shop)
    url = f"/api/orders/{order_id}/status"
    invalid = shop.patch(
        url, headers=seller(shop), json={"from_status": "placed", "status": "delivered"}
    )
    assert invalid.json()["error_code"] == "ORDER_TRANSITION_INVALID"
    ok = shop.patch(
        url, headers=seller(shop), json={"from_status": "placed", "status": "confirmed"}
    )
    assert ok.status_code == 200
    assert ok.json()["data"]["status"] == "confirmed"
    stale = shop.patch(
        url, headers=seller(shop), json={"from_status": "placed", "status": "cancelled"}
    )
    assert stale.status_code == 409
    assert stale.json()["error_code"] == "ORDER_STATUS_CHANGED"
    assert stock(database_url, KURTA) == 10
    for previous, status in (("confirmed", "shipped"), ("shipped", "delivered")):
        response = shop.patch(
            url, headers=seller(shop), json={"from_status": previous, "status": status}
        )
        assert response.status_code == 200
    detail = response.json()["data"]
    assert [e["status"] for e in detail["events"]] == [
        "placed",
        "confirmed",
        "shipped",
        "delivered",
    ]
    assert detail["next_statuses"] == []


def test_cancellation_restocks_once(shop, database_url):
    order_id, _ = placed(shop)
    assert stock(database_url, KURTA) == 10
    url = f"/api/orders/{order_id}/status"
    response = shop.patch(
        url, headers=seller(shop), json={"from_status": "placed", "status": "cancelled"}
    )
    assert response.status_code == 200
    assert stock(database_url, KURTA) == 12
    again = shop.patch(
        url, headers=seller(shop), json={"from_status": "placed", "status": "cancelled"}
    )
    assert again.status_code == 409
    assert stock(database_url, KURTA) == 12


def test_tracking_requires_matching_phone_and_hides_private_fields(shop):
    order_id, number = placed(shop)
    shop.patch(
        f"/api/orders/{order_id}/status",
        headers=seller(shop),
        json={"from_status": "placed", "status": "confirmed"},
    )
    response = shop.post(
        "/api/shop/orders/track", json={"order_number": number.lower(), "phone": "0300 1234567"}
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "confirmed"
    assert [e["status"] for e in data["events"]] == ["placed", "confirmed"]
    assert data["city"] == "Lahore"
    assert data["tracking_source"] == "seller_updates"
    for private in ("03001234567", "Model Town", "Ayesha", "Call before"):
        assert private not in response.text
    wrong = shop.post(
        "/api/shop/orders/track", json={"order_number": number, "phone": "03009999999"}
    )
    unknown = shop.post(
        "/api/shop/orders/track", json={"order_number": "DD-ZZZZZZZZ", "phone": "03001234567"}
    )
    assert wrong.status_code == unknown.status_code == 404
    assert wrong.json()["error_code"] == unknown.json()["error_code"] == "ORDER_NOT_FOUND"


def test_tracking_failures_are_rate_limited(shop):
    _order_id, number = placed(shop)
    for _ in range(5):
        response = shop.post(
            "/api/shop/orders/track", json={"order_number": number, "phone": "03009999999"}
        )
        assert response.status_code == 404
    limited = shop.post(
        "/api/shop/orders/track", json={"order_number": number, "phone": "03001234567"}
    )
    assert limited.status_code == 429
    assert limited.json()["error_code"] == "TRACKING_RATE_LIMITED"
    shop.app_state.order_limiter.clear()
    allowed = shop.post(
        "/api/shop/orders/track", json={"order_number": number, "phone": "03001234567"}
    )
    assert allowed.status_code == 200


def test_order_logs_do_not_contain_customer_details(shop, caplog):
    caplog.set_level(logging.INFO)
    order_id, number = placed(shop)
    shop.patch(
        f"/api/orders/{order_id}/status",
        headers=seller(shop),
        json={"from_status": "placed", "status": "confirmed"},
    )
    shop.post("/api/shop/orders/track", json={"order_number": number, "phone": "03009999999"})
    order(shop, customer={**CUSTOMER, "phone": "12345"})
    logs = caplog.text
    assert "order_placed" in logs
    for private in ("03001234567", "Model Town", "Ayesha", "03009999999", number):
        assert private not in logs


def test_order_events_belong_to_order_store(shop, database_url):
    order_id, _ = placed(shop)
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            events = db.scalars(select(OrderEvent).where(OrderEvent.order_id == order_id)).all()
            assert {e.store_id for e in events} == {"demo-clothing"}
    finally:
        engine.dispose()


def test_tracking_limit_is_shared_between_workers_and_stores_only_hashes(shop, database_url):
    _, number = placed(shop)
    shop.app_state.order_limiter.clear()
    config = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        storefront_enabled=True,
    )
    with TestClient(create_app(config)) as second:
        for client in [shop, second, shop, second, shop]:
            wrong = {"order_number": number, "phone": "03011234567"}
            assert client.post("/api/shop/orders/track", json=wrong).status_code == 404
        right = {"order_number": number, "phone": "03001234567"}
        assert second.post("/api/shop/orders/track", json=right).status_code == 429
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            rows = db.scalars(select(LookupFailure)).all()
            assert len(rows) == 10
            assert all(len(r.key_hash) == 64 and number not in r.key_hash for r in rows)
            for row in rows:
                row.created_at -= 16 * 60
            db.commit()
        assert shop.post("/api/shop/orders/track", json=right).status_code == 200
        shop.app_state.order_limiter.fail("ip:test")
        with Session(engine) as db:
            assert len(db.scalars(select(LookupFailure)).all()) == 1
    finally:
        engine.dispose()


def test_concurrent_duplicate_submissions_create_one_order(shop, database_url):
    config = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        storefront_enabled=True,
    )
    items = [{"variant_id": KURTA, "quantity": 2}]
    total = shop.post("/api/shop/cart/quote", json={"items": items}).json()["data"]["total_minor"]
    with TestClient(create_app(config)) as second:
        for _ in range(3):
            request_id = str(uuid4())
            start = Barrier(8)

            def attempt(index, start=start, request_id=request_id):
                start.wait()
                client = shop if index % 2 else second
                return order(client, items=items, total=total, request_id=request_id)

            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(attempt, range(8)))
            assert [r.status_code for r in results] == [201] * 8
            assert len({r.json()["data"]["order_number"] for r in results}) == 1
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            assert len(db.scalars(select(Order)).all()) == 3
    finally:
        engine.dispose()
    assert stock(database_url, KURTA) == 12 - 3 * 2
