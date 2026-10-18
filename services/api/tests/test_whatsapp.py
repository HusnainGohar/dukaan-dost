import hashlib
import hmac
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import TOKEN
from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.delivery import DeliveryFailure
from dukaan_api.main import create_app
from dukaan_api.models import Conversation, DeliveryEvent, Message, WhatsAppJob, WorkerLease
from dukaan_api.worker import Worker
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

SECRET = "fictional-app-secret"
VERIFY = "fictional-verification-token-long-enough-000"


@pytest.fixture
def channel(database_url):
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        dev_admin_enabled=True,
        dev_admin_token=TOKEN,
        whatsapp_enabled=True,
        whatsapp_app_secret=SECRET,
        whatsapp_verify_token=VERIFY,
        whatsapp_phone_number_id="10001",
        whatsapp_business_account_id="20001",
        whatsapp_store_id="demo-clothing",
    )
    with TestClient(create_app(settings)) as client:
        client.headers["Authorization"] = f"Bearer {TOKEN}"
        yield client, settings


def payload(
    identifier="wamid.in-1",
    *,
    timestamp=None,
    phone="10001",
    account="20001",
    sender="923000000001",
    text="Black kurta hai?",
):
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": account,
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {"phone_number_id": phone},
                            "messages": [
                                {
                                    "from": sender,
                                    "id": identifier,
                                    "timestamp": str(
                                        int(time.time()) if timestamp is None else timestamp
                                    ),
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def post(client, data, *, secret=SECRET):
    raw = json.dumps(data, ensure_ascii=False).encode()
    signature = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return client.post(
        "/webhooks/whatsapp",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": signature,
        },
    )


def status_payload(status="delivered", identifier="wamid.out-1", recipient="923000000001"):
    data = payload()
    value = data["entry"][0]["changes"][0]["value"]
    value.pop("messages")
    value["statuses"] = [
        {
            "id": identifier,
            "status": status,
            "timestamp": str(int(time.time())),
            "recipient_id": recipient,
        }
    ]
    return data


class FakeSender:
    def __init__(self, failure=None):
        self.sent = []
        self.failure = failure

    def send(self, phone_id, recipient, body):
        self.sent.append((phone_id, recipient, body))
        if self.failure:
            raise self.failure
        return f"wamid.out-{len(self.sent)}"


def get_job(engine):
    with Session(engine) as db:
        return db.scalar(select(WhatsAppJob).order_by(WhatsAppJob.id))


def test_challenge_requires_exact_private_token(channel):
    client, _ = channel
    params = {"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "123456"}
    response = client.get("/webhooks/whatsapp", params=params)
    assert response.status_code == 200
    assert response.text == "123456"
    params["hub.verify_token"] = "invalid"
    assert client.get("/webhooks/whatsapp", params=params).status_code == 403


def test_disabled_channel_does_not_accept_events(client):
    assert post(client, payload()).status_code == 503


def test_signed_intake_persists_context_and_deduplicates(channel):
    client, settings = channel
    assert post(client, payload(), secret="wrong").status_code == 403
    assert post(client, payload()).json()["data"]["messages"] == 1
    assert post(client, payload()).json()["data"]["duplicates"] == 1
    assert post(client, payload("wamid.in-2", text="Medium bhi hai?")).status_code == 200
    engine = make_engine(settings.database_url)
    try:
        with Session(engine) as db:
            assert db.scalar(select(func.count()).select_from(Conversation)) == 1
            assert db.scalar(select(func.count()).select_from(Message)) == 2
            assert db.scalar(select(func.count()).select_from(WhatsAppJob)) == 2
            assert {job.state for job in db.scalars(select(WhatsAppJob))} == {"pending"}
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "phone,account,code",
    [
        ("99999", "20001", "WHATSAPP_NUMBER_MISMATCH"),
        ("10001", "99999", "WHATSAPP_ACCOUNT_MISMATCH"),
    ],
)
def test_business_identity_comes_from_verified_configuration(channel, phone, account, code):
    client, _ = channel
    response = post(client, payload(phone=phone, account=account))
    assert response.status_code == 403
    assert response.json()["error_code"] == code
    assert client.get("/api/conversations").json()["data"] == []


def test_atomic_batch_rejects_untrusted_number_without_partial_intake(channel):
    client, _ = channel
    data = payload()
    data["entry"].extend(payload("wamid.other", phone="99999")["entry"])
    assert post(client, data).status_code == 403
    assert client.get("/api/conversations").json()["data"] == []


def test_payload_boundaries_and_future_timestamp(channel):
    client, settings = channel
    response = client.post("/webhooks/whatsapp", content=b"x" * (settings.webhook_max_bytes + 1))
    assert response.status_code == 413
    assert post(client, payload(timestamp=int(time.time()) + 3600)).status_code == 422
    assert post(client, payload(text="")).status_code == 422
    assert post(client, {"object": "unexpected", "entry": []}).status_code == 422
    data = payload()
    del data["entry"][0]["changes"][0]["value"]["messages"][0]["text"]
    assert post(client, data).json()["error_code"] == "WHATSAPP_TEXT_REQUIRED"


def test_concurrent_replay_commits_only_one_message_and_job(channel):
    client, settings = channel
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: post(client, payload()), range(2)))
    assert [r.status_code for r in responses] == [200, 200]
    assert sum(r.json()["data"]["messages"] for r in responses) == 1
    engine = make_engine(settings.database_url)
    try:
        with Session(engine) as db:
            assert db.scalar(select(func.count()).select_from(WhatsAppJob)) == 1
    finally:
        engine.dispose()


