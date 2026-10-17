import runpy

import pytest
from alembic import command
from alembic.config import Config
from conftest import API, ROOT, TOKEN
from dukaan_api.config import Settings
from dukaan_api.db import Base, make_engine
from dukaan_api.main import create_app
from dukaan_api.models import Conversation, Customer, Message, Policy, Store, Variant
from dukaan_api.seed import seed
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

PRODUCT = "classic-black-kurta"
VARIANT = "classic-black-kurta-m-black"
OTHER_PRODUCT = "isolation-only-shirt"
OTHER_VARIANT = "isolation-only-shirt-m-red"


def test_health_and_seed_counts(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["data"]["database"] == "ready"
    assert response.headers["x-request-id"] == response.json()["request_id"]
    assert response.headers["cache-control"] == "no-store"
    data = client.get("/api/catalog/products").json()["data"]
    assert data["total"] == 17
    assert len(data["items"]) == 17
    all_items = client.get("/api/catalog/products?include_archived=true").json()["data"]
    assert all_items["total"] == 18
    assert any(not p["active"] for p in all_items["items"])
    assert any(v["stock"] == 0 for p in data["items"] for v in p["variants"])
    assert client.get("/api/store").json()["data"]["currency"] == "PKR"
    assert len(client.get("/api/policies").json()["data"]) == 6
    assert client.get("/api/conversations").json()["data"] == []


def test_auth_and_store_identity(client):
    client.headers.pop("Authorization")
    response = client.get("/api/catalog/products")
    assert response.status_code == 401
    assert response.json()["error_code"] == "UNAUTHORIZED"
    client.headers["Authorization"] = "Bearer incorrect-token"
    assert client.get("/api/store").status_code == 401


def test_auth_disabled_and_production_guard(database_url):
    with TestClient(
        create_app(Settings(_env_file=None, database_url=database_url, dev_admin_enabled=False))
    ) as client:
        assert client.get("/api/store").status_code == 503
    with pytest.raises(ValidationError, match="not permitted in production"):
        Settings(
            _env_file=None, app_env="production", dev_admin_enabled=True, dev_admin_token=TOKEN
        )
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(_env_file=None, dev_admin_enabled=True, dev_admin_token="weak")


def test_store_isolation_on_all_surfaces(client, database_url):
    assert client.get(f"/api/catalog/products/{OTHER_PRODUCT}").status_code == 404
    assert client.get(f"/api/catalog/variants/{OTHER_VARIANT}").status_code == 404
    assert (
        client.patch(f"/api/catalog/products/{OTHER_PRODUCT}", json={"title": "Attack"}).status_code
        == 404
    )
    assert (
        client.patch(f"/api/catalog/variants/{OTHER_VARIANT}", json={"stock": 99}).status_code
        == 404
    )
    results = client.get("/api/catalog/products?q=Isolation&include_archived=true").json()["data"]
    assert results["total"] == 0
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
        dev_store_id="isolation-store",
    )
    with TestClient(create_app(settings)) as other:
        other.headers["Authorization"] = f"Bearer {TOKEN}"
        assert other.get("/api/catalog/products").json()["data"]["total"] == 1
        assert other.get(f"/api/catalog/products/{PRODUCT}").status_code == 404
        assert other.get("/api/policies").json()["data"][0]["id"] == "isolation-store-delivery"


@pytest.mark.parametrize(
    "payload",
    [
        {"stock": -1},
        {"stock": 1.5},
        {"stock": True},
        {"stock": "2"},
        {"unit_price_minor": -1},
        {"unit_price_minor": 2.5},
        {"unit_price_minor": True},
        {"unit_price_minor": 2_000_000_001},
        {"stock": 1_000_001},
        {"sku": ""},
        {"sku": "lower case invalid"},
        {"stock": None},
        {},
        {"store_id": "isolation-store"},
        {"stock": 5, "unknown": "value"},
    ],
)
def test_variant_validation(client, payload):
    response = client.patch(f"/api/catalog/variants/{VARIANT}", json=payload)
    assert response.status_code == 422
    assert response.json()["error_code"] == "INVALID_INPUT"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": None},
        {"title": "   "},
        {"category": ""},
        {"description": ""},
        {"store_id": "isolation-store"},
    ],
)
def test_product_validation(client, payload):
    assert client.patch(f"/api/catalog/products/{PRODUCT}", json=payload).status_code == 422


