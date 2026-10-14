# Progress and evidence

## Current state

Version 0.0 is **approved as a local checkpoint**, committed at `0d8ae33`.
`main` and `version/0.0` both contain that initial commit. Since the repository
was empty, `main` was established at the checkpoint; the merge reports already
up to date and ancestry was verified. Current branch is `version/0.1`.
On 15 October 2026, the user authorized committing and pushing its current
checkpoint for testing and a full walkthrough, explicitly deferring the merge.
This is not Version 0.1 release approval; `main` remains unchanged.

Remote: `https://github.com/HusnainGohar/dukaan-dost`. Publication is authorized
only for the current version branch; Git history and upstream status are the
publication record. No release tag or hosted repository creation is authorized.
External checks remain release blockers; checkpoint publication does not waive them.

## Version 0.1 channel milestone

Implemented:

- Raw-body HMAC verification, subscription challenge and fixed trusted
  business-account/number/store mapping. Disabled/incomplete setup fails closed.
- Atomic persisted intake, provider-ID deduplication, concurrent replay handling,
  conversation history and separate deduplicated delivery events.
- New explicit migration `0002_whatsapp`, preserving the existing catalog.
- Durable globally leased worker for ordered basic text replies; accepted versus
  delivered/read states, bounded provider-rejection retries, 24-hour free-form
  window block, human-mode checks and visible unsupported messages.
- No automatic resend after transport uncertainty/interrupted send. Manual
  recovery preserves earlier provider message IDs and requires acknowledgement
  for closing unknown outcomes.
- Real seller inbox, message/job/delivery inspection, takeover/resume and explicit
  failed-job retry/closure. No mock phone conversation is inserted in the local shop.
- Opt-in Compose worker profile and safe webhook-only ingress instructions.

Verified locally in this continuation:

| Check | Outcome |
|---|---|
| API/repository suite | **72 passed**, including the earlier foundation checks, signed intake/concurrent replay, sender transport, status races, failures/recovery, send-time window expiry and wrong-store access |
| Browser suite | **7 passed**: six real-API checks, including signed fictional intake and takeover/resume, plus an isolated truncated-history presentation fixture |
| Strict TypeScript + production build | Passed |
| Ruff check/format | Passed |
| Persistent local migration + model drift | Upgraded to `0002_whatsapp`; `alembic check` reports no new upgrade operations |

The HTTP sender is tested with an injected fake transport; it has not called Meta.
The basic Roman Urdu response explicitly says AI is inactive and is not a product
or policy answer. No model, embeddings, n8n agent or RAG is implemented. The guide
requires basic real inbound/outbound verification before connecting AI; that next
integration gate is blocked by the private external setup listed below.

## Implemented

- Python `src` package, explicit Alembic migration and SQLAlchemy foundation.
- Store-scoped catalog reads/create/edit, policy reads and conversation summaries.
- Strict commercial validation, integer minor units, constraint conflict handling,
  request IDs, store isolation and fail-closed development access.
- Idempotent fictional seed: 18 clothing products, variants and six demo policies,
  plus a separate one-product isolation fixture.
- Connected React seller catalog, create/edit forms and policy screens.
  The current inbox replaces the foundation conversation shell; orders remain
  an explicitly incomplete shell.
- PostgreSQL/pgvector/API/n8n Compose definition and inactive readiness workflow.
- Required project/module documentation, branch approval rules and WhatsApp setup.
- Research protocol, proposal/data card, literature starting matrix and 36
  synthetic unreviewed development cases with a hash manifest.

## Verified locally

Initial foundation verification date: 14 October 2026. The approved tested
checkpoint is `0d8ae33`; no release tag exists. The following is historical
foundation evidence, separate from the current 0.1 checks above.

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
| Basic real WhatsApp | Meta app/test sender, allowed verified recipient, private access token/app secret/verify token, sender/account IDs, supported Graph version and webhook-only public HTTPS ingress; adapter/worker code is ready for this check |
| AI conversation / RAG | Basic real messaging verification, reviewed provider comparison, selected LLM/embedding config and credentials, ingestion/tool/workflow implementation |
| Production access | Real seller authentication/authorization, TLS/private administration, privacy/retention/backup controls |
| Release | Testing/full walkthrough, 0.1 approval and separate merge/tag authorization; required live acceptance/demo evidence. Current checkpoint commit/push is authorized, not release approval |

Reserved WhatsApp/model fields are empty. No real inbound/outbound message,
conversation history, model response, n8n run or research score is claimed.
SQLite checks do not prove PostgreSQL locking, vector behavior or deployment success.

## Handoff

Follow [setup](setup.md) to run services, [workflow instructions](../workflows/n8n/README.md)
to import the internal check, and [WhatsApp setup](whatsapp-setup.md) for secure
configuration. Keep credentials in local/deployment secret storage, not chat.

Next: configure the private Meta sender and webhook-only HTTPS ingress, run the
basic worker and verify a real phone message/reply. Record anonymized evidence
instead of inferring success from tests. Then review provider candidates and
implement scoped tools, pgvector ingestion/retrieval and the n8n agent. Remain on
`version/0.1` until its approval. Commit/push of this checkpoint is authorized;
merge, release tagging and the next version branch remain deferred.

Version 0.2 later adds COD carts/quotes, explicit confirmation, transactional
idempotent orders, live order dashboard and full seller handover controls.

Suggested 0.1 commit message (not executed):
`feat: add verified WhatsApp intake and durable basic delivery`
