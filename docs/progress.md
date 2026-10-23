# Progress and evidence

## Current state

Version 0.0 is **approved as a local checkpoint**, committed at `0d8ae33`.
`main` and `version/0.0` both contain that initial commit. Since the repository
was empty, `main` was established at the checkpoint; the merge reports already
up to date and ancestry was verified. Current branch is `version/0.1`.
On 15 October 2026, the user authorized committing and pushing its current
checkpoint for testing and a full walkthrough, explicitly deferring the merge.
This is not Version 0.1 release approval; `main` remains unchanged.

Remote: `https://github.com/HusnainGohar/dukaan-dost`. Publication is authorized
only for the current version branch; Git history and upstream status are the
publication record. No release tag or hosted repository creation is authorized.
External checks remain release blockers; checkpoint publication does not waive them.

## WhatsApp blocker recheck (23 October 2026)

Read-only recheck after the user signed in:

- WhatsApp Manager still shows **Account restricted** and says business
  verification is required before messaging.
- The account-specific Business Support Home lists **Duration: Permanent**,
  with starting conversations, replying to customers and adding phone numbers
  blocked. Its only recovery action is **Start Verification**; no Request Review
  button is shown. This duration label does not establish that verification
  cannot restore access.
- The existing restricted-asset support case now appears under **Resolved**,
  last updated 19 October. Opening its details brought up Meta's AI assistant,
  which reported that the case was automatically closed. This is not evidence
  of a human review or restored messaging access.
- Security Centre shows the verification draft started on 17 October as
  **Pending submission**, with a Continue button. No verification approval is
  shown. Attempting to open the draft timed out; no details were entered or
  submitted.
- The developer-support page failed to load on two attempts, so that route
  could not be re-evaluated.

Outcome: D030 remains in effect; no new working recovery route was verified.
No WhatsApp message was sent, no token was generated or tested, and no local
channel configuration was changed. The last verified token status remains
expired on 15 October; this recheck does not establish current API authorization.

## Vector retrieval and n8n-run assistant (17 October 2026)

Implemented D031, both opt-in; the defaults stay `CHAT_RETRIEVAL=menu` and
`CHAT_ENGINE=backend`.

- **Retrieval** ([knowledge.py](../services/api/src/dukaan_api/knowledge.py),
  migration `0008_knowledge_chunks`):
  - `OllamaEmbedder` calls `qwen3-embedding:0.6b` (1024 dimensions) and validates
    the count, dimensions and finiteness of the vectors.
  - Product chunks hold title, category, description, sizes and colours, never
    price or stock. Policy chunks hold policy text.
  - Sync is hash-based and runs before each search. It embeds outside the write
    lock, then upserts and deletes stale chunks.
  - Search uses pgvector cosine distance (`<=>`) on PostgreSQL and a Python
    dot product on SQLite. The query is the last two customer messages, and it
    returns the top 5 products and top 3 policies as planner candidates.
- **Assistant stages** ([assistant.py](../services/api/src/dukaan_api/assistant.py)):
  - `respond` is split into `begin`, `after_plan` and `finish`.
  - `after_plan` rejects IDs outside the candidates (`MODEL_TOOL_SELECTION_INVALID`)
    and reloads live rows before answering.
  - The turn's `prompt_version` records the pipeline: for example,
    `web-assistant-0.1.7+vector+n8n`.
- **n8n engine** ([n8n_engine.py](../services/api/src/dukaan_api/n8n_engine.py),
  [storefront-assistant.json](../workflows/n8n/storefront-assistant.json)):
  - The backend posts HMAC-signed, expiring state to the n8n webhook (header-auth
    secret).
  - n8n relays it to `POST /api/assistant/n8n/step` and sends the
    backend-built Ollama requests.
  - The backend validates each model reply and returns a signed result.
  - The backend accepts only a result for the same turn, and the step endpoint
    only serves turns that are `processing`.
  - The step endpoint does not exist in backend mode.

Verified evidence:

| Check | Result |
|---|---|
| New tests (`test_knowledge_n8n.py`, workflow contract, smoke harness) | 13 + 1 + 4 passed on SQLite; `test_knowledge_n8n.py` also on PostgreSQL 17.11 + pgvector 0.8.7, exercising the real `<=>` query |
| Full API suite | 204 passed on SQLite and 204 on PostgreSQL 17.11 + pgvector 0.8.7, both after the two fixes below. Ruff check and format passed |
| Real smoke, qwen3:1.7b, 9 cases (3 new paraphrases) | Vector: 9/9 routing, 6–39 s per case. Menu: 9/9, 2–17 s. Menu stays the default for 18 products. Reply language is not accepted: one reply came back in English and one exchange clause was garbled |
| Real n8n 2.43.5 (Node 24.22.0, local) | Workflow imported and published. Webhook returned 403 for a missing or wrong key. Two real storefront chats (`CHAT_ENGINE=n8n`, `CHAT_RETRIEVAL=vector`) completed through n8n: a festive kurta question (40.5 s, live product evidence) and an exchange-policy question (8.5 s, policy evidence). n8n recorded both executions as successful. A forged step state returned 401 `N8N_STATE_INVALID` |

Findings during the real run:

- The first PostgreSQL full run had one failure: the WhatsApp duplicate-status
  test, which passed when run alone. Cause: a test timing bug that predates this
  work. Its two status posts were built separately with `int(time.time())`, so a
  second boundary between them changed the event ID. The test now posts the same
  payload twice.
- The migration/model comparison warned that it could not recognise the reflected
  `vector` type. The pgvector type is now registered for PostgreSQL reflection,
  and those tests pass with SQLAlchemy warnings treated as errors.
- The first n8n chat failed with `DATABASE_UNAVAILABLE` because I had run Alembic
  from `services/api`. That migrated a new, empty `services/api/dukaan.db` instead
  of the root database. That stray file was deleted. Always run the documented
  root command `alembic -c services\api\alembic.ini upgrade head`. Only readiness
  reports `MIGRATION_REQUIRED`; chat requests surface a missing table as a
  database failure.
- The native `isolated-vm` module failed to build in the npm install, so local
  n8n ran with `N8N_EXPRESSION_ENGINE=legacy` (unisolated expressions; local
  only, see D031).
