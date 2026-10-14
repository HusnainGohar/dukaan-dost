# Dukaan Dost

A WhatsApp-first Roman Urdu ecommerce assistant for Pakistani shops.
Customers will ask questions on WhatsApp; sellers use a separate React dashboard.
Website customer chat is deferred to Version 0.5.

**Version 0.0: locally verified and approved as a checkpoint; external release acceptance pending.**
**Current branch: Version 0.1, verified channel adapter and operational inbox in development.**
Real WhatsApp and AI are not connected. No research results are claimed.

Implemented on the new branch: signed WhatsApp webhook/challenge handling, durable
deduplicated intake, delivery-status processing, a bounded connection-test reply
worker, and seller inbox/handover/recovery controls. Local tests do not establish
that a phone received a message. AI/RAG integration remains gated until the basic
real messaging check required by the guide is verified.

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
record is store scoped. Human takeover must pause automation. COD ordering later
requires explicit acceptance of a fresh quote and idempotent confirmation.

See [roadmap](docs/roadmap.md), [architecture](docs/architecture.md),
[research protocol](research/protocol.md), and [decisions](docs/decisions.md).
