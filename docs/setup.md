# Setup and verification

Commands below use Windows PowerShell from the repository root. Do not activate
the virtual environment or change PowerShell's execution policy; call its Python
and the Windows `npm.cmd` entry point directly.

## Requirements and dependencies

- Python 3.13 (the package uses Python 3.13 type parameters).
- Node 22.12+ (tested with Node 22.15.0), npm, and Git.
- Preferred deployment: Docker Desktop with Linux containers and Compose.
- No paid model or WhatsApp credential is needed for the foundation.

Runtime and developer transitive dependencies are pinned in
`services/api/requirements.lock` and `requirements-dev.lock`; the project package
is installed separately without resolving its dependencies again. Frontend exact
versions and transitive resolution are in `apps/web/package-lock.json`.
The current Starlette test client uses `httpx2` rather than deprecated `httpx`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r services\api\requirements-dev.lock
.\.venv\Scripts\python -m pip install --no-deps -e .\services\api
Set-Location apps\web
npm.cmd ci
Set-Location ..\..
```

## Option A: PostgreSQL/pgvector + API + n8n (integration target)

Generate a root `.env` once. The helper refuses to overwrite it and never prints
generated keys. It creates separate random development admin and n8n encryption
keys; provider fields remain empty.

```powershell
python infra\configure_local.py
docker compose --env-file .env -f infra\compose.yaml config --quiet
docker compose --env-file .env -f infra\compose.yaml up --build -d
docker compose --env-file .env -f infra\compose.yaml ps
Invoke-RestMethod http://127.0.0.1:8000/health
```

Readiness must show `dialect: postgresql` and `vector_extension: ready`.
The migration job enables pgvector; the seed job inserts missing demo records.
Fresh named volumes preserve catalog edits and n8n settings across restarts.
The application and n8n use separate data stores. PostgreSQL is on 5432, API on
8000 and n8n on 5678, all bound to localhost. The dashboard is started separately:

```powershell
Set-Location apps\web
npm.cmd run dev
```

Open http://127.0.0.1:5173. Read `DEV_ADMIN_TOKEN` from your local ignored `.env`
and enter it into the dashboard. Do not share this file or paste provider secrets
in chat. The dashboard holds the token only in memory.

Open http://127.0.0.1:5678 and create the local n8n owner account. Import the
[readiness workflow](../workflows/n8n/README.md) manually. The workflow is not
automatically imported, published, or a WhatsApp bot.

Stop using `docker compose --env-file .env -f infra\compose.yaml down`.
This preserves named volumes. There is deliberately no automatic data reset.
Do not remove volumes containing needed records. Changing the PostgreSQL
password in `.env` does not rotate the password in an existing database volume.
URL-reserved characters in a custom database password must be percent-encoded in
the SQLAlchemy URL; use URL-safe local values or adjust Compose accordingly.

## Option B: local SQLite fallback (no Docker)

This supports seller catalog and customer browsing development. It does not test PostgreSQL, pgvector,
n8n or WhatsApp. Do not label it as an integrated deployment.

```powershell
python infra\configure_local.py --sqlite
.\.venv\Scripts\alembic -c services\api\alembic.ini upgrade head
.\.venv\Scripts\dukaan-seed --data-dir data\demo
.\.venv\Scripts\uvicorn dukaan_api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

In another terminal run the dashboard commands above. Always start the local API
from the repository root so `.env` and the relative SQLite path resolve together.
If `.env` already exists, configure `DATABASE_URL=sqlite:///./dukaan.db` there
rather than rerunning the generator. Health reports `vector_extension:
not_applicable`, never a fake pgvector success.

## Sample catalog and access

`demo-clothing` has 18 products, including one archived product. The second
`isolation-store` has one intentionally separate test product. Fixtures are
synthetic and prices are integer minor units: `249950` = PKR 2,499.50.
The seed command is idempotent and preserves edits; it is not a reset command.
Run `alembic upgrade head` on existing databases before restarting the API, from the
repository root with `-c services\api\alembic.ini` (the SQLite URL is relative;
running from `services\api` migrates a different, empty file).
Head `0008_knowledge_chunks` adds the optional vector knowledge index;
`0007_lookup_failures` adds the shared hashed tracking-failure table;
`0006_orders` adds order tables and includes default-only upgrades for the
Rang Clothing shop name and six sample policies (COD text updated again in 0006). Custom names/text stay unchanged. Migrated policy
content increments its source version; fresh seed content starts at version 1.
These data migrations intentionally do not reverse copy/version changes on downgrade.
`DELIVERY_FEE_MINOR` (default `25000` = Rs 250) sets the flat COD delivery fee.
For a separate read of the test store, run a separate private API configuration
with `DEV_STORE_ID=isolation-store`. Never take store identity from input text.

`DEV_ADMIN_ENABLED` defaults to false without configuration. Enabling it requires
a token of at least 32 characters and `APP_ENV=development` or `test`.
Production mode refuses demo administration. Bind development services to loopback;
do not expose the Vite server, API admin routes, database or n8n editor to the Internet.