- The n8n instance, its credentials and the run secrets are in session storage
  outside the repository. The exported workflow has no credentials and is inactive.

Not established: Compose or Docker n8n, n8n against PostgreSQL, accepted reply
language, retrieval quality on a larger catalog, and production n8n hosting.

## WhatsApp blocker recheck (17 October 2026)

Read-only recheck after the user signed in (D030):

- WhatsApp Manager still shows the test WABA as **"Account restricted — Before
  you can begin messaging, you will need to verify your business."** The test
  number itself is Connected with High quality.
- The Graph API rejected the saved access token: it **expired on 15 October 2026**
  (OAuth 190/463). A new token is needed whenever delivery resumes.
- The support case "Disabled or restricted asset" (opened 15 October) is still
  active. The user approved and sent a follow-up asking for a test-account review,
  whether verification is mandatory and the trigger. The automated reply again
  declined human transfer, said a missing "Request Review" option can mean the
  restriction is final, offered no individual-developer path, would not disclose
  the trigger and pointed to developer support.
- Developer support: the general error path says "incorrect help center"; the
  "I am a developer" bug form lists WhatsApp Business API only under "Show all
  products", and its Next button stays disabled because neither app has WhatsApp
  as an associated product. Nothing was submitted.
- Business verification shows "Eligible for verification". Its form needs a legal
  business name, address, phone, email, website, a contact confirmation and
  possibly documents. The user has no registered business documents, so it was
  opened read-only and closed without entering anything.

Outcome: real WhatsApp outbound delivery is deferred out of Version 0.1 as an
external blocker; the storefront web chat is the working customer channel.

## PostgreSQL verification (17 October 2026, published `825f5fc`)

The user chose a portable PostgreSQL 17.11 server with pgvector 0.8.7 (built from
source with Visual Studio C++ tools), outside the repository, on 127.0.0.1:55432
(D029). Results:

- **190/190 backend tests pass on PostgreSQL** (and 190/190 on SQLite). Every test
  except one SQLite-only startup check uses the PostgreSQL fixture.
- **Bug found and fixed.** Simultaneous identical order submissions returned 409
  `CONSTRAINT_CONFLICT` to 7 of 8 requests on PostgreSQL, because the duplicate-key
  error is raised when the order row is inserted, before commit, outside the replay
  handler. The handler now covers the whole write; the new
  `test_concurrent_duplicate_submissions_create_one_order` (8 requests, two app
  instances, 3 rounds) failed before the fix and passed in 3 repeated PostgreSQL runs.
- **Real app on PostgreSQL.** Migrations upgraded, downgraded to base and upgraded
  again; seeding twice inserted nothing the second time; a 2-worker uvicorn API
  reported `dialect: postgresql` and `vector_extension: ready`, placed an order
  and returned 429 on the 6th wrong tracking attempt. Which worker served each
  request was not observed.

Known limit: `write_lock` is SQLite-only, so on PostgreSQL the limiter's check and
insert are not atomic and parallel wrong guesses can briefly exceed five.
Not verified: Docker Compose startup (Docker not installed) and production load.
## Inbox AI sources, shared limiter, qwen3:4b comparison (17 October 2026, published `182f5b8`)

The user chose the first four remaining Version 0.1 items (D028).

- **Inbox AI sources.** Each assistant web reply in the seller inbox has a
  collapsed "AI reply · N sources" summary (product, policy or order sources from
  its stored turn, model and prompt version). Seller replies are never labeled
  AI; customer messages whose AI turn failed show Failed with the error code.
- **Shared tracking limiter.** Track order and chatbot lookup failures are stored
  in `lookup_failures` (migration `0007_lookup_failures`) as SHA-256 key hashes
  plus timestamps, so all API workers share one 5-per-15-minute limit. Expired
  rows are pruned. Unsalted hashes of short keys (IPv4) are guessable; the
  15-minute pruning limits exposure.
- **qwen3:4b comparison.** The download finished (2.5 GB). Three interleaved
  six-case smoke runs per model on prompt `web-assistant-0.1.7`:
  `qwen3:1.7b` routed **18/18**, median 4.2 s per case; `qwen3:4b` routed
  **6/18** (only the order-status and handover cases, which skip the answer
  model), median 70.3 s. A raw capture showed 4B choosing the correct plan, then
  echoing the question as the reply and repeating filler text until the
  600-token limit (`MODEL_RESPONSE_INCOMPLETE`). 4B is rejected for the current
  prompt/schema; the preview stays on `qwen3:1.7b`. Not tried: prompt changes,
  repeat penalties or other 4B settings.
- **Roman Urdu grading tool.** `research/review_sheet.py` builds a blind CSV and
  separate key under `research/private` and scores a filled sheet per model.
  A sheet of the 18 `qwen3:1.7b` replies is ready for human grading; **no
  grades exist yet**, so Roman Urdu and factual quality are still not accepted.

Verification (local, SQLite, injected model fixtures for tests): backend tests
for the inbox sources/failures, the two-instance shared limiter and the review
sheet; browser inbox source assertions; real model runs as above.
PostgreSQL was verified afterwards (see above).
## Chatbot order status lookup (17 October 2026, published `eac70ca`)

The user chose chatbot order lookup with order number plus mobile verification
(D027, [chatbot guide](modules/storefront-chat.md)). Prompt `web-assistant-0.1.7`
replaces `orders_unavailable` with an `orders` action. The backend extracts the
order number and checkout mobile from recent customer messages, asks for missing
details, verifies both through `orders.find_order` (now shared with Track order)
and the same failure limiter, and returns a deterministic Roman Urdu status
reply without name, mobile, address, city or notes. When the latest message
carries the details, no model call is made. A new chat starter "Where is my
order?" and order evidence labels were added.

Verification (local, SQLite, injected model fixtures): **186 backend tests**
(five new), one new browser flow (**27 browser tests** passed), frontend build,
browser-test TypeScript and Ruff. Real `qwen3:1.7b` on the preview: the
six-case smoke runner routed 6/6 (new `order-status` case → `orders`), and a
three-message chat (status question → order number → mobile) returned the
verified status for the preview order. Language/factual review is still pending.
Not verified: PostgreSQL. (The limiter became shared under D028 above.)

