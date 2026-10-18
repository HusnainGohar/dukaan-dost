import base64
import hashlib
import json
import re
import time
from uuid import uuid4

import pytest
from conftest import TOKEN
from dukaan_api.assistant import PROMPT_VERSION, Answer, AssistantFailure, Plan
from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.knowledge import Retriever, checked, nearest, sync
from dukaan_api.main import create_app
from dukaan_api.models import KnowledgeChunk, Product
from dukaan_api.n8n_engine import N8nEngine, sign, verify
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException
from test_web_chat import FakeModel, send, start

SELLER = {"Authorization": f"Bearer {TOKEN}"}
TOOL_KEY = "tool-key-for-tests-only-not-real-0000000"
N8N_SECRET = "n8n-secret-for-tests-only-not-real-00000"


class FakeEmbedder:
    """Bag-of-words hashing: shared words give similar vectors, deterministically."""

    model = "fake-embedding"
    dimensions = 512

    def __init__(self):
        self.calls = []
        self.failure = None

    def embed(self, texts):
        if self.failure:
            raise AssistantFailure(self.failure)
        self.calls.append(texts)
        vectors = []
        for text in texts:
            vector = [0.0] * self.dimensions
            for word in re.findall(r"[a-z]+", text.lower().split("query:")[-1]):
                vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % self.dimensions] += 1
            vector[0] += 0.01
            vectors.append(vector)
        return checked(vectors, len(texts), self.dimensions)


def settings(database_url, **extra):
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        storefront_enabled=True,
        chat_enabled=True,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
        **extra,
    )


def chunks(db, store="demo-clothing"):
    return {
        (c.source_type, c.source_id): c
        for c in db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.store_id == store))
    }


def test_sync_embeds_only_changed_store_text_without_prices(database_url):
    engine = make_engine(database_url)
    embedder = FakeEmbedder()
    try:
        with Session(engine) as db:
            created = sync(db, "demo-clothing", embedder)
            rows = chunks(db)
            assert created == len(rows) > 6
            assert ("product", "classic-black-kurta") in rows
            assert ("product", "archived-kurta") not in rows
            assert not chunks(db, "isolation-store")
            kurta = rows[("product", "classic-black-kurta")]
            assert kurta.dimensions == 512 and len(kurta.embedding) == 512
            assert "PKR" not in kurta.content and "2499" not in kurta.content
            assert sync(db, "demo-clothing", embedder) == 0
            product = db.get(Product, "classic-black-kurta")
            product.variants[0].unit_price_minor += 100
            db.commit()
            assert sync(db, "demo-clothing", embedder) == 0
            product = db.get(Product, "classic-black-kurta")
            product.description += " Naya kapra."
            db.commit()
            assert sync(db, "demo-clothing", embedder) == 1
            product = db.get(Product, "classic-black-kurta")
            product.active = False
            db.commit()
            assert sync(db, "demo-clothing", embedder) == 0
            assert ("product", "classic-black-kurta") not in chunks(db)
    finally:
        engine.dispose()


def test_vector_search_ranks_related_text_and_stays_in_store(database_url):
    engine = make_engine(database_url)
    embedder = FakeEmbedder()
    try:
        with Session(engine) as db:
            sync(db, "demo-clothing", embedder)
            sync(db, "isolation-store", embedder)
            vector = embedder.embed(["Query: exchange"])[0]
            assert nearest(db, "demo-clothing", embedder, vector, "policy", 1) == ["exchange"]
            retriever = Retriever(embedder)
            products, policies = retriever.candidates(
                db, "demo-clothing", [{"role": "user", "content": "black kurta chahiye"}]
            )
            ids = [p.id for p in products]
            assert 0 < len(ids) <= 5 and ids[0] == "classic-black-kurta"
            assert all(p.store_id == "demo-clothing" for p in products + policies)
            assert len(policies) <= 3
    finally:
        engine.dispose()


def test_embedding_vectors_are_validated():
    with pytest.raises(AssistantFailure, match="EMBEDDING_RESPONSE_INVALID"):
        checked([[0.0, 0.0]], 1, 2)
    with pytest.raises(AssistantFailure):
        checked([[1.0]], 1, 2)
    with pytest.raises(AssistantFailure):
        checked([[1.0, float("nan")]], 1, 2)
    assert checked([[3.0, 4.0]], 1, 2) == [[0.6, 0.8]]


