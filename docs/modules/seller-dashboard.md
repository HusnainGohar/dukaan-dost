# Seller dashboard

## Purpose, entry points and flow

`apps/web/src/main.tsx` mounts `App.tsx`. `api.ts` defines view contracts,
authenticated JSON calls, exact decimal-to-minor-unit conversion and stock checks.
`ProductEditor.tsx` owns create/edit forms and variant rows; `styles.css` handles
desktop/mobile presentation. Vite proxies `/api` and `/health` to localhost:8000.

The seller enters a local token -> the app loads store/catalog/policies/
conversations from real endpoints -> mutations call PATCH/POST -> data reloads
from the database. Tokens remain in component memory, never local/session storage,
URL parameters, build variables or logs; disconnect/reload clears access.
The server, not the browser, selects the store.

## UI contracts and business rules

- Catalog: literal search, archived visibility, product selection and current
  product/variant views. At most the first 100 matching products are shown; the UI
  says to narrow search when there are more.
- Create one-variant products; edit title, description, category, active, price
  and stock. SKU edits and multi-variant product creation are supported by the API;
  additional variant UI is deferred.
- Decimal prices accept at most two fractional digits. Integer conversion splits
  decimal text; it does not multiply a floating-point price to calculate minor units.
- Conversations reads the real summary endpoint and is empty before intake exists.
  Detailed inbox/evidence/handover controls are planned for 0.1/0.2.
- Orders is explicitly a planned 0.2 shell with no mock orders or sales numbers.
- Policies show real fictional store content and source IDs.

## Errors and dependencies

Loading and API/network errors are visible. Error messages include server error
codes and request IDs where available; failed saves do not show success. Data
loads are aborted when search/configuration changes. API failure hides potentially
stale catalog views until retry. The UI is development-only, not production login.
No model or third-party asset/CDN dependency is needed.

React, React DOM, Vite, TypeScript and Playwright versions are locked. Node 22.12+
is required by the selected Vite/plugin versions. See [setup](../setup.md).

## Verification and extension

`npm.cmd run build` runs strict TypeScript checking before a production bundle.
`tests/seller.spec.ts` uses a real migrated/seeded API via `tests/serve_api.py`
and Playwright's web servers. It covers price/stock parsing, real edits,
reconnection persistence, search/archives, product creation, planned-feature
labels, API errors and mobile overflow. The isolated token is a test fixture only.

Run `npm.cmd run test:e2e` with 8000/5173 free. The current runner targets Windows
and uses the root virtual environment. Adapt launcher paths explicitly for Linux CI.
Add polling/events, inbox evidence and authenticated seller sessions in their
scheduled releases; do not introduce a website customer chat ahead of 0.5.
Refresh does not yet poll other sellers' edits or resolve concurrent-edit conflicts.