## Cart, COD checkout and private tracking (17 October 2026, published `c887f7d`)

The user chose cart + COD checkout, then private order tracking, as the next
Version 0.1 slice (D026, [orders guide](modules/orders.md)). Implemented:
localStorage cart of variant IDs/quantities; server quote with flat
`DELIVERY_FEE_MINOR`; explicit COD acceptance of the exact total; idempotent
`request_id` placement with conditional stock/price updates in one transaction;
receipt with order number; seller Orders tab with confirm/ship/deliver/cancel
(restock) and optimistic status checks; tracking by order number plus checkout
mobile number with uniform not-found errors, failure rate limiting (per process until D028)
and no name/phone/address in the view. Migration `0006_orders` adds the tables
and updates only the original default COD policy text. Prompt
`web-assistant-0.1.6` and the `orders_unavailable` reply pointed customers to the
cart and Track order page (superseded by the chatbot lookup above).

Verification (local, SQLite): **181 backend tests** (28 new in `test_orders.py`;
one existing WhatsApp status test failed once in a full run, then passed alone, in
its file and in a full rerun), **26 browser tests** including two new checkout/
tracking flows, frontend build, browser-test TypeScript, Ruff lint/format,
research validation (catalog hash updated) and diff whitespace checks. The local
preview database was migrated to `0006_orders`; a manual test order was placed and
tracked in the browser at desktop and 390 px widths.

Not verified at the time: PostgreSQL and a shared limiter (both done later the same
day, above), payment/courier integrations and WhatsApp
ordering. Statuses are seller-maintained, not courier tracking.

## Storefront polish publication checkpoint (17 October 2026)

Published as `4ca6f94` on `origin/version/0.1`; exact remote SHA and 0-ahead/0-behind
state were verified with a clean worktree before starting the next slice.

The user authorized committing and pushing the accumulated presentation/default-copy
work on `version/0.1`, then continuing remaining Version 0.1 work. The entries below
describe their original uncommitted verification stages; this publication checkpoint
supersedes those status notes. No merge, release tag or next version is authorized.

Final pre-publication verification: **146 backend tests**, **24 full browser tests**,
frontend build, explicit browser-test TypeScript, Ruff lint/format, research fixture
validation and diff whitespace checks passed. Coverage includes modal/popover focus,
motion/reduced motion, search debounce, pending/retry/handover behavior, both COD
headings and preservation/versioning of default-only migrations. Private local
settings, databases, model downloads and generated browser/build artifacts are
excluded from the commit. Git history/upstream state records publication.

Next pending assistant work is the previously approved larger Qwen candidate and
actual Roman Urdu language-quality checks; its earlier DNS failure is not resolved
by browser fixture tests. Vector RAG/n8n, COD ordering and private tracking remain
pending, with WhatsApp delivery acceptance separate.

## Continuing assistant quality verification (17 October 2026)

Added `research/smoke_chat.py`: six independent synthetic real-model cases through
the existing shared assistant, using a disposable seeded database rather than
private preview chats/data. Records are written only under ignored
`research/private`, with model digest, prompt, source/catalog hashes, git state,
plans/replies/evidence/timings, explicit failures and pending manual review.
The runner refuses to overwrite prior outputs and never equates routing success
with language/factual acceptance. It does not change the preview model or execute
the registered A-D research conditions.
Verification: **5 focused runner tests**, Ruff lint/format and diff whitespace
checks passed. An attempted rerun to the same output path was refused and the
original report's SHA256 stayed unchanged. The new runner/docs are subsequent
uncommitted work, separate from the published UI checkpoint.

An actual `qwen3:1.7b` / `web-assistant-0.1.4` run against the revised synthetic
catalog matched **3/6 routing/source expectations**: product price/stock,
unsupported tracking and handover. Exchange selected the size guide and repeated
the question; delivery failed with `MODEL_TOOL_SELECTION_INVALID`; requested
English exchange unnecessarily clarified. The product answer retained PKR 2499.50
and M/Black availability in Roman Urdu, but this does not accept policy/language
quality. The run intentionally exited 1; all six cases/errors were saved locally.
These are engineering observations, not reviewed research scores or a regression
claim against earlier different prompts/questions/catalog content.

### Prompt 0.1.5 constrained decoding (uncommitted)

`web-assistant-0.1.5` adds per-request enum planner schemas (store IDs/topics),
policy "about" snippets, mixed Roman Urdu/English planner examples, an ASCII-only
reply pattern and facts placed after the conversation. The smoke tracking query
was changed because it duplicated a planner few-shot example and inflated that
pass. **153 backend tests** (including new schema-constraint tests), **24 browser
tests** (fixture updated for the per-store plan schema) and Ruff pass.

Actual `qwen3:1.7b` runs (`smoke-qwen3-1.7b-prompt015*.jsonl`, local only):
- Before the ASCII constraint, two policy replies switched to Urdu script and
  looped until the 600-token limit (`MODEL_RESPONSE_INCOMPLETE`).
- Final run: exchange, delivery, tracking, requested English and handover all
  routed correctly (5/6). The product case retrieved the correct kurta and correct
  PKR 2499.50/available facts, but also selected an unrequested product, so it
  is counted as a mismatch.
- Unreviewed but visible quality failures remain: delivery was answered in
  English, and the exchange reply partly echoed the question with weak Roman Urdu.
  Successive prompt edits moved 1.7B errors between cases rather than removing
  them; further 1.7B prompt tuning was stopped. Quality is not accepted.

A second `qwen3:4b` download attempt (90-minute client limit) ran about 68
minutes. Progress repeatedly regressed (peaks of 50%, 80% and 70%, falling back to
30-40%), consistent with chunk retries on an unstable connection, then was
stopped manually. Installed inventory still lists only `qwen3:1.7b`; partial
blobs remain in Ollama's store for a later resume. The 4B candidate remains
blocked on a completed download, then actual inference verification.

