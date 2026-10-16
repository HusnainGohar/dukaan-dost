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

### Live setup in progress (15 October 2026)

The development app and business portfolio have been created in Meta. Meta has
provisioned a test sender and the user's recipient is selected. The private
access token is saved locally and a read-only sender API request succeeded.
Meta's dashboard reports a test send, but the user has not received it; delivery
is still unverified. Do not infer delivery from that notification or the sender's
quality rating. App secret, webhook subscription and live inbound evidence are
still pending.

The user requested a no-domain temporary tunnel. An exact-path loopback gateway
has been added for that purpose, with 22 passing focused tests. New gateway work
is not part of checkpoint `df1bae9`; it remains uncommitted until authorized.
Only the gateway will be exposed; public catalog/admin routes must remain blocked.
The gateway and temporary Cloudflare tunnel were started and publicly checked:
catalog/admin, documentation and health paths return 404; unsigned intake is
rejected by the still-disabled API. No callback subscription or worker has been
enabled. The user reports that local settings other than the app secret are saved.
Revealing the app secret is blocked by Meta password reauthentication; the user
must resolve that through Meta's account recovery. Do not restart the API with
enabled-but-incomplete settings or disable signature verification to bypass this.
Full API/repository verification after the gateway addition: **94 passed**.
The first run was blocked during fixture migrations by the incomplete enabled
local channel settings. The successful rerun sets `WHATSAPP_ENABLED=false` only
in the test process; signed-channel tests explicitly enable their fictional
configuration. No private local settings were overwritten. Ruff and diff checks
also pass; the seven earlier browser checks were not rerun for this backend-only change.

Subsequent live verification: private settings validate and the public challenge
returns the exact expected response; public admin/docs/health paths remain 404.
After a password/session change invalidated the previous token (190/467), the user
saved a fresh token, and sender/account API reads succeeded. The app was missing
from the WABA subscription; explicit subscription now succeeds and was read back.
Meta's `messages` webhook field is subscribed. A stopped temporary tunnel was
restored with a new hostname and the user reverified Meta's callback.

Real inbound intake and outbound acceptance are now observed: two inbound jobs,
one accepted outbound attempt, and a signed asynchronous failed-delivery event
with `META_131031`. The phone reply was not received. Failure correctly switched
the conversation to human mode; later work is blocked rather than retried.
Meta's messaging Health Status API reports overall `BLOCKED`, citing WABA
payment error 141006 and business verification/profile errors 141010/131000.
The profile is missing Legal Name, Country and Website. These are provider
account gates, not evidence of a working delivered conversation. SIP/calling
warnings are unrelated to this text-only test. The user must review accurate
business details and Meta's account requirements; do not fabricate verification
data, automatically add billing or bypass provider restrictions.

Business Support Home explicitly shows the test WABA as restricted, with a
verification-required notice and a "Permanent" duration label. No "Request
review" control was offered; "Start Verification" was available. The user
confirmed this is a student/development project without a registered business
or website, so verification was not started. Contact support classified the
draft issue as "Disabled or restricted asset". Its asset picker offered the
owning Dukaan Dost business portfolio rather than the test WABA; that portfolio
was selected with the affected WhatsApp IDs supplied in the description.
The user started Chat with Meta's automated support. A read-only restriction
check and WhatsApp specialist routing were requested; no files were attached.
The automated response reported no portfolio enforcements it could resolve,
claimed it could not inspect the test WABA's enforcement details due to asset
access, and offered no specialist handoff. These are automated support claims,
not independently verified permission findings or a successful review.
No case reference or restriction resolution has been confirmed.
Subsequent read-only permission checks in Business Settings show the signed-in
user has "Full access / Everything" on the portfolio. The test WABA is owned by
Dukaan Dost, and its People tab lists the same user under "People with full
access". The visible permissions therefore do not support the automated chat's
missing-admin-access explanation. No permissions were changed.

On 2026-10-16, a focused escalation was sent in the existing official support
chat, correcting the permission finding and requesting WhatsApp Cloud API manual
review, a case reference, or an exact official alternative. The message was
confirmed "Sent". Automated support explicitly declined human transfer and a
case number, and suggested developer support; its explanations of possible
restriction causes remain unverified. The developer portal exposed no Direct
Support option during inspection. Its bug-report creation page instead showed
"No access to Platform Bug Reporting Tool", listing developer registration and
an Administrator/Developer role on an app more than 24 hours old as prerequisites.
The failed prerequisite was not identified. No developer bug report was
submitted, no screenshots or private data were attached, and the restriction
remains unresolved.
The user confirmed the app is more than 24 hours old. Direct inspection of
the app's Roles Table lists the user as Administrator. Retrying the developer
bug-report page still shows the same access denial, despite that visible role
and the user-reported app age. No role change or additional waiting period is
established as a remedy.
The developer support portal links to the private Facebook Developer Community.
Its rules explicitly state it is not a support channel. With user approval,
membership was requested; the user submitted the membership form after reviewing
the rules. The page confirms "Your membership is pending". No community question
has been published and no support ticket resulted from joining. Any eventual
question should request guidance on the official route without private account
details, rather than ask community members to unlock the account.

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
