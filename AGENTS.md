# Dukaan Dost

Read [README](README.md) -> [progress](docs/progress.md) ->
[code map](docs/code-map.md) -> the relevant [module guide](docs/modules/) and
[decisions](docs/decisions.md) -> referenced source and tests.

- WhatsApp is the first customer interface. The web app is the seller dashboard;
  customer website chat starts in Version 0.5.
- Work on `version/<major.minor>`. Stop for approval before merging a version or
  creating the next version branch. Never commit, tag or push without authorization.
- The backend supplies trusted store context, current price and stock. AI and
  retrieved text cannot authorize operations or choose another store.
- Keep credentials, customer data and raw uploads out of Git and workflow exports.
  Development admin access is not production authentication.
- Update module documentation, progress, code map and roadmap with meaningful changes.
  Distinguish implemented, scaffolded, planned, blocked and actually verified behavior.
- Run the relevant checks documented in [setup](docs/setup.md). Local harnesses,
  SQLite tests and JSON validation do not establish live WhatsApp, PostgreSQL or n8n success.
