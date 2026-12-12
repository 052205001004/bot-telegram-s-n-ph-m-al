# V11 Overnight Progress

Updated: 2026-12-12 (Asia/Bangkok), continuation checkpoint `6c8f6bbd03a5e45d7e4b335d5e1e02ef4e201a1b`

Task 11 adds an accessible 430px left-opening Admin drawer, fixes logout failure handling and records the exact source/UI/API boundary in [Task 11 report](V11_TASK11_ADMIN_INTEGRATION.md). Task 12 reuses the existing append-only finance, credit, refund, warranty and support modules; adds authenticated filtered CSV/XLSX exports and evidence-bound store-level operating-expense entry to the local loopback Admin. Latest focused tests pass **50/50** for Admin/ledger; historical full Task 12 suites passed 94/94 before the newest expense slice. Shared Worker/Supabase finance and warranty remain incomplete. Cloudflare deploy/live acceptance remain blocked by expired Wrangler authorization.

## Run contract

This run continues V10.1–V10.9 on `main` without changing the customer-website branch. Detailed task criteria have been supplied through Task 15. Tasks 14–15 have reports, but their cloud/live acceptance remains incomplete. No requirements or pass states are inferred.

Exit predicate for each numbered task: its actual requested behavior is implemented or verified at the requested environment, the relevant checks pass, evidence is linked here, and any commit/deploy is identified. For live bot or cloud claims, a local test or static asset response alone is not sufficient.

## V11 task queue