## Customer storefront (local read-only phase)

Set these non-secret settings in your ignored root `.env`, or set them only in
the API process before starting it:

```powershell
$env:STOREFRONT_ENABLED = "true"
$env:STOREFRONT_STORE_ID = "demo-clothing"
# Meta is not required for browsing; this changes only the current process.
$env:WHATSAPP_ENABLED = "false"
.\.venv\Scripts\uvicorn dukaan_api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Use the existing migrated/seeded database; do not reset it. Run the frontend
normally and open http://127.0.0.1:5173/shop. The seller portal stays at
http://127.0.0.1:5173/ and still requires its private token. Customer browsing
needs no admin token. Compose forwards both storefront settings from the root
environment; recreate the API service after changing its environment.

This is an opt-in local storefront, not production authentication/deployment.
Local AI chat is an additional opt-in slice under D025. Cart, COD checkout and
private order tracking (D026) use the same storefront setting; see the
[orders guide](modules/orders.md).
See the [storefront guide](modules/customer-storefront.md).

Focused verification:

```powershell
$env:WHATSAPP_ENABLED = "false"
.\.venv\Scripts\python -m pytest services\api\tests\test_storefront.py services\api\tests\test_orders.py services\api\tests\test_foundation.py -q
Set-Location apps\web
npm.cmd run build
npm.cmd run test:e2e -- storefront.spec.ts checkout.spec.ts seller.spec.ts
```

## Local Ollama chat

Install the official [Ollama runtime](https://ollama.com/download/windows), then
download the user-selected small engineering model:

```powershell
ollama pull qwen3:1.7b
ollama list
```

Keep Ollama on its default host loopback endpoint `127.0.0.1:11434`. No paid key,
external model URL or browser provider credential is needed. `qwen3:1.7b` is not a
research winner; actual inference is distinct from fixture-based test success.

Stop the API before migrating, preserve the database and existing private `.env`,
then restart with process-local settings:

```powershell
$env:WHATSAPP_ENABLED = "false"
.\.venv\Scripts\alembic -c services\api\alembic.ini upgrade head
$env:STOREFRONT_ENABLED = "true"
$env:CHAT_ENABLED = "true"
$env:OLLAMA_MODEL = "qwen3:1.7b"
$env:CHAT_MODEL_TIMEOUT = "180"
.\.venv\Scripts\uvicorn dukaan_api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Start Vite normally and open `/shop` -> Ask Dukaan Dost. Test product names,
price/availability, exchange policy and shopkeeper handover. For order status,
send an order number and its checkout mobile number (e.g. the preview order you
placed); a wrong mobile gets the same not-found reply. The first CPU response may be
slow; errors remain visible, and Retry same message preserves its UUID/inbound.
Use New chat after expiry or the 40-turn limit. Sessions are private anonymous
capabilities, **not** verified customer/order identities. Do not share personal data.

Seller `/` -> Conversations -> Website conversation -> Take over -> reply.
Customer Refresh chat retrieves the manual reply; neither side polls. Model
download/inference errors must not be represented as successful answers.
`GET /api/shop/chat/status` reports configuration only, not readiness.

Compose explicitly disables chat: its container loopback cannot access host
Ollama. Use the host API path above; do not expose Ollama or enable Docker chat
without implementing an explicit supported network configuration. See the
[chatbot guide](modules/storefront-chat.md) for limits, cancellation and privacy.

### Optional vector retrieval (D031)

```powershell
ollama pull qwen3-embedding:0.6b
$env:CHAT_RETRIEVAL = "vector"   # default: menu
```

Restart the API with the chat settings above. The first chat embeds the catalog
and policies into `knowledge_chunks`; later chats only embed changed text.
`EMBEDDING_MODEL`/`EMBEDDING_DIMENSIONS` must match (default
`qwen3-embedding:0.6b`/1024). Changing the model creates a separate index.

### Optional n8n-run assistant (D031)

The workflow [storefront-assistant.json](../workflows/n8n/storefront-assistant.json)
relays backend-signed steps to Ollama. Local n8n 2.43.5 needs Node 24 or newer.
Verified locally with a portable Node 24.22.0 and `npm install n8n` outside the
repository; Docker n8n is the supported deployment path but is not yet verified.

1. Generate two different random values of at least 32 characters, for example
   `.\.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(48))"`.
   Keep them out of Git and chat. The webhook secret is shared with n8n; the tool
   key is the backend's private HMAC signing key and is never given to n8n.
2. In n8n, create a **Header Auth** credential with header name
   `X-Dukaan-Assistant-Key` and the webhook secret as its value.
3. Import the workflow, attach that credential to its "Assistant turn" Webhook
   node and publish (activate) it. See the [workflow guide](../workflows/n8n/README.md)
   for CLI import.
4. Start the API with:

```powershell
$env:CHAT_ENGINE = "n8n"
$env:N8N_ASSISTANT_URL = "http://127.0.0.1:5678/webhook/dukaan-assistant"
$env:N8N_ASSISTANT_SECRET = "<webhook secret>"
$env:N8N_TOOL_KEY = "<tool key>"
```

