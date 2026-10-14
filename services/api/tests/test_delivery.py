import io
import json
from urllib.error import HTTPError, URLError

import pytest
from dukaan_api.config import Settings
from dukaan_api.delivery import DeliveryFailure, NoRedirect, WhatsAppSender


class Opener:
    def __init__(self, body=None, error=None):
        self.body = json.dumps(body).encode() if body is not None else b"invalid json"
        self.error = error
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        if self.error is not None:
            raise self.error
        return io.BytesIO(self.body)


def sender():
    config = Settings(
        _env_file=None,
        whatsapp_phone_number_id="10001",
        whatsapp_graph_api_version="v99.0",
        whatsapp_access_token="fictional-transport-test-token",
    )
    return WhatsAppSender(config)


def test_sender_uses_fixed_https_host_private_header_and_text_contract():
    instance = sender()
    opener = Opener({"messages": [{"id": "wamid.test-outbound"}]})
    instance.opener = opener
    assert instance.send("10001", "923000000001", "Test reply") == "wamid.test-outbound"
    request, timeout = opener.requests[0]
    assert request.full_url == "https://graph.facebook.com/v99.0/10001/messages"
    assert request.get_header("Authorization") == "Bearer fictional-transport-test-token"
    assert timeout == 10
    body = json.loads(request.data)
    assert body["text"] == {"preview_url": False, "body": "Test reply"}
    assert body["to"] == "923000000001"
    assert (
        NoRedirect().redirect_request(None, None, 302, "", {}, "https://untrusted.invalid") is None
    )


@pytest.mark.parametrize("status,retryable", [(400, False), (401, False), (429, True), (500, True)])
def test_provider_rejections_are_explicit_and_only_transient_ones_retry(status, retryable):
    instance = sender()
    instance.opener = Opener(error=HTTPError("https://graph.facebook.com/", status, "", {}, None))
    with pytest.raises(DeliveryFailure) as error:
        instance.send("10001", "923000000001", "Test reply")
    assert error.value.code == f"WHATSAPP_HTTP_{status}"
    assert error.value.retryable is retryable
    assert error.value.uncertain is False


@pytest.mark.parametrize("failure", [URLError("test network failure"), TimeoutError(), OSError()])
def test_ambiguous_network_failures_never_claim_rejection(failure):
    instance = sender()
    instance.opener = Opener(error=failure)
    with pytest.raises(DeliveryFailure) as error:
        instance.send("10001", "923000000001", "Test reply")
    assert error.value.uncertain
    assert not error.value.retryable


@pytest.mark.parametrize("body", [None, {}, {"messages": []}, {"messages": [{"id": ""}]}])
def test_invalid_success_response_is_an_unknown_delivery_not_a_retry(body):
    instance = sender()
    instance.opener = Opener(body)
    with pytest.raises(DeliveryFailure) as error:
        instance.send("10001", "923000000001", "Test reply")
    assert error.value.code == "WHATSAPP_RESPONSE_INVALID"
    assert error.value.uncertain


def test_missing_configuration_never_calls_provider():
    instance = WhatsAppSender(Settings(_env_file=None))
    instance.opener = Opener()
    with pytest.raises(DeliveryFailure, match="WHATSAPP_SENDER_NOT_CONFIGURED"):
        instance.send("10001", "923000000001", "Test reply")
    assert instance.opener.requests == []


def test_oversized_success_response_requires_manual_review():
    instance = sender()
    opener = Opener()
    opener.body = b"x" * 65537
    instance.opener = opener
    with pytest.raises(DeliveryFailure) as error:
        instance.send("10001", "923000000001", "Test reply")
    assert error.value.code == "WHATSAPP_RESPONSE_TOO_LARGE"
    assert error.value.uncertain
