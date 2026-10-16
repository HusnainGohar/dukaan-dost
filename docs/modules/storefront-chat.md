# Storefront chatbot

## Implemented local scope

Under D025, the user selected a local small Qwen model through Ollama, with its
download authorized. `qwen3:1.7b` is an engineering candidate, not a measured
research winner. The storefront at `/shop` hosts `Chat.tsx`; the seller inbox
supports website conversations and manual replies after takeover.
Actual 1.7B smoke tests exposed policy-language failures; it remains experimental.
The user approved downloading/testing `qwen3:4b`; its download failed with a DNS
error. No 4B inference or quality improvement is claimed.

`web_chat.py` owns customer capability sessions and persistent turns.
`assistant.py` contains the channel-neutral `respond` function, structured
planner/generator and server-scoped read-only tools. The retained WhatsApp worker
does not yet invoke this assistant. No simulator is present.

## Request flow

1. A customer opens chat and creates an anonymous, server-scoped conversation.
2. A UUID identifies each submitted message. Its inbound row and processing turn
   commit before inference, so a failed request can be retried without duplicating it.
3. Qwen interprets Roman Urdu/history and selects product IDs or policy topics
   from a bounded, in-store menu. Invalid, archived or cross-store IDs fail explicitly.
4. Backend code loads selected facts: current variant prices/availability or
   policy content/version. The model cannot choose another store or write data.
5. Qwen generates a schema-validated reply from those facts. Reply, evidence,
   configured model and prompt version persist; customer history displays source
   links/versions and distinguishes seller replies.
6. Explicit clarification, handover and unsupported-order paths use transparent
   deterministic messages, not a pretend AI answer or an error fallback.

This is **direct structured lookup**, not embedding retrieval or completed RAG.
No embeddings, pgvector knowledge index or n8n agent is wired. Price/stock are
point-in-time facts, not reservations. JSON validation does not prove factual
accuracy: generation can still hallucinate, and the UI warns customers to check
product details. Evaluation and semantic output guarantees remain future work.

## API and identity

| Method/path | Contract |
|---|---|
| `GET /api/shop/chat/status` | Configured enabled/model/runtime; not a model-readiness or inference check |
| `POST /api/shop/chat/sessions` | Create a conversation; return private token and expiry |
| `GET /api/shop/chat` | Restore only the session's history with `X-Chat-Token` |
| `POST /api/shop/chat/messages` | UUID `request_id` and nonempty text of at most 1,000 characters |
| `POST /api/conversations/{id}/reply` | Seller-authenticated, in-store, web-only, human-mode reply; UUID and at most 2,000 characters |

All use the standard envelope, visible error codes, request IDs and no-store
headers. The server selects `STOREFRONT_STORE_ID`; customer text/body cannot.
`CHAT_ENABLED` defaults to false, requires the local storefront, and is rejected
in production. The Ollama endpoint is fixed to loopback; redirects are refused.
Provider/admin tokens are never passed to customer chat.

Anonymous access tokens are random; only SHA256 hashes persist. The tab keeps its
capability in `sessionStorage`; it grants access to that conversation, not an
authenticated customer identity. Anyone possessing it can read that chat.
Expiry is 24 hours, not sliding; New chat disconnects the tab but does **not**
delete saved messages. Expired sessions fail with `CHAT_SESSION_INVALID`.
There is no automated retention/deletion, production authentication or order
ownership verification. Do not enter private information.

## Reliability, limits and takeover

- At most 40 turns per session, last 100 messages displayed, last eight used as
  model history. New chat is available at the limit; no hidden infinite memory.
- At most 100 active products in the planner menu; larger catalogs return
  `CHAT_CATALOG_LIMIT`. Selection is capped at three products/topics; product
  descriptions, variants and policy text are bounded.
- Ollama requests use JSON schema, `think: false`, temperature zero, a 16,384-token
  context and 600 output tokens. A conservative 14,000-byte messages/schema cap
  fails with `CHAT_CONTEXT_LIMIT` before inference rather than silently dropping
  input. Narrow the question or start a new chat; large catalogs need retrieval.
- Each model call defaults to 180 seconds (configurable 5..240). A normal answer
  has two calls. Incomplete, oversized or invalid output and unavailable models
  are explicit failures, never plausible-looking fallback answers.
- A process-local semaphore allows one request at a time. A database session
  lease blocks conflicting work for up to 600 seconds after interruption.
  This is not a cluster-global inference capacity limiter.
- The same UUID/text replays a completed or cancelled turn without inference.
  Different text with that UUID returns `CHAT_REQUEST_CONFLICT`. A failed turn
  retries the same inbound row; a different request is blocked until resolved.
  Reload restores saved failed/processing turns for exact retry.
- Takeover cancels unfinished web turns. Even if the seller resumes while a
  model call is running, its stale reply is not published. Human-mode customer
  messages persist without invoking the model. Seller replies are idempotent.
- Model calls run outside database write locks. Unexpected database/process
  interruptions may leave a processing lease until it expires; exact retry can
  then recover. Neither browser nor seller inbox automatically polls: use Refresh.

## Running and evidence

Follow [setup](../setup.md#local-ollama-chat) and migrate existing data to
`0003_web_chat`; no reset is needed. Host API is supported first. Compose
explicitly leaves chat disabled because container loopback is not the host's
Ollama endpoint.

`test_web_chat.py` checks private scope, idempotency, restart recovery, expired
sessions, the 40-turn boundary, interrupted lease recovery, model errors, current
facts, invalid tool choices, takeover races, seller replies and output validation.
`web-chat.spec.ts` exercises saved history, takeover/manual response, visible
failure/retry and mobile layout through a real migrated SQLite API. Automated
tests inject explicitly labelled model fixtures; they do **not** establish real
Qwen inference, research scores, PostgreSQL/n8n or WhatsApp success.

See [progress](../progress.md) for separately observed inference and verification.
COD/cart/orders, private shipping lookup, RAG, research comparisons and later
WhatsApp integration remain pending.
