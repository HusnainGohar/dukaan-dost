# Verified WhatsApp channel and basic delivery

## State and responsibility

Version 0.1 channel milestone: implemented and locally tested. Real signed inbound
was observed, but **outbound phone delivery remains blocked by Meta**.
`whatsapp.py` verifies/normalizes intake,
`worker.py:Worker` processes durable jobs, and `delivery.py:WhatsAppSender` calls
the official Graph messages endpoint. `main.py` exposes store-scoped seller inbox
and recovery APIs. WhatsApp has no AI replies: the web chat's optional
embeddings and n8n engine (D031) are not wired to this channel.
Basic text explicitly identifies itself as a connection test.

Rechecked on 23 October 2026: Meta still blocks both starting conversations and
replying; no Request Review action is shown. The support case has been closed
without restored access, and business verification remains pending submission.
No new live messaging test was performed; see [progress](../progress.md).

Development now targets the storefront chatbot and shared backend assistant
(planned, not implemented). D024 removes the offline simulator. This real adapter,
worker and delivery tests remain for later WhatsApp integration and separate
phone acceptance once Meta permits delivery.

## Public contracts

- `GET /webhooks/whatsapp`: `hub.mode=subscribe`, exact private
  `hub.verify_token`, and bounded nonempty `hub.challenge`; returns the raw
  challenge as text. Disabled configuration returns 503, mismatch returns 403.
- `POST /webhooks/whatsapp`: bounded raw JSON bytes and
  `X-Hub-Signature-256: sha256=<HMAC-SHA256>`, verified with the app secret
  before parsing. Exact raw bytes matter, not reserialized JSON.
- Payload root is `whatsapp_business_account`, with bounded entry/change/message/
  status lists. Business account and receiving phone IDs must exactly match
  trusted configuration. The server assigns the store and stable customer/
  conversation/message identities; customer text/profile fields cannot override them.
- Success acknowledges a committed transaction and reports messages/statuses/
  duplicates/ignored counts in the normal API envelope. It does not wait for
  sending or assert that a reply was delivered.

Persist text messages and provider timestamps; reject missing text, invalid
fields, future timestamps beyond five minutes, mismatched sender assets, invalid
signatures and oversized bodies. Unknown non-text message types store a
placeholder, create a visible `UNSUPPORTED_MESSAGE` block and switch to human
support. No media/profile payload, caption, raw webhook or contact name is stored.

Database uniqueness enforces one inbound job per provider message. Concurrent
callback races retry the atomic transaction against committed records, at most
three times; database errors remain visible. Status callbacks create events, never
customer messages or jobs.

## Persistence and state changes

`0002_whatsapp` adds:

- `whatsapp_jobs`: ordered durable inbound/reply work, one unique inbound ID,
  current outbound ID, state, attempt count, next availability, update time and
  error code. `evidence_json` is reserved and empty; it is not fabricated AI evidence.
- `delivery_events`: deduplicated store/provider/status/timestamp events with
  trusted number and recipient identifiers plus sanitized error code.
- `worker_leases`: one initially free `whatsapp` lease.
- `messages.reply_to_message_id`: preserves each outbound attempt's inbound
  provenance. Manual retry after provider-confirmed delivery failure creates a new
  outbound record instead of overwriting the old provider ID.

Job transitions:

```text
pending -> persisted outbound intent -> sending -> accepted
  provider 429/5xx rejection -> ready -> bounded backoff -> sending
  definitive unrecoverable rejection / exhausted retries -> failed + human
  transport/invalid-success response / interrupted send -> uncertain + human
  outside service window / unsupported / configuration mismatch -> blocked + human
  seller closes failed/blocked/uncertain work -> cancelled
```

`accepted` means Graph returned a provider message ID, **not phone delivery**.
Store every status callback, even if it arrives before that ID is committed.
Delivery view uses read > delivered > failed > sent > accepted, so callbacks cannot
regress observed read/delivery. The worker also reconciles failed delivery events
on subsequent ticks to handle the callback/commit race.
Asynchronous failure pauses the conversation and exposes a manual retry path.
Late positive evidence prevents retry if already visible at the retry decision.
No system can promise exactly-once remote sending here: a manual resend after a
reported failure can still race with later contradictory provider evidence.

## Worker, ordering and recovery

