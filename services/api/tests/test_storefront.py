import pytest
from conftest import TOKEN
from dukaan_api.config import Settings
from dukaan_api.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError


@pytest.fixture
def shop(database_url):
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
        storefront_enabled=True,
    )
    with TestClient(create_app(settings)) as client:
        yield client


def test_public_browsing_needs_no_seller_token_and_uses_explicit_views(shop):
    assert shop.get("/api/shop/store").json()["data"]["name"] == "Rang Demo Clothing"
    response = shop.get("/api/shop/products?limit=100")
    assert response.status_code == 200
    body = response.json()
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"] == body["request_id"]
    assert body["status"] == "success"
    assert body["data"]["total"] == 17
    assert all(
        set(item) == {"id", "title", "description", "category", "variants"}
        for item in body["data"]["items"]
    )
    variants = [v for item in body["data"]["items"] for v in item["variants"]]
    assert all(set(v) == {"id", "size", "color", "unit_price_minor", "available"} for v in variants)
    assert any(v["available"] for v in variants)
    assert any(not v["available"] for v in variants)
    policies = shop.get("/api/shop/policies").json()["data"]
    assert len(policies) == 6
    assert all(policy["id"].startswith("demo-clothing-") for policy in policies)


def test_public_identity_is_server_owned_and_archives_are_never_exposed(shop):
    data = shop.get(
        "/api/shop/products?include_archived=true&store_id=isolation-store&limit=100"
    ).json()["data"]
    assert data["total"] == 17
    assert not any(p["id"] in {"archived-kurta", "isolation-only-shirt"} for p in data["items"])
    for product_id in ("archived-kurta", "isolation-only-shirt", "missing"):
        response = shop.get(f"/api/shop/products/{product_id}?store_id=isolation-store")
        assert response.status_code == 404
        assert response.json()["error_code"] == "PRODUCT_NOT_FOUND"
    assert shop.get("/api/shop/products?q=Isolation").json()["data"]["total"] == 0


def test_public_api_is_read_only_and_seller_surfaces_stay_private(shop):
    for path in ("/api/store", "/api/catalog/products", "/api/policies", "/api/conversations"):
        assert shop.get(path).status_code == 401
    assert (
        shop.patch(
            "/api/catalog/variants/classic-black-kurta-m-black", json={"stock": 999}
        ).status_code
        == 401
    )
    assert (
        shop.patch("/api/shop/products/classic-black-kurta", json={"title": "Changed"}).status_code
        == 405
    )
    assert shop.post("/api/shop/products", json={}).status_code == 405


def test_public_facts_follow_seller_edits_and_archiving(shop):
    headers = {"Authorization": f"Bearer {TOKEN}"}
    path = "/api/shop/products/classic-black-kurta"
    variant = "/api/catalog/variants/classic-black-kurta-m-black"
    assert (
        shop.patch(
            variant, headers=headers, json={"unit_price_minor": 253157, "stock": 0}
        ).status_code
        == 200
    )
    product = shop.get(path).json()["data"]
    selected = next(v for v in product["variants"] if v["id"] == "classic-black-kurta-m-black")
    assert selected["unit_price_minor"] == 253157
    assert selected["available"] is False
    assert shop.patch(variant, headers=headers, json={"stock": 3}).status_code == 200
    product = shop.get(path).json()["data"]
    assert next(v for v in product["variants"] if v["id"] == selected["id"])["available"] is True
    assert (
        shop.patch(
            "/api/catalog/products/classic-black-kurta", headers=headers, json={"active": False}
        ).status_code
        == 200
    )
    assert shop.get(path).status_code == 404
    results = shop.get("/api/shop/products?q=Classic Black").json()["data"]["items"]
    assert all(item["id"] != "classic-black-kurta" for item in results)


def test_pagination_and_literal_search(shop):
    first = shop.get("/api/shop/products").json()["data"]
    second = shop.get("/api/shop/products?offset=9").json()["data"]
    assert (first["limit"], first["offset"], first["total"]) == (9, 0, 17)
    assert len(first["items"]) == 9
    assert len(second["items"]) == 8
    assert {p["id"] for p in first["items"]}.isdisjoint({p["id"] for p in second["items"]})
    assert shop.get("/api/shop/products?offset=1000").json()["data"]["items"] == []
    assert shop.get("/api/shop/products?q=black").json()["data"]["total"] >= 2
    assert shop.get("/api/shop/products?q=black+kurta").json()["data"]["total"] == 2
    for query in ("%", "_", "no-such-product"):
        assert shop.get("/api/shop/products", params={"q": query}).json()["data"]["total"] == 0


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", f"q={'x' * 201}"])
def test_public_query_limits(shop, query):
    response = shop.get(f"/api/shop/products?{query}")
    assert response.status_code == 422
    assert response.json()["error_code"] == "INVALID_INPUT"


def test_storefront_defaults_off_and_does_not_require_admin(database_url):
    config = Settings(
        _env_file=None,
        database_url=database_url,
        dev_admin_enabled=False,
        storefront_enabled=False,
    )
    with TestClient(create_app(config)) as client:
        for path in (
            "/api/shop/store",
            "/api/shop/products",
            "/api/shop/products/classic-black-kurta",
            "/api/shop/policies",
        ):
            response = client.get(path)
            assert response.status_code == 503
            assert response.json()["error_code"] == "STOREFRONT_DISABLED"
    with TestClient(
        create_app(
            config.model_copy(
                update={
                    "storefront_enabled": True,
                    "dev_store_id": "isolation-store",
                }
            )
        )
    ) as client:
        assert client.get("/api/shop/products").json()["data"]["total"] == 17
        assert client.get("/api/store").json()["error_code"] == "SELLER_AUTH_NOT_CONFIGURED"
    with TestClient(
        create_app(
            config.model_copy(
                update={
                    "storefront_enabled": True,
                    "storefront_store_id": "isolation-store",
                }
            )
        )
    ) as client:
        assert client.get("/api/shop/products").json()["data"]["total"] == 1
        assert client.get("/api/shop/products/classic-black-kurta").status_code == 404
        assert (
            client.get("/api/shop/policies").json()["data"][0]["id"] == "isolation-store-delivery"
        )


def test_storefront_configuration_guards():
    with pytest.raises(ValidationError, match="not permitted in production"):
        Settings(
            _env_file=None, app_env="production", dev_admin_enabled=False, storefront_enabled=True
        )
    with pytest.raises(ValidationError, match="STOREFRONT_STORE_ID"):
        Settings(_env_file=None, storefront_store_id=" ")
