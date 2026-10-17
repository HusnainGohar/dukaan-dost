import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest
from conftest import TOKEN
from dukaan_api.assistant import (
    ORDER_ASK,
    PROMPT_VERSION,
    Answer,
    AssistantFailure,
    Ollama,
    Plan,
    order_details,
    respond,
)
from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.main import create_app
from dukaan_api.models import WebSession, WebTurn
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


class FakeModel:
    def __init__(self):
        self.action = "products"
        self.ids = ["classic-black-kurta"]
        self.calls = []
        self.failure = None
        self.hook = None

    def complete(self, messages, schema):
        self.calls.append((messages, schema))
        if self.failure:
            raise AssistantFailure(self.failure)
        if self.hook:
            self.hook()
        if issubclass(schema, Plan):
            return Plan(action=self.action, product_ids=self.ids, policy_topics=["exchange"])
        return Answer(reply="Classic Black Cotton Kurta ki price PKR 2499.50 hai.")


@pytest.fixture
def chat(database_url):
    config = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        storefront_enabled=True,
        chat_enabled=True,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
    )
    app = create_app(config)
    model = FakeModel()
    app.state.chat_model = model
    with TestClient(app) as client:
        yield client, model, config


def start(client):
    response = client.post("/api/shop/chat/sessions")
    assert response.status_code == 201
    return {"X-Chat-Token": response.json()["data"]["token"]}


def send(client, headers, text="Classic black kurta M black ki price?", request_id=None):
    return client.post(
        "/api/shop/chat/messages",
        headers=headers,
        json={"request_id": request_id or str(uuid4()), "text": text},
    )


def test_private_sessions_idempotence_history_and_seller_visibility(chat):
    client, model, _ = chat
    headers = start(client)
    other = start(client)
    request_id = str(uuid4())
    response = send(client, headers, request_id=request_id)
    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["messages"]) == 2
    assert data["turns"][0]["model_name"] == "qwen3:1.7b"
    assert data["turns"][0]["prompt_version"] == PROMPT_VERSION
    assert data["turns"][0]["evidence"] == [
        {"type": "product", "id": "classic-black-kurta", "version": "live"}
    ]
    assert send(client, headers, request_id=request_id).json()["data"] == data
    assert len(model.calls) == 2
    assert send(client, headers, "Different", request_id).status_code == 409
    assert client.get("/api/shop/chat", headers=other).json()["data"]["messages"] == []
    assert client.get("/api/shop/chat").status_code == 401
    assert client.get("/api/shop/chat", headers={"X-Chat-Token": TOKEN}).status_code == 401
    assert client.get("/api/conversations").status_code == 401
    seller = {"Authorization": f"Bearer {TOKEN}"}
    inbox = client.get(f"/api/conversations/{data['conversation_id']}", headers=seller)
    assert inbox.json()["data"]["conversation"]["channel"] == "web"
    assert len(inbox.json()["data"]["messages"]) == 2
    send(client, headers, "Iska L size?")
    assert model.calls[2][0][-2]["role"] == "assistant"
    assert model.calls[2][0][-1]["content"] == "Iska L size?"


def test_model_failure_is_persisted_and_retry_does_not_duplicate(chat):
    client, model, _ = chat
    headers = start(client)
    request_id = str(uuid4())
    model.failure = "MODEL_UNAVAILABLE"
    response = send(client, headers, request_id=request_id)
    assert response.status_code == 503
    assert response.json()["error_code"] == "MODEL_UNAVAILABLE"
    data = client.get("/api/shop/chat", headers=headers).json()["data"]
    assert len(data["messages"]) == 1
    assert data["turns"][0]["state"] == "failed"
    assert send(client, headers, "another request").json()["error_code"] == "CHAT_REPLY_PENDING"
    model.failure = None
    assert send(client, headers, request_id=request_id).status_code == 200
    data = client.get("/api/shop/chat", headers=headers).json()["data"]
    assert len(data["messages"]) == 2
    assert data["turns"][0]["state"] == "complete"


