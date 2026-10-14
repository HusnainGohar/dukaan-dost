# Code map

| Area | Entry points | Guide |
|---|---|---|
| API | `services/api/src/dukaan_api/main.py:create_app`, `config.py:Settings` | [Catalog API](modules/catalog-api.md) |
| Persistence | `models.py`, `db.py:make_engine`, `services/api/migrations/versions/0001_foundation.py` | [Catalog API](modules/catalog-api.md) |
| Fixtures | `services/api/src/dukaan_api/seed.py:seed`, `data/demo/catalog.json` | [Catalog API](modules/catalog-api.md) |
| API checks | `services/api/tests/conftest.py`, `test_foundation.py` | [Setup](setup.md) |
| Seller UI | `apps/web/src/App.tsx`, `ProductEditor.tsx`, `api.ts`, `styles.css` | [Seller dashboard](modules/seller-dashboard.md) |
| Browser checks | `apps/web/playwright.config.ts`, `tests/seller.spec.ts`, `tests/serve_api.py` | [Seller dashboard](modules/seller-dashboard.md) |
| Deployment | `infra/compose.yaml`, `infra/Dockerfile.api`, root `.env.example` | [Infrastructure](modules/infrastructure.md) |
| n8n | `workflows/n8n/foundation-health.json` | [Workflow instructions](../workflows/n8n/README.md) |
| AI boundary | `ai/README.md` | [Architecture](architecture.md) |
| Research | `research/validate.py`, `research/datasets/development.json`, `research/experiment_manifest.json` | [Protocol](../research/protocol.md) |

There are no WhatsApp intake, AI, embedding, order or media entry points yet.
Do not infer working features from reserved environment variables, tables or UI shells.