The previously approved `qwen3:4b` download was resumed after publication.
Reported blob progress reached 20%, then restarted at 0%; the bounded client
stopped waiting after 15 minutes and exited 1. A subsequent installed-model
inventory still listed only `qwen3:1.7b`. The 4B candidate is not installed or
inference-verified; this attempt does not establish a DNS cause or a completed
download. Preview configuration remains unchanged. Download readiness and actual
candidate replies must be verified separately before switching models.

## Composer focus and new-chat confirmation (17 October 2026)

Follow-up: replaced the second native modal with an anchored nonmodal popover
above the New chat control. No extra backdrop or focus trap; other chat controls
remain usable. Escape/Keep chatting restores trigger focus, while outside clicks
or tabbing away dismiss without stealing focus. Explicit confirmation still clears
only the tab's draft/session; saved messages remain in the seller inbox.
Build and chat-test TypeScript passed; seven chat regressions passed, followed by
the desktop/mobile confirmation test after making its bounds assertion wait for
the entrance animation to settle. No model or backend behavior changes.

Replaced the textarea's inner focus outline with an emerald focus border/ring on
the complete rounded input bar. Keyboard indicators remain on icon controls.
New chat now opens a styled native confirmation with Keep chatting focused first.
Cancel, Escape and backdrop dismissal preserve the session/draft; only explicit
Start new chat clears them. Copy explains that saved seller-inbox messages remain.
Focus returns to the trigger on cancellation and the composer on confirmation.

Verified: **8 chat browser tests**, frontend build and explicit chat-test TypeScript
passed, including focused styling, confirmation keyboard loop, all dismissal
paths, draft/token preservation, confirmed reset and viewport bounds at desktop/
mobile sizes. Existing pending, retry, takeover, motion and scrolling checks pass.
No backend behavior or inference changes. Work remains uncommitted.

## Search and chat motion polish (17 October 2026)

Added pulsing catalog skeletons, reserved previous result height while loading and
short staggered result entrances. Old prices/links remain hidden during fetches
and failures. Chat now uses a stable viewport-bounded frame, immediate pending
customer bubble, animated send icon/progress spinner, branded thinking card with
staggered dots and new-message entrances. The pending bubble reconciles with the
saved inbound message; errors stop waiting feedback and preserve exact retries.
Initialization, refresh and human-mode sends do not claim AI is generating.
Restored history does not animate again. Latest-message scrolling follows sends
and replies without pulling a reader away from older history. Reduced-motion
preference disables entrances/loops and uses instant scrolling.

Verified: **16 targeted storefront/chat browser tests**, frontend build and
explicit browser-test TypeScript passed. Held-response tests cover immediate
feedback, one inbound after confirmation, loader cleanup, reduced motion,
unchanged/restored history, stable panel height, reader-aware scrolling and
skeleton/real-result visibility. Existing modal, welcome, debounce, product,
retry, takeover and manual-seller-reply checks also passed. These tests use a real
SQLite API with labelled injected model responses, not new real-model or speed
acceptance. No backend changes; work remains uncommitted.
Final visual follow-up keeps an empty welcome at the top instead of scrolling
past its illustration and uses a quieter scrollbar. All **7 chat browser tests**,
build and test TypeScript were rerun successfully after that correction.

## Debounced storefront search (17 October 2026)

Replaced the separate product Search button with an inset left-hand Lucide icon
and a rounded, focusable search field. Queries apply after 350 ms without edits;
clearing restores the collection and query changes reset pagination. Equivalent
trimmed text makes no extra request. Timers clean up on edits/unmount, and existing
request cancellation/error/retry behavior remains intact.

Verified: **8 targeted storefront browser tests**, frontend build and explicit
storefront-test TypeScript passed. The new clock-controlled test checks no request
at 349 ms, one at 350 ms after rapid edits, first-page reset, clearing, whitespace
deduplication, Enter/focus behavior and icon placement within mobile/desktop fields.
Existing browsing, privacy, price, refresh, failure/retry and mobile checks passed.
No backend changes or new inference acceptance; changes remain uncommitted.

## Product-facing language (17 October 2026)

Replaced development-heavy storefront, chat and seller labels with product-oriented
copy. Dukaan Dost presents shopping assistance rather than a model/runtime name.
AI/privacy details, sample inventory/policies, preview-only access and unsupported
checkout/tracking remain explicit in compact disclosures and feature labels.
Source/model/prompt metadata and error codes remain available; this is not
production authentication, real commerce or model-quality acceptance.

The user approved renaming the unchanged sample shop to **Rang Clothing**.
Migration `0004_store_name` changes only its exact original default name.
Migration `0005_policy_copy` removes development prefixes from the six exact
original sample policies and replaces stale COD/version wording with an explicit
checkout-unavailable statement. Customized names/policies and other stores remain
untouched. Changed persisted policies increment their source version; fresh seed
policies start at version 1. Both data migrations intentionally preserve copy on
downgrade rather than overwriting seller edits or reversing source history.
The fixture remains synthetic with draft research provenance; the content hash
was regenerated, not presented as a new dataset or experiment result.

Verification: **19 full customer/seller browser tests passed**, including copy,
sample-store/access disclosures, modal, welcome, composer, retries and takeover.
**146 backend tests**, Ruff lint/format, frontend build, explicit browser-test
TypeScript and research manifest validation passed. Migration checks cover all
six original policies, customized text, cross-store preservation, source-version
increments and non-reverting/idempotent rollback/re-upgrade behavior. The existing
SQLite preview was upgraded without reset: Rang Clothing and all six unchanged
policies now show the new copy (version 2). API readiness and storefront HTTP
response passed; refreshed modal copy was visually inspected. No new real-model,
PostgreSQL, n8n or WhatsApp acceptance is claimed. These newer presentation changes
are not committed or pushed.

## Chat modal and library icons (17 October 2026)

Welcome follow-up: replaced repeated introductory paragraphs with a branded
Roman Urdu new-chat welcome, illustrated logo/sparkle, two actionable suggestion
cards and a compact scope note. Suggestions fill/focus the composer without
sending. The welcome is absent during history restore, after submission, in
saved chats and after failures; New chat brings it back. AI limitations and
session/privacy information remain accessible via a collapsed Chat information
disclosure. **11 targeted storefront/chat browser tests**, frontend build and
explicit chat-test TypeScript passed. Coverage includes welcome lifecycle,
suggestions, failure/pending state, reload and reset as well as modal/mobile
regressions. This is UI verification, not new model/inference acceptance.

