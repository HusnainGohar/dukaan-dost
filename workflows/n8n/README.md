# n8n workflows

## Current definition: foundation-health.json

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

## Planned Version 0.1

The foundation is approved and durable backend intake/basic delivery now exists.
After basic **real** inbound/outbound verification: per-conversation processing
-> n8n AI agent -> approved store-scoped backend tools -> structured reply
validation/persistence -> outbox delivery. Knowledge ingestion stages and activates
source versions. Delivery statuses never become customer turns. Handover bypasses
automation. Record limits, retries, errors, schemas and credential references for
each meaningful node when implemented.

Keep exports sanitized: remove credentials, tokens, pinned execution/customer data
and instance-specific secrets. Use n8n credentials and documented deployment secret
configuration. A JSON syntax check does not prove import compatibility or execution.
See [WhatsApp setup](../../docs/whatsapp-setup.md) and
[architecture](../../docs/architecture.md).
