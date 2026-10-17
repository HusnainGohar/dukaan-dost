# Customer storefront

## Scope and entry points

Decision D023 advances a phased local single-shop MVP instead of waiting for Meta.
The user selected building/verifying the storefront before choosing an AI provider.
Browsing remains read-only; the subsequent opt-in [local chatbot](storefront-chat.md)
adds private conversations, product/policy answers and seller handover. This is
not a finished commerce system.

- `apps/web/src/main.tsx` renders `Storefront.tsx` at `/shop` or `/shop/`.
  Other existing paths retain the seller application; its root remains `/`.
- `storefront.css` scopes customer styling; catalog illustrations are explicitly
  marked as illustrations, not product photos.
- Header/footer branding uses shared `Logo.tsx` and the local SVG master, also
  used for browser favicons; see [visual identity](../branding.md).
- `services/api/src/dukaan_api/main.py` defines customer routes and reuses catalog
  query construction with seller reads. `schemas.py` defines customer-safe views.
- `config.py` explicitly enables local browsing and selects the customer shop.

## Contracts and trust boundaries

| Method/path | Behavior |
|---|---|
| `GET /api/shop/store` | Store identity and currency |
| `GET /api/shop/products` | Active products only; bounded `q`, `limit=1..100` (default 9), `offset>=0` |
| `GET /api/shop/products/{id}` | Active, in-store product details; missing/archived/cross-store returns 404 |
| `GET /api/shop/policies` | Published policies for the configured shop |

All use the standard success/error envelope, request IDs and no-store headers.
`STOREFRONT_ENABLED` defaults to false; disabled routes report 503
`STOREFRONT_DISABLED`. `STOREFRONT_STORE_ID` defaults to `demo-clothing`, must be
nonempty and is independent of `DEV_STORE_ID`. The customer cannot select a store
via query/body/text. Seller auth may be disabled while browsing is enabled.
Enabling the local storefront in production is rejected at configuration time.

Public variants expose ID, size, color, integer unit price and boolean availability.
They omit SKU and exact stock count. No seller token, inbox or customer data is
needed or returned. Existing seller writes and conversation APIs stay authenticated.
Catalog/policy routes remain read-only. Separate token-scoped chat writes are
documented in the [chatbot guide](storefront-chat.md); cart, COD order and private
tracking routes are documented in the [orders guide](orders.md).

Customer search matches every whitespace-separated term against literal
title/description/SKU substrings, allowing "black kurta" to find "Black Cotton
Kurta". Wildcards remain literal; this is not Roman Urdu normalization, semantic
retrieval or AI. Seller phrase-search behavior is unchanged.

## User experience

- Search, bounded pagination, linked product details, size/color selection and
  in-stock/out-of-stock labels use the real database.
- Search uses an inset left-hand Lucide icon with no separate submit button.
  Typing or clearing applies the trimmed query after 350 ms without further edits,
  resetting pagination to the first page. Pending timers are cancelled on edits
  or unmount; superseded requests retain the existing abort protection. Equivalent
  trimmed text does not issue another request or reset pagination.
- Loading shows pulsing catalog skeletons instead of a collapsing result area;
  the last result area's height is reserved during the request. Previous product
  facts/links remain hidden until success. Results fade/slide in with a short,
  capped card stagger. Reduced-motion preference disables these animations.
- Prices explicitly retain two decimal places, including paisa.
- Refresh rechecks catalog facts and preserves a selected variant when it still
  exists. Loading/errors hide previous facts; failures show a request ID and Retry.
- Availability is a point-in-time read, not a stock reservation or live push.
- Policy accordions display the actual fictional source text, not AI summaries.
  The `cod` topic is labelled COD in both customer and seller policy headings.
- Product-facing copy uses Rang Clothing for the unchanged sample shop. About this
  store retains the sample-data/no-purchases disclosure; policy accordions use
  polished source text rather than development prefixes. Fixtures remain synthetic.
- Migrations `0004_store_name` and `0005_policy_copy` update only exact original
  defaults for `demo-clothing`, preserving customized names/policies and other stores.
  Changed existing policies increment their source version; freshly seeded text
  starts at version 1. Downgrades deliberately leave published copy/versions intact.
- Product details add a quantity stepper and Add to cart; the header shows Track
  order and a cart link with an item badge. Cart, checkout, receipt and tracking
  pages are described in the [orders guide](orders.md). The real chat
  modal opens from a fixed bottom-right launcher on collection and detail pages.
  It reports when server-side chat is disabled or inference fails; it cannot read
  orders. Lucide icons replace text arrows in collection links,
  product actions, pagination, search and refresh while preserving text labels.

## Running and verification

See [setup](../setup.md#customer-storefront-local-read-only-phase). Keep the API
and Vite bound to loopback. Do not tunnel private admin routes or deploy this local
MVP as a production store.

`services/api/tests/test_storefront.py` covers opt-in/config guards, server-owned
scope, archive exclusion, safe response shape, anonymous browsing, private seller
surfaces, current seller edits, pagination, search and validation.
`apps/web/tests/storefront.spec.ts` covers browsing, pagination, search, variants,
seller-edit refresh, policy display, no authorization headers, paisa precision,
failures/retry and mobile overflow. Run it with the existing seller suite.

## Next phases (not implemented)

1. Evaluate the implemented local Qwen assistant against reviewed Roman Urdu cases;
   engineering selection is not research selection.
2. Extend direct catalog/policy tools with versioned knowledge retrieval and n8n
   orchestration. Sessions, local AI and takeover are implemented in the chat slice.
3. Done under D026: cart, fresh quote, explicit COD confirmation, transactional
   orders, seller statuses and private storefront tracking ([orders](orders.md)).
4. Done under D027: chatbot order status lookup reusing the same ownership check
   (order number plus checkout mobile number). Real courier integration needs
   separate credentials, scope and acceptance. Do not implement a public
   order-number-only lookup.
5. Connect the shared assistant to WhatsApp when Meta permits delivery, retaining
   signature verification, messaging-window checks and outbox recovery.

The offline simulator was removed by user request under D024. Test customer
functionality through the storefront; the retained real WhatsApp adapter is a
future channel for the same assistant, not a separate bot implementation.