| Task | Status | Evidence / next action |
|---|---|---|
| 01 — Autonomous overnight orchestration | VERIFIED | Repo state, latest handoff, migration history, staging settings, and safe runtime probes reconciled. This progress register is the checkpoint. |
| 02 — Telegram runtime and cloud deployment | BLOCKED | Source checks and staging behavior are logged below; active Worker traffic and real Telegram replies need Cloudflare control-plane access. |
| 03 — Telegram customer interface | BLOCKED | Source screens and local fixtures pass; staging migration is applied. Commit/CI, Worker deploy/traffic allocation and real button acceptance remain outstanding. |
| 04 — HitMeow reseller core | BLOCKED | Existing supplier/mock adapters, contract, balance/13%/idempotency gates audited; official public CanBoSo 2.3.0 contract fetched without credentials. Added owner pricing modes (percentage/additive/fixed) with migration and fixtures. HitMeow identity/wallet link still unverified; no safe key or authenticated read. Supplier cost-change owner alert remains open. See [Task 04 audit](V11_TASK04_HITMEOW_RESELLER.md). |
| 05 | TESTED / DEPLOYED | Cart, private customer ownership, mock order creation, coupon and expiry controls shipped in `482b74d6`; CI passed. Public checkout remains disabled. See Task 05 section below. |
| 06 | IN_PROGRESS / BLOCKED | Python Stars mock flow reused and verified; Worker now promptly rejects pre-checkout while checkout is disabled. Worker/Supabase paid Stars pipeline is not implemented, so invoices remain disabled and `successful_payment` is retryable 503. See [Task 06 report](V11_TASK06_TELEGRAM_STARS.md). |
| 07 — Hybrid product management | SOURCE TESTED / STAGING APPLIED; WORKER DEPLOY BLOCKED | Extended canonical catalog/Admin with private direct cost, validated promotional price, explicit channel selection and archive restore. Follow-up aligns Telegram list/detail/search/cart/coupon/order snapshot with the effective promo price. Worker 51/51, PostgreSQL 16 E2E 1/1, migration contract 19/19. Staging migration `20261212042749` applied and postflight verified; MOCK mode and checkout lock unchanged. Wrangler auth expired, so active Worker version and live Telegram UI are not verified. Details below. |
| 08 — Local inventory | SOURCE TESTED / CI PASSED / CLOUD ADMIN GAP | Existing encrypted Python inventory now has batch cost/date, expiry-first allocation, committed expiry before payment reservation, quarantine/defective states, masked CSV/XLSX/manual preview, low-stock warning, aggregate export and mock delivery cost ledger. `test_internal_inventory` 15/15 and `test_admin_web` 41/41 pass. Commit `cef68893cebc5fa09fa3cc5b3a0f7806e736ef73` is pushed and remote-matched; exact-SHA GitHub Actions passed. Only SQLite MOCK fixtures; shared Worker/Supabase inventory writes remain blocked/out of scope in this slice. See [Task 08 report](V11_TASK08_LOCAL_INVENTORY.md). |
| 09 — Owner manual services | PARTIAL / SOURCE TESTED / STAGING APPLIED / CI PASSED | State management, owner actions, capacity, status outbox and audit are implemented and verified locally/staging. Required-field labels are configurable, but customer value capture/storage is not implemented; owner queue shows labels only. Migration `20261212020123` and postflight verified; source is pushed at `6017107e285c7f4afa1787101430e072adb028b1` and exact-SHA CI [48917215229](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48917215229) passed. Worker deploy and live Telegram action proof remain unverified. See [Task 09 report](V11_TASK09_MANUAL_SERVICES.md). |
| 10 — Telegram Admin | PARTIAL / SOURCE TESTED / STAGING APPLIED | Owner-only `/admin`, bounded read screens, audited publish/hide, forged callback rejection. Unit tests 51/51; PostgreSQL 16 integration 1/1; check passes. Migration `20261212023617` verified. Wrangler auth expired blocks deploy/live acceptance. Product/category forms and customer/warranty/refund/credit/notification/supplier workflows remain gaps; see [Task 10 report](V11_TASK10_TELEGRAM_ADMIN.md). |
| 11 — Approved Admin Command Center integration | PARTIAL / SOURCE TESTED / LIVE STAGING BLOCKED | Existing Admin backend reused. Local Playwright fixture check at 430×932, 768×1024 and 1440×900 verifies no viewport overflow, table-local scrolling, left drawer, keyboard close and catalog navigation. Worker 51/51; PostgreSQL 16 integration 1/1; `npm run check` and Admin JS syntax pass. ZIP UI is bundled with customer/demo app and mock adapter; exact approved visual import, missing API areas, authenticated staging browser acceptance and deploy remain open. See [Task 11 report](V11_TASK11_ADMIN_INTEGRATION.md). |
| 12 — Financial ledger, warranty and customer support | PARTIAL / SOURCE TESTED | Existing Python append-only finance, separated VND/XTR/USD, isolated compensation credit, owner-approved refunds, explicit warranty eligibility, and owner support were verified. Local Admin has filtered CSV/XLSX export and store-level operating expense entry; latest Admin/ledger tests 50/50. Shared Worker/Supabase still lacks full ledger, warranty/customer ownership, cloud export and complete net-profit integration. See [Task 12 report](V11_TASK12_FINANCIAL_WARRANTY_SUPPORT.md). |
| 13 — SePay OCB sandbox backend | TESTED / SANDBOX BLOCKED | Read-only SePay MCP documentation confirmed the sandbox/API/HMAC/OCB VA contracts. Fixed OCB QR generation to use the official Test Mode VA. Python 13/13, Worker 51/51, syntax check, and isolated PostgreSQL Worker E2E 1/1 pass, including exact, under/over, late, and duplicate events plus one-time ledger/fulfillment. Source SHA `9f0d8ee845606e0c9506f3ec2049ab15b16c0192` is remote-matched; exact-SHA Actions [48925725188](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48925725188) passed. SePay API key auth, actual Test Mode delivery, and HMAC match remain blocked; see [Task 13 report](V11_TASK13_SEPAY_OCB_SANDBOX.md). |
| 14 — Security, cloud reliability and backup | SOURCE REVIEWED / LOCAL RESTORE PASS / CLOUD & POLICY BLOCKED | No critical/warning Supabase advisor findings; inspected public tables all have RLS and no browser-role direct reads or RPC execution. Worker/Admin auth, webhook, outbox, SQL and access control reviewed. Local PostgreSQL 16 fixture backup/restore passed 1/1. Cloudflare active version/traffic/logs are blocked by expired Wrangler auth; Supabase Free automated/cloud backup is unavailable; privacy retention/approval remains owner/counsel action. See [Task 14 security report](V11_TASK14_SECURITY_CLOUD_RELIABILITY.md) and [backup report](V11_TASK14_BACKUP_RESTORE.md). |
| 15 — Final acceptance and morning handoff | PARTIAL / SOURCE CI PASS / LIVE ACCEPTANCE BLOCKED | Strict 15-gate register: 2 scoped PASS, 13 not passed (13.3%). Latest exact-SHA Actions [48931671511](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931671511) passed 456 Python + 51 Worker + 1 PostgreSQL integration tests (508 total). Local Playwright static Admin viewport probe passed width checks only. Cloudflare runtime/traffic, fresh Telegram replies, live Admin, provider sandboxes, cloud backup and legal/privacy approval remain blocked. See [final acceptance](V11_FINAL_ACCEPTANCE.md), [morning summary](V11_MORNING_SUMMARY.md), and [owner actions](OWNER_ACTION_REQUIRED.md). |

