# WhatsApp setup - adapter implemented, live verification blocked

Version 0.1 now implements the signed backend webhook, trusted account/number
mapping, durable basic reply worker and seller inbox. These are locally tested,
not a verified live connection. No WhatsApp AI workflow exists yet; the n8n
assistant workflow and embeddings serve only the web chat (D031). See the
[channel module](modules/whatsapp-channel.md) for contracts and limitations.

**Status (17 October 2026, D030):** Meta restricts the test WhatsApp Business
Account until business verification. Verification needs a genuine legal business
name, address, website and matching documents, so live delivery is deferred out
of Version 0.1. The saved access token expired on 15 October 2026; generate a new
one after verification before retrying.

**Rechecked 23 October 2026:** the restriction remains. Account-specific Support
Home lists messaging/replies/adding numbers as blocked and offers only business
verification, not Request Review. The existing support case is now in Resolved;
Meta's AI assistant reports automatic closure, not restored access. Security
Centre shows the verification draft as **Pending submission**, not approved.
Developer support could not be loaded. No message or token test was performed;
see [progress](progress.md) for the exact evidence and limitations.

## External account actions

1. Create/configure a Meta developer app with the WhatsApp Business Platform
   product and appropriate business assets.
2. Record the test sender's phone-number ID and WhatsApp Business Account ID.
3. Add and verify an allowed test recipient phone in Meta's setup UI.
4. Prepare an access token with the messaging permissions required by the current
   Cloud API configuration. Temporary test tokens expire; use the supported
   managed/system-user setup for deployment.
5. Obtain the app secret for signature verification and generate a distinct private
   verification token for the webhook challenge.
6. Select a currently supported Graph API version from Meta's app documentation.
   No unverified API version is hard-coded in this foundation.
7. Arrange public HTTPS ingress for the **webhook only**, with valid TLS. Keep
   development admin and n8n editor ports private.

## Required private configuration for 0.1

| Variable | Meaning |
|---|---|
| `WHATSAPP_ENABLED` | Default false; enables the adapter after required private fields validate |
| `WHATSAPP_STORE_ID` | Server-controlled store for this receiving number; default `demo-clothing` |
| `WHATSAPP_APP_SECRET` | Verify raw request signatures |
| `WHATSAPP_VERIFY_TOKEN` | Validate the subscription verification challenge |
| `WHATSAPP_ACCESS_TOKEN` | Server-side Graph API authorization |
| `WHATSAPP_PHONE_NUMBER_ID` | Trusted receiving/sending business-number identifier |
| `WHATSAPP_BUSINESS_ACCOUNT_ID` | Business account configuration |
| `WHATSAPP_GRAPH_API_VERSION` | Explicit supported Graph API version |
| `WHATSAPP_PUBLIC_WEBHOOK_URL` | Deployed HTTPS callback URL used in Meta setup; not an automatic subscription |
| `WHATSAPP_REPLY_MODE` | `basic` is operational; `n8n` is explicitly blocked, not an AI fallback |
| `WORKER_MAX_ATTEMPTS` | 1-5, default 3; bounds retries for transient provider rejections |

Store values only in an ignored local `.env`, deployment secret manager, or n8n
credentials as appropriate. Never paste them in chat, browser code, logs, research
exports or workflow JSON. Future backend service credentials must be distinct from
the development seller token.

## Safe integration sequence

1. Edit the ignored local `.env`/deployment secret configuration with the values
   above. `WHATSAPP_VERIFY_TOKEN` must contain at least 32 characters; app secret,
   sender/account IDs and store are validated when enabling the adapter.
2. Stop/restart the API after changing settings; it does not hot-reload secrets.
   Run migrations first, then start it without access logs:

   ```powershell
   .\.venv\Scripts\alembic -c services\api\alembic.ini upgrade head
   .\.venv\Scripts\uvicorn dukaan_api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
   ```

3. Route public HTTPS **only** to `/webhooks/whatsapp` (GET and POST). Do not
   expose `/api`, `/docs`, the editor or the entire API through an unrestricted
   tunnel. Disable/redact reverse-proxy query logging: verification URLs contain
   the private verify token. The API access log is disabled above.