@pytest.mark.parametrize("action", ["handover", "orders", "clarify"])
def test_explicit_routing_paths_are_not_generated_fake_answers(chat, action):
    client, model, _ = chat
    model.action = action
    headers = start(client)
    response = send(client, headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert len(model.calls) == 1
    assert data["turns"][0]["evidence"] == []
    if action == "handover":
        assert data["mode"] == "human"
        assert send(client, headers, "Aur ek baat").status_code == 200
        assert len(model.calls) == 1
        seller = {"Authorization": f"Bearer {TOKEN}"}
        assert (
            client.patch(
                f"/api/conversations/{data['conversation_id']}/mode",
                headers=seller,
                json={"mode": "bot"},
            ).status_code
            == 200
        )
    if action == "orders":
        assert "Track order" in data["messages"][-1]["text"]


@pytest.mark.parametrize("identifier", ["isolation-only-shirt", "archived-kurta", "invented"])
def test_model_cannot_select_other_store_archived_or_unknown_products(chat, identifier):
    client, model, _ = chat
    model.ids = [identifier]
    response = send(client, start(client))
    assert response.status_code == 503
    assert response.json()["error_code"] == "MODEL_TOOL_SELECTION_INVALID"
    menu = model.calls[0][0][0]["content"]
    assert "Isolation Store Only" not in menu
    assert "Archived Festive" not in menu
    assert len(model.calls) == 1


def test_planner_schema_limits_choices_to_current_store(chat):
    client, model, _ = chat
    send(client, start(client))
    schema = model.calls[0][1].model_json_schema()
    products = schema["properties"]["product_ids"]["items"]["enum"]
    assert "classic-black-kurta" in products
    assert not {"isolation-only-shirt", "archived-kurta"} & set(products)
    assert "exchange" in schema["properties"]["policy_topics"]["items"]["enum"]
    with pytest.raises(ValueError):
        model.calls[0][1](action="products", product_ids=["m-black"], policy_topics=[])


def test_answer_schema_rejects_non_latin_script():
    assert Answer.model_json_schema()["properties"]["reply"]["pattern"]
    with pytest.raises(ValueError):
        Answer(reply="\u0627\u06cc\u06a9\u0633\u0686\u06cc\u0646\u062c")
    assert Answer(reply="Exchange 7 din ke andar hota hai.\nShukriya!").reply


def test_product_and_policy_tools_read_current_store_facts(chat):
    client, model, _ = chat
    headers = start(client)
    seller = {"Authorization": f"Bearer {TOKEN}"}
    client.patch(
        "/api/catalog/variants/classic-black-kurta-m-black",
        headers=seller,
        json={"unit_price_minor": 253157, "stock": 0},
    )
    assert send(client, headers).status_code == 200
    facts = json.loads(model.calls[-1][0][-1]["content"].split("Facts: ")[1])
    assert any(v["price_PKR"] == "2531.57" and not v["available"] for v in facts[0]["variants"])
    model.action = "policies"
    data = send(client, headers, "Exchange policy?").json()["data"]
    assert any(
        t["evidence"] == [{"type": "policy", "id": "demo-clothing-exchange", "version": "1"}]
        for t in data["turns"]
    )


def test_expired_session_and_wrong_store_cannot_read_history(chat):
    client, _, config = chat
    headers = start(client)
    engine = make_engine(config.database_url)
    try:
        with Session(engine) as db:
            record = db.scalar(select(WebSession))
            assert record.token_hash == hashlib.sha256(headers["X-Chat-Token"].encode()).hexdigest()
            record.expires_at = int(time.time()) - 1
            db.commit()
        assert client.get("/api/shop/chat", headers=headers).status_code == 401
    finally:
        engine.dispose()
    headers = start(client)
    other_config = config.model_copy(update={"storefront_store_id": "isolation-store"})
    with TestClient(create_app(other_config)) as other:
        assert other.get("/api/shop/chat", headers=headers).status_code == 401


@pytest.mark.parametrize("resume", [False, True])
def test_takeover_during_generation_suppresses_reply_and_model_busy_is_explicit(chat, resume):
    client, model, _ = chat
    headers = start(client)
    entered, release = Event(), Event()

    def pause():
        entered.set()
        assert release.wait(10)

    model.hook = pause
    with ThreadPoolExecutor(1) as executor:
        task = executor.submit(send, client, headers)
        assert entered.wait(10)
        try:
            assert send(client, headers).json()["error_code"] == "CHAT_MODEL_BUSY"
            data = client.get("/api/shop/chat", headers=headers).json()["data"]
            client.patch(
                f"/api/conversations/{data['conversation_id']}/mode",
                headers={"Authorization": f"Bearer {TOKEN}"},
                json={"mode": "human"},
            )
            if resume:
                client.patch(
                    f"/api/conversations/{data['conversation_id']}/mode",
                    headers={"Authorization": f"Bearer {TOKEN}"},
                    json={"mode": "bot"},
                )
        finally:
            release.set()
        assert task.result().status_code == 200
    data = client.get("/api/shop/chat", headers=headers).json()["data"]
    assert len(data["messages"]) == 1
    assert data["mode"] == ("bot" if resume else "human")
    assert data["turns"][0]["state"] == "cancelled"
    assert send(client, headers, request_id=data["turns"][0]["request_id"]).status_code == 200
    assert len(model.calls) == 2


def test_ollama_rejects_context_before_silent_truncation():
    model = Ollama(Settings(_env_file=None))
    with pytest.raises(AssistantFailure) as failure:
        model.complete([{"role": "user", "content": "x" * 14001}], Answer)
    assert failure.value.code == "CHAT_CONTEXT_LIMIT"


@pytest.mark.parametrize(
    "payload",
    [
        {"request_id": str(uuid4()), "text": " "},
        {"request_id": "not-uuid", "text": "hello"},
        {"request_id": str(uuid4()), "text": "x" * 1001},
        {"request_id": str(uuid4()), "text": "hello", "store_id": "isolation-store"},
    ],
)
def test_chat_input_is_bounded_and_cannot_assign_store(chat, payload):
    client, _, _ = chat
    assert (
        client.post("/api/shop/chat/messages", headers=start(client), json=payload).status_code
        == 422
    )


def test_chat_disabled_by_default(database_url):
    with TestClient(
        create_app(Settings(_env_file=None, database_url=database_url, dev_admin_enabled=False))
    ) as client:
        assert client.get("/api/shop/chat/status").json()["data"]["enabled"] is False
        assert client.post("/api/shop/chat/sessions").json()["error_code"] == "CHAT_DISABLED"


def test_seller_reply_requires_takeover_and_is_idempotent(chat):
    client, _, _ = chat
    headers = start(client)
    view = send(client, headers).json()["data"]
    route = f"/api/conversations/{view['conversation_id']}"
    payload = {"request_id": str(uuid4()), "text": "Seller ka asal jawab"}
    assert client.post(f"{route}/reply", json=payload).status_code == 401
    seller = {"Authorization": f"Bearer {TOKEN}"}
    assert client.post(f"{route}/reply", json=payload, headers=seller).status_code == 409
    client.patch(f"{route}/mode", json={"mode": "human"}, headers=seller)
    response = client.post(f"{route}/reply", json=payload, headers=seller)
    assert response.status_code == 200
    assert (
        client.post(f"{route}/reply", json=payload, headers=seller).json()["data"]
        == response.json()["data"]
    )
    payload["text"] = "Different reply"
    assert client.post(f"{route}/reply", json=payload, headers=seller).status_code == 409
    data = client.get("/api/shop/chat", headers=headers).json()["data"]
    assert data["messages"][-1]["text"] == "Seller ka asal jawab"
    assert data["messages"][-1]["author"] == "seller"


def test_saved_response_survives_application_restart(chat):
    client, _, config = chat
    headers = start(client)
    request_id = str(uuid4())
    saved = send(client, headers, request_id=request_id).json()["data"]
    app = create_app(config)
    model = FakeModel()
    app.state.chat_model = model
    with TestClient(app) as restarted:
        assert restarted.get("/api/shop/chat", headers=headers).json()["data"] == saved
        assert send(restarted, headers, request_id=request_id).json()["data"] == saved
    assert model.calls == []


def test_session_accepts_exactly_40_turns(chat):
    client, model, _ = chat
    headers = start(client)
    model.action = "handover"
    assert send(client, headers).status_code == 200
    for _ in range(39):
        assert send(client, headers).status_code == 200
    response = send(client, headers)
    assert response.status_code == 409
    assert response.json()["error_code"] == "CHAT_SESSION_LIMIT"
    assert len(client.get("/api/shop/chat", headers=headers).json()["data"]["turns"]) == 40
    assert len(model.calls) == 1


def test_interrupted_processing_can_retry_only_after_lease_expires(chat):
    client, model, config = chat
    headers = start(client)
    request_id = str(uuid4())
    model.failure = "MODEL_UNAVAILABLE"
    assert send(client, headers, request_id=request_id).status_code == 503
    engine = make_engine(config.database_url)
    try:
        with Session(engine) as db:
            db.scalar(select(WebTurn)).state = "processing"
            db.scalar(select(WebSession)).busy_until = int(time.time()) + 600
            db.commit()
        assert (
            send(client, headers, request_id=request_id).json()["error_code"]
            == "CHAT_CONVERSATION_BUSY"
        )
        with Session(engine) as db:
            db.scalar(select(WebSession)).busy_until = int(time.time()) - 1
            db.commit()
        model.failure = None
        recovered = send(client, headers, request_id=request_id)
        assert recovered.status_code == 200
        assert len(recovered.json()["data"]["messages"]) == 2
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "payload,code",
    [
        ({}, "MODEL_RESPONSE_INCOMPLETE"),
        ([], "MODEL_RESPONSE_INVALID"),
        ({"done": True, "done_reason": "length"}, "MODEL_RESPONSE_INCOMPLETE"),
        (
            {"done": True, "done_reason": "stop", "message": {"content": "{}"}},
            "MODEL_RESPONSE_INVALID",
        ),
        (
            {"done": True, "done_reason": "stop", "message": {"content": '{"reply":"<think>bad"}'}},
            "MODEL_RESPONSE_INVALID",
        ),
    ],
)
def test_ollama_rejects_invalid_or_truncated_output(payload, code):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def read(self, _limit):
            return json.dumps(payload).encode()

    class Opener:
        def open(self, *_args, **_kwargs):
            return Response()

    model = Ollama(Settings(_env_file=None))
    model.opener = Opener()
    with pytest.raises(AssistantFailure) as failure:
        model.complete([], Answer)
    assert failure.value.code == code