def test_precision_persistence_and_seed_does_not_reset_edits(client, database_url):
    result = client.patch(
        f"/api/catalog/variants/{VARIANT}", json={"unit_price_minor": 123457, "stock": 19}
    )
    assert result.status_code == 200
    assert result.json()["data"]["unit_price_minor"] == 123457
    assert (
        client.patch(f"/api/catalog/products/{PRODUCT}", json={"title": "Edited title"}).status_code
        == 200
    )
    assert seed(database_url, ROOT / "data" / "demo") == {
        "stores": 0,
        "products": 0,
        "variants": 0,
        "policies": 0,
    }
    settings = Settings(
        _env_file=None,
        database_url=database_url,
        app_env="test",
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
    )
    with TestClient(create_app(settings)) as restarted:
        restarted.headers["Authorization"] = f"Bearer {TOKEN}"
        assert restarted.get(f"/api/catalog/variants/{VARIANT}").json()["data"]["stock"] == 19
        assert (
            restarted.get(f"/api/catalog/products/{PRODUCT}").json()["data"]["title"]
            == "Edited title"
        )


def test_duplicate_sku_is_atomic(client):
    payload = {
        "title": "New product",
        "description": "New description",
        "category": "kurta",
        "variants": [
            {
                "sku": "UNIQUE-001",
                "size": "S",
                "color": "Black",
                "unit_price_minor": 123456,
                "stock": 1,
            },
            {
                "sku": "KUR-001-M-BLACK",
                "size": "M",
                "color": "Black",
                "unit_price_minor": 123456,
                "stock": 1,
            },
        ],
    }
    assert client.post("/api/catalog/products", json=payload).status_code == 409
    assert client.get("/api/catalog/products?include_archived=true").json()["data"]["total"] == 18
    payload["variants"][1]["sku"] = "UNIQUE-002"
    response = client.post("/api/catalog/products", json=payload)
    assert response.status_code == 201
    assert len(response.json()["data"]["variants"]) == 2
    assert response.json()["data"]["variants"][0]["unit_price_minor"] == 123456


def test_archive_live_variant_lookup_and_catalog_search(client):
    assert client.get("/api/catalog/products?q=KUR-001-M-BLACK").json()["data"]["total"] == 1
    assert client.get("/api/catalog/products?q=%25").json()["data"]["total"] == 0
    assert client.get("/api/catalog/products?q=%27%20OR%201%3D1").json()["data"]["total"] == 0
    result = client.get("/api/catalog/products?limit=3&offset=3").json()["data"]
    assert len(result["items"]) == 3
    assert result["total"] == 17
    assert client.get("/api/catalog/products?limit=101").status_code == 422
    assert (
        client.patch(f"/api/catalog/products/{PRODUCT}", json={"active": False}).status_code == 200
    )
    assert client.get(f"/api/catalog/variants/{VARIANT}").status_code == 404
    assert client.get("/api/catalog/products").json()["data"]["total"] == 16
    assert (
        client.patch(f"/api/catalog/products/{PRODUCT}", json={"active": True}).status_code == 200
    )
    assert client.get(f"/api/catalog/variants/{VARIANT}").status_code == 200