Set these in the API process or the ignored `.env`, never in committed files.
A missing or wrong webhook key gets 403 from n8n; a stopped n8n gives
`N8N_UNAVAILABLE`. Keep n8n, the API and Ollama on loopback.

## Upgrade the approved 0.0 checkout to 0.1 development

Stop the API first, then run
`.\.venv\Scripts\alembic -c services\api\alembic.ini upgrade head`.
Migration `0002_whatsapp` preserves the catalog and adds channel jobs, delivery
events, a worker lease and outbound reply provenance. Existing `.env` files do
not need WhatsApp values for catalog development: the adapter defaults to disabled.
Migration `0003_web_chat` adds private sessions and idempotent turns, including
evidence/model/prompt metadata, without resetting the catalog or channel history.
Do not regenerate or overwrite existing local secrets.

Follow [WhatsApp setup](whatsapp-setup.md) when the Meta test sender and HTTPS
ingress are ready. Only then enable the adapter and start the separate worker.
The Compose `whatsapp` profile is opt-in:
`docker compose --env-file .env -f infra\compose.yaml --profile whatsapp up --build -d`.
Basic mode sends a clearly labeled connection-test response; it is not the agent.
Do not expose all API routes, the Vite server or n8n editor to get a webhook URL.

## Automated checks

Develop through the customer storefront/chatbot and seller portal. The offline
simulator and its launcher/tests have been
removed. Retained signed-webhook/worker tests use fictional fixtures and injected
transports, not a runnable simulator or proof of phone delivery.

```powershell
$env:WHATSAPP_ENABLED = "false"
.\.venv\Scripts\python -m pytest services\api\tests -q
.\.venv\Scripts\ruff check --config services\api\pyproject.toml services\api apps\web\tests\serve_api.py infra\configure_local.py research\validate.py
.\.venv\Scripts\ruff format --check --config services\api\pyproject.toml services\api apps\web\tests\serve_api.py infra\configure_local.py research\validate.py
python research\validate.py
Set-Location apps\web
npm.cmd run build
npm.cmd run test:e2e
```

Browser tests start their own API, fresh migrated/seeded SQLite database, and Vite
server. Chat tests explicitly inject a labelled model fixture, never the real
Ollama provider; test success is not inference or Roman Urdu quality evidence.
The browser suite does not require a model download. Its servers
need ports 8000/5173 free: stop your local services first; tests intentionally refuse
to reuse an existing service. If Chromium is missing, run
`npx.cmd playwright install chromium` and retry. Ignored browser fixture databases
and failure artifacts live under `apps/web/test-results`.

For actual local inference rather than injected browser fixtures:

```powershell
.\.venv\Scripts\python research\smoke_chat.py --model qwen3:1.7b --output research\private\smoke-1.7b.jsonl
```

Requires an already-installed model and the running local Ollama service. Use a
new filename; raw synthetic replies/provenance stay in ignored `research/private`.
The runner creates its own disposable SQLite fixture database, never uses the
preview database, and does not change its model configuration. Exit 0 checks
routing/sources only; manually review language and factual accuracy separately.
See the [chatbot guide](modules/storefront-chat.md#repeatable-real-model-smoke-checks).

The same API suite can target a **disposable PostgreSQL database** ending in
`_test`, with pgvector available. Create that separate database explicitly first:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://dukaan:local-demo-only@localhost:5432/dukaan_test"
.\.venv\Scripts\python -m pytest services\api\tests -q
Remove-Item Env:\TEST_DATABASE_URL
```

Each test creates and drops only its uniquely named schema in that disposable
database. Never point it at a live database. On 17 October 2026 all 190 tests passed
against PostgreSQL 17.11 with pgvector 0.8.7 (D029, about 10 minutes).

Without Docker or admin rights, a portable server works: extract the EDB
`postgresql-17.x-windows-x64-binaries.zip`, build pgvector 0.8.7 from source with
Visual Studio C++ build tools (`set PGROOT=...` then
`nmake /F Makefile.win` and `nmake /F Makefile.win install`), run `initdb` with a
password and `-A scram-sha-256`, set `listen_addresses = '127.0.0.1'` and a free
port, then start `postgres -D <data>`. Keep the server, password and data
directory outside the repository.

## Troubleshooting and release gates

- `/health` 503: check migration job, database connectivity and extension;
  do not create tables automatically at API startup.
- `SELLER_AUTH_NOT_CONFIGURED`: explicitly enable private development access.
- `UNAUTHORIZED`: use the correct local token; inspect no secret in server logs.
- `CONSTRAINT_CONFLICT`: duplicate SKU or database invariant; a failed product
  creation rolls back all its variants.
- API error envelopes contain `status`, `data`, `error_code`, `request_id`.
  Use request IDs to investigate; inputs and database parameter values are not echoed.
- Keep local checks, PostgreSQL checks, workflow execution and real phone tests
  separate in [progress](progress.md). Approval does not waive failed acceptance gates.
