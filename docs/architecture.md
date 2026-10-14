# Architecture

## Implemented foundation

```text
Seller browser (React / TypeScript / Vite)
  -> /api proxy in local Vite
  -> FastAPI development bearer authorization
  -> server-configured store context
  -> SQLAlchemy -> PostgreSQL (deployment) or SQLite (local fallback)

n8n manual readiness workflow -> FastAPI /health
Alembic -> explicit schema migration (+ pgvector extension on PostgreSQL)
Seed CLI -> fictional catalog/policies; never resets existing records
```

The n8n editor is internal and bound to localhost. Its metadata is stored in a
separate persistent volume, not in the application's business database.
The web dev server runs on the host; Compose runs PostgreSQL, migration, seed,
API and n8n services. See [setup](setup.md).

## Target Version 0.1 (not implemented)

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

## Data and invariants

Foundation: stores, products, variants, policies, customers, conversations, messages.
Amounts are integer PKR minor units (100 minor units = PKR 1), never floats.
SKUs are unique per store. Prices and stock cannot be negative. Products may be
archived; live variant lookup excludes archived products. Channel provider IDs
have a store/channel uniqueness constraint in preparation for intake deduplication.
No message intake or processing is implemented merely by creating these tables.

Future migrations add channel mappings/jobs, knowledge chunks, tool audit,
outbox, carts, quotes, order snapshots and media. Avoid migrating unimplemented
commercial schemas prematurely. See [catalog module](modules/catalog-api.md).

## Reliability and production gaps

Foundation edits are committed transactionally and duplicate create requests
that violate constraints roll back completely. No order flow exists yet.
Production seller authentication, TLS, tenant provisioning, messaging retries,
outbox and retention automation remain future work. Local SQLite does not prove
PostgreSQL locking, pgvector retrieval, or cross-process reliability.
