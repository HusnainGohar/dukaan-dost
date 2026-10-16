# Catalog API and persistence

## Purpose and source

`services/api/src/dukaan_api/main.py:create_app` builds the application from
`config.py:Settings` and `db.py:make_engine`. `models.py` owns the relational
foundation, `schemas.py` validates contracts, and `seed.py:seed` inserts demo data.
The `src` package is installed as `dukaan-dost-api`; imports do not rely on
ad-hoc `sys.path` changes. Alembic configuration points at explicit migrations.

## HTTP contracts

All successful responses are `{status:"success",data:...,error_code:null,request_id}`.
Known errors have `status:"error"`, `data:null`, a stable `error_code` and request ID.
Each request receives a server-generated UUID and `X-Request-ID`; responses are
`Cache-Control: no-store`. Request input/database parameters are not reflected in errors.

| Method and path | Contract |
|---|---|
| `GET /health` | Public local readiness: database, applied revision, PostgreSQL extension status |
| `GET /api/store` | Trusted configured store and PKR currency |
| `GET /api/catalog/products` | `q`, `include_archived=false`, `limit=1..100`, `offset>=0`; returns items/total/limit/offset |
| `GET /api/catalog/products/{id}` | Seller-scoped product details, including archived items |
| `POST /api/catalog/products` | Title, description, category, active and 1..100 variants; returns 201 |
| `PATCH /api/catalog/products/{id}` | Nonempty subset of title/description/category/active |
| `GET /api/catalog/variants/{id}` | Current commercial facts; archived parent returns 404 |
| `PATCH /api/catalog/variants/{id}` | Nonempty subset of SKU, integer price minor units and stock |
| `GET /api/policies` | Store-scoped policy IDs, topics, content and source version |
| `GET /api/conversations` | Real persisted summaries; first 100 ordered by ID, empty until intake |
| `GET /api/conversations/{id}` | Store-scoped latest 100 messages, job/delivery states, errors, attempts and truncation flag |
| `PATCH /api/conversations/{id}/mode` | Explicit bot/human transition |
| `POST /api/whatsapp/jobs/{id}/action` | Controlled retry or close, unknown-outcome acknowledgement required |

See `/docs` and `/openapi.json` on the running API for success/input schemas.
Seller `/api` routes require a development bearer token. The separately opt-in
`/api/shop/*` read-only routes use server-configured customer store scope without
seller credentials; see [customer storefront](customer-storefront.md).
Public signed channel routes are documented in the [channel module](whatsapp-channel.md).
No browser customer chat, order or AI tool endpoint exists.

## Data flow and invariants

Request -> development authorization -> `DEV_STORE_ID` -> validated body/filter
-> SQLAlchemy query/transaction -> typed view -> envelope.
Unknown request-body fields and null/empty patches are rejected. The client cannot
select `store_id`. Escaped parameterized substring search preserves literal `%`
and `_`; it is not semantic retrieval or Roman Urdu normalization.

Tables: stores, products, variants, policies, customers, conversations, messages.
Variant/product, conversation/customer and message/conversation composite foreign
keys enforce matching store scope. Verified channel intake now uses the message
uniqueness constraint and durable jobs. `0002_whatsapp` adds delivery events, a
worker lease and reply-to links for attempt history.

Stock and prices are nonnegative. JSON integers are strict: floats, bools and
numeric strings are rejected for commercial fields. PKR amounts use minor units.
The API bounds prices at 2,000,000,000 and stock at 1,000,000.
SKU format is uppercase letters/digits/underscore/hyphen, <=64 chars, unique per
store. Create product + variants commits once; any constraint conflict rolls back.

`0001_foundation` explicitly creates tables/indexes and enables pgvector on
PostgreSQL. It does not create embeddings. Downgrade drops only application
foundation tables, leaving the shared extension managed by the database owner.
The seed fixture generates size/color combinations with deterministic IDs/SKUs;
the last size of multi-size products is out of stock. Single-size accessories
retain their supplied stock. Existing products/policies are never overwritten.

## Configuration and errors

`DATABASE_URL`, `APP_ENV`, `DEV_ADMIN_ENABLED`, `DEV_ADMIN_TOKEN`, `DEV_STORE_ID`,
`CORS_ORIGINS`, `STOREFRONT_ENABLED`, `STOREFRONT_STORE_ID`; see [setup](../setup.md).
Production refuses both the demo access path and enabling this local storefront.
Responses: 401 `UNAUTHORIZED`; 404 missing store/product/variant; 422 `INVALID_INPUT`;
409 `CONSTRAINT_CONFLICT`; 503 unconfigured seller auth, migration/extension
readiness or `DATABASE_UNAVAILABLE`. Failures log status/code/request ID, not private
input. Database exceptions identify their class only; no raw parameters are logged.

## Tests and modifications

`services/api/tests/test_foundation.py` exercises migrations/model drift,
upgrade/downgrade, restart persistence, precision, authentication, both-store
isolation, constraints, atomic creation, literal search, CORS and health failures.
Run commands in [setup](../setup.md). The same suite optionally uses disposable
PostgreSQL schemas, but SQLite results alone do not verify PostgreSQL.

For schema changes add a new explicit Alembic revision, update models/contracts,
then run `alembic check` and tests. Preserve historical revisions. Future channel
identity must come from verified adapter context, not this seller demo token.
Production auth, optimistic edit conflict control, audit history, policy editing,
bulk import and additional variant creation are not implemented.
