# Code map

| Area | Entry points | Guide |
|---|---|---|
| API | `services/api/src/dukaan_api/main.py:create_app`, `config.py:Settings` | [Catalog API](modules/catalog-api.md) |
| Persistence | `models.py`, `db.py:make_engine`, `services/api/migrations/versions/0001_foundation.py` | [Catalog API](modules/catalog-api.md) |
| Fixtures | `services/api/src/dukaan_api/seed.py:seed`, `data/demo/catalog.json` | [Catalog API](modules/catalog-api.md) |
| API checks | `services/api/tests/conftest.py`, `test_foundation.py` | [Setup](setup.md) |
| WhatsApp intake | `services/api/src/dukaan_api/whatsapp.py:router`, `ingest`; `migrations/versions/0002_whatsapp.py` | [Channel](modules/whatsapp-channel.md) |
| Durable delivery | `services/api/src/dukaan_api/worker.py:Worker`, `delivery.py:WhatsAppSender` | [Channel](modules/whatsapp-channel.md) |
| Channel checks | `services/api/tests/test_whatsapp.py`, `test_delivery.py` | [Channel](modules/whatsapp-channel.md) |
| Seller UI | `apps/web/src/App.tsx`, `ProductEditor.tsx`, `api.ts`, `styles.css` | [Seller dashboard](modules/seller-dashboard.md) |
| Inbox UI | `apps/web/src/Inbox.tsx`; scoped detail/mode/job routes in `main.py` | [Seller dashboard](modules/seller-dashboard.md) |
| Browser checks | `apps/web/playwright.config.ts`, `tests/seller.spec.ts`, `tests/serve_api.py` | [Seller dashboard](modules/seller-dashboard.md) |
| Deployment | `infra/compose.yaml`, `infra/Dockerfile.api`, root `.env.example` | [Infrastructure](modules/infrastructure.md) |
| Development webhook tunnel | `services/api/src/dukaan_api/webhook_gateway.py`, `services/api/tests/test_webhook_gateway.py` | [WhatsApp setup](whatsapp-setup.md) |
| n8n | `workflows/n8n/foundation-health.json` | [Workflow instructions](../workflows/n8n/README.md) |
| AI boundary | `ai/README.md` | [Architecture](architecture.md) |
| Research | `research/validate.py`, `research/datasets/development.json`, `research/experiment_manifest.json` | [Protocol](../research/protocol.md) |

There are no AI, embedding, order or media-processing entry points yet.
WhatsApp intake/delivery code exists but has no verified live connection. Do not
infer live success from local test fixtures, reserved environment variables or UI.