def test_database_constraints_and_conversation_foundation(database_url):
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            record = db.scalar(select(Variant).where(Variant.id == VARIANT))
            record.stock = -1
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
            record = db.scalar(select(Variant).where(Variant.id == VARIANT))
            record.store_id = "isolation-store"
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
            customer = Customer(
                id="test-customer",
                store_id="demo-clothing",
                channel="whatsapp",
                channel_identity="fictional-test-identity",
            )
            db.add(customer)
            db.flush()
            db.add(
                Conversation(
                    id="test-conversation",
                    store_id="demo-clothing",
                    customer_id=customer.id,
                    channel="whatsapp",
                    mode="bot",
                    state="browsing",
                )
            )
            db.flush()
            db.add(
                Message(
                    id="test-message",
                    store_id="demo-clothing",
                    conversation_id="test-conversation",
                    channel="whatsapp",
                    provider_message_id="provider-test-1",
                    direction="inbound",
                    text="fictional test message",
                )
            )
            db.commit()
            db.add(
                Message(
                    id="test-duplicate",
                    store_id="demo-clothing",
                    conversation_id="test-conversation",
                    channel="whatsapp",
                    provider_message_id="provider-test-1",
                    direction="inbound",
                    text="duplicate",
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
            db.add(
                Conversation(
                    id="cross-store-conversation",
                    store_id="isolation-store",
                    customer_id="test-customer",
                    channel="whatsapp",
                    mode="bot",
                    state="browsing",
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        engine.dispose()


def test_migrations_match_models_and_roundtrip(database_url):
    config = Config(str(API / "alembic.ini"))
    command.check(config)
    engine = make_engine(database_url)
    try:
        assert set(inspect(engine).get_table_names()) >= set(Base.metadata.tables)
    finally:
        engine.dispose()
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    assert seed(database_url, ROOT / "data" / "demo")["products"] == 19


@pytest.mark.parametrize("name", ["Rang Demo Clothing", "My Custom Shop"])
def test_store_name_migration_updates_only_the_original_default(database_url, name):
    config = Config(str(API / "alembic.ini"))
    command.downgrade(config, "0003_web_chat")
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            db.get(Store, "demo-clothing").name = name
            other = db.get(Store, "isolation-store")
            other.name = "Rang Demo Clothing"
            db.commit()
        command.upgrade(config, "head")
        with Session(engine) as db:
            assert db.get(Store, "demo-clothing").name == (
                "Rang Clothing" if name == "Rang Demo Clothing" else name
            )
            assert db.get(Store, "isolation-store").name == "Rang Demo Clothing"
            assert db.get(Variant, VARIANT).unit_price_minor == 249950
        command.downgrade(config, "0003_web_chat")
        with Session(engine) as db:
            assert db.get(Store, "demo-clothing").name != "Rang Demo Clothing"
    finally:
        engine.dispose()


@pytest.mark.parametrize("custom", [False, True])
@pytest.mark.parametrize("topic", ["delivery", "cod", "exchange", "returns", "care", "sizes"])
def test_policy_copy_migration_preserves_custom_text_and_versions(database_url, custom, topic):
    originals = runpy.run_path(str(API / "migrations" / "versions" / "0005_policy_copy.py"))[
        "POLICIES"
    ]
    policy_id = f"demo-clothing-{topic}"
    # 0006 updates the unchanged COD copy again once checkout exists.
    upgraded = 9 if topic == "cod" else 8
    config = Config(str(API / "alembic.ini"))
    command.downgrade(config, "0004_store_name")
    engine = make_engine(database_url)
    try:
        with Session(engine) as db:
            policy = db.get(Policy, policy_id)
            expected = policy.content
            assert policy.version == 1
            original = "Seller's custom policy" if custom else originals[topic]
            policy.content, policy.version = original, 7
            other = db.get(Policy, "isolation-store-delivery")
            other.content = original
            db.commit()
        command.upgrade(config, "head")
        with Session(engine) as db:
            policy = db.get(Policy, policy_id)
            assert policy.content == (original if custom else expected)
            assert policy.version == (7 if custom else upgraded)
            assert db.get(Policy, "isolation-store-delivery").content == original
        command.downgrade(config, "0004_store_name")
        with Session(engine) as db:
            policy = db.get(Policy, policy_id)
            assert policy.content == (original if custom else expected)
            assert policy.version == (7 if custom else upgraded)
        command.upgrade(config, "head")
        with Session(engine) as db:
            assert db.get(Policy, policy_id).version == (7 if custom else upgraded)
    finally:
        engine.dispose()


def test_missing_database_schema_is_not_healthy(tmp_path):
    settings = Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'empty.db'}")
    with TestClient(create_app(settings)) as client:
        response = client.get("/health")
        assert response.status_code == 503
        assert response.json()["error_code"] == "DATABASE_UNAVAILABLE"


def test_cors_allows_only_configured_origin(client):
    response = client.options(
        "/api/store",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    response = client.options(
        "/api/store",
        headers={
            "Origin": "https://untrusted.invalid",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in response.headers
