# Code map

| Area | Entry points | Guide |
|---|---|---|
| API | `services/api/src/dukaan_api/main.py:create_app`, `config.py:Settings` | [Catalog API](modules/catalog-api.md) |
| Persistence | `models.py`, `db.py:make_engine`, `services/api/migrations/versions/0001_foundation.py` | [Catalog API](modules/catalog-api.md) |
| Fixtures | `services/api/src/dukaan_api/seed.py:seed`, `data/demo/catalog.json` | [Catalog API](modules/catalog-api.md) |
| Sample copy upgrades | `services/api/migrations/versions/0004_store_name.py`, `0005_policy_copy.py`, default-only COD text in `0006_orders.py`; preservation/version tests in `test_foundation.py` | [Customer storefront](modules/customer-storefront.md) |
| Cart, COD orders, tracking | `services/api/src/dukaan_api/orders.py:router`, `Order`/`OrderItem`/`OrderEvent` in `models.py`, `0006_orders.py`, shared `Limiter`/`LookupFailure` with `0007_lookup_failures.py`; `apps/web/src/cart.ts`, `Checkout.tsx`, `Orders.tsx`; checks in `tests/test_orders.py`, `apps/web/tests/checkout.spec.ts` | [Orders](modules/orders.md) |
| API checks | `services/api/tests/conftest.py`, `test_foundation.py` | [Setup](setup.md) |
| WhatsApp intake | `services/api/src/dukaan_api/whatsapp.py:router`, `ingest`; `migrations/versions/0002_whatsapp.py` | [Channel](modules/whatsapp-channel.md) |
| Durable delivery | `services/api/src/dukaan_api/worker.py:Worker`, `delivery.py:WhatsAppSender` | [Channel](modules/whatsapp-channel.md) |
| Channel checks | `services/api/tests/test_whatsapp.py`, `test_delivery.py` | [Channel](modules/whatsapp-channel.md) |
| Seller UI | `apps/web/src/App.tsx`, `ProductEditor.tsx`, `api.ts`, `styles.css` | [Seller dashboard](modules/seller-dashboard.md) |
| Shared branding | `apps/web/public/brand/dukaan-dost.svg`, `apps/web/src/Logo.tsx`, `apps/web/index.html` | [Visual identity](branding.md) |
| UI icons | Pinned `lucide-react` in `apps/web/package.json`; direct imports in `Chat.tsx`, `Storefront.tsx`, `App.tsx`; `.icon-label` in `styles.css` | [Visual identity](branding.md) |
| Customer storefront | `apps/web/src/main.tsx`, `Storefront.tsx`, `storefront.css`; `/api/shop/*` in `services/api/src/dukaan_api/main.py`, `Shop*View` in `schemas.py` | [Customer storefront](modules/customer-storefront.md) |
| Storefront checks | `services/api/tests/test_storefront.py`, `apps/web/tests/storefront.spec.ts` (including inset search layout, 350 ms debounce, clear and page reset) | [Customer storefront](modules/customer-storefront.md) |
| Storefront chat | Fixed launcher/native modal, welcome, pending-bubble reconciliation, message entrances, typing feedback and scroll following in `apps/web/src/Chat.tsx`; motion/reduced-motion styles in `storefront.css`; `services/api/src/dukaan_api/web_chat.py`; `WebSession`/`WebTurn` in `models.py`, migration `0003_web_chat.py` | [Storefront chatbot](modules/storefront-chat.md) |
| Local shared assistant | `services/api/src/dukaan_api/assistant.py:respond` (stages `begin`/`after_plan`/`finish`, `chat_request`, `parse_reply`, `pipeline_label`), `Ollama`, `Plan`, `Answer`; chat order status via `order_details`, `lookup` and `orders.find_order` | [Storefront chatbot](modules/storefront-chat.md) |
| Vector retrieval (optional) | `services/api/src/dukaan_api/knowledge.py:Retriever`, `OllamaEmbedder`, `sync`, `nearest`; `KnowledgeChunk`/`Embedding` in `models.py`, `0008_knowledge_chunks.py` | [Storefront chatbot](modules/storefront-chat.md) |
| n8n assistant engine (optional) | `services/api/src/dukaan_api/n8n_engine.py:step_router`, `N8nEngine`, `sign`/`verify`; engine switch in `web_chat.py`; `workflows/n8n/storefront-assistant.json` | [Workflow instructions](../workflows/n8n/README.md) |
| Chat checks | `services/api/tests/test_web_chat.py`, `test_knowledge_n8n.py`, `apps/web/tests/web-chat.spec.ts`; labelled model fixture in `tests/serve_api.py` | [Storefront chatbot](modules/storefront-chat.md) |
| Chat reset/focus UX | Anchored nonmodal confirmation popover, outside/Escape dismissal and focus restoration in `apps/web/src/Chat.tsx`; full composer focus ring and popover styles in `storefront.css`; desktop/mobile coverage in `tests/web-chat.spec.ts` | [Storefront chatbot](modules/storefront-chat.md) |
| Inbox UI | `apps/web/src/Inbox.tsx` (`AiSources`); scoped detail/mode/job routes and WebTurn AI/failure join in `main.py`; `AiReplyView` in `schemas.py` | [Seller dashboard](modules/seller-dashboard.md) |
| Browser checks | `apps/web/playwright.config.ts`, `tests/seller.spec.ts`, `tests/serve_api.py` | [Seller dashboard](modules/seller-dashboard.md) |
| Deployment | `infra/compose.yaml`, `infra/Dockerfile.api`, root `.env.example` | [Infrastructure](modules/infrastructure.md) |
| Development webhook tunnel | `services/api/src/dukaan_api/webhook_gateway.py`, `services/api/tests/test_webhook_gateway.py` | [WhatsApp setup](whatsapp-setup.md) |
| n8n | `workflows/n8n/storefront-assistant.json` (optional assistant relay), `foundation-health.json` | [Workflow instructions](../workflows/n8n/README.md) |
| AI boundary | `ai/README.md` | [Architecture](architecture.md) |
| Research | `research/validate.py`, `research/datasets/development.json`, `research/experiment_manifest.json` | [Protocol](../research/protocol.md) |
| Assistant smoke runner | `research/smoke_chat.py`, blind grading `research/review_sheet.py`, `services/api/tests/test_chat_smoke.py`; real synthetic runs only under ignored `research/private` | [Storefront chatbot](modules/storefront-chat.md) |

There are no media-processing entry points yet. Chat uses direct catalog/policy
lookup by default; optional vector retrieval and the optional n8n relay engine
(D031) reuse the same assistant stages. Chat reads orders only through the
verified order-number-plus-mobile lookup. The storefront and
opt-in local chatbot are the first phases of the revised local MVP.
Real signed inbound intake was observed; outbound delivery remains blocked by
Meta. Do not infer phone delivery from local tests or UI. Simulator source,
launcher, tests and guide have been removed under D024; no active entry points remain.
