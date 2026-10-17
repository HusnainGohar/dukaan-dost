# Seller dashboard

## Purpose, entry points and flow

`apps/web/src/main.tsx` mounts `App.tsx`. `api.ts` defines view contracts,
authenticated JSON calls, exact decimal-to-minor-unit conversion and stock checks.
`ProductEditor.tsx` owns create/edit forms and variant rows; `styles.css` handles
desktop/mobile presentation. `Inbox.tsx` owns conversation details, delivery/job
states, takeover/resume and manual recovery. Vite proxies `/api` and `/health`
to localhost:8000. It deliberately does not proxy public webhook ingress.
The dashboard remains at `/`; a separate customer storefront is at `/shop`.
Its navigation link does not pass the seller token to the customer page.
The header uses the shared `Logo.tsx`/SVG mark; see [visual identity](../branding.md).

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
- Conversations reads persisted summaries/details. It shows latest messages,
  processing/delivery states, errors and attempts, with manual refresh and a
  truncation notice. No customer profile numbers are needed in the summary.
- Take over pauses automation; Resume bot does not retry failed/blocked jobs.
  Explicitly retry a confirmed failed job or close it without resending.
  Unknown delivery requires an acknowledgement before closure and cannot be
  retried automatically. Mode remains human until explicitly resumed.
- Website conversations support manual seller replies in human mode. One reply
  composer is shown per conversation; request UUIDs prevent duplicate retries.
  Takeover cancels unfinished web generations, including across a quick resume.
  Each assistant web reply has a collapsed "AI reply · N sources" summary (D028)
  listing the product, policy or order sources stored on its turn plus model and
  prompt version; fixed replies say no store data was used. Seller replies are
  never labeled AI. Customer messages whose AI turn failed show Failed with the
  error code.
- Orders lists storefront COD orders (status filter, refresh) with a detail panel:
  customer contact and address, lines, totals, status history and Confirm order,
  Mark shipped, Mark delivered and two-step Cancel order actions. Stale updates
  are rejected with a reload message. See the [orders guide](orders.md).
- Policies show persisted sample store content, visible source versions and
  source IDs under Policy reference.
- Product-oriented workspace/access labels retain a collapsed About workspace
  access disclosure explaining development-only authentication. Inbox Channel
  information distinguishes experimental website AI from connection-test WhatsApp
  behavior and its blocked delivery. No mock metrics or commerce claims are added.

## Errors and dependencies

Loading and API/network errors are visible. Error messages include server error
codes and request IDs where available; failed saves do not show success. Data
loads are aborted when search/configuration changes. API failure hides potentially
stale catalog views until retry. The UI is development-only, not production login.
No model or third-party asset/CDN dependency is needed.

React, React DOM, Vite, TypeScript and Playwright versions are locked. Node 22.12+
is required by the selected Vite/plugin versions. Local customer AI additionally
requires Ollama, not the seller catalog UI. See [setup](../setup.md).

## Verification and extension

`npm.cmd run build` runs strict TypeScript checking before a production bundle.
`tests/seller.spec.ts` uses a real migrated/seeded API via `tests/serve_api.py`
and Playwright's web servers. It covers price/stock parsing, real edits,
reconnection persistence, search/archives, product creation, planned-feature
labels, API errors, mobile overflow, signed test intake, blocked unsupported
messages, job closure and takeover/resume. The isolated token and signed webhook
are test fixtures only, not a real Meta event or phone conversation.

Run `npm.cmd run test:e2e` with 8000/5173 free. The current runner targets Windows
and uses the root virtual environment. Adapt launcher paths explicitly for Linux CI.
Add polling/events and authenticated seller sessions in their
scheduled phases. Decision D023 advances the storefront and shared customer chat;
catalog browsing remains read-only, while [local chat](storefront-chat.md) is
implemented with product/policy tools. Storefront COD orders are managed in the
Orders tab; there are no sales metrics. Customers can ask the chatbot for status
with order number plus mobile (D027); sellers see those messages in the inbox.
Refresh does not yet poll other sellers' edits or resolve concurrent-edit conflicts.
