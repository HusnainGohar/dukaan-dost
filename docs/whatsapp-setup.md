# WhatsApp setup - blocked, not connected

Version 0.0 prepares these requirements. No webhook handler, receiving-number
mapping, outbound adapter or AI workflow is implemented yet. Reserved variable
names do not establish a connection.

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
| `WHATSAPP_APP_SECRET` | Verify raw request signatures |
| `WHATSAPP_VERIFY_TOKEN` | Validate the subscription verification challenge |
| `WHATSAPP_ACCESS_TOKEN` | Server-side Graph API authorization |
| `WHATSAPP_PHONE_NUMBER_ID` | Trusted receiving/sending business-number identifier |
| `WHATSAPP_BUSINESS_ACCOUNT_ID` | Business account configuration |
| `WHATSAPP_GRAPH_API_VERSION` | Explicit supported Graph API version |
| `WHATSAPP_PUBLIC_WEBHOOK_URL` | Deployed HTTPS callback URL, once handler exists |

Store values only in an ignored local `.env`, deployment secret manager, or n8n
credentials as appropriate. Never paste them in chat, browser code, logs, research
exports or workflow JSON. Future backend service credentials must be distinct from
the development seller token.

## Safe integration sequence

After 0.0 approval, implement a verified backend webhook adapter. Validate the
GET challenge and POST HMAC signature over the exact raw bytes. Map the receiving
number to the store in trusted configuration. Subscribe to message events,
persist and deduplicate inbound messages, and acknowledge durable intake promptly.
Status callbacks update delivery state only.

Prove a basic inbound message and plain outbound reply with an allowed phone
**before** inserting the n8n AI agent. Then add bounded history, approved tools,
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