## V11 Task 04 checkpoint — 2026-12-12

- Task04 source changes: `pricing.py` adds version 3 strategy columns while preserving v1/v2 percentage rules; `/pricing` Admin supports percentage, additional VND and fixed retail price. Default 13% and existing scope precedence are unchanged.
- Focused verification: `test_pricing`, supplier catalog/balance/provider/checkout suites, Telegram admin, and Admin web suite passed **135/135**; the Admin audit-view regression passed **1/1** after the final column selection adjustment. `py_compile` and `git diff --check` pass. Commit `d64b5cf7efe50d941d5b7dcf0264676b5c2d6564` is pushed and remote-matched; exact-SHA GitHub Actions run [48896182955](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48896182955) passed.
- Official API evidence: public CanBoSo Buyer API Swagger 2.3.0, read without credentials. Rate limits, fields and routes are recorded in `reports/V11_TASK04_HITMEOW_RESELLER.md`.
- Safety: no credential/API key read or transmitted, no authenticated supplier requests, purchase, wallet deduction, top-up, live payment, or deployment. HitMeow identity and wallet linkage remain unverified; purchase remains locked. The source-level cost-change owner alert also remains open.
- Task05 was subsequently provided and is recorded below; Task06 scope remains pending.

## Current V10 continuation checkpoint