def test_unsupported_media_is_visible_and_pauses_bot(channel):
    client, _ = channel
    data = payload()
    incoming = data["entry"][0]["changes"][0]["value"]["messages"][0]
    incoming["type"] = "image"
    incoming.pop("text")
    incoming["image"] = {"id": "fictional-media-id", "caption": "private caption not retained"}
    assert post(client, data).status_code == 200
    conversation = client.get("/api/conversations").json()["data"][0]
    assert conversation["mode"] == "human"
    inbox = client.get(f"/api/conversations/{conversation['id']}").json()["data"]
    assert inbox["messages"][0]["text"] == "[Unsupported message type]"
    assert inbox["messages"][0]["error_code"] == "UNSUPPORTED_MESSAGE"


def test_status_only_events_never_create_customer_turns(channel):
    client, settings = channel
    status = status_payload()
    assert post(client, status).json()["data"]["statuses"] == 1
    assert post(client, status).json()["data"]["duplicates"] == 1
    assert client.get("/api/conversations").json()["data"] == []
    engine = make_engine(settings.database_url)
    try:
        with Session(engine) as db:
            assert db.scalar(select(func.count()).select_from(DeliveryEvent)) == 1
            assert db.scalar(select(func.count()).select_from(WhatsAppJob)) == 0
    finally:
        engine.dispose()


def test_worker_sends_basic_reply_once_and_records_reordered_statuses(channel):
    client, settings = channel
    post(client, payload())
    # Delivery can reach the webhook before the worker commits the provider ID.
    post(client, status_payload("read"))
    engine = make_engine(settings.database_url)
    sender = FakeSender()
    try:
        worker = Worker(settings, engine, sender)
        assert worker.run_once()
        assert not worker.run_once()
        assert len(sender.sent) == 1
        assert "connection test" in sender.sent[0][2]
        job = get_job(engine)
        assert job.state == "accepted"
        post(client, status_payload("sent"))
        post(client, status_payload("failed"))
        inbox = client.get(f"/api/conversations/{job.conversation_id}").json()["data"]
        outbound = next(row for row in inbox["messages"] if row["direction"] == "outbound")
        assert outbound["provider_message_id"] == "wamid.out-1"
        assert outbound["delivery_state"] == "read"
        assert len(inbox["messages"]) == 2
    finally:
        engine.dispose()


def test_handover_blocks_new_messages_and_requires_explicit_recovery(channel):
    client, settings = channel
    post(client, payload())
    engine = make_engine(settings.database_url)
    sender = FakeSender()
    try:
        job = get_job(engine)
        route = f"/api/conversations/{job.conversation_id}/mode"
        assert client.patch(route, json={"mode": "human"}).status_code == 200
        assert not Worker(settings, engine, sender).run_once()
        post(client, payload("wamid.followup"))
        assert not sender.sent
        assert client.patch(route, json={"mode": "bot"}).status_code == 200
        assert Worker(settings, engine, sender).run_once()
        # The follow-up received during human mode stays blocked until explicitly closed.
        assert not Worker(settings, engine, sender).run_once()
    finally:
        engine.dispose()


