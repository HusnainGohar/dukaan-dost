# Decisions

| ID | Decision | Rationale / limitation |
|---|---|---|
| D001 | One monorepo, remote owned by HusnainGohar | Keep app, workflows and research versioned together; publication requires explicit authorization |
| D002 | `main` base, `version/0.0` first | Reversible naming default; approval before merge and next branch, explicit authorization for commits/tags/push |
| D003 | Originally WhatsApp first, web = seller dashboard; revised by D023 | Preserve the channel foundation while advancing a real customer storefront |
| D004 | FastAPI + SQLAlchemy + Alembic | Explicit models/migrations, typed API envelopes, importable `src` package |
| D005 | PostgreSQL + pgvector deployment; SQLite fallback | Docker/PostgreSQL absent in the initial environment; fallback is labeled and cannot satisfy PostgreSQL gates |
| D006 | Development-only bearer token, one server-configured store | No public demo admin; fail closed unless enabled with a >=32-character private token; production enabling is rejected |
| D007 | Integer PKR minor units | Preserve exact values in the database, JSON and UI parsing |
| D008 | Fictional 18-product shop plus isolation fixture | Includes similar black kurtas, zero-stock sizes and an archived item; no real customer data |
| D009 | Seed inserts missing records, never resets edits | Safe to rerun/restart; fixture revisions need explicit migrations or new test databases |
| D010 | Research model/provider selection pending; local engineering choice in D025 | A reviewed comparison must precede research selection; no model keys required for 0.0 |
| D011 | n8n uses separate local metadata persistence | No access to application tables by default; its editor stays localhost-only |
| D012 | Text research first; all initial cases draft | No held-out test results, review claims, novelty claims or fabricated scores |
| D013 | Dependency versions pinned from package registries | Exact npm lock and Python runtime/dev locks; compatible Node >=22.12 and Python 3.13 tested locally |
| D014 | Version 0.0 approval gate before 0.1 implementation | Respect requested branch flow instead of mixing both versions in one unapproved branch |
| D015 | Approved 0.0 checkpoint `0d8ae33` on main; develop 0.1 separately | Local commit/incorporation and next branch explicitly authorized; no release tag or push |
| D016 | Backend adapter verifies raw-body signatures and fixed account/number/store mapping | Customer text, contact profile names and client-selected IDs cannot select store context |
| D017 | One global leased worker for the initial shop | Serializes durable jobs across restarts/processes; throughput is intentionally limited until measured scaling work |
| D018 | Unknown outbound outcomes require manual review, not resend | Graph message sending has no supplied idempotency key; do not claim exactly-once remote delivery |
| D019 | Stop free-form sends outside 24 hours; template sender not yet implemented | An explicit `APPROVED_TEMPLATE_REQUIRED` block is safer than a policy-violating fallback |
| D020 | Original live-first AI sequence superseded for web development by D023 | Real WhatsApp acceptance is still required for that channel; it no longer blocks web AI development |
| D021 | Disable HTTP access logs for webhook deployment | Verification query strings can contain private verification tokens; edge proxy logs must also redact or omit them |
| D022 | Historical isolated offline simulator decision, retired by D024 | Originally tested transport without Meta; its source, dedicated tests and guide are now removed |
| D023 | User-approved storefront-first phased local MVP (2026-10-17) | First build/verify a read-only single-shop storefront alongside the seller portal; choose the AI provider next, then implement shared web chat/AI, COD checkout and private order tracking in subsequent phases. Meta delivery no longer gates web AI. Preserve real WhatsApp work, never treat web tests as WhatsApp acceptance. Simulator retention superseded by D024. No production payments, courier integration, merge or new branch authorized |
| D024 | Remove offline simulator; develop the shared assistant through storefront chat (2026-10-17) | User explicitly removed the simulator from scope. Delete its implementation, launcher, tests, guide and package wiring; stop its process, preserve ignored local history/token without reading them. Planned chat covers product/policy questions and private order/shipping lookup with order number plus backend-verified ownership. Retain the real WhatsApp adapter for later integration once Meta permits delivery. AI provider selection and order implementation remain pending |
| D025 | User-selected local Ollama/Qwen engineering chatbot (2026-10-17) | Small-model download authorized; start with `qwen3:1.7b`, no paid provider/key. After real policy-language failures, the user explicitly authorized downloading/testing `qwen3:4b`; that candidate is not yet accepted. On 17 October 2026 it was installed and compared (3 runs each): it chose correct plans but its answers repeated text until the 600-token limit in 12/12 model-written cases, so it is rejected for the current prompt/schema and `qwen3:1.7b` stays. Host-loopback inference, private anonymous tab sessions, schema-validated planning and replies, backend-owned read-only catalog/policy tools, persisted retry/cancellation and seller replies. No embedding/RAG/n8n-agent or order completion claimed. Actual inference evidence is separate from injected-model automated tests; this is not the final research model selection |
| D026 | Web cart, COD orders and private tracking (2026-10-17) | User chose cart + COD checkout, then private tracking. The browser stores only variant IDs/quantities; the backend recomputes prices, stock and a configurable flat delivery fee (`DELIVERY_FEE_MINOR`, default Rs 250). Placement requires explicit COD acceptance, the exact quoted total and a client request ID (idempotent replay, conflicting reuse rejected); stock is decremented with conditional updates in one transaction. Seller flow placed→confirmed→shipped→delivered with cancellation (restock) before delivery and optimistic `from_status` checks. Tracking needs order number plus checkout mobile number, returns one not-found response for both mismatches, omits name/address/phone and rate-limits failures per IP/order in-process. Statuses are seller-maintained, not courier tracking; no payment provider, courier, customer accounts or chatbot order lookup. Only SQLite is verified; the limiter is per process |
| D027 | Chatbot order status lookup (2026-10-17) | User chose chatbot order lookup with order number plus mobile verification. The backend, not the model, extracts the order number and checkout mobile from recent customer messages, verifies both with the same `find_order` helper and failure limiter as Track order, returns one reply for unknown orders and wrong mobiles, and answers with a deterministic status/date/items/COD-total reply without name, mobile, address, city or notes. Latest messages carrying details skip the model; otherwise the planner `orders` action (replacing `orders_unavailable`, prompt `web-assistant-0.1.7`) routes to the same path. Typed details remain in chat history, the seller inbox and later model context. No order changes, cancellation or courier data through chat |
| D028 | Inbox AI sources and shared lookup limiter (2026-10-17) | User chose the remaining 0.1 items. The seller inbox shows, for each assistant web reply, the evidence already stored on its `WebTurn` (product, policy or order IDs/versions), model and prompt version, and marks inbound messages whose turn failed with the error code; seller replies are never labeled AI. Tracking and chatbot lookup failures move from process memory to the `lookup_failures` table so all API workers share one limit; only SHA-256 key hashes and timestamps are stored and expire after the 15-minute window. Verified on SQLite, then on PostgreSQL under D029 |
| D029 | Local PostgreSQL verification (2026-10-17) | User chose a portable PostgreSQL 17.11 server with pgvector 0.8.7 built from source, kept outside the repository (no Docker or admin rights available), listening only on 127.0.0.1 with a random password and a disposable `dukaan_test` database. The full API suite runs against it through `TEST_DATABASE_URL`. A new concurrent duplicate-order test exposed and now guards a PostgreSQL-only bug (duplicate key raised at flush, outside the replay handler). The limiter's check and insert are not atomic on PostgreSQL; small bursts over the limit are accepted. Compose startup remains unverified |

## Unresolved before relevant release

- WhatsApp business assets, permitted recipient, public HTTPS host and supported
  Graph API version; production versus test app strategy.
- Research LLM/embedding comparison, embedding dimensions, reviewed aliases and thresholds.
- Production seller authentication, deployment region, data retention and privacy notice.
- Commercial n8n license/credential model and first consenting pilot shop.

Runtime documentation consulted: [FastAPI SQL databases](https://fastapi.tiangolo.com/tutorial/sql-databases/),
[SQLAlchemy](https://docs.sqlalchemy.org/en/20/intro.html),
[pgvector](https://github.com/pgvector/pgvector),
[n8n Docker](https://docs.n8n.io/hosting/installation/docker/),
[n8n WhatsApp Trigger](https://docs.n8n.io/integrations/builtin/trigger-nodes/n8n-nodes-base.whatsapptrigger/),
[WhatsApp policy](https://business.whatsapp.com/policy).
Check current platform terms and image tags before deployment; consultation is not live integration verification.