Follow-up: replaced the stacked message form with a compact WhatsApp-style
composer: new-chat icon at the left of a rounded input and circular send button
at the right, with accessible labels/tooltips. The textarea grows from one line
to a 120-pixel cap. **Four focused chat browser tests**, frontend build and explicit
test TypeScript passed after this change, including measured left/input/right
positions and multiline growth on mobile/desktop. No backend changes or inference
claims are involved.

Moved the storefront chatbot out of the in-page assistant section into a native
modal, opened from a branded fixed bottom-right launcher on collection/detail
pages. Added a backdrop, background scroll lock, keyboard focus loop, accessible
close button, Escape/backdrop dismissal and focus restoration. The header/composer
stay visible while the body scrolls within mobile viewport bounds. Closing and
reopening preserves drafts and in-flight requests without reinitializing history.

Added pinned `lucide-react` 1.58.0 with the npm lockfile. Customer navigation,
product actions, pagination, search/refresh, chat actions and seller navigation/
catalog placeholders now use library icons instead of text arrows/pluses. Icons
bundle locally; visible labels remain, decorative SVGs are aria-hidden, and the
project logo is retained. No backend/model behavior changed.

Verified: **17 customer/seller browser tests passed**, strict frontend build and
explicit browser-test TypeScript passed, and diff whitespace checks passed.
New tests assert a stationary launcher before/after page scrolling, native modal
state, viewport bounds at 390/1280 widths with a short 568-pixel viewport, focus
loop/restoration, all dismissal paths, preserved drafts and exactly one request
across close/reopen during a send. Desktop/mobile visual inspection also completed.
Existing saved-chat, retry, takeover, seller reply and catalog checks passed.
The backend suite was not rerun for this frontend-only change; browser tests used
the real SQLite API with explicitly labelled model fixtures, not real inference.
Local API/frontend were restarted and verified responsive. No commit, push or
merge is authorized by this UI request.

## Local storefront chatbot (17 October 2026)

The user asked to continue pending Version 0.1 work rather than merge/rescope.
After storefront verification, they selected local Ollama with a small Qwen model
and explicitly authorized the download. D025 records `qwen3:1.7b` as an engineering
starting point, not a research winner. The first model download failed with a
blob-host DNS error; a resumed retry succeeded. No paid provider/key was used.

Implemented:

- Opt-in storefront chat with private 24-hour anonymous tab capabilities; only
  token hashes persist. Customer sessions are not verified order identities.
- Persistent inbound/turn records, UUID idempotency, exact failure retry after
  reload/restart, per-session processing leases and a 40-turn session boundary.
- Channel-neutral structured planner -> trusted in-store product/policy reads ->
  grounded reply through real host-loopback Ollama. Stored source references,
  model configuration and prompt version; explicit unsupported-order responses.
- Seller website conversation takeover/resume and idempotent manual replies.
  Takeover cancels unfinished web turns even if resumed before inference finishes.
  No WhatsApp manual sender or shared-assistant wiring was silently added.
- Visible model/tool/context errors, bounded history and inputs, privacy/AI warnings,
  source links and distinct seller attribution. No fake success fallback.
- Migration `0003_web_chat` applied to the existing local SQLite database without
  resetting catalog edits/channel history. Compose explicitly keeps chat off;
  container access to host Ollama is not implemented.

Verification: the full 132-case backend suite and Ruff lint/format were rerun
successfully after the final prompt revision, before publishing this checkpoint.
Browser/build checks below preceded the prompt-only revisions.

| Check | Evidence |
|---|---|
| API/repository regression | **132 passed**, including chat/session/restart/lease/boundary/takeover cases |
| Customer + seller browser suite | **15 passed**, including two chat tests using an explicitly labelled injected model |
| Build/type checks | Strict TypeScript/Vite build and explicit browser-test TypeScript passed |
| Hygiene/research manifest | Ruff lint/format and the 36-case draft development manifest validation passed; no experiment results |
| Local persistence | API health reports SQLite ready after migration; model installed and host storefront responds |

The first real three-question model pilot answered exact product price/availability
and refused unavailable order tracking, but unnecessarily clarified a clear
exchange-policy question. That routing failure was **not** counted as success.
Prompt-only routing changes did not resolve this reliably: `0.1.1` incorrectly
handed the policy question to a seller. A shorter few-shot planner in `0.1.2`
then passed six observed routing checks: exact product price/availability,
exchange policy, general delivery timing, unsupported tracking, an English
request and explicit handover. Warm observed turn times were approximately
2..11 seconds; this is a small development smoke check, **not** a benchmark.

Actual **language quality is not accepted**: policy answers remained English
despite Roman Urdu requests. A `0.1.3` language-style example also leaked an
irrelevant unused-item sentence into a product answer. Removed that example in
`0.1.4`; do not count route-only assertions as language/factual acceptance.
The local 1.7B model remains experimental. The user then explicitly authorized
downloading and testing `qwen3:4b`. Its download failed with a DNS resolution
error; no 4B inference or quality improvement is claimed. The host API continues using 1.7B with
the rejected style example removed while the larger candidate is unavailable.

This slice is not complete Version 0.1 acceptance. Direct catalog/policy lookup is
**not** vector RAG. Embeddings/pgvector ingestion, n8n agent orchestration,
reviewed Roman Urdu evaluation, cart/COD/orders, private shipping lookup and
later shared-assistant WhatsApp integration remain pending. Local automated
checks do not establish PostgreSQL, n8n, courier or phone success. The user
subsequently authorized committing and pushing this chatbot checkpoint on
`version/0.1`; Git history/upstream status record publication. This is not approval
to merge, tag, create the next version branch or declare Version 0.1 complete.

## Simulator retired; storefront chatbot plan confirmed (17 October 2026)

Historical checkpoint below; chatbot implementation is recorded above.