@pytest.fixture
def vector_chat(database_url):
    config = settings(database_url, chat_retrieval="vector")
    app = create_app(config)
    model, embedder = FakeModel(), FakeEmbedder()
    app.state.chat_model = model
    app.state.chat_retrieval = Retriever(embedder)
    with TestClient(app) as client:
        yield client, model, embedder


def test_vector_mode_gives_planner_only_retrieved_candidates(vector_chat):
    client, model, _ = vector_chat
    headers = start(client)
    data = send(client, headers, "Classic black kurta ki price?").json()["data"]
    assert data["turns"][0]["prompt_version"] == f"{PROMPT_VERSION}+vector"
    assert data["turns"][0]["evidence"][0]["id"] == "classic-black-kurta"
    menu = json.loads(model.calls[0][0][0]["content"].split("Menu: ")[1])
    assert 0 < len(menu["products"]) <= 5 and len(menu["policy_topics"]) <= 3
    schema = model.calls[0][1].model_json_schema()
    assert set(schema["properties"]["product_ids"]["items"]["enum"]) == {
        p["id"] for p in menu["products"]
    }


def test_vector_mode_rejects_products_outside_candidates(vector_chat):
    client, model, _ = vector_chat
    model.ids = ["isolation-only-shirt"]
    response = send(client, start(client))
    assert response.json()["error_code"] == "MODEL_TOOL_SELECTION_INVALID"


def test_embedding_failure_is_visible_not_silent(vector_chat):
    client, model, embedder = vector_chat
    embedder.failure = "EMBEDDING_UNAVAILABLE"
    response = send(client, start(client))
    assert response.status_code == 503
    assert response.json()["error_code"] == "EMBEDDING_UNAVAILABLE"
    assert model.calls == []


def test_signed_state_rejects_tampering_kind_and_expiry():
    token = sign(TOOL_KEY, {"kind": "state", "exp": int(time.time()) + 60, "store": "a"})
    assert verify(TOOL_KEY, token, "state")["store"] == "a"
    body, mac = token.split(".")
    forged = sign("x" * 40, {"kind": "state", "exp": int(time.time()) + 60, "store": "b"})
    for bad in [forged, f"{forged.split('.')[0]}.{mac}", body, None, token + "x"]:
        with pytest.raises(HTTPException) as failure:
            verify(TOOL_KEY, bad, "state")
        assert failure.value.detail == "N8N_STATE_INVALID"
    with pytest.raises(HTTPException):
        verify(TOOL_KEY, token, "result")
    expired = sign(TOOL_KEY, {"kind": "state", "exp": int(time.time()) - 1})
    with pytest.raises(HTTPException) as failure:
        verify(TOOL_KEY, expired, "state")
    assert failure.value.detail == "N8N_STATE_EXPIRED"


def test_n8n_settings_require_distinct_long_secrets():
    base = {"_env_file": None, "chat_engine": "n8n", "n8n_assistant_url": "http://127.0.0.1:5678/x"}
    with pytest.raises(ValidationError):
        Settings(**base, n8n_assistant_secret="short", n8n_tool_key=TOOL_KEY)
    with pytest.raises(ValidationError):
        Settings(**base, n8n_assistant_secret=TOOL_KEY, n8n_tool_key=TOOL_KEY)
    with pytest.raises(ValidationError):
        Settings(**{**base, "n8n_assistant_url": "file:///x"}, n8n_tool_key=TOOL_KEY)
    assert Settings(**base, n8n_assistant_secret=N8N_SECRET, n8n_tool_key=TOOL_KEY)