Run `python -m dukaan_api.worker` or the installed `dukaan-worker` entry point.
`--once` performs one tick. A 180-second database lease admits one global worker;
each tick releases it conditionally on ownership. Jobs for a conversation cannot
overtake an earlier unclosed job, even during backoff. Different conversations can
progress while one is waiting. Global serialization is deliberately low-throughput.

Sending intent commits before HTTP. Recovery of an interrupted `sending` job
marks it uncertain, never pending. Interrupted pre-reply processing can return to
pending. Generation is not implemented in this milestone.

The worker rechecks the clock after acquiring the send lock, checks the latest
genuine inbound timestamp and rejects free-form
text at or beyond 24 hours. It returns `APPROVED_TEMPLATE_REQUIRED`; it does not
invent/send a template. The selected Graph version is explicitly configured.
HTTPS host is fixed to `graph.facebook.com`; redirects are rejected. Network
timeout is 10 seconds and the success body is bounded to 64 KiB. Only documented
provider rejection categories are retried, with bounded exponential delays.
No response body, access token, recipient or message text is logged.

The conversation is locked while the send decision/HTTP call completes. Takeover
is therefore ordered relative to a send: it can wait for an already-started call,
but after takeover returns later jobs will not send until explicit resume.
SQLite uses an immediate write transaction for this dev-only guarantee; this can
briefly delay intake and is not a production throughput claim.

## Seller contracts and errors

All `/api` routes require the private seller development token and trusted store:

- `GET /api/conversations`: first 100 summaries.
- `GET /api/conversations/{id}`: latest 100 messages (truncation flag), current job
  state, delivery state, error, attempts and provider IDs. No reasoning traces.
- `PATCH /api/conversations/{id}/mode`: `{mode:"human"|"bot"}`. Resume alone does not
  retry terminal failed/blocked work.
- `POST /api/whatsapp/jobs/{id}/action`: `{action:"retry"|"close"}`. Retry requires
  `failed` and bot mode. Unknown/blocked results are not retryable. Closing uncertain
  work additionally requires `acknowledge_unknown_outcome:true`; this never sends.

Close old blocked work explicitly before expecting newer work in that conversation
to progress. Resume is an explicit seller decision, not triggered by a customer.
Recovery controls stay available on a visible outbound attempt if the original
inbound message is outside the latest-100-message view.
Stable errors include `WHATSAPP_NOT_CONFIGURED`, `WHATSAPP_SIGNATURE_INVALID`,
`WHATSAPP_ACCOUNT_MISMATCH`, `WHATSAPP_NUMBER_MISMATCH`, `WHATSAPP_PAYLOAD_INVALID`,
`WEBHOOK_TOO_LARGE`, `RESUME_BOT_FIRST`, `JOB_RETRY_NOT_SAFE`,
`ACKNOWLEDGE_UNKNOWN_OUTCOME` and `JOB_ALREADY_DELIVERED`.
All are visible with request IDs. Unknown database failures do not become success.

## Configuration, verification and extension

Use [WhatsApp setup](../whatsapp-setup.md) for exact private variables, public
HTTPS routing and no-access-log requirements. Keep `/api`, `/docs`, database and
n8n private. Only the verified webhook is public. Disabled configuration is safe
for ordinary catalog development and requires no paid keys.

`test_whatsapp.py` covers signature/challenge validation, trusted identity, atomic
batches, concurrent replay, persistence, unsupported inputs, status-only events,
worker leasing, ordered backoff, service-window blocking, human mode, delivery
failures, uncertain outcomes, manual recovery and wrong-store access.
`test_delivery.py` checks Graph request shape, fixed host, redirect policy,
timeouts, provider rejections and ambiguous/invalid responses without network calls.
Browser tests sign a fictional event and exercise the real inbox/recovery API.

Run [setup checks](../setup.md). These fixtures are not real Meta delivery.
The full API suite, including these worker and lease tests, passes on a local
PostgreSQL 17.11 test server (D029); deployment behavior remains unverified.
Before adding AI, prove basic live messaging, then introduce job-scoped approved
tools, bounded n8n execution, source-versioned pgvector retrieval and audited
evidence. Do not give a model this seller administration token. Template sending,
multi-number onboarding, retention automation and private image processing remain
separate work.
