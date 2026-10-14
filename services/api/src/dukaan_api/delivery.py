import json
import logging
import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from dukaan_api.config import Settings

logger = logging.getLogger("dukaan_api.delivery")


@dataclass
class DeliveryFailure(Exception):
    code: str
    retryable: bool = False
    uncertain: bool = False


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class WhatsAppSender:
    def __init__(self, config: Settings):
        self.config = config
        self.opener = build_opener(NoRedirect)

    def send(self, phone_id: str, recipient: str, body: str) -> str:
        config = self.config
        if not config.whatsapp_access_token.get_secret_value() or not re.fullmatch(
            r"v\d{1,3}\.\d{1,2}", config.whatsapp_graph_api_version
        ):
            raise DeliveryFailure("WHATSAPP_SENDER_NOT_CONFIGURED")
        if phone_id != config.whatsapp_phone_number_id:
            raise DeliveryFailure("WHATSAPP_NUMBER_MISMATCH")
        request = Request(
            f"https://graph.facebook.com/{config.whatsapp_graph_api_version}/{phone_id}/messages",
            data=json.dumps(
                {
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": recipient,
                    "type": "text",
                    "text": {"preview_url": False, "body": body},
                }
            ).encode(),
            headers={
                "Authorization": f"Bearer {config.whatsapp_access_token.get_secret_value()}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=10) as response:
                raw = response.read(65537)
                if len(raw) > 65536:
                    raise DeliveryFailure("WHATSAPP_RESPONSE_TOO_LARGE", uncertain=True)
        except HTTPError as exc:
            # A provider rejection is distinguishable from an unknown transport outcome.
            exc.close()
            raise DeliveryFailure(
                f"WHATSAPP_HTTP_{exc.code}", retryable=exc.code == 429 or exc.code >= 500
            ) from None
        except (URLError, TimeoutError, ConnectionError, OSError):
            # Meta's messages endpoint has no caller-supplied deduplication key.
            # Never automatically resend after a potentially accepted request.
            raise DeliveryFailure("WHATSAPP_SEND_OUTCOME_UNKNOWN", uncertain=True) from None
        try:
            payload = json.loads(raw)
            identifier = payload["messages"][0]["id"]
            if not isinstance(identifier, str) or not 1 <= len(identifier) <= 255:
                raise ValueError("Invalid provider ID")
            return identifier
        except (ValueError, KeyError, IndexError, TypeError):
            raise DeliveryFailure("WHATSAPP_RESPONSE_INVALID", uncertain=True) from None
