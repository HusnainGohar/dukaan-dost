# Storefront chatbot

## Implemented local scope

Under D025, the user selected a local small Qwen model through Ollama, with its
download authorized. `qwen3:1.7b` is an engineering candidate, not a measured
research winner. The storefront at `/shop` hosts `Chat.tsx`; the seller inbox
supports website conversations and manual replies after takeover.
Actual 1.7B smoke tests exposed policy-language failures; it remains experimental.
The user approved downloading/testing `qwen3:4b`; its download failed with a DNS
error. No 4B inference or quality improvement is claimed.

## Customer chat presentation

The branded launcher stays fixed at the bottom-right of the viewport on collection
and product pages. It opens a native modal `dialog`, not an inline conversation.
The backdrop makes the shop inert; background scrolling is locked while open.
Close, Escape and backdrop clicks dismiss it, returning focus to the launcher.
Keyboard focus cycles within the dialog. The heading labels the modal and the
icon-only close button has an explicit accessible name.

The header and composer remain visible while the conversation body scrolls.
The WhatsApp-style composer places a labelled new-chat icon on the left inside
the rounded message field and a circular send button on the right. The textarea
starts at one line, expands up to 120 pixels, then scrolls. Both icon buttons have
accessible names and native hover tooltips; multiline input remains supported.
Focus highlights the entire rounded input bar instead of outlining the inner
textarea separately; icon buttons retain their keyboard focus indicators.
New chat opens a compact nonmodal confirmation popover above the composer,
anchored near its trigger, with Keep chatting focused by default. There is no
second modal/backdrop or independent focus trap; the rest of the chat stays usable.
Cancel or Escape preserves the draft, conversation and tab capability and returns
focus to New chat. Clicking outside or tabbing away dismisses the popover without
stealing focus from the chosen control. Start new chat explicitly disconnects
the tab, clears the draft and returns focus to the composer; saved messages remain
in the seller inbox. Confirmation is disabled while work is in flight.
Viewport-relative sizing and safe-area spacing keep the panel usable on mobile.
Closing does not clear drafts, conversation state, errors or pending requests.
New chats show a branded Roman Urdu welcome with product/policy suggestion cards.
Suggestions populate and focus the input; they never send automatically. The
welcome disappears as soon as a send begins, stays hidden for saved/failed
conversations and returns only for an empty new chat. While saved history is
restoring, it is not shown. AI limitations and 24-hour session/privacy details
remain available in a collapsed Chat information disclosure instead of taking
space above every conversation.
The header uses Dukaan Dost and a shopping-help subtitle; the ongoing bot label is
Shopping assistant. Model/prompt identifiers remain in sourced-answer details
rather than the primary heading. Seller support explicitly states that automation
is paused and response time is not guaranteed. Product wording does not remove
error codes, AI warnings or checkout/tracking limitations.
Initialization runs once per mounted chat, so reopening during a send cannot
reload stale history over its result or enable a second submission. Refresh chat
still explicitly retrieves seller replies.

The modal keeps a stable viewport-bounded height between welcome, pending and
answered states. Send clears the composer and immediately displays one pending
customer bubble, with a brief send-icon flight and progress spinner. A branded
thinking card uses a pulsing mark and staggered dots while an automated reply is
pending; initialization/refresh and human-mode sends use non-AI status wording.
This is waiting feedback, not streamed tokens or a simulated completed response.
Failures stop the loader and preserve the exact retry payload with a Needs retry
label. Confirmation reconciles the pending bubble with the server inbound ID
without duplication; newly received assistant/seller messages animate into place.
Restored history and unchanged refreshes do not replay message animations.

New sends follow the latest message with smooth scrolling. Readers who scroll
up during generation retain their position when the reply arrives; returning
near the bottom resumes following. Reduced-motion preference disables CSS
entrances, loops and send effects and uses instant rather than smooth scrolling.
Status text remains available without motion; decorative dots do not repeatedly
announce to assistive technology. Closing chat still preserves in-flight work.

Lucide React supplies locally bundled close, send, new-chat, refresh and retry
icons; visible text remains the accessible action name. The original project
logo remains on the launcher. No icon CDN or remote asset request is required.