class FakeN8n(N8nEngine):
    """Runs the exported workflow's logic: step, model, step, model, step."""

    def __init__(self, config, model):
        super().__init__(config)
        self.model = model
        self.client = None
        self.steps = []
        self.tamper = None

    def call(self, state):
        assert self.config.n8n_assistant_secret.get_secret_value() == N8N_SECRET
        body = {"state": state}
        for _ in range(3):
            if self.tamper:
                body = self.tamper(body)
            response = TestClient(self.client.app).post("/api/assistant/n8n/step", json=body)
            self.steps.append(response)
            if response.status_code != 200:
                raise AssistantFailure("N8N_HTTP_ERROR")
            output = response.json()
            if output["done"]:
                return output["result"]
            request = output["ollama"]
            assert request["model"] == self.config.ollama_model and request["stream"] is False
            schema = Plan if "action" in request["format"]["properties"] else Answer
            reply = self.model.complete(request["messages"], schema)
            body = {
                "state": output["state"],
                "ollama_response": {
                    "done": True,
                    "done_reason": "stop",
                    "message": {"role": "assistant", "content": reply.model_dump_json()},
                },
            }
        raise AssertionError("workflow did not finish")


@pytest.fixture
def n8n_chat(database_url):
    config = settings(
        database_url,
        chat_engine="n8n",
        n8n_assistant_url="http://127.0.0.1:5678/webhook/dukaan-assistant",
        n8n_assistant_secret=N8N_SECRET,
        n8n_tool_key=TOOL_KEY,
    )
    app = create_app(config)
    model = FakeModel()
    n8n = FakeN8n(config, model)
    app.state.chat_n8n = n8n
    with TestClient(app) as client:
        n8n.client = client
        yield client, model, n8n


def test_n8n_engine_completes_turn_with_backend_validated_facts(n8n_chat):
    client, model, n8n = n8n_chat
    data = send(client, start(client)).json()["data"]
    assert data["turns"][0]["state"] == "complete"
    assert data["turns"][0]["prompt_version"] == f"{PROMPT_VERSION}+n8n"
    assert data["turns"][0]["evidence"] == [
        {"type": "product", "id": "classic-black-kurta", "version": "live"}
    ]
    assert "PKR 2499.50" in data["messages"][-1]["text"]
    assert len(n8n.steps) == 3 and len(model.calls) == 2
    facts = json.loads(model.calls[-1][0][-1]["content"].split("Facts: ")[1])
    assert facts[0]["variants"][0]["price_PKR"]


def test_n8n_cannot_select_unknown_products_or_replay_finished_turns(n8n_chat):
    client, model, n8n = n8n_chat
    model.ids = ["isolation-only-shirt"]
    response = send(client, start(client))
    # The backend parses n8n-relayed plans against the candidate-constrained schema.
    assert response.json()["error_code"] == "MODEL_RESPONSE_INVALID"
    model.ids = ["classic-black-kurta"]
    headers = start(client)
    assert send(client, headers).status_code == 200
    first_state = n8n.steps[-3].request.content
    replay = TestClient(client.app).post(
        "/api/assistant/n8n/step", content=first_state, headers={"content-type": "application/json"}
    )
    assert replay.status_code == 409
    assert replay.json()["error_code"] == "N8N_TURN_NOT_PROCESSING"


def test_n8n_tampered_state_or_store_switch_fails_closed(n8n_chat):
    client, model, n8n = n8n_chat

    def switch_store(body):
        data = json.loads(base64.urlsafe_b64decode(body["state"].split(".")[0] + "=="))
        data["store"] = "isolation-store"
        payload = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
        return {**body, "state": payload.rstrip("=") + "." + body["state"].split(".")[1]}

    n8n.tamper = switch_store
    response = send(client, start(client))
    assert response.status_code == 503
    assert response.json()["error_code"] == "N8N_HTTP_ERROR"
    assert n8n.steps[-1].json()["error_code"] == "N8N_STATE_INVALID"
    assert model.calls == []


def test_n8n_result_must_be_signed_for_this_turn(n8n_chat):
    client, _, n8n = n8n_chat
    forged = sign(
        TOOL_KEY,
        {
            "kind": "result",
            "turn": str(uuid4()),
            "exp": int(time.time()) + 60,
            "reply": "x",
            "evidence": [],
            "handover": False,
        },
    )
    n8n.call = lambda state: forged
    assert send(client, start(client)).json()["error_code"] == "N8N_RESPONSE_INVALID"
    n8n.call = lambda state: "not-a-token"
    response = send(client, start(client))
    assert response.json()["error_code"] == "N8N_RESPONSE_INVALID"


def test_step_endpoint_absent_in_backend_mode(client):
    assert client.post("/api/assistant/n8n/step", json={"state": "x"}).status_code == 404