The user explicitly requested removing the simulator. Removed its Python/HTML
implementation, API tests, Playwright configuration/spec/fixture, operation guide,
package-data declaration and simulator-only Alembic URL override. Removed active
setup/code-map/branding references and stopped its attached loopback process.
Ignored historical local database/token files are not deleted or read; `.local/`
remains ignored to keep them out of Git. Earlier test counts below are historical
checkpoint evidence, not the current suite or retained simulator functionality.

D024 confirms the storefront chatbot as the customer development interface:
product/policy questions first, followed by private order/shipping lookup once
orders are implemented. Customers may supply an order number; the backend must
also verify ownership before disclosing private information. The exact identity
verification flow remains a future implementation decision.

The real WhatsApp signature adapter, durable worker, delivery handling, seller
inbox and their tests remain for later integration with the same shared assistant
after Meta delivery is resolved. No AI provider is selected, no chatbot/order
endpoint is implemented, and this removal does not claim those features exist.
No commit, push, merge or version-branch change is authorized.

Verified after removal: **105 API/repository checks passed** (118 minus the 13
removed simulator cases), including retained signed-channel/worker and storefront
coverage. Ruff lint/format, frontend TypeScript/Vite build and diff checks passed.
Playwright discovery lists only **13 customer/seller tests in two files**, with
no simulator test/config remaining; those browser tests were not rerun because UI
behavior is unchanged by this removal. Ports 8020/8021 have no listeners. The
existing storefront/API processes on 5173/8000 were left running.

## Storefront-first local MVP (17 October 2026)

Historical evidence in this section includes the simulator before its removal
under D024 above.

### Shared project logo

Created original emerald/cream/gold artwork: a smiling shopfront inside a chat
bubble with a gold sparkle. The SVG master is in
`apps/web/public/brand/dukaan-dost.svg`; `Logo.tsx` reuses it in the seller header
and customer header/footer. The same asset is the browser favicon, offline
simulator header/favicon and README mark. No CDN, font or image package is needed.
The [visual identity guide](branding.md) documents source, palette, accessibility
and reuse. Previously exported slide/PDF artifacts were not regenerated.

Verified: frontend build, explicit browser-test TypeScript, SVG XML parsing and
diff whitespace checks passed. **13 customer/seller browser tests** passed,
including image decoding, favicon references and desktop/mobile overflow.
**Two simulator browser tests** passed with the rebuilt asset and actual static
mount. No backend behavior changed; the preceding 118 backend checks were not
rerun for branding. No commit, push, merge or new branch was made.

The user requested a customer ecommerce site and chatbot alongside the admin
portal, developing shared AI functionality there while Meta is blocked, then
integrating WhatsApp. They approved a **phased local single-shop MVP** and
explicitly selected **storefront implementation/verification before AI provider
selection**. D023 supersedes the original web-chat deferral and Meta-first gate
for web AI development. Continue on `version/0.1`; no merge, new branch, commit
or push was authorized in this continuation.

Implemented in this phase:

- `/shop` customer storefront, retaining `/` seller portal and its authentication.
- Anonymous read-only `/api/shop/*`, opt-in with `STOREFRONT_ENABLED`, independently
  scoped by server-owned `STOREFRONT_STORE_ID`. No browser-selected tenant.
- Active product search/pagination, linked details, size/color selection, exact
  two-decimal PKR prices, current availability and source policy accordions.
  Customer variants omit SKU and exact stock counts.
- Explicit loading/error/retry and planned-feature labels, responsive layout and
  illustrations marked as illustrations. Refresh reflects seller edits and keeps
  the selected variant when it remains present.
- Fixed shared currency presentation to retain paisa on browsers whose PKR
  currency default uses zero decimal digits. Seller phrase-search behavior is
  preserved; customer search matches every word as a literal substring.
- Existing WhatsApp and simulator work/data preserved, not deleted or reset.

Actually verified:

| Check | Evidence |
|---|---|
| API/repository regression | **118 passed**, including 11 storefront cases |
| Customer + seller browser suite | **12 passed** (five new storefront checks and seven seller regressions) |
| Retained simulator browser suite | **2 passed** against the rebuilt UI |
| Build/type checks | Strict frontend TypeScript + Vite build and explicit new Playwright test TypeScript passed |
| Backend hygiene | Ruff lint/format and `git diff --check` passed |
| Running local services | API health reports SQLite; 17 active customer products; `/shop` and seller root HTTP 200; shop opened for visual inspection |

The first browser pass exposed phrase-search expectations and browser PKR rounding;
both were corrected and the combined suite rerun successfully. SQLite and local
browser results do **not** establish PostgreSQL/pgvector, n8n, model inference,
real orders, courier events or WhatsApp success.

Still **not implemented**: customer chat/sessions, shared AI engine, model/provider
selection, RAG/embeddings, n8n agent, cart, quote/checkout, order management, private
tracking or live courier integration. No mock assistant or fake checkout was
introduced. Next phase is explicit server-side AI provider configuration and
shared web-chat implementation; later phases add transactional COD and private
tracking. See [storefront guide](modules/customer-storefront.md) and
[revised roadmap](roadmap.md).

## Version 0.1 channel milestone

### Live setup in progress (15 October 2026)

The development app and business portfolio have been created in Meta. Meta has
provisioned a test sender and the user's recipient is selected. The private
access token is saved locally and a read-only sender API request succeeded.
Meta's dashboard reports a test send, but the user has not received it; delivery
is still unverified. Do not infer delivery from that notification or the sender's
quality rating. App secret, webhook subscription and live inbound evidence are
still pending.

The user requested a no-domain temporary tunnel. An exact-path loopback gateway
has been added for that purpose, with 22 passing focused tests. New gateway work
is not part of checkpoint `df1bae9`; it remains uncommitted until authorized.
Only the gateway will be exposed; public catalog/admin routes must remain blocked.
The gateway and temporary Cloudflare tunnel were started and publicly checked:
catalog/admin, documentation and health paths return 404; unsigned intake is
rejected by the still-disabled API. No callback subscription or worker has been
enabled. The user reports that local settings other than the app secret are saved.
Revealing the app secret is blocked by Meta password reauthentication; the user
must resolve that through Meta's account recovery. Do not restart the API with
enabled-but-incomplete settings or disable signature verification to bypass this.
Full API/repository verification after the gateway addition: **94 passed**.
The first run was blocked during fixture migrations by the incomplete enabled
local channel settings. The successful rerun sets `WHATSAPP_ENABLED=false` only
in the test process; signed-channel tests explicitly enable their fictional
configuration. No private local settings were overwritten. Ruff and diff checks
also pass; the seven earlier browser checks were not rerun for this backend-only change.