`web_chat.py` owns customer capability sessions and persistent turns.
`assistant.py` contains the channel-neutral `respond` function, structured
planner/generator and server-scoped read-only tools. The retained WhatsApp worker
does not yet invoke this assistant. No simulator is present.

## Request flow

1. A customer opens chat and creates an anonymous, server-scoped conversation.
2. A UUID identifies each submitted message. Its inbound row and processing turn
   commit before inference, so a failed request can be retried without duplicating it.
3. Qwen interprets Roman Urdu/history and selects product IDs or policy topics
   from a bounded, in-store menu. Invalid, archived or cross-store IDs fail explicitly.
4. Backend code loads selected facts: current variant prices/availability or
   policy content/version. The model cannot choose another store or write data.
5. Qwen generates a schema-validated reply from those facts. Reply, evidence,
   configured model and prompt version persist; customer history displays source
   links/versions and distinguishes seller replies.
6. Explicit clarification, handover and unsupported-order paths use transparent
   deterministic messages, not a pretend AI answer or an error fallback.

With the default `CHAT_RETRIEVAL=menu`, step 3 uses this **direct structured
lookup** over the whole store menu; there is no embedding search. Price and stock
are point-in-time facts, not reservations. JSON validation does not prove factual
accuracy: generation can still hallucinate, and the UI warns customers to check
product details. Evaluation and semantic output guarantees remain future work.

### Vector retrieval and n8n engine (optional, D031)

- `CHAT_RETRIEVAL=vector` replaces the full menu with vector candidates from
  [knowledge.py](../../services/api/src/dukaan_api/knowledge.py):
  - The top 5 products and top 3 policies nearest to the last two customer
    messages.
  - Embedded with `EMBEDDING_MODEL` (default `qwen3-embedding:0.6b`, 1024
    dimensions) through local Ollama `/api/embed`.
  - Chunks live in `knowledge_chunks` (migration `0008_knowledge_chunks`), keyed by
    store, source and embedding model. Product chunks hold only title, category,
    description, sizes and colours; prices and stock are always read live, so
    stock changes never need re-embedding.
  - Each search first runs a hash-based sync that embeds only new or changed text
    and deletes stale chunks.
  - PostgreSQL uses pgvector cosine distance; SQLite (tests and local) ranks in
    Python.
  - Embedding failures are explicit (`EMBEDDING_UNAVAILABLE`,
    `EMBEDDING_MODEL_NOT_FOUND`, `EMBEDDING_HTTP_ERROR`,
    `EMBEDDING_RESPONSE_INVALID`).
  - The planner may only choose among the candidates; the backend reloads the live
    rows (`CATALOG_CHANGED` if they vanished).
- `CHAT_ENGINE=n8n` runs the same stages through
  [storefront-assistant.json](../../workflows/n8n/storefront-assistant.json),
  driven by [n8n_engine.py](../../services/api/src/dukaan_api/n8n_engine.py):
  - The message endpoint posts a signed `state` token to `N8N_ASSISTANT_URL`,
    sending `N8N_ASSISTANT_SECRET` as the `X-Dukaan-Assistant-Key` header.
  - n8n calls `POST /api/assistant/n8n/step` (begin, plan, answer) and forwards the
    backend-built Ollama chat requests unchanged.
  - Each step returns either the next signed state plus Ollama request, or a signed
    result.
  - Tokens are HMAC-SHA256 with `N8N_TOOL_KEY`, kind-tagged and expiring.
  - The step endpoint only serves turns still `processing` in the same store and
    conversation, and the backend accepts only a result signed for this turn.
  - Errors: `N8N_STATE_INVALID` and `N8N_STATE_EXPIRED` (step endpoint, 401);
    `N8N_HTTP_ERROR`, `N8N_UNAVAILABLE` and `N8N_RESPONSE_INVALID` (message
    endpoint, 503).
  - The step route is not mounted in backend mode.
- `prompt_version` gains `+vector` and/or `+n8n` so saved turns show which
  pipeline answered.

## API and identity

| Method/path | Contract |
|---|---|
| `GET /api/shop/chat/status` | Configured enabled/model/runtime; not a model-readiness or inference check |
| `POST /api/shop/chat/sessions` | Create a conversation; return private token and expiry |
| `GET /api/shop/chat` | Restore only the session's history with `X-Chat-Token` |
| `POST /api/shop/chat/messages` | UUID `request_id` and nonempty text of at most 1,000 characters |
| `POST /api/conversations/{id}/reply` | Seller-authenticated, in-store, web-only, human-mode reply; UUID and at most 2,000 characters |