ORDER_CUSTOMER = {
    "name": "Ayesha Khan",
    "phone": "+92 300-1234567",
    "address": "House 12, Street 4, Model Town",
    "city": "Lahore",
    "notes": "Call before delivery",
}


def place_order(client):
    items = [{"variant_id": "classic-black-kurta-m-black", "quantity": 2}]
    total = client.post("/api/shop/cart/quote", json={"items": items}).json()["data"]
    response = client.post(
        "/api/shop/orders",
        json={
            "request_id": str(uuid4()),
            "items": items,
            "customer": ORDER_CUSTOMER,
            "accepted_total_minor": total["total_minor"],
            "accept_cod": True,
        },
    )
    assert response.status_code == 201
    return response.json()["data"]


def last_reply(response):
    assert response.status_code == 200
    data = response.json()["data"]
    return data["messages"][-1]["text"], data["turns"][-1]["evidence"]


def test_chat_order_lookup_is_verified_by_backend_without_private_fields(chat):
    client, model, _ = chat
    receipt = place_order(client)
    number = receipt["order_number"]
    headers = start(client)
    reply, evidence = last_reply(
        send(client, headers, f"{number.lower()} ka status? number 0300-1234567")
    )
    assert model.calls == []
    assert number in reply and "Placed" in reply
    assert "Classic Black Cotton Kurta (M / Black) x2" in reply
    total = receipt["total_minor"]
    assert f"PKR {total // 100}.{total % 100:02}" in reply
    assert "seller ki updates" in reply
    for private in ["Ayesha", "Model Town", "Lahore", "03001234567", "Call before"]:
        assert private not in reply
    assert evidence == [{"type": "order", "id": number, "version": "placed"}]