| Work item | Status | Evidence |
|---|---|---|
| Main baseline and worktree | VERIFIED | Branch `main`; local HEAD and `origin/main` both `5035c24f9d3beffed8630f6cb7c7f69b551efa5b`. Pre-existing untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/` are preserved. |
| V11 documentation checkpoint | VERIFIED | Commit `70fa8d8544ebe23c808b0519829c447a4a764c71` pushed to `main`; fetched `origin/main` matched. Exact-SHA GitHub Actions run [48884877755](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48884877755) completed successfully. |
| V11 verification update | VERIFIED | Commit `8dcb4c0b2d5fc0cb68ca860dd221ce5a51de483e` pushed and remote-matched. Exact-SHA GitHub Actions run [48885318395](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48885318395) completed successfully. Independent read-only migration review passed with the P1 operational risk below. |
| Approved Telegram inline menu migration | VERIFIED | Supabase MCP migration history contains the already-applied `telegram_inline_store_menu`; it was not rerun. |
| MOCK cart migration `20261212000500` | VERIFIED | Applied to `LHBAppPremiumAI-Staging` through the connected staging MCP. Postflight: cart table exists, RLS enabled, table grants are false for inspected roles, cart RPC execute denied to `anon`/`authenticated` and granted to `service_role`. |
| Admin ledger migration `20261212000600` | VERIFIED | Applied to staging. Postflight: RPC exists, execute denied to `anon`/`authenticated`, granted to `service_role`. |
| Commerce safety state | VERIFIED | Staging `web_store_settings` reports `MOCK` and `checkout_enabled=false`; the Worker `/api/config` public probe reports payments disabled as well. |
| Public Admin asset | VERIFIED | Staging `/admin.js` returned HTTP 200 and its UTF-8 SHA-256 matched `cloudflare/storefront/admin.js` at the inspected local HEAD (`919b42af98c2f67d5d28814b85ba044cc63b485da66c41f9ef8606d67d258399`). |
| Protected route smoke checks | TESTED | Unauthenticated `/api/admin/ledger` and POST `/webhooks/telegram` both returned HTTP 401. The latter used a dummy update with no secret; no bot token or webhook secret was sent. |
| Cloudflare Worker active version and traffic split | BLOCKED | Public probes do not expose version/traffic allocation. Wrangler, Cloudflare token, dashboard connector, and browser bridge are unavailable in this session. Matching static assets do not prove which Worker version has traffic. |
| Independent migration/security review | VERIFIED (PASS with P1 risk) | Read-only reviewer found no SQL, RLS, RPC grant, replay, or commerce-side-effect defect. P1: deployed asset/401 probes do not establish active Worker traffic; test a fresh cart interaction only after active version is verified. |
| Fresh Telegram `/start`, menu, category, search, product and cart replies | BLOCKED | No live Telegram reply was observed in this run. Native Telegram Chrome window is minimized, and browser bridge access is unavailable. Do not mark live bot acceptance passed. |
| Customer order history/account/warranty ownership | BLOCKED | Supabase `web_store_orders` has no customer or Telegram principal column; the inspected schema cannot safely scope orders/warranties to a Telegram chat. Do not expose a cross-customer listing. A supported identity/order-linking design is needed before these journeys can be enabled. |
| SePay Test Mode API authentication/HMAC | BLOCKED | SePay MCP is connected for read-only documentation. No API key/HMAC was read; no SePay sandbox authentication or webhook verification was attempted. |
| Local source tests | TESTED (prior checkpoint) | V10.9 feature SHA `56ae9d41a6b4ea42c2138c93139acf014c611545`: Worker 48/48 and PostgreSQL integration 1/1, plus syntax/diff checks; GitHub Actions run 48882657360 passed. No source code changed in this V11 checkpoint, so those tests were not repeated. |

## Next authorized sequence

1. Obtain a supported Cloudflare dashboard/CLI connection that exposes the active Worker deployment and traffic allocation; do not alter secrets.
2. Verify the deployed Worker contains the cart callback handler and owner-only ledger route, then check live Telegram replies using the permitted test account.
3. Complete only the remaining Telegram source journeys in the existing shared Worker/backend; keep payment, order creation, supplier purchase, and fulfillment disabled unless separately authorized and tested in MOCK.
4. Resume the actual V11 Task 02–15 queue when their specifications are available. Keep SePay, live supplier, and real commerce gates blocked until required safe sandbox evidence exists.

## Safety and scope

No production project, website branch, credential, token, payment, supplier purchase, refund, or checkout state was changed. The only staging writes were the two additive, locally tested migrations explicitly authorized for staging. No order, payment, or customer fixture was inserted in staging. Local tests from the prior feature checkpoint were not repeated.

## Task 02 — Telegram runtime and Cloud deployment (2026-12-12)

| Gate | Status | Evidence |
|---|---|---|
| Migration 20261212000400 | VERIFIED | Staging history lists `20261211211202 telegram_inline_store_menu`, corresponding to source file `20261212000400_telegram_inline_store_menu.sql`; no rerun. |
| Worker tests / check / PostgreSQL integration | TESTED | 48/48, `npm run check` passed, PostgreSQL 16 integration 1/1 with local mock fixture. |
| GitHub Actions | VERIFIED | Current SHA `3945fa9e21070204eac5ebc88da40770bf563c36`, run [48885924519](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48885924519), success. |
| Telegram receipt/outbox | OBSERVED | Aggregate at query time: 55 receipts, 55 sent rows, no pending/sending/review. Historical aggregate only. |
| Auth, dispatch and recovery source | REVIEWED | HMAC secret check retained; durable outbox; immediate dispatch via `ctx.waitUntil`; Cron reconciles webhook and stale outbox and retries. |
| Cloudflare Ready / active deployment / traffic split / observed requests | BLOCKED | No Cloudflare deployment/control-plane connector or Wrangler credential available. Public endpoints cannot identify version allocation. |
| getWebhookInfo and live endpoint errors | BLOCKED | No safe bot credential path available in this session. |
| Actual `/start`, `/menu`, `/products`, `/search`, `/admin`, `/language` replies | BLOCKED | Telegram browser window inaccessible/minimized; no commands sent blindly. |
| TELEGRAM_RUNTIME_VERIFIED | BLOCKED | Requires actual new bot-authored Telegram replies and deployment/traffic evidence. |

No root cause is claimed for reported no-response, latency, or 503. Traffic allocation remains an unverified hypothesis. Task 02 itself made no runtime code change because the available evidence did not establish a source defect. Task 03 requirements are now supplied and tracked separately below.

## Task 03 — Telegram customer interface (2026-12-12)

| Gate | Status | Evidence / remaining action |
|---|---|---|
| Branded home, products, featured, categories and product details | TESTED | Worker → local PostgreSQL fixture covers screen RPCs, visible MOCK catalog, price, stock, duration, category/product navigation, back-to-products and callback replay. |
| Pagination | TESTED | Products, featured, categories and category products use bounded page callbacks. Search result pagination remains a documented gap. |
| Search and navigation | TESTED | Search prompt, pending-action expiry behavior, search result, back/home/products navigation exercised locally. |
| MOCK cart quantity | TESTED | Quantity controls, stock cap, remove-to-zero and replay behavior use the fixture DB; no order or payment is created. |
| VI/EN | TESTED | VI fallback, stored EN preference, `/language` selection and `/language off` exercised locally. |
| Account/orders/tracking/warranty/new-stock alerts | BLOCKED | No customer ownership relation or notification opt-in/event/retention contract exists; no placeholder UI buttons were added. |
| Purchase/payment/supplier | BLOCKED | Checkout remains disabled; no real or mock order was created by Task 03. |
| Staging migration | VERIFIED | Additive `20261212000700_telegram_customer_store_navigation.sql` applied once; history version `20261211225634`. New RPCs exist, execute is denied to `anon`/`authenticated` and granted to `service_role`; pending-action/preferences RLS is enabled; staging remains MOCK with checkout disabled. |
| Worker unit / check / PostgreSQL 16 integration | TESTED | Worker 49/49; `npm run check`; local PostgreSQL integration 1/1, including fake `sendMessage` keyboard payloads. No Telegram API request was sent. |
| Commit/push and exact-SHA CI | VERIFIED | Feature commit `f654ce7a16a52038c5600e76a12e375c2de9d5f0` is on `main`; remote matches. GitHub Actions run [48893940163](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48893940163) passed for this exact SHA. |
| Cloudflare deploy / active traffic / real Telegram button acceptance | BLOCKED | No Cloudflare deploy/control-plane tool or Wrangler credential is available. Local tests cannot prove that Telegram users receive the new UI. |

See [Telegram customer interface report](TELEGRAM_CUSTOMER_INTERFACE.md) for screen behavior and dependencies. Do not mark `TELEGRAM_RUNTIME_VERIFIED` or Task 03 `VERIFIED` until the Worker deployment and actual Telegram button replies are observed.

## Task 05 — Cart, customers and order management (2026-12-12)

| Gate | Status | Evidence / remaining action |
|---|---|---|
| Existing order model reused | TESTED | Telegram uses the shared order and order-item records, existing cart, receipt, outbox, RPC boundary, and Cron. No duplicate order subsystem. |
| Customer profile and private ownership | TESTED | Numeric `chat_id == telegram_user_id`; private order history/detail/cancel are owner-scoped; local PostgreSQL covers cross-chat denial. |
| Server price, stock, limits, coupons | TESTED | Local integration verifies stale-price re-read, current availability, quantity limit, percent/fixed coupon, use cap, allowlist and positive total. |
| Duplicate/concurrent checkout | TESTED | Receipt replay and concurrent per-chat check produced one order; no payment intent or fulfillment job. |
| Order cancel/expiry | TESTED | Cancellation releases stock/coupon reservation; Cron expiry releases reservations and sets terminal `expired`. |
| Source routing metadata | TESTED | Order items snapshot one of the three allowed source types; local inventory checkout additionally checks available MOCK inventory. Actual supplier/manual/local fulfillment remains on existing paid-order workflow and was not activated by Telegram test orders. |
| Worker tests / syntax / PostgreSQL 16 | TESTED | Worker 49/49; `npm run check`; PostgreSQL Worker integration 1/1, local MOCK fixture and fake calls only. |
| Staging migration and postflight | VERIFIED | `20261211234906:telegram_customer_orders`; RLS and RPC grants verified; staging is `MOCK` / checkout off and existing manual order states remain allowed. |
| Cloudflare version/traffic and live Telegram replies | BLOCKED | No supported Cloudflare deploy/control-plane access in this session. No actual bot-authored response or live purchase is claimed. |
| Variants/duration, coupon Admin UI, expiry notice | TODO | Current catalog has no validated variant/cart-line option contract; coupon configuration is trusted database-only; cron does not message customers when an order expires. |

Task 05 source and staging schema are committed/pushed. Task 06 scope was subsequently supplied and is tracked below. See [Task 05 report](V11_TASK05_CART_CUSTOMERS_ORDERS.md).

Task 05 feature checkpoint `482b74d6eaa76feceeb97a575025bec7043dbce0` was pushed to `main`; remote SHA matched. Exact-SHA GitHub Actions [run 48901697503](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48901697503) passed Python and Worker/PostgreSQL jobs.

## Task 06 — Telegram Stars and automatic fulfillment (2026-12-12)

| Gate | Status | Evidence / remaining action |
|---|---|---|
| Current Telegram Stars contract | VERIFIED | Official docs require digital goods in `XTR`, empty `provider_token`, a pre-checkout answer within 10 seconds, delivery only after `successful_payment`, and retention of `telegram_payment_charge_id`. |
| Existing Python Stars/fulfillment source | TESTED | `Stars.invoice/precheckout/paid`, XTR append-only ledger, idempotent supplier job, no-auto-retry on uncertain supplier outcomes, encrypted delivery queue. Regression covers a duplicate successful-payment update: one SALE ledger event, one supplier mock purchase, one Telegram delivery. |
| Python focused suites | TESTED | `.venv\\Scripts\\python.exe -m unittest test_stars test_stars_sandbox test_supplier_checkout test_v91_e2e` — **40/40** pass. All Telegram/supplier transports are fixtures. |
| Worker pre-checkout | TESTED | Valid pre-checkout is explicitly declined while Worker Stars checkout is not wired, and is answered through `answerPreCheckoutQuery`; unit suite **49/49**, `npm run check`, and diff check pass. Authentication remains mandatory. |
| Worker/Supabase invoice and successful-payment pipeline | BLOCKED | No XTR invoice intent or atomic receipt→XTR ledger→fulfillment RPC exists on the shared Worker schema. Worker still returns retryable HTTP 503 for a `successful_payment` update; no payment is acknowledged as processed. |
| Dedicated Telegram Stars test environment | NOT RUN | No dedicated test-environment bot/session was available; production bot was not sent an invoice. |
| Checkout/live acceptance | BLOCKED | `CHECKOUT_ENABLED=0` remains unchanged. No invoice, Stars expenditure, real payment, refund, supplier call, staging migration, or deployment occurred. |

No direct Stripe/SePay/QR/credit path was introduced. The existing Python implementation is mock-tested but does not prove the Worker staging bot accepts Stars. Task 06 remains open until the shared Worker/Supabase contract is implemented and tested; an actual Stars test environment is still needed for live acceptance.

## Task 07 — Hybrid product management (2026-12-12)

| Gate | Status | Evidence / remaining action |
|---|---|---|
| Canonical schema reuse | IMPLEMENTED | Extends the existing `web_store_products` with private `direct_cost_vnd` and optional validated `promo_price_vnd`; no parallel product table. |
| Admin product CRUD and lifecycle | IMPLEMENTED | Existing owner-session APIs/RPCs reused for create/update/copy, draft default, publish, hide, archive, category, featured, ordering, multilingual content, image, duration, warranty and quantity limit. |
| Channel selector | IMPLEMENTED | Admin explicitly selects WEBSITE, TELEGRAM or BOTH; persists through canonical `show_website` / `show_telegram` flags. |
| Three source modes | IMPLEMENTED | SUPPLIER_API mappings remain draft and cannot publish until verified; MANUAL_SERVICE and LOCAL_INVENTORY retain their independent routing. |
| Prices and privacy | IMPLEMENTED | Owner Admin RPC returns cost and direct cost; public Worker catalog adds only `promo_price_vnd`; it never selects or returns either cost field. Telegram now uses effective promo price across display, cart, coupons, and order item snapshots. |
| Telegram catalog acceptance | TESTED | Local PostgreSQL Worker integration creates and publishes an Admin product, reads it through Telegram catalog RPC, updates price/channel and confirms hidden products disappear. |
| Validation, idempotency, audit | TESTED | Owner-only SECURITY DEFINER RPC, request-key replay, product audit, draft default and supplier publish rejection covered by fixture checks. |
| Worker unit/syntax checks | TESTED | 51/51 Worker tests, `npm run check`, `git diff --check`, and `test_supabase_migration` 19/19 passed. |
| Local PostgreSQL 16 integration | TESTED | Full isolated Worker→PostgreSQL integration 1/1 passed, including promotion price through list/detail/search/cart/coupon/order snapshot and existing mock fulfillment/restore checks. |
| Staging migrations | VERIFIED | `20261212003108:hybrid_product_management_v2` and `20261212042749:telegram_promotional_price_consistency` are present. Postflight confirms MOCK mode, `checkout_enabled=false`, products RLS enabled, price constraint intact, and exposed Telegram RPCs remain service_role-only. |
| Cloudflare Worker deploy / traffic | BLOCKED | `npx wrangler whoami` reports the saved auth token is expired and the shell is non-interactive. Need owner to reauthenticate Wrangler or provide an authorized staging deploy session. No secret was read or changed. |
| Real Telegram UI proof | BLOCKED | Local DB outbox proves the shared Telegram RPC catalog sees the published product; it does not prove the active Cloudflare version or a real Telegram message. |
| Promotion calculation | SOURCE + STAGING VERIFIED | Effective `coalesce(promo_price_vnd,price_vnd)` drives Telegram list/detail/search/cart/coupon/order snapshots. Local PostgreSQL E2E verifies promotion, discount, and stored amounts. Deployed Worker and actual Telegram presentation remain unverified. |

Promotion follow-up commit `f84719806b44ca4de761f55ca9a5f14e82397565` is pushed and remote-matched. Exact-SHA GitHub Actions run [48931015317](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931015317) passed Python and Worker/PostgreSQL jobs. Staging migrations: `20261212003108` and `20261212042749`.

See [Task 07 hybrid product report](V11_TASK07_HYBRID_PRODUCTS.md).

## Task 12 — Financial ledger, warranty, and customer support (continued 2026-12-12)

| Slice | Status | Evidence / limit |
|---|---|---|
| Store-level operating expense | TESTED — LOCAL MOCK | Owner-authenticated Admin entry accepts an empty order reference only for `OPERATING_EXPENSE`; actor, evidence, idempotency, append-only ledger and `STORE` audit target are verified. Order-scoped fees without an order remain rejected. |
| Python/Admin regression | PASS | `test_financial_ledger` + `test_admin_web`: 50/50 passed after this change. |
| Shared Worker/Supabase ledger | PARTIAL | This patch changes only the local SQLite Admin ledger; cloud ledger integration, cloud export, and unified net profit remain open. |
| Deployment | NOT DEPLOYED | Wrangler authorization remains unavailable; no Cloudflare deploy was attempted. |

Task 12 continuation was committed as `6c8f6bbd03a5e45d7e4b335d5e1e02ef4e201a1b`; exact-SHA GitHub Actions [48931671511](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931671511) passed all 508 automated tests. This remains source/local MOCK evidence; it does not change the shared Worker/Supabase finance gaps.
## V11.1 staging baseline

Cloudflare Dashboard confirmed `fac34899` at 100% traffic for `e6399c5`. Telegram returned fresh replies for the main commands and read-only category, cart and order callbacks. A sequential retest confirmed English selection persisted through `/menu`. The [V11.1 acceptance register](V11_1_FINAL_ACCEPTANCE.md) records the scope and remaining checks.

Worker `d03d349f` for `8aac021` took 100% of traffic before staging migration `20261212053209`. Telegram then returned fresh replies for `/account`, `/support` and the Account button. Both GitHub Actions jobs passed on the code commit. The staging Admin deploy serves the approved shell and still requires an authenticated owner test.