All use the standard envelope, visible error codes, request IDs and no-store
headers. The server selects `STOREFRONT_STORE_ID`; customer text/body cannot.
`CHAT_ENABLED` defaults to false, requires the local storefront, and is rejected
in production. The Ollama endpoint is fixed to loopback; redirects are refused.
Provider/admin tokens are never passed to customer chat.

Anonymous access tokens are random; only SHA256 hashes persist. The tab keeps its
capability in `sessionStorage`; it grants access to that conversation, not an
authenticated customer identity. Anyone possessing it can read that chat.
Expiry is 24 hours, not sliding; New chat disconnects the tab but does **not**
delete saved messages. Expired sessions fail with `CHAT_SESSION_INVALID`.
There is no automated retention/deletion, production authentication or order
ownership verification. Do not enter private information.

## Reliability, limits and takeover

- At most 40 turns per session, last 100 messages displayed, last eight used as
  model history. New chat is available at the limit; no hidden infinite memory.
- At most 100 active products in the planner menu; larger catalogs return
  `CHAT_CATALOG_LIMIT` in menu mode (use `CHAT_RETRIEVAL=vector`). Selection is capped at three products/topics; product
  descriptions, variants and policy text are bounded.
- Ollama requests use JSON schema, `think: false`, temperature zero, a 16,384-token
  context and 600 output tokens. A conservative 14,000-byte messages/schema cap
  fails with `CHAT_CONTEXT_LIMIT` before inference rather than silently dropping
  input. Narrow the question or start a new chat; large catalogs need retrieval.
- Decoding is constrained, not just validated afterwards. The planner schema is
  built per request with enums of this store's active product IDs and policy
  topics, so a model cannot emit invented IDs such as a size/colour slug. The
  backend still rejects unknown selections. Replies must match printable ASCII
  plus newlines, preventing drift into Urdu script and runaway repetition seen
  with 1.7B; replies are therefore Roman Urdu or English only.
- The planner menu includes each policy's first 90 characters as untrusted
  "about" text. The generator receives current facts in a final system message
  after the conversation, which reduced 1.7B question echoing.
- Each model call defaults to 180 seconds (configurable 5..240). A normal answer
  has two calls. Incomplete, oversized or invalid output and unavailable models
  are explicit failures, never plausible-looking fallback answers.
- A process-local semaphore allows one request at a time. A database session
  lease blocks conflicting work for up to 600 seconds after interruption.
  This is not a cluster-global inference capacity limiter.
- The same UUID/text replays a completed or cancelled turn without inference.
  Different text with that UUID returns `CHAT_REQUEST_CONFLICT`. A failed turn
  retries the same inbound row; a different request is blocked until resolved.
  Reload restores saved failed/processing turns for exact retry.
- Takeover cancels unfinished web turns. Even if the seller resumes while a
  model call is running, its stale reply is not published. Human-mode customer
  messages persist without invoking the model. Seller replies are idempotent.
- Model calls run outside database write locks. Unexpected database/process
  interruptions may leave a processing lease until it expires; exact retry can
  then recover. Neither browser nor seller inbox automatically polls: use Refresh.

## Running and evidence

### Repeatable real-model smoke checks

`research/smoke_chat.py` runs nine independent synthetic questions through the
actual shared assistant and an already-installed local Ollama model. It uses a
disposable seeded SQLite database, not the seller's saved database or private
chats. Cases cover price/stock, exchange, delivery, unavailable tracking, requested
English and handover (the unavailable-tracking case became `order-status`), plus
three paraphrases without catalog words (festive embroidery, winter shawl, office
chinos). `--retrieval vector` runs the vector pipeline and records the embedding
model. It does not download a model or change the preview's model.

```powershell
.\.venv\Scripts\python research\smoke_chat.py --model qwen3:1.7b --output research\private\smoke-1.7b.jsonl
.\.venv\Scripts\python research\smoke_chat.py --model qwen3:1.7b --retrieval vector --output research\private\smoke-vector.jsonl
```