Subsequent live verification: private settings validate and the public challenge
returns the exact expected response; public admin/docs/health paths remain 404.
After a password/session change invalidated the previous token (190/467), the user
saved a fresh token, and sender/account API reads succeeded. The app was missing
from the WABA subscription; explicit subscription now succeeds and was read back.
Meta's `messages` webhook field is subscribed. A stopped temporary tunnel was
restored with a new hostname and the user reverified Meta's callback.

Real inbound intake and outbound acceptance are now observed: two inbound jobs,
one accepted outbound attempt, and a signed asynchronous failed-delivery event
with `META_131031`. The phone reply was not received. Failure correctly switched
the conversation to human mode; later work is blocked rather than retried.
Meta's messaging Health Status API reports overall `BLOCKED`, citing WABA
payment error 141006 and business verification/profile errors 141010/131000.
The profile is missing Legal Name, Country and Website. These are provider
account gates, not evidence of a working delivered conversation. SIP/calling
warnings are unrelated to this text-only test. The user must review accurate
business details and Meta's account requirements; do not fabricate verification
data, automatically add billing or bypass provider restrictions.

Business Support Home explicitly shows the test WABA as restricted, with a
verification-required notice and a "Permanent" duration label. No "Request
review" control was offered; "Start Verification" was available. The user
confirmed this is a student/development project without a registered business
or website, so verification was not started. Contact support classified the
draft issue as "Disabled or restricted asset". Its asset picker offered the
owning Dukaan Dost business portfolio rather than the test WABA; that portfolio
was selected with the affected WhatsApp IDs supplied in the description.
The user started Chat with Meta's automated support. A read-only restriction
check and WhatsApp specialist routing were requested; no files were attached.
The automated response reported no portfolio enforcements it could resolve,
claimed it could not inspect the test WABA's enforcement details due to asset
access, and offered no specialist handoff. These are automated support claims,
not independently verified permission findings or a successful review.
No case reference or restriction resolution has been confirmed.
Subsequent read-only permission checks in Business Settings show the signed-in
user has "Full access / Everything" on the portfolio. The test WABA is owned by
Dukaan Dost, and its People tab lists the same user under "People with full
access". The visible permissions therefore do not support the automated chat's
missing-admin-access explanation. No permissions were changed.

On 2026-10-16, a focused escalation was sent in the existing official support
chat, correcting the permission finding and requesting WhatsApp Cloud API manual
review, a case reference, or an exact official alternative. The message was
confirmed "Sent". Automated support explicitly declined human transfer and a
case number, and suggested developer support; its explanations of possible
restriction causes remain unverified. The developer portal exposed no Direct
Support option during inspection. Its bug-report creation page instead showed
"No access to Platform Bug Reporting Tool", listing developer registration and
an Administrator/Developer role on an app more than 24 hours old as prerequisites.
The failed prerequisite was not identified. No developer bug report was
submitted, no screenshots or private data were attached, and the restriction
remains unresolved.
The user confirmed the app is more than 24 hours old. Direct inspection of
the app's Roles Table lists the user as Administrator. Retrying the developer
bug-report page still shows the same access denial, despite that visible role
and the user-reported app age. No role change or additional waiting period is
established as a remedy.
The developer support portal links to the private Facebook Developer Community.
Its rules explicitly state it is not a support channel. With user approval,
membership was requested; the user submitted the membership form after reviewing
the rules. The page confirms "Your membership is pending". No community question
has been published and no support ticket resulted from joining. Any eventual
question should request guidance on the official route without private account
details, rather than ask community members to unlock the account.

Implemented:

- User-authorized pre-simulator checkpoint `f763aeb` committed and pushed to
  `origin/version/0.1`; upstream synchronized before new development began.
  No merge, tag or new version branch was created.
- Offline WhatsApp simulator: separate loopback console and built seller
  dashboard, isolated persistent SQLite/token, signed in-process webhook events,
  real worker ticks and fake send outcomes. It ignores private root/process
  settings, retains previous attempts and offers explicit synthetic callbacks.
  Normal API startup does not expose simulator routes. Meta, phone delivery,
  AI/RAG and n8n acceptance remain blocked/unverified. This implementation and
  its operation guide were subsequently removed under D024.
- Simulator verification: **107 API/repository tests passed**, including
  **13 simulator checks**; **two dedicated Chromium browser tests passed**,
  covering signed intake/replay, synthetic delivery in the real seller inbox,
  mobile controls and uncertain outcomes without resend. Ruff check/format,
  seller TypeScript/build, explicit simulator browser-test type checking and
  diff checks passed. Initialization/restart tests preserve history/token while
  ignoring deliberately invalid private configuration. The persistent launcher
  was started on loopback 8020; health, console and built seller pages returned
  HTTP 200. The earlier seven general seller browser checks were not rerun.
  Simulator changes were never committed and were subsequently removed under D024.

- Raw-body HMAC verification, subscription challenge and fixed trusted
  business-account/number/store mapping. Disabled/incomplete setup fails closed.
- Atomic persisted intake, provider-ID deduplication, concurrent replay handling,
  conversation history and separate deduplicated delivery events.
- New explicit migration `0002_whatsapp`, preserving the existing catalog.
- Durable globally leased worker for ordered basic text replies; accepted versus
  delivered/read states, bounded provider-rejection retries, 24-hour free-form
  window block, human-mode checks and visible unsupported messages.
- No automatic resend after transport uncertainty/interrupted send. Manual
  recovery preserves earlier provider message IDs and requires acknowledgement
  for closing unknown outcomes.
- Real seller inbox, message/job/delivery inspection, takeover/resume and explicit
  failed-job retry/closure. No mock phone conversation is inserted in the local shop.
