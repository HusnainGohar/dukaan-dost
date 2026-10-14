# Progress and evidence

## Current state

Version 0.0 foundation is implemented locally and **approved as a local checkpoint**.
Current branch is `version/0.0`; remote is configured as
`https://github.com/HusnainGohar/dukaan-dost`. The user authorized the foundation
commit, local merge into `main`, and creation of `version/0.1` on 14 October 2026.
No release tag, push or hosted repository creation is authorized. Outstanding
external checks below remain release blockers, not waived by checkpoint approval.

## Implemented

- Python `src` package, explicit Alembic migration and SQLAlchemy foundation.
- Store-scoped catalog reads/create/edit, policy reads and conversation summaries.
- Strict commercial validation, integer minor units, constraint conflict handling,
  request IDs, store isolation and fail-closed development access.
- Idempotent fictional seed: 18 clothing products, variants and six demo policies,
  plus a separate one-product isolation fixture.
- Connected React seller catalog, create/edit forms and policy screens.
  Conversations and orders are explicitly incomplete shells.
- PostgreSQL/pgvector/API/n8n Compose definition and inactive readiness workflow.
- Required project/module documentation, branch approval rules and WhatsApp setup.
- Research protocol, proposal/data card, literature starting matrix and 36
  synthetic unreviewed development cases with a hash manifest.

## Verified locally

Initial verification date: 14 October 2026. Code is uncommitted; there is no
tested commit/tag to cite yet.

| Check | Evidence |
|---|---|
| API + repository-contract suite (SQLite) | 35 passed: 32 foundation checks plus three manifest/workflow/documentation-link checks; no warnings |
| Browser suite against real isolated SQLite API | 5 passed; exact price/stock edits, reconnection persistence, search/archives, filtered product creation, errors and mobile overflow |
| Strict TypeScript + production bundle | `npm.cmd run build` passed |
| Python lint and formatting | Ruff check/format passed for API and helper scripts |
| Dependency consistency | `pip check` passed |
| Research structure | 36 cases, 29 families; manifest generated with actual source hashes; no experiments |
| Packaged runtime | Wheel built, installed with the production lock into a clean virtual environment; `pip check`, import and application construction passed |
| Image tag availability | Python/pgvector tags and digests and n8n version tag resolved from registries; images were not pulled/built |
| Git ignores | Local environment, virtualenv, node_modules, database and browser artifacts excluded |
| Local service smoke | API health HTTP 200 (`sqlite`, vector `not_applicable`), dashboard HTTP 200, authenticated persisted catalog returns 18 products |
| Browser preview | Local development connection screen opened and visually inspected; no private token was exposed |

The root ignored `.env` was generated with distinct random local keys and SQLite
configuration. The root ignored `dukaan.db` was migrated/seeded. The local API
and dashboard were started on loopback for preview; their processes are attached
to the development session, not installed as persistent OS services.
See [setup](setup.md) to restart them. The dashboard's private token is read locally
from `.env`, never from chat or a committed file.

The first mobile browser run failed because the test expected a hidden sidebar
store label. The top bar now identifies the connected store at mobile widths and
the full browser suite passes. Filtered product creation is covered against stale
query refresh regressions. These fixes are not live channel evidence.

## Blocked / unverified

| Gate | Exact missing dependency or action |
|---|---|
| PostgreSQL/pgvector and Compose startup | Docker Desktop/Compose or a reachable configured PostgreSQL/pgvector runtime; neither command/runtime was available |
| PostgreSQL suite | Create disposable `dukaan_test` database and run with `TEST_DATABASE_URL` |
| n8n import/execution | Running n8n instance; manually import/execute the readiness definition |
| Basic real WhatsApp | Meta app/test sender, allowed verified recipient, private access token/app secret/verify token, sender/account IDs, supported Graph version, public HTTPS webhook, and the 0.1 verified adapter |
| AI conversation / RAG | 0.0 approval, reviewed provider comparison, selected LLM/embedding config and credentials, ingestion/tool/workflow implementation |
| Production access | Real seller authentication/authorization, TLS/private administration, privacy/retention/backup controls |
| Release | User approval and explicit commit/merge/tag/publication authorization; required acceptance/demo evidence |

Reserved WhatsApp/model fields are empty. No real inbound/outbound message,
conversation history, model response, n8n run or research score is claimed.
SQLite checks do not prove PostgreSQL locking, vector behavior or deployment success.

## Handoff

Follow [setup](setup.md) to run services, [workflow instructions](../workflows/n8n/README.md)
to import the internal check, and [WhatsApp setup](whatsapp-setup.md) for secure
configuration. Keep credentials in local/deployment secret storage, not chat.

Next: complete the authorized local checkpoint and create `version/0.1`.
Its first task is verified basic WhatsApp messaging,
then durable intake, n8n, retrieval, live tools and real-phone acceptance.

Version 0.2 later adds COD carts/quotes, explicit confirmation, transactional
idempotent orders, live order dashboard and full seller handover controls.

Suggested commit message (not executed):
`feat: establish v0.0 monorepo and store-scoped catalog foundation`