def test_chat_order_lookup_collects_number_and_mobile_across_turns(chat):
    client, model, _ = chat
    number = place_order(client)["order_number"]
    headers = start(client)
    model.action = "orders"
    reply, evidence = last_reply(send(client, headers, "Mera order kahan hai?"))
    assert "order number" in reply and "Track order" in reply and evidence == []
    assert len(model.calls) == 1
    reply, _ = last_reply(send(client, headers, f"Ye raha {number}"))
    assert "checkout wala mobile number" in reply
    reply, evidence = last_reply(send(client, headers, "+92 300 1234567"))
    assert len(model.calls) == 1
    assert "Placed" in reply and evidence[0]["type"] == "order"
    model.action = "orders"
    reply, _ = last_reply(send(client, headers, "Status dobara check karein"))
    assert len(model.calls) == 2 and number in reply


def test_chat_order_lookup_hides_mismatch_and_shares_tracking_limit(chat):
    client, model, _ = chat
    number = place_order(client)["order_number"]
    headers = start(client)
    wrong, _ = last_reply(send(client, headers, f"{number} 03011234567"))
    unknown, _ = last_reply(send(client, headers, "DD-ZZZZZZZZ 03001234567"))
    assert wrong == unknown and "nahi mila" in wrong
    for _ in range(3):
        last_reply(send(client, headers, f"{number} 03011234567"))
    blocked, evidence = last_reply(send(client, headers, f"{number} 03001234567"))
    assert "15 minute" in blocked and evidence == []
    track = client.post(
        "/api/shop/orders/track", json={"order_number": number, "phone": "03001234567"}
    )
    assert track.status_code == 429
    assert model.calls == []