4. Set Meta's callback URL to `https://<your-host>/webhooks/whatsapp`, enter the
   matching verify token in Meta's UI, and subscribe to `messages`.
   The handler returns the exact challenge and verifies POST HMAC over raw bytes.
5. Start the separately configured worker:

   ```powershell
   .\.venv\Scripts\python -m dukaan_api.worker
   ```

   Or, after configuring credentials, use:
   `docker compose --env-file .env -f infra\compose.yaml --profile whatsapp up --build -d`.
   The normal profile leaves the worker off. Never publish interpolated
   `docker compose config` output because it can contain secrets.
6. Send a text from the permitted recipient to the test sender. Verify a
   persisted inbound message, accepted send ID, delivery callback and actual
   phone reply. The reply states that AI is inactive and this is a connection test.
   Inspect Conversations in the seller dashboard; refresh it manually.

### No-domain development tunnel

Meta's current dashboard may show **Basic setup -> Step 1. Try it out** instead
of **API Setup**. Use its test sender and **Manage phone number list** to verify
your own recipient. Production setup and business verification are separate steps.
The dashboard's "Message sent" notification does not prove phone delivery.

For a temporary URL without a domain, install the official Windows connector from
[Cloudflare downloads](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/).
Run the API above, then start the dedicated gateway in another root terminal:

```powershell
.\.venv\Scripts\uvicorn dukaan_api.webhook_gateway:app --host 127.0.0.1 --port 8010 --no-access-log
```

In a separate terminal, using the installed connector's actual executable path:

```powershell
cloudflared.exe tunnel --url http://127.0.0.1:8010
```

Do not point the tunnel at port 8000. The gateway accepts only GET/POST on the
exact `/webhooks/whatsapp` path and forwards to the fixed loopback API. It
preserves raw signed bytes/query strings, bounds request/response sizes, strips
unneeded headers, rejects redirects and does not log request URLs or bodies.
It does not replace the backend's signature, verification-token or tenant checks.
Do not enable connector debug logs or interactive email authentication: Meta
cannot complete an interactive login.

Use `https://<generated-host>.trycloudflare.com/webhooks/whatsapp` as the callback,
record it in `WHATSAPP_PUBLIC_WEBHOOK_URL`, and complete steps 4-6 above.
Before subscribing, check the public `/api/store`, `/docs` and `/health` paths
return 404. An unsigned webhook POST must be rejected, not acknowledged.
The connector and gateway both need to stay running. Each tunnel restart changes
the hostname and requires updating Meta's callback. This is a development-only
service with no uptime guarantee, not a stable production deployment.

See [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

For this channel, prove a basic inbound message and plain outbound reply with an
allowed phone **before** switching its worker to the shared AI agent. Decision
D023 permits developing that assistant through web chat independently of Meta.
Then add bounded history, approved tools,
retrieval, persisted replies and durable delivery. No fake transcripts count as
proof. Unsupported media must be explicitly handled until Version 0.3.

## Test versus production

Use separate app/configuration when practical. WhatsApp permits one webhook
configuration per app; switching n8n test/production URLs can replace the existing
callback and interrupt traffic. Record which app, sender and deployment were tested
without publishing tokens or recipient numbers.

Follow the current customer-service window (24 hours after the customer's last
message) and approved-template requirements outside it. Obtain required opt-in and
provide a human support path; do not send unsolicited test messages. Changing
policy/provider behavior must be checked against official documentation before
deployment.

## Real messaging acceptance evidence

Record timestamp, tested code/workflow version, anonymized inbound/outbound IDs,
conversation reference, evidence/tool IDs, delivery result and observed phone reply.
Test follow-up context, live stock changes without re-embedding, duplicate
callbacks, status-only callbacks, missing evidence, isolation, handover and failed
send recovery. Keep screenshots private/redacted. List failed or unrun checks
instead of claiming the connection works.

References:
[Cloud API](https://developers.facebook.com/docs/whatsapp/cloud-api/),
[n8n trigger](https://docs.n8n.io/integrations/builtin/trigger-nodes/n8n-nodes-base.whatsapptrigger/),
[n8n messaging](https://docs.n8n.io/integrations/builtin/app-nodes/n8n-nodes-base.whatsapp/),
[WhatsApp policy](https://business.whatsapp.com/policy).
