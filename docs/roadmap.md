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

## 0.1 - Storefront-first local MVP + shared assistant (revised current branch)

The user approved a phased local single-shop MVP on 2026-10-17 and explicitly
selected storefront implementation/verification before AI provider selection.
Stay on `version/0.1`; this is not approval to merge or create another branch.

### Revised delivery sequence

1. Read-only customer storefront: active catalog, current variant prices and
   availability, product details and shop policies, without seller credentials.
2. Select/configure a server-side model; implement customer web conversations and
   a channel-neutral assistant with trusted catalog tools, knowledge retrieval,
   Roman Urdu replies, visible errors and seller handover. No scripted AI claims.
3. Cart and COD checkout: fresh quote, explicit acceptance, transactional stock
   handling, idempotent order confirmation, seller order management.
4. Private customer order tracking through the storefront and chatbot: an order
   number identifies the request, but backend ownership verification authorizes
   access. Clearly distinguish seller-maintained demo shipping statuses from
   live courier tracking. Order/shipping tools depend on implemented orders.
5. Reuse the shared assistant through the existing WhatsApp adapter when Meta is
   available, and separately verify real phone behavior.

- [x] Local customer storefront browsing, product details, variant prices and availability.
- [x] Inset-icon product search without a submit button; 350 ms debounce and
  first-page reset when the query changes.
- [x] Original shared logo across customer/seller UI, favicon and README.
- [x] Opt-in public read-only catalog/policy API, distinct from seller authorization.
- [x] Verify storefront and seller regressions locally (118 API checks; 12 shared
  browser checks at that checkpoint; build/lint/type checks).
- [x] Remove simulator source, launcher, dedicated tests and guide under D024;
  preserve real WhatsApp adapter for later shared-assistant integration.
- [x] Select local Ollama/Qwen engineering model and implement opt-in private web
  sessions, schema-bound planner/replies, direct product/policy tools and seller replies.
- [x] Persist exact retries, cancelled takeover generations and source/model/prompt metadata.
- [x] Fixed bottom chat launcher and accessible responsive modal; locally bundled
  library icons instead of text-symbol controls, with desktop/mobile browser checks.
- [x] Compact WhatsApp-style composer and branded new-chat-only welcome with
  non-sending suggestion cards; privacy/limitations kept in a compact disclosure.
- [x] Whole-composer focus styling and anchored nonmodal new-chat confirmation that
  preserves the draft/session on cancellation and restores keyboard focus.
- [x] Smooth catalog skeleton/result transitions, immediate pending chat bubble,
  send/message/typing animations, stable modal height and reader-aware scrolling,
  with reduced-motion alternatives and retry/history regression checks.
- [x] Product-oriented storefront/seller/chat copy and approved Rang Clothing
  sample name, with default-only versioned policy upgrades and explicit preview,
  AI, access and unavailable-commerce disclosures.
- [x] Optional vector retrieval (`qwen3-embedding:0.6b`, pgvector) and the optional
  n8n-run assistant engine with signed steps (D031); real n8n 2.43.5 run locally.
- [ ] Complete reviewed Roman Urdu evaluation; local engineering model selection is
  not a research comparison.
- [x] Local client cart, server-priced quote with flat delivery fee, explicit COD
  acceptance, idempotent stock-safe order placement and seller order screen with
  confirm/ship/deliver/cancel (cancellation restocks) under D026.
- [x] Private storefront order tracking by order number plus checkout mobile
  number, uniform not-found errors, failure rate limiting and seller-updates
  disclaimer.
- [x] Chatbot order status lookup (D027): backend-extracted order number plus
  checkout mobile, shared verification helper and limiter, deterministic
  private-safe reply without a model call for the lookup itself.
- [x] Database-backed tracking limiter shared by API workers (D028; hashed keys,
  SQLite-tested with separate limiter instances).
- [x] Seller inbox shows each AI reply's sources (product, policy, order),
  model and prompt version, and marks failed web chat turns (D028).
- [x] Full backend suite, concurrent duplicate orders, migrations (up/down/up) and
  a 2-worker API verified on local PostgreSQL 17.11 + pgvector 0.8.7 (D029).
- [ ] Docker Compose startup (Docker is not installed on the development machine).

Real payments, courier integrations and production authentication/deployment are
separate future milestones. The simulator is removed from the plan and source;
the storefront is the customer development interface.

### Existing channel work and remaining assistant work

- [x] Create `version/0.1` from the approved checkpoint on `main`.
- [ ] Verify real WhatsApp messaging before accepting that channel (not a web AI prerequisite).
  Deferred out of 0.1 under D030: Meta requires business verification, which
  needs genuine registered business documents.
- [x] Signed webhook, trusted receiving-number/account mapping, durable intake and deduplication (locally tested).
- [x] Separate delivery events, persisted history and leased global worker serialization (locally tested).
- [x] Basic Roman Urdu connection-test reply, 24-hour free-form window block and bounded delivery retries.
- [x] Visible failures, explicit uncertain-outcome handling and seller inbox takeover/resume.
- [x] Webhook-only development gateway for a temporary no-domain tunnel (22 focused tests); live subscription/delivery verification pending.
- [x] Offline simulator removed under D024; historical local test evidence is
  retained in progress only, not current product functionality.
- [x] 72 API/repository checks and seven browser checks, migration/model consistency and production UI build.
- [ ] Review development cases and compare LLM/embedding candidates.
- [x] Repeatable real local assistant smoke runner (nine cases, menu or vector
  retrieval) with model/source provenance, explicit route failures and pending
  manual language/factual review.
- [x] Store-scoped pgvector ingestion and retrieval, keyed by embedding model and
  content hash (D031). Source-version staging is not implemented.
- [x] n8n engine for web chat, relaying backend-owned catalog, variant, knowledge,
  order and handover steps (D031). Not yet wired to WhatsApp.
- [ ] Accept Roman Urdu responses/language switching on reviewed cases; local
  prompts, explicit clarification and web human path are implemented, not benchmarked.
- [x] Durable text-reply/outbox jobs, bounded retry and recovery; accepted/send/delivery states distinguished.
- [ ] Approved template sending and end-to-end n8n agent integration (web chat AI
  evidence display is done under D028).
- [ ] Real phone acceptance: context, live stock changes, replay, isolation and failure recovery.
- [ ] Approval and authorized release package.

## Later

- **0.2:** Reassess after the revised local MVP; reuse web COD/order rules for
  WhatsApp with channel-specific confirmation and delivery checks.
- **0.3:** Private WhatsApp images, vision observations, product clarification,
  owned order lookup and retention.
- **0.4:** Reliability/restore checks, frozen research artifact and measured A-D comparisons.
- **0.5:** Original website-chat milestone moved into the revised 0.1 local MVP;
  remaining scope to be reassessed, not silently assigned to a new version.
- **1.0:** Authenticated multi-shop pilot, onboarding, licensing, costs and support.