def test_chat_order_lookup_is_scoped_to_server_store(chat):
    client, model, config = chat
    number = place_order(client)["order_number"]
    engine = make_engine(config.database_url)
    try:
        with Session(engine) as db:
            reply, evidence, handover = respond(
                db, "isolation-store", [{"role": "user", "content": f"{number} 03001234567"}], model
            )
    finally:
        engine.dispose()
    assert "nahi mila" in reply and evidence == [] and handover is False


def test_order_details_extraction_ignores_unrelated_numbers():
    assert order_details([{"role": "user", "content": "Price 2499 hai? 12345678901"}]) == (
        None,
        None,
        False,
    )
    history = [
        {"role": "user", "content": "mera order kahan hai"},
        {"role": "assistant", "content": ORDER_ASK},
        {"role": "user", "content": "923001234567"},
    ]
    assert order_details(history) == (None, "03001234567", True)


def test_seller_inbox_shows_ai_sources_and_web_failures(chat):
    client, model, _ = chat
    headers = start(client)
    data = send(client, headers).json()["data"]
    seller = {"Authorization": f"Bearer {TOKEN}"}
    url = f"/api/conversations/{data['conversation_id']}"
    messages = client.get(url, headers=seller).json()["data"]["messages"]
    assert messages[0]["ai"] is None
    assert messages[1]["ai"] == {
        "model_name": "qwen3:1.7b",
        "prompt_version": PROMPT_VERSION,
        "evidence": [{"type": "product", "id": "classic-black-kurta", "version": "live"}],
    }
    model.failure = "MODEL_UNAVAILABLE"
    assert send(client, headers, "Aur kya hai?").status_code == 503
    failed = client.get(url, headers=seller).json()["data"]["messages"][-1]
    assert (failed["processing_state"], failed["error_code"]) == ("failed", "MODEL_UNAVAILABLE")
    assert failed["job_id"] is None and failed["ai"] is None
    client.patch(f"{url}/mode", headers=seller, json={"mode": "human"})
    reply = client.post(
        f"{url}/reply", headers=seller, json={"text": "Seller here", "request_id": str(uuid4())}
    )
    assert reply.status_code == 200
    last = client.get(url, headers=seller).json()["data"]["messages"][-1]
    assert last["text"] == "Seller here" and last["ai"] is None
