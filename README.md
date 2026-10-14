# Dukaan Dost

A WhatsApp-first Roman Urdu ecommerce assistant for Pakistani shops.
Customers will ask questions on WhatsApp; sellers use a separate React dashboard.
Website customer chat is deferred to Version 0.5.

**Version 0.0: locally verified and approved as a checkpoint; external release acceptance pending.**
WhatsApp and AI are not connected. No research results are claimed.

## Monorepo

| Location | Responsibility |
|---|---|
| [apps/web](apps/web/) | React/TypeScript seller dashboard; customer web chat later |
| [services/api](services/api/) | FastAPI, authorization, catalog, persistence and migrations |
| [workflows/n8n](workflows/n8n/) | Sanitized workflow definitions and setup |
| [ai](ai/) | Shared AI contracts and future prompts/retrieval configuration |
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

See [WhatsApp setup](docs/whatsapp-setup.md) for the exact external prerequisites,
[progress](docs/progress.md) for evidence and blockers, and
[code map](docs/code-map.md) for implementation entry points.

## Version control

Remote: https://github.com/HusnainGohar/dukaan-dost

Owner: `HusnainGohar`

Base branch: `main`; current development branch: `version/0.0`.

Each version has a separate branch. Approval is required before merging it into
`main`, then the next version branch is created. Initial branches have no commits
until commit authorization is given. Configuring `origin` does not create a hosted
repository or publish anything. Release tags also require authorization and
verified acceptance evidence.

## Product rules

RAG answers policies and descriptive searches; live backend tools answer current
price, stock and order status. Business operations stay in the backend. Every
record is store scoped. Human takeover must pause automation. COD ordering later
requires explicit acceptance of a fresh quote and idempotent confirmation.

See [roadmap](docs/roadmap.md), [architecture](docs/architecture.md),
[research protocol](research/protocol.md), and [decisions](docs/decisions.md).
