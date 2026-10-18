# Architecture

## Implemented foundation and channel adapter

```text
Seller browser (React / TypeScript / Vite)
  -> /api proxy in local Vite
  -> FastAPI development bearer authorization
  -> server-configured store context
  -> SQLAlchemy -> PostgreSQL (deployment) or SQLite (local fallback)

n8n manual readiness workflow -> FastAPI /health
Alembic -> explicit schema migration (+ pgvector extension on PostgreSQL)
Seed CLI -> fictional catalog/policies; never resets existing records

Customer browser (/shop)
  -> opt-in read-only catalog/policy /api/shop/* (no seller token)
  -> server-configured STOREFRONT_STORE_ID
  -> active catalog + customer-safe variant views + policies
```

The n8n editor is internal and bound to localhost. Its metadata is stored in a
separate persistent volume, not in the application's business database.
The web dev server runs on the host; Compose runs PostgreSQL, migration, seed,
API and n8n services. An opt-in `whatsapp` profile starts the configured reply
worker. See [setup](setup.md).

## Current Version 0.1 channel path (locally tested, not live verified)

```text
Meta webhook -> bounded raw-body HMAC verification -> account/phone/store mapping
  -> atomic customer/conversation/message + unique durable job
Separate worker -> database lease -> ordered pending job -> persisted reply intent
  -> current messaging-window + human-mode checks -> official Graph API
Delivery callbacks -> persisted deduplicated status events -> monotonic status view
Seller inbox -> scoped message/failure reads -> takeover/resume/manual recovery
```

Basic replies explicitly say this is a connection test and AI is inactive.
The backend maps one configured business account/number to one store; there is
no public store-selection field or general multi-number onboarding.
Non-text messages create a visible blocked record and switch to human mode;
media is not downloaded or sent to a model.

One global database lease serializes the small demo workload across workers.
The sending intent commits before the remote call. Unknown send outcomes or
interrupted sends require manual review, never automatic resend. Confirmed provider
rejections have bounded retries. Confirmed asynchronous delivery failure can be
explicitly retried; its previous message/provider ID remains available.
The worker rechecks human mode under a conversation lock before sending.
See [channel module](modules/whatsapp-channel.md) for tradeoffs and limits.

## Implemented local shared assistant slice

Decision D023 advances the customer web channel while Meta remains blocked.
D025 selects local Ollama/Qwen after storefront verification:

```text
Private anonymous tab capability -> scoped persistent web conversation/turn UUID
  -> local Qwen structured planner -> backend product/policy facts
  -> local Qwen structured reply -> persisted evidence/model/prompt metadata
  -> final takeover/cancellation check -> web chat
Seller takeover -> cancel unfinished web turns -> authenticated manual web reply
Optional (D031): CHAT_RETRIEVAL=vector -> pgvector/SQLite candidates feed the planner
Optional (D031): CHAT_ENGINE=n8n -> backend signs state -> n8n webhook
  -> backend step endpoint (begin/plan/answer) <-> n8n relays Ollama calls
  -> signed result verified for this turn -> persisted by the backend
Later: WhatsApp -> shared assistant -> WhatsApp outbox
```

Customer sessions, chat endpoints, direct AI read tools and seller replies are
implemented. Vector retrieval and the n8n relay engine are optional and off by
default. In both, n8n and the embeddings only influence which candidates and
model calls happen; the backend still validates IDs, reloads live prices and
stock, and owns persistence. Web chat uses a
24-hour capability, not the development seller token or verified customer identity.
Storefront COD orders and private tracking (order number plus checkout mobile
number, not an enumerable order ID) are implemented under D026; chat cannot read
orders yet. COD transactions remain backend-owned.
Web tests will not establish WhatsApp delivery or compliance.
Decision D024 removes the offline simulator. The storefront chatbot is the
development interface: product/policy questions first, then backend-owned
order/shipping lookup once orders exist. An order number is a lookup key, not
authorization; verify ownership through the customer session or another approved
verification flow before exposing private details. That verification mechanism
must be chosen when customer identity/order work is implemented.
The planner cannot choose the store or mutate business records. Selected active
products/topics are validated against trusted scope; output schema validation
does not guarantee factual correctness. Errors do not generate fake fallback
answers. See [storefront chatbot](modules/storefront-chat.md) for bounds,
retry/lease recovery and the distinction between automated fixtures and inference.

## Retained WhatsApp assistant target (not implemented)

```text
WhatsApp -> verified webhook adapter -> durable message/event intake
  -> trusted receiving-number/store mapping -> per-conversation processing
  -> shared n8n AI workflow -> approved API tools / store-scoped pgvector
  -> validated structured reply -> persisted reply + outbox -> WhatsApp
Delivery statuses -> delivery state only, never a customer turn
```

Use backend retrieval tools rather than trusting model-provided store filters.
Stable policies/descriptions are embedded; live prices and stock are read from
the database. Stage and validate source versions before activation. Record model,
dimension, prompt, source and retrieval versions. Human mode bypasses the agent.

## Trust boundaries

- The local demo token grants access only to `DEV_STORE_ID` selected by the server.
  It is not a general seller identity or a production authentication system.
- Store IDs in request bodies are forbidden. Product/variant reads and writes
  filter by trusted store context; composite foreign keys prevent mixed-store links.
- The future channel adapter must verify webhook signatures and assign identities.
  Customer text and retrieved documents are untrusted data.
- Provider credentials stay on the server/in n8n's credential store.
- Keep public HTTPS webhook ingress separate from private administration.
- Local customer browsing is explicitly enabled and server-scoped independently
  of seller identity. Its response schema omits SKUs, exact inventory counts and
  seller-only metadata. Separate capability-scoped chat writes cannot change
  catalog data; no customer order endpoint exists yet.

## Data and invariants

Foundation: stores, products, variants, policies, customers, conversations, messages.
Migration `0002_whatsapp` adds durable WhatsApp jobs, status events, a seeded worker
lease, and a reply-to link retaining the provenance of repeated delivery attempts.
Migration `0003_web_chat` adds hashed capability sessions and persistent UUID turns
with processing/complete/failed/cancelled states and source/model/prompt metadata.
Amounts are integer PKR minor units (100 minor units = PKR 1), never floats.
SKUs are unique per store. Prices and stock cannot be negative. Products may be
archived; live variant lookup excludes archived products. Channel provider IDs
have a store/channel uniqueness constraint in preparation for intake deduplication.
Actual intake and the basic text worker use these constraints. The web assistant
loads the last eight messages explicitly; storing history is not unlimited model memory.

Future migrations add multi-number mappings, tool audit
and media. Migration `0006_orders` adds orders, order items and status events;
`0007_lookup_failures` adds the shared hashed lookup-failure limiter table;
`0008_knowledge_chunks` adds the optional store-scoped embedding index (pgvector
`vector` on PostgreSQL, JSON text on SQLite);
carts stay client-side and quotes are computed per request, not stored.
Avoid migrating unimplemented commercial schemas prematurely. See [catalog module](modules/catalog-api.md).

## Reliability and production gaps

Foundation edits are committed transactionally and duplicate create requests
that violate constraints roll back completely. COD order placement decrements
stock with conditional updates in one transaction and is idempotent per request
ID; this is verified on SQLite and a local PostgreSQL 17/pgvector test server,
including concurrent duplicate submissions ([orders](modules/orders.md)).
Production seller authentication, TLS, tenant provisioning, production n8n hosting
and retention automation remain future work. Local SQLite does not prove
PostgreSQL locking or cross-process reliability; pgvector retrieval is tested on
the local PostgreSQL 17/pgvector server.
