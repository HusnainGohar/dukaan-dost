# Decisions

| ID | Decision | Rationale / limitation |
|---|---|---|
| D001 | One monorepo, remote owned by HusnainGohar | Keep app, workflows and research versioned together; publication requires explicit authorization |
| D002 | `main` base, `version/0.0` first | Reversible naming default; approval before merge and next branch, explicit authorization for commits/tags/push |
| D003 | WhatsApp first, web = seller dashboard | Customer web channel is Version 0.5; internal harnesses are not WhatsApp |
| D004 | FastAPI + SQLAlchemy + Alembic | Explicit models/migrations, typed API envelopes, importable `src` package |
| D005 | PostgreSQL + pgvector deployment; SQLite fallback | Docker/PostgreSQL absent in the initial environment; fallback is labeled and cannot satisfy PostgreSQL gates |
| D006 | Development-only bearer token, one server-configured store | No public demo admin; fail closed unless enabled with a >=32-character private token; production enabling is rejected |
| D007 | Integer PKR minor units | Preserve exact values in the database, JSON and UI parsing |
| D008 | Fictional 18-product shop plus isolation fixture | Includes similar black kurtas, zero-stock sizes and an archived item; no real customer data |
| D009 | Seed inserts missing records, never resets edits | Safe to rerun/restart; fixture revisions need explicit migrations or new test databases |
| D010 | No model/provider selection yet | A small reviewed development comparison must precede the decision; no model keys required for 0.0 |
| D011 | n8n uses separate local metadata persistence | No access to application tables by default; its editor stays localhost-only |
| D012 | Text research first; all initial cases draft | No held-out test results, review claims, novelty claims or fabricated scores |
| D013 | Dependency versions pinned from package registries | Exact npm lock and Python runtime/dev locks; compatible Node >=22.12 and Python 3.13 tested locally |
| D014 | Version 0.0 approval gate before 0.1 implementation | Respect requested branch flow instead of mixing both versions in one unapproved branch |
| D015 | Approved 0.0 checkpoint `0d8ae33` on main; develop 0.1 separately | Local commit/incorporation and next branch explicitly authorized; no release tag or push |
| D016 | Backend adapter verifies raw-body signatures and fixed account/number/store mapping | Customer text, contact profile names and client-selected IDs cannot select store context |
| D017 | One global leased worker for the initial shop | Serializes durable jobs across restarts/processes; throughput is intentionally limited until measured scaling work |
| D018 | Unknown outbound outcomes require manual review, not resend | Graph message sending has no supplied idempotency key; do not claim exactly-once remote delivery |
| D019 | Stop free-form sends outside 24 hours; template sender not yet implemented | An explicit `APPROVED_TEMPLATE_REQUIRED` block is safer than a policy-violating fallback |
| D020 | AI connection remains gated on basic real messaging | Local verified adapter tests do not satisfy the guide's required live-first sequence; model choice remains unevaluated |
| D021 | Disable HTTP access logs for webhook deployment | Verification query strings can contain private verification tokens; edge proxy logs must also redact or omit them |

## Unresolved before relevant release

- WhatsApp business assets, permitted recipient, public HTTPS host and supported
  Graph API version; production versus test app strategy.
- LLM/embedding providers, embedding dimensions, reviewed aliases and thresholds.
- Production seller authentication, deployment region, data retention and privacy notice.
- Commercial n8n license/credential model and first consenting pilot shop.

Runtime documentation consulted: [FastAPI SQL databases](https://fastapi.tiangolo.com/tutorial/sql-databases/),
[SQLAlchemy](https://docs.sqlalchemy.org/en/20/intro.html),
[pgvector](https://github.com/pgvector/pgvector),
[n8n Docker](https://docs.n8n.io/hosting/installation/docker/),
[n8n WhatsApp Trigger](https://docs.n8n.io/integrations/builtin/trigger-nodes/n8n-nodes-base.whatsapptrigger/),
[WhatsApp policy](https://business.whatsapp.com/policy).
Check current platform terms and image tags before deployment; consultation is not live integration verification.