- Opt-in Compose worker profile and safe webhook-only ingress instructions.

Verified locally in this continuation:

| Check | Outcome |
|---|---|
| API/repository suite | **72 passed**, including the earlier foundation checks, signed intake/concurrent replay, sender transport, status races, failures/recovery, send-time window expiry and wrong-store access |
| Browser suite | **7 passed**: six real-API checks, including signed fictional intake and takeover/resume, plus an isolated truncated-history presentation fixture |
| Strict TypeScript + production build | Passed |
| Ruff check/format | Passed |
| Persistent local migration + model drift | Upgraded to `0002_whatsapp`; `alembic check` reports no new upgrade operations |

The HTTP sender is tested with an injected fake transport; it has not called Meta.
The basic Roman Urdu response explicitly says AI is inactive and is not a product
or policy answer. No model, embeddings, n8n agent or RAG is implemented. This
milestone originally required basic real inbound/outbound before AI; D023 later
removed that prerequisite for web AI while preserving WhatsApp acceptance.

## Implemented

- Python `src` package, explicit Alembic migration and SQLAlchemy foundation.
- Store-scoped catalog reads/create/edit, policy reads and conversation summaries.
- Strict commercial validation, integer minor units, constraint conflict handling,
  request IDs, store isolation and fail-closed development access.
- Idempotent fictional seed: 18 clothing products, variants and six demo policies,
  plus a separate one-product isolation fixture.
- Connected React seller catalog, create/edit forms and policy screens.
  The current inbox replaces the foundation conversation shell; orders remain
  an explicitly incomplete shell.
- PostgreSQL/pgvector/API/n8n Compose definition and inactive readiness workflow.
- Required project/module documentation, branch approval rules and WhatsApp setup.
- Research protocol, proposal/data card, literature starting matrix and 36
  synthetic unreviewed development cases with a hash manifest.

## Verified locally

Initial foundation verification date: 14 October 2026. The approved tested
checkpoint is `0d8ae33`; no release tag exists. The following is historical
foundation evidence, separate from the current 0.1 checks above.

| Check | Evidence |
|---|---|
| API + repository-contract suite (SQLite) | 35 passed: 32 foundation checks plus three manifest/workflow/documentation-link checks; no warnings |
| Browser suite against real isolated SQLite API | 5 passed; exact price/stock edits, reconnection persistence, search/archives, filtered product creation, errors and mobile overflow |
| Strict TypeScript + production bundle | `npm.cmd run build` passed |
| Python lint and formatting | Ruff check/format passed for API and helper scripts |
| Dependency consistency | `pip check` passed |
| Research structure | 36 cases, 29 families; manifest generated with actual source hashes; no experiments |
| Packaged runtime | Wheel built, installed with the production lock into a clean virtual environment; `pip check`, import and application construction passed |
| Image tag availability | Python/pgvector tags and digests and n8n version tag resolved from registries; images were not pulled/built |
| Git ignores | Local environment, virtualenv, node_modules, database and browser artifacts excluded |
| Local service smoke | API health HTTP 200 (`sqlite`, vector `not_applicable`), dashboard HTTP 200, authenticated persisted catalog returns 18 products |
| Browser preview | Local development connection screen opened and visually inspected; no private token was exposed |

The root ignored `.env` was generated with distinct random local keys and SQLite
configuration. The root ignored `dukaan.db` was migrated/seeded. The local API
and dashboard were started on loopback for preview; their processes are attached
to the development session, not installed as persistent OS services.
See [setup](setup.md) to restart them. The dashboard's private token is read locally
from `.env`, never from chat or a committed file.

The first mobile browser run failed because the test expected a hidden sidebar
store label. The top bar now identifies the connected store at mobile widths and
the full browser suite passes. Filtered product creation is covered against stale
query refresh regressions. These fixes are not live channel evidence.

## Blocked / unverified

| Gate | Exact missing dependency or action |
|---|---|
| Compose startup | Docker Desktop/Compose; not installed. The API itself is verified on local PostgreSQL 17.11 + pgvector 0.8.7 (D029) |
| n8n import/execution | Storefront assistant workflow imported and executed on local n8n 2.43.5 (D031, legacy expression engine). The Compose/Docker n8n path and the readiness definition are not executed |
| Basic real WhatsApp | **Deferred out of 0.1 (D030).** Meta restricts the test WABA until business verification, which needs genuine registered business documents the user does not have; support offers no other route. The saved access token expired on 15 October 2026. Signed inbound intake was observed; adapter/worker code is ready |
| AI conversation / RAG | Web chat with local Qwen, optional vector retrieval and an optional n8n engine is implemented and verified locally (D025–D031). Still needed: accepted reply-language review, retrieval evaluation on a larger catalog and a WhatsApp AI path (blocked by D030) |
| Production access | Real seller authentication/authorization, TLS/private administration, privacy/retention/backup controls |
| Release | Testing/full walkthrough, 0.1 approval and separate merge/tag authorization; required live acceptance/demo evidence. Current checkpoint commit/push is authorized, not release approval |

Reserved WhatsApp/model fields are empty. No real inbound/outbound message,
conversation history, model response, n8n run or research score is claimed.
SQLite checks do not prove PostgreSQL locking, vector behavior or deployment success.

## Handoff

Follow [setup](setup.md) to run services, [workflow instructions](../workflows/n8n/README.md)
to import the internal check, and [WhatsApp setup](whatsapp-setup.md) for secure
configuration. Keep credentials in local/deployment secret storage, not chat.

Next: configure the private Meta sender and webhook-only HTTPS ingress, run the
basic worker and verify a real phone message/reply. Record anonymized evidence
instead of inferring success from tests. Then review provider candidates and
implement scoped tools, pgvector ingestion/retrieval and the n8n agent. Remain on
`version/0.1` until its approval. Commit/push of this checkpoint is authorized;
merge, release tagging and the next version branch remain deferred.

Version 0.2 later adds COD carts/quotes, explicit confirmation, transactional
idempotent orders, live order dashboard and full seller handover controls.

Suggested 0.1 commit message (not executed):
`feat: add verified WhatsApp intake and durable basic delivery`
