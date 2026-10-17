<img src="apps/web/public/brand/dukaan-dost.svg" alt="Dukaan Dost: a friendly shopfront in a chat bubble" width="88" height="88">

# Dukaan Dost

A Roman Urdu ecommerce assistant for Pakistani shops. Development now starts with
a customer storefront and local AI chatbot alongside the seller dashboard,
followed by COD checkout/private order tracking and WhatsApp integration.
The existing real WhatsApp adapter is preserved for later integration; the
offline simulator has been removed from the development plan and source.
See the [visual identity guide](docs/branding.md) for the shared logo and usage.

**Version 0.0: locally verified and approved as a checkpoint; external release acceptance pending.**
**Current branch: Version 0.1, storefront-first local MVP in development.**
Real signed WhatsApp inbound was observed, but outbound phone delivery is blocked
by Meta's test-account restriction. Experimental opt-in web chat uses local Ollama/Qwen;
see [progress](docs/progress.md) for actual inference evidence. No research results are claimed.
The small model's Roman Urdu policy-answer quality is not accepted; a larger
user-approved 4B candidate download failed with a DNS error and remains pending.

Implemented on the new branch: signed WhatsApp webhook/challenge handling, durable
deduplicated intake, delivery-status processing, a bounded connection-test reply
worker, and seller inbox/handover/recovery controls. Local tests do not establish
that a phone received a message. User-approved decision D023 removes real WhatsApp
delivery as a prerequisite for web AI development; channel acceptance stays separate.
After storefront verification, the user selected local Ollama with `qwen3:1.7b`
as an engineering starting point, not a research benchmark winner.

The opt-in local [customer storefront](docs/modules/customer-storefront.md) at
`/shop` browses the active catalog, product variants, exact prices, availability
and policies without a seller token. The seller dashboard stays at `/`.
The opt-in [chatbot](docs/modules/storefront-chat.md) answers product/policy
questions, persists private tab sessions and supports seller takeover/replies.
Customers can add items to a cart, place cash-on-delivery orders and privately
track them with order number plus mobile number; sellers confirm, ship, deliver
or cancel orders ([orders guide](docs/modules/orders.md)). There is no payment
provider or courier integration, and statuses are seller-maintained.

The chatbot can report an order's status once the customer provides the order
number and checkout mobile number; the backend verifies both, as on the Track
order page, and an order number alone never exposes order data. The model never
reads or verifies orders. The same assistant and backend tools will later serve
WhatsApp.

## Monorepo

| Location | Responsibility |
|---|---|
| [apps/web](apps/web/) | React/TypeScript customer storefront, chat and private seller dashboard |
| [services/api](services/api/) | FastAPI, authorization, catalog, persistence and migrations |
| [workflows/n8n](workflows/n8n/) | Sanitized workflow definitions and setup |
| [ai](ai/) | Shared AI boundary and research/retrieval direction |
| [research](research/) | Protocol, draft development cases and reproducibility manifests |
| [infra](infra/) | Docker and deployment configuration |
| [data/demo](data/demo/) | Fictional catalogs and policies |
| [docs](docs/) | Architecture, roadmap, module guides and progress |

## Start here

Follow [setup](docs/setup.md) for either:

1. PostgreSQL/pgvector + API + n8n through Docker Compose (preferred integration target).
2. An explicitly limited SQLite local development path with no Docker or paid model keys.

The dashboard runs with `npm.cmd run dev` from `apps\web` after installing its
locked dependencies. It connects to the API on port 8000 and requires your private
development admin token. Never put a provider key in the browser.
To browse the customer shop, enable `STOREFRONT_ENABLED=true` on the local API
and open http://127.0.0.1:5173/shop. The public read-only shop is separately
scoped by `STOREFRONT_STORE_ID`; seller access remains authenticated.

See [WhatsApp setup](docs/whatsapp-setup.md) for the exact external prerequisites,
[progress](docs/progress.md) for evidence and blockers, and
[code map](docs/code-map.md) for implementation entry points.

## Version control

Remote: https://github.com/HusnainGohar/dukaan-dost

Owner: `HusnainGohar`

Base branch: `main`; current development branch: `version/0.1`.

Each version has a separate branch. Approval is required before merging it into
`main`, then the next version branch is created. The approved 0.0 checkpoint is
commit `0d8ae33`, shared by `main` and `version/0.0`.
The user authorized committing and pushing the current `version/0.1` checkpoint
for testing and a full walkthrough. This is not merge or release approval;
`main` stays unchanged. Git history and upstream status record publication.
Release tags, merges and subsequent publication require explicit authorization.

## Product rules

RAG answers policies and descriptive searches; live backend tools answer current
price, stock and order status. Business operations stay in the backend. Every
record is store scoped. Human takeover must pause automation. COD ordering
requires explicit acceptance of a fresh quote and idempotent confirmation.

See [roadmap](docs/roadmap.md), [architecture](docs/architecture.md),
[research protocol](research/protocol.md), and [decisions](docs/decisions.md).