def test_service_window_closes_without_sending_freeform(channel):
    client, settings = channel
    post(client, payload(timestamp=int(time.time()) - 24 * 3600 - 1))
    engine = make_engine(settings.database_url)
    sender = FakeSender()
    try:
        Worker(settings, engine, sender).run_once()
        job = get_job(engine)
        assert job.state == "blocked"
        assert job.error_code == "APPROVED_TEMPLATE_REQUIRED"
        assert sender.sent == []
    finally:
        engine.dispose()


def test_service_window_is_rechecked_after_tick_started(channel, monkeypatch):
    client, settings = channel
    now = int(time.time())
    assert post(client, payload(timestamp=now - 24 * 3600 + 1)).status_code == 200
    engine = make_engine(settings.database_url)
    sender = FakeSender()
    monkeypatch.setattr("dukaan_api.worker.time.time", lambda: now + 2)
    try:
        assert Worker(settings, engine, sender).run_once(now)
        job = get_job(engine)
        assert job.state == "blocked"
        assert job.error_code == "APPROVED_TEMPLATE_REQUIRED"
        assert sender.sent == []
    finally:
        engine.dispose()


def test_bounded_retry_preserves_reply_and_prevents_followup_overtaking(channel):
    client, settings = channel
    post(client, payload())
    post(client, payload("wamid.in-2"))
    engine = make_engine(settings.database_url)
    sender = FakeSender(DeliveryFailure("WHATSAPP_HTTP_429", retryable=True))
    try:
        worker = Worker(settings, engine, sender)
        now = int(time.time())
        assert worker.run_once(now)
        first = get_job(engine)
        assert first.state == "ready"
        assert not worker.run_once(now)
        assert worker.run_once(now + 6)
        assert worker.run_once(now + 17)
        first = get_job(engine)
        assert first.state == "failed"
        assert first.attempts == 3
        assert not worker.run_once(now + 18)
        assert len(sender.sent) == 3
        assert len({row[2] for row in sender.sent}) == 1
        with Session(engine) as db:
            assert (
                db.scalar(
                    select(func.count()).select_from(Message).where(Message.direction == "outbound")
                )
                == 1
            )
        action = f"/api/whatsapp/jobs/{first.id}/action"
        assert client.post(action, json={"action": "retry"}).status_code == 409
        client.patch(f"/api/conversations/{first.conversation_id}/mode", json={"mode": "bot"})
        assert client.post(action, json={"action": "retry"}).status_code == 200
        sender.failure = None
        assert worker.run_once(now + 20)
        assert get_job(engine).state == "accepted"
    finally:
        engine.dispose()


def test_unknown_send_outcome_never_automatically_resends(channel):
    client, settings = channel
    post(client, payload())
    engine = make_engine(settings.database_url)
    sender = FakeSender(DeliveryFailure("WHATSAPP_SEND_OUTCOME_UNKNOWN", uncertain=True))
    try:
        worker = Worker(settings, engine, sender)
        assert worker.run_once()
        job = get_job(engine)
        assert job.state == "uncertain"
        assert not worker.run_once()
        action = f"/api/whatsapp/jobs/{job.id}/action"
        assert client.post(action, json={"action": "retry"}).status_code == 409
        assert client.post(action, json={"action": "close"}).status_code == 409
        assert (
            client.post(
                action,
                json={
                    "action": "close",
                    "acknowledge_unknown_outcome": True,
                },
            ).status_code
            == 200
        )
        assert get_job(engine).state == "cancelled"
        assert len(sender.sent) == 1
    finally:
        engine.dispose()


