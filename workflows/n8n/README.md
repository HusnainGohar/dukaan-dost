# n8n workflows

## Storefront assistant engine: storefront-assistant.json

**Imported and executed on a local n8n 2.43.5 (17 October 2026, D031).** The
exported file is inactive and has no credentials. It is used only when the API
runs with `CHAT_ENGINE=n8n`; the default backend engine does not need n8n.

n8n is a relay, not the decision-maker. The backend signs every state, builds
every Ollama request, validates every model reply and persists the turn. n8n
cannot choose a store, product, price or order, and it never holds the backend's
signing key.

### Nodes and contract

1. **Assistant turn**: Webhook `POST /webhook/dukaan-assistant`, Header Auth
   credential (`X-Dukaan-Assistant-Key` = `N8N_ASSISTANT_SECRET`), responds from
   the last node. Body: `{"state": "<signed token>"}` from the backend.
2. **Begin step**: HTTP POST `http://127.0.0.1:8000/api/assistant/n8n/step` with
   `{state}`. Returns either `{done: true, result}` or
   `{done: false, state, ollama}`, where `ollama` is a complete `/api/chat` body.
3. **Done after begin?**: IF `done`; true goes straight to the response.
4. **Plan with Ollama**: HTTP POST `http://127.0.0.1:11434/api/chat` with the
   backend's `ollama` body, unchanged.
5. **Plan step**: POST `{state, ollama_response}` to the step endpoint.
6. **Done after plan?**, **Answer with Ollama**, **Answer step**: the same pattern
   for the reply stage.
7. **Return signed result**: responds `{"result": "<signed token>"}`.

Step calls time out after 60 s and Ollama calls after 240 s; the backend waits
`2 × CHAT_MODEL_TIMEOUT + 30` seconds in total. Any HTTP failure stops the
execution, and the backend reports `N8N_HTTP_ERROR`; there is no fallback answer.
Hostnames are loopback for a host-run API, n8n and Ollama. Change them only to
private addresses, never to public endpoints.

### Import (local CLI, as verified)

Create the Header Auth credential in the editor, or import a private credential
file kept outside the repository, then:

```powershell
n8n import:workflow --input=storefront-assistant.json   # attach the credential
n8n publish:workflow --id=<workflow id>                   # then restart n8n
```

After importing, attach the credential to the webhook node (in the editor, or in
a private copy of the JSON before import). On n8n 2.x `publish:workflow`
replaces the deprecated `update:workflow --active`. Changes take effect after
n8n restarts. On this development machine, n8n's native `isolated-vm` failed to
build, so `N8N_EXPRESSION_ENGINE=legacy` was set locally. Do not use that in
deployment. See [setup](../../docs/setup.md#optional-n8n-run-assistant-d031) for
the API settings.

## Foundation readiness check: foundation-health.json

**Scaffolded; not imported or executed in the initial development environment.**
This is a hand-authored importable workflow definition, not a claim that an
instance exported or ran it. It is inactive and has no credentials.

Import through the local n8n editor's workflow import-from-file action. Select
`foundation-health.json`, save, and execute manually after Compose is healthy.
Do not publish it as a WhatsApp workflow.

### Nodes and contract

1. **Run local readiness check**: Manual Trigger; no external input.
2. **Check backend and migrations**: HTTP Request GET `http://api:8000/health`.
   Returns the backend envelope containing database/dialect/extension readiness.
   Five-second timeout, at most three attempts with one second between attempts.
   Default HTTP failure stops the workflow visibly; there is no success fallback.

There are no branches, customer messages, model calls, policies, embeddings,
credentials, webhook subscriptions or delivery nodes. When n8n is not running
inside this Compose network, replace the local service hostname with the actual
private API endpoint. Never expose the seller API publicly for this check.

## Planned after Version 0.1

The WhatsApp AI path is blocked by D030. Once real messaging works, it should
reuse the same signed-step engine: per-conversation processing, then the n8n
relay, store-scoped backend steps, structured reply validation and persistence,
and outbox delivery. Delivery statuses never become customer turns, and handover
bypasses automation. Record limits, retries, errors, schemas and credential
references for each meaningful node when implemented.

Keep exports sanitized: remove credentials, tokens, pinned execution/customer data
and instance-specific secrets. Use n8n credentials and documented deployment secret
configuration. A JSON syntax check does not prove import compatibility or execution.
See [WhatsApp setup](../../docs/whatsapp-setup.md) and
[architecture](../../docs/architecture.md).
