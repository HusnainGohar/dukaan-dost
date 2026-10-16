import io
from email.message import Message
from urllib.error import HTTPError, URLError

import pytest
from dukaan_api import webhook_gateway as gateway
from fastapi.testclient import TestClient


class Upstream(io.BytesIO):
    code = 200

    def __init__(self, body=b"123456"):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = "text/plain"


class Opener:
    def __init__(self, response=None, error=None):
        self.response = response if response is not None else Upstream()
        self.error = error
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        if self.error:
            raise self.error
        return self.response


@pytest.fixture
def gateway_client(monkeypatch):
    opener = Opener()
    monkeypatch.setattr(gateway, "opener", opener)
    with TestClient(gateway.app) as client:
        yield client, opener


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/health",
        "/api/store",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/webhooks/whatsapp/",
        "/webhooks/whatsapp/extra",
        "/webhooks%2Fwhatsapp",
    ],
)
def test_gateway_never_forwards_non_webhook_paths(gateway_client, path):
    client, opener = gateway_client
    assert client.get(path, follow_redirects=False).status_code == 404
    assert opener.requests == []


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
def test_gateway_rejects_other_methods(gateway_client, method):
    client, opener = gateway_client
    assert client.request(method, gateway.PATH).status_code == 405
    assert opener.requests == []


def test_challenge_query_and_raw_signed_body_are_not_rewritten(gateway_client):
    client, opener = gateway_client
    query = "hub.mode=subscribe&hub.verify_token=fictional%2Btoken&hub.challenge=123456"
    response = client.get(gateway.PATH + "?" + query)
    assert response.content == b"123456"
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8000" + gateway.PATH + "?" + query
    assert timeout == 15
    assert response.headers["cache-control"] == "no-store"
    opener.response = Upstream(b'{"status":"success"}')
    raw = b'{ "fixture": "exact raw bytes" }\n'
    assert (
        client.post(
            gateway.PATH,
            content=raw,
            headers={
                "Content-Type": "application/json",
                "X-Hub-Signature-256": "sha256=fixture",
                "Authorization": "fictional-do-not-forward",
                "Cookie": "fixture=private",
            },
        ).status_code
        == 200
    )
    request, _ = opener.requests[-1]
    assert request.data == raw
    assert request.get_header("X-hub-signature-256") == "sha256=fixture"
    assert request.get_header("Authorization") is None
    assert request.get_header("Cookie") is None


def test_gateway_limits_body_and_query_before_forwarding(gateway_client):
    client, opener = gateway_client
    assert client.post(gateway.PATH, content=b"x" * (gateway.MAX_BODY + 1)).status_code == 413
    assert client.get(gateway.PATH + "?q=" + "x" * gateway.MAX_QUERY).status_code == 414
    assert opener.requests == []


def test_gateway_preserves_api_rejections(gateway_client):
    client, opener = gateway_client
    opener.error = HTTPError("http://127.0.0.1:8000", 403, "", Message(), io.BytesIO(b"denied"))
    response = client.post(gateway.PATH, content=b"unsigned")
    assert response.status_code == 403
    assert response.content == b"denied"


def test_gateway_does_not_expose_upstream_redirects(gateway_client):
    client, opener = gateway_client
    headers = Message()
    headers["Location"] = "https://untrusted.invalid/"
    opener.error = HTTPError("http://127.0.0.1:8000", 302, "", headers, io.BytesIO())
    response = client.get(gateway.PATH, follow_redirects=False)
    assert response.status_code == 502
    assert "location" not in response.headers


@pytest.mark.parametrize("error", [URLError("fixture"), TimeoutError(), OSError()])
def test_gateway_reports_transport_failure(gateway_client, error):
    client, opener = gateway_client
    opener.error = error
    assert client.get(gateway.PATH).status_code == 502


def test_gateway_bounds_upstream_response(gateway_client):
    client, opener = gateway_client
    opener.response = Upstream(b"x" * (gateway.MAX_BODY + 1))
    assert client.get(gateway.PATH).status_code == 502
