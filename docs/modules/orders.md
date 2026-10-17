# Cart, COD orders and private tracking

Decision D026. The user chose cart + cash-on-delivery checkout, then private order
tracking, as the next Version 0.1 slice. It is a local single-shop implementation:
no payment provider, courier integration or customer accounts. Chatbot status
lookup was added afterwards under D027.

## Entry points

- Backend: `services/api/src/dukaan_api/orders.py:router`, wired in `main.py`
  after the storefront routes. Models `Order`, `OrderItem`, `OrderEvent` in
  `models.py`; migration `0006_orders.py`; `DELIVERY_FEE_MINOR` in `config.py`.
- Customer UI: `apps/web/src/cart.ts` (`useCart`), `Checkout.tsx`
  (`CartView`, `TrackView`), cart/track routing and Add to cart in `Storefront.tsx`.
  Pages: `/shop?view=cart` and `/shop?view=track[&order=DD-XXXXXXXX]`.
- Seller UI: `apps/web/src/Orders.tsx` in the dashboard Orders tab.
- Checks: `services/api/tests/test_orders.py`, `apps/web/tests/checkout.spec.ts`.

## Contracts

| Method/path | Auth | Behavior |
|---|---|---|
| `POST /api/shop/cart/quote` | none (storefront enabled) | Current prices, availability per line, subtotal, delivery fee, total, `orderable` |
| `POST /api/shop/orders` | none | 201 receipt; idempotent on `request_id` |
| `POST /api/shop/orders/track` | none | Order number + mobile number; private-safe status view |
| `GET /api/orders?status&limit` | seller token | Newest first, `limit` 1..100 |
| `GET /api/orders/{id}` | seller token | Full order with customer details and history |
| `PATCH /api/orders/{id}/status` | seller token | `{from_status, status}` transition |

All responses use the standard envelope, request IDs and no-store headers.
Customer routes report 503 `STOREFRONT_DISABLED` when the storefront is off.

## Trust and consistency rules

- The browser stores only variant IDs and quantities (max 10 per line, 20 lines)
  in localStorage. Prices, availability and totals always come from the backend.
  Public quotes report `insufficient_stock` without revealing exact stock counts.
- Placement requires `accept_cod: true` and `accepted_total_minor` equal to the
  freshly computed total; otherwise 409 `QUOTE_CHANGED`, `OUT_OF_STOCK` or
  `ITEM_UNAVAILABLE`. Archived, foreign-store or missing variants are unavailable.
- Each line is decremented with a conditional update (`price` unchanged and
  `stock >= quantity`) in one transaction under the database write lock, so a
  concurrent change aborts the whole order instead of overselling.
- `request_id` is unique per store. Replaying the same payload returns the original
  receipt; reusing it with different content returns 409 `ORDER_REQUEST_CONFLICT`.
  The UI keeps one request ID while the cart, details and total are unchanged.
- Mobile numbers accept `03XXXXXXXXX`, `+92`/`92` prefixes, spaces and dashes,
  and are stored as `03XXXXXXXXX`. Order numbers are `DD-` plus 8 characters
  from an unambiguous alphabet, unique per store.
- Seller statuses: placed → confirmed → shipped → delivered; cancel from placed,
  confirmed or shipped. Cancellation restocks the variants. `from_status` must
  match (409 `ORDER_STATUS_CHANGED`); invalid moves return `ORDER_TRANSITION_INVALID`.
  Every change appends an `OrderEvent`.
- Tracking requires both order number and mobile number and returns the same
  404 `ORDER_NOT_FOUND` for an unknown order or a wrong phone. Five failures per
  client IP or per order number in 15 minutes return 429 `TRACKING_RATE_LIMITED`.
  Under D028 failures are stored in the `lookup_failures` table (migration
  `0007_lookup_failures`) so every API worker shares one count. Rows hold only a
  SHA-256 hash of the IP or order key and a timestamp; rows older than the window
  are pruned on each failure and all rows for a key are cleared after a success.
  The hashes are unsalted, so short keys such as IPv4 addresses could be guessed;
  pruning after 15 minutes limits that exposure.
  The view omits name, phone and address and states `tracking_source:
  "seller_updates"`; the UI says this is not live courier tracking.
- Logs record order IDs and statuses only, never customer details.

## Assistant boundary

The chatbot cannot place or change orders. Under D027 it can report status: the
backend extracts the order number and checkout mobile from customer messages and
calls the shared `find_order(db, store_id, number, phone)` helper also used by
`POST /api/shop/orders/track`, with the same uniform not-found reply and the same
database-backed limiter. Replies omit name, mobile, address, city and notes. Details are
in the [chatbot guide](storefront-chat.md#order-status-lookup-prompt-web-assistant-017-d027).

## Verification and limits

Verified locally on SQLite and on PostgreSQL 17.11 with pgvector 0.8.7 (D029): backend tests in `test_orders.py` (quote, placement,
idempotency, conflicts, stock races via conditional updates, status flow,
restock, tracking privacy and rate limiting, store isolation) and the
`checkout.spec.ts` browser flow (cart editing, checkout, receipt, wrong/right
phone tracking, seller confirm/ship, sold-out/unavailable lines, stale quote).

On PostgreSQL, `test_concurrent_duplicate_submissions_create_one_order` sends 8
simultaneous identical submissions through two app instances: all receive the
same receipt and one order is stored. It first exposed a bug: PostgreSQL raised the
duplicate-key error at the order insert (flush), outside the recovery block, so 7
of 8 got 409 `CONSTRAINT_CONFLICT`. Recovery now covers the whole write. A
2-worker uvicorn API on PostgreSQL also placed an order and enforced the shared
limit (6th wrong attempt returned 429).

Limits: on PostgreSQL `write_lock` takes no lock, so the limiter's count check and
insert are not atomic and a burst of parallel wrong guesses can briefly exceed
five. Not verified: Docker Compose startup, production load, real
payment/courier integration and WhatsApp ordering. The default COD policy text
was updated by migration `0006` only when it still matched the original default.
