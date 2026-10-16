# Roadmap

Checkboxes distinguish implementation from release acceptance. A version is not
released until approved, committed/tagged with authorization, and supported by
the required evidence. Estimates in the supplied guide are proposals, not promises.

## 0.0 - Foundation (approved local checkpoint)

- [x] Initialize local monorepo, remote configuration and `version/0.0`.
- [x] Importable API package, migrations and exact dependency pins.
- [x] Fictional 18-product clothing shop, variants, archived/out-of-stock cases and policies.
- [x] Store-scoped catalog reads, seller create/edit and persistence checks.
- [x] Connected seller catalog/policy screens; honest conversation/order shells.
- [x] PostgreSQL/pgvector, API and n8n Compose configuration.
- [x] Initial research protocol, synthetic draft cases and manifest validation.
- [x] Document WhatsApp prerequisites and missing account/configuration dependencies.
- [x] Verify 35 API/repository checks, five browser checks and the frontend build locally.
- [x] Verify the packaged wheel/runtime lock and responsive local API/dashboard.
- [ ] Verify Compose/PostgreSQL/pgvector from a fresh checkout.
- [ ] Import and execute the n8n readiness workflow.
- [ ] Verify basic real WhatsApp inbound/outbound messaging when configured.
- [x] User approval for local checkpoint, authorized commit `0d8ae33`, and incorporation into `main`.
- [ ] External acceptance, separately authorized release tag and demo evidence.

## 0.1 - Live WhatsApp text + RAG (current branch, incomplete)

- [x] Create `version/0.1` from the approved checkpoint on `main`.
- [ ] Verify basic messaging before adding AI.
- [x] Signed webhook, trusted receiving-number/account mapping, durable intake and deduplication (locally tested).
- [x] Separate delivery events, persisted history and leased global worker serialization (locally tested).
- [x] Basic Roman Urdu connection-test reply, 24-hour free-form window block and bounded delivery retries.
- [x] Visible failures, explicit uncertain-outcome handling and seller inbox takeover/resume.
- [x] Webhook-only development gateway for a temporary no-domain tunnel (22 focused tests); live subscription/delivery verification pending.
- [x] 72 API/repository checks and seven browser checks, migration/model consistency and production UI build.
- [ ] Review development cases and compare LLM/embedding candidates.
- [ ] Versioned store-scoped pgvector ingestion and retrieval.
- [ ] n8n agent with catalog, variant, knowledge and handover tools.
- [ ] Roman Urdu responses, requested language switching, clarification and human path.
- [x] Durable text-reply/outbox jobs, bounded retry and recovery; accepted/send/delivery states distinguished.
- [ ] Approved template sending, AI evidence display and end-to-end n8n agent integration.
- [ ] Real phone acceptance: context, live stock changes, replay, isolation and failure recovery.
- [ ] Approval and authorized release package.

## Later

- **0.2:** WhatsApp COD carts, fresh quotes, explicit confirmation, idempotent
  transactional orders, live seller dashboard and handover controls.
- **0.3:** Private WhatsApp images, vision observations, product clarification,
  owned order lookup and retention.
- **0.4:** Reliability/restore checks, frozen research artifact and measured A-D comparisons.
- **0.5:** Website customer chatbot using the same backend and conversation engine.
- **1.0:** Authenticated multi-shop pilot, onboarding, licensing, costs and support.