Use a new output filename per run; existing results are never overwritten.
Output is restricted to ignored `research/private` and flushed after each case.
Records include model digest, code/source/catalog hashes, prompt version, plans,
replies, source references, elapsed time and explicit failures. Exit 1 indicates a
routing/source mismatch or model failure; exit 0 means only those structural
checks matched. Factual/language review remains pending and quality acceptance
is always false until separately reviewed. This is not a held-out evaluation,
latency benchmark, migration test, retrieval-quality evaluation or n8n/WhatsApp acceptance.

For human review, `research/review_sheet.py build` merges several run files into
a blind CSV (grouped by question, shuffled within each) (model names hidden, fixed-text replies marked) and a
separate key; both must stay in `research/private`. Reviewers fill the Roman Urdu
1-5, facts correct y/n and unsupported claim y/n columns, then
`review_sheet.py score` reports routing, median time and grades per model.

Follow [setup](../setup.md#local-ollama-chat) and migrate existing data to
head (`0008_knowledge_chunks`, including `0003_web_chat`) with the root command
in setup; no reset is needed. Host API is supported first. Compose
explicitly leaves chat disabled because container loopback is not the host's
Ollama endpoint.

`test_knowledge_n8n.py` uses a labelled deterministic word-hashing embedder and
an in-process n8n relay to cover:

- chunk sync and change detection, stale deletion and the price/stock exclusion;
- vector ranking and the vector chat path;
- token signing, expiry and tampering;
- settings validation and an end-to-end n8n turn;
- replay of a used state (409), forged results and the absent step route in
  backend mode.

The real-model and real-n8n runs are recorded in [progress](../progress.md).

`test_web_chat.py` checks private scope, idempotency, restart recovery, expired
sessions, the 40-turn boundary, interrupted lease recovery, model errors, current
facts, invalid tool choices, takeover races, seller replies and output validation.
`web-chat.spec.ts` exercises saved history, takeover/manual response, visible
failure/retry and mobile layout through a real migrated SQLite API. It also checks
the fixed launcher, modal bounds at 390/1280-pixel viewport widths, keyboard focus
loop/restoration, close/Escape/backdrop dismissal, retained drafts and exactly one
send when closed/reopened during a pending response. Automated
tests inject explicitly labelled model fixtures; they do **not** establish real
Qwen inference, research scores, PostgreSQL/n8n or WhatsApp success.

See [progress](../progress.md) for separately observed inference and verification.
Cart/COD orders and private storefront tracking are implemented separately
([orders](orders.md)).

### Order status lookup (prompt `web-assistant-0.1.7`, D027)

`assistant.order_details` reads the order number (`DD-` pattern, any case) and a
Pakistani mobile number from the last four customer messages. If the latest
message contains an order number, or a mobile number while an order number was
already given or the previous reply asked for details, the backend answers
without calling the model. Otherwise the planner may choose the `orders` action
(order status, how to order, payment or cancellation), which replaced
`orders_unavailable`; the model still never selects, reads or verifies orders.

`assistant.lookup` then asks for whichever detail is missing, or calls
`orders.find_order` scoped to the server-configured store. Unknown numbers and
wrong mobiles get one identical reply and count as failures in the same
database-backed `app.state.order_limiter` (D028) used by Track order (keys `ip:<client>` and
`order:<number>`), so chat and the tracking page share one 5-per-15-minute limit.
A match returns a deterministic Roman Urdu reply with the order number, status,
placed date (Pakistan time), up to five item lines and the COD total, plus the
seller-updates disclaimer; name, mobile, address, city and notes are never
included. Evidence is `{"type":"order","id":<order number>,"version":<status>}`
and the chat shows it as a verified order source.

Privacy: the order number and mobile that the customer types are stored in chat
history, visible in the seller inbox and included in later model context as
recent history, like any other customer message. Welcome and chat information copy
tells customers to share only those two details and not addresses.

Checks: five backend tests in `test_web_chat.py` (single-message match without a
model call, collection across turns, uniform mismatch plus shared rate limit,
store isolation, extraction) and one `web-chat.spec.ts` flow (starter card,
missing mobile, wrong mobile, match, no private fields, evidence label). Reviewed
retrieval evaluation, research comparisons and later WhatsApp integration remain pending.