def test_lease_prevents_parallel_workers_and_recovers_crashed_send(channel):
    client, settings = channel
    post(client, payload())
    engine = make_engine(settings.database_url)
    sender = FakeSender()
    try:
        now = int(time.time())
        with Session(engine) as db, db.begin():
            db.execute(update(WorkerLease).values(owner="other-worker", expires_at=now + 60))
        worker = Worker(settings, engine, sender)
        assert not worker.run_once(now)
        with Session(engine) as db, db.begin():
            db.execute(update(WorkerLease).values(expires_at=now - 1))
            db.execute(update(WhatsAppJob).values(state="sending"))
        assert not worker.run_once(now)
        assert get_job(engine).state == "uncertain"
        assert not sender.sent
    finally:
        engine.dispose()


def test_cross_store_cannot_read_or_operate_inbox(channel):
    client, settings = channel
    post(client, payload())
    conversation = client.get("/api/conversations").json()["data"][0]
    other_settings = settings.model_copy(update={"dev_store_id": "isolation-store"})
    with TestClient(create_app(other_settings)) as other:
        other.headers["Authorization"] = f"Bearer {TOKEN}"
        assert other.get(f"/api/conversations/{conversation['id']}").status_code == 404
        assert (
            other.patch(
                f"/api/conversations/{conversation['id']}/mode",
                json={
                    "mode": "human",
                },
            ).status_code
            == 404
        )
        assert (
            other.post("/api/whatsapp/jobs/1/action", json={"action": "close"}).status_code == 404
        )


def test_configuration_fails_closed_for_incomplete_enabled_channel():
    with pytest.raises(ValidationError, match="phone and business account"):
        Settings(_env_file=None, whatsapp_enabled=True)


def test_confirmed_delivery_failure_can_retry_without_overwriting_old_attempt(channel):
    client, settings = channel
    post(client, payload())
    engine = make_engine(settings.database_url)
    sender = FakeSender()
    try:
        worker = Worker(settings, engine, sender)
        worker.run_once()
        job = get_job(engine)
        assert post(client, status_payload("failed")).status_code == 200
        assert get_job(engine).state == "failed"
        client.patch(f"/api/conversations/{job.conversation_id}/mode", json={"mode": "bot"})
        assert (
            client.post(f"/api/whatsapp/jobs/{job.id}/action", json={"action": "retry"}).status_code
            == 200
        )
        assert worker.run_once()
        assert get_job(engine).state == "accepted"
        detail = client.get(f"/api/conversations/{job.conversation_id}").json()["data"]
        outgoing = [row for row in detail["messages"] if row["direction"] == "outbound"]
        assert len(outgoing) == 2
        assert {row["provider_message_id"] for row in outgoing} == {"wamid.out-1", "wamid.out-2"}
        assert {row["delivery_state"] for row in outgoing} == {"failed", "accepted"}
    finally:
        engine.dispose()


def test_late_delivery_evidence_prevents_manual_duplicate_retry(channel):
    client, settings = channel
    post(client, payload())
    engine = make_engine(settings.database_url)
    try:
        Worker(settings, engine, FakeSender()).run_once()
        post(client, status_payload("failed"))
        post(client, status_payload("delivered"))
        job = get_job(engine)
        client.patch(f"/api/conversations/{job.conversation_id}/mode", json={"mode": "bot"})
        response = client.post(f"/api/whatsapp/jobs/{job.id}/action", json={"action": "retry"})
        assert response.status_code == 409
        assert response.json()["error_code"] == "JOB_ALREADY_DELIVERED"
    finally:
        engine.dispose()


def test_failed_status_arriving_before_send_id_commit_is_reconciled(channel):
    client, settings = channel
    post(client, payload())
    post(client, status_payload("failed"))
    engine = make_engine(settings.database_url)
    try:
        assert Worker(settings, engine, FakeSender()).run_once()
        job = get_job(engine)
        assert job.state == "failed"
        assert job.error_code == "WHATSAPP_DELIVERY_FAILED"
        assert client.get("/api/conversations").json()["data"][0]["mode"] == "human"
    finally:
        engine.dispose()


def test_misattributed_delivery_callback_cannot_pause_another_customer(channel):
    client, settings = channel
    post(client, payload())
    engine = make_engine(settings.database_url)
    try:
        Worker(settings, engine, FakeSender()).run_once()
        post(client, status_payload("failed", recipient="923000000009"))
        assert get_job(engine).state == "accepted"
        assert client.get("/api/conversations").json()["data"][0]["mode"] == "bot"
    finally:
        engine.dispose()
