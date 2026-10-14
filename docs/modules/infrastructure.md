# Development infrastructure

## Responsibility and entry points

`infra/compose.yaml` wires the database, migration job, seed job, API and n8n.
The opt-in `whatsapp` profile adds a separately configured durable reply worker.
`Dockerfile.api` installs the pinned Python runtime and importable backend package,
then runs as a non-root user. `infra/configure_local.py` exclusively creates a
new ignored `.env` and generates distinct local keys without printing them.
It refuses to overwrite any existing environment file.

## Startup and persisted state

PostgreSQL health -> Alembic completion -> seed completion -> API health -> n8n.
Readiness verifies migrations and the vector extension on PostgreSQL, not just
an open socket. Named volumes persist PostgreSQL and n8n's local metadata.
The workflow editor does not get direct application database credentials.
The dashboard's Vite server runs separately on the host.

Compose environment fields are explicit and fail interpolation if local admin or
n8n encryption keys are missing. `DATABASE_URL` is built for the Compose internal
database host; a SQLite fallback in the root `.env` does not replace it. See
[setup](../setup.md) for password encoding and existing-volume caveats.
Ports 5432/8000/5678 bind to loopback. This is not a production deployment:
n8n's local HTTP cookie mode must change with a proper HTTPS production setup.
The API container disables access logs because Meta's verification query includes
a private token. Public ingress must forward only GET/POST `/webhooks/whatsapp`
and disable or redact equivalent proxy logs.

## Workflow

See [n8n documentation](../../workflows/n8n/README.md) for the sanitized manual
readiness definition, nodes, timeout/retry behavior and import instructions.
This is not the customer conversation workflow. It needs no credentials.

## Verification and extension

Run `docker compose --env-file .env -f infra\compose.yaml config --quiet`,
build/start, inspect service/job status, read `/health`, restart and verify a
saved catalog edit. Import/execute the readiness workflow and record its result.
Without Docker these checks remain blocked; file inspection is not runtime proof.

Before production add seller authentication, secret management, HTTPS-only webhook
ingress, private editor access, least-privilege DB identities, backups/restore
checks and appropriate retention controls. Do not mount raw customer data or real
credentials into the image or workflow exports.
