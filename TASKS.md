
## V11 Task 13 — SePay OCB sandbox backend — 2026-12-12

- [x] Read official SePay docs through the connected read-only SePay MCP. Confirmed Test Mode API v2 base, Bearer authentication, the `/bank-accounts` connection check, OCB Test Mode official VA format, OCB VA requirement for VietQR, and HMAC timestamp/raw-body contract. No SePay account data or transactions were read through MCP; no write tool or permission expansion was used.
- [x] Fixed OCB QR receiver selection: local VietQR now uses the official Test Mode `SBSEPAY` + 12-character virtual account, not the linked bank account number. Exact amount, payment code, OCB BIN, and root-account consistency checks remain server-owned. Python mock adapter rejects non-OCB sandbox VA shapes.
- [x] Worker webhook fixtures cover missing/invalid/stale signature rejection, documented HMAC over raw body, durable RPC acknowledgment, and failure retry. PostgreSQL harness covers exact verified payment, under/overpayment review, late payment expiry, duplicate and changed-payload transaction IDs, VND ledger, one-time MOCK fulfillment, and cost ledger.
- [x] Local tests: SePay Python unit suite 13/13; Worker suite 51/51; `npm run check` passed; isolated PostgreSQL 16 Worker E2E 1/1 passed with exact, under/over, late, duplicate, ledger and mock fulfillment assertions.
- [ ] BLOCKED / NOT VERIFIED: the existing Test Mode API key remains masked and no `SEPAY_TEST_API_TOKEN` encrypted field or read-only SePay API client exists. SePay API auth/query and checklist step **Thử kết nối API** were not executed. The configured HMAC value's match to the Test Mode webhook is also unverified. No sandbox transaction/webhook was triggered.
- [ ] No migration, staging change, deploy, real transfer, refund, purchase, or checkout enablement in Task 13. Preserve `PAYMENT_MODE=MOCK` and checkout disabled.
- Report: [reports/V11_TASK13_SEPAY_OCB_SANDBOX.md](reports/V11_TASK13_SEPAY_OCB_SANDBOX.md).

## V11 Task 12 — Financial ledger, warranty, and customer support — 2026-12-12

- [x] Reuse the existing append-only financial ledger and keep VND, XTR, and USD events separate. Existing finance views already expose per-order/day/month/product contribution only when revenue and cost are paired, and mark net profit unavailable while costs are incomplete.
- [x] Reuse existing evidence-bound expense entries, owner-approved refund workflow, and isolated non-cash customer compensation credit. Tests cover ownership, duplicate requests, changed-fact idempotency conflicts, actor authorization, amount checks, and append-only history.
- [x] Reuse warranty/support cases: eligibility begins `UNKNOWN`; owner must record an explicitly verified product policy/expiry; customer ticket/history is owner-scoped; support contact is `@Lehoaibao09`.
- [x] Add authenticated local Admin financial ledger CSV/XLSX export with existing date/customer/search/type filters, a 10,000-row bound, currency separation, Stars reference redaction and spreadsheet-formula neutralization.
- [x] The loopback Admin records store-level `OPERATING_EXPENSE` without a fabricated order ID; order-scoped expenses still require a real order. Owner auth, actor/evidence, idempotency, append-only row and STORE audit event are tested. `test_financial_ledger` + `test_admin_web` — **50/50**.
- [x] Latest tested code checkpoint `6c8f6bbd03a5e45d7e4b335d5e1e02ef4e201a1b`; exact-SHA Actions [48931671511](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931671511) passed **456 Python + 51 Worker + 1 PostgreSQL integration = 508**, zero failures. The subsequent checkpoint refresh changes reports only.
- [ ] Shared Worker/Supabase Admin finance remains partial: canonical staging ledger is VND-only, bounded read RPC only; cloud export, full cost-completeness/net-profit reporting and shared warranty/customer ownership workflow remain open. No cloud migration/deploy/live claim is made by this slice.
- Report: [reports/V11_TASK12_FINANCIAL_WARRANTY_SUPPORT.md](reports/V11_TASK12_FINANCIAL_WARRANTY_SUPPORT.md).

## V11 Task 09 — Owner manual service management — 2026-12-12

- [x] Reuse the canonical hybrid catalog, orders, manual-service jobs, fulfillment and existing Admin/Worker auth; add editable service capacity (default 5), allowed customer-field names and service metadata.
- [x] Add transactional, owner-authorized, audited state changes and map them to existing order/fulfillment states. Notify owner after mock verified payment; queue at-most-once customer state notices. No supplier calls or wallet deduction.
- [x] Cover concurrency cap, replay/conflict handling, status transitions, PII redaction, notification dedupe, refund approval with no financial transfer, and browser-role denial in PostgreSQL 16 mock E2E.
- [x] Worker tests 50/50; `npm run check`, Admin syntax and diff checks pass; PostgreSQL Worker E2E 1/1 passes.
- [x] Applied staging migration once: `20261212020123:owner_manual_service_management`. RLS, direct-table denial, service-role RPC permission and MOCK/checkout-off were verified.
- [x] Pushed source to `main`; exact-SHA Actions run [48917215229](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48917215229) passed Python and Worker/PostgreSQL jobs. Cloudflare Worker deploy and real Telegram action/message proof remain separate, unverified gates.
- [ ] Customer value intake is not implemented: service field names are configurable, but customer values are neither collected nor stored; owner queue displays labels only. Keep this capability marked partial until an approved privacy-safe intake/store flow exists.

See [Task 09 report](reports/V11_TASK09_MANUAL_SERVICES.md) and [V11 progress](reports/V11_OVERNIGHT_PROGRESS.md).

## V11 Task 08 — complete local inventory — 2026-12-12

- [x] Extend existing encrypted inventory schema to version 3 with per-batch cost and received time, preserving legacy encrypted rows.
- [x] Add server-side preview for manual/CSV/XLSX import with duplicate validation and masked samples; XLSX formulas remain rejected. The owner must confirm import after preview.
- [x] Add expiry-first allocation, non-sellable QUARANTINED/DEFECTIVE states, per-batch status/cost/date projections, low-stock alert at 3, and aggregate CSV export with no item payloads.
- [x] Record mock local inventory cost in the existing append-only financial ledger as part of the one-time transactional delivery.
- [x] `test_internal_inventory` 15/15; `test_admin_web` 41/41; `py_compile` and `git diff --check` pass. All data is temporary MOCK fixture data.
- [ ] Cloud Admin V2.4.2/Worker/Supabase inventory remains read-only and separate; no shared-cloud write/import path or staging deployment is claimed. Reservations occur only after mock payment; expiry cleanup commits before a reservation/payment attempt, and paid reservations remain attached to their order.
- Report: [reports/V11_TASK08_LOCAL_INVENTORY.md](reports/V11_TASK08_LOCAL_INVENTORY.md).

## V11 Task 04 — HitMeow reseller core — 2026-12-12

- [x] Reconciled existing supplier adapter, mock provider, catalog snapshot, balance alerts, purchase/reconciliation safety and contract notes on `main`.
- [x] Fetched the official public CanBoSo Buyer API 2.3.0 OpenAPI spec without credentials; documented operations and rate limits in [Task 04 audit](reports/V11_TASK04_HITMEOW_RESELLER.md). It does not establish HitMeow identity or wallet linkage.
- [x] Extended versioned local pricing rules to percentage (13% default), additive VND and fixed-price modes; added owner Admin form support and migration-preservation tests.
- [x] Regression tests for pricing and supplier safety pass (see final checkpoint). Supplier sync remains scoped to CanBoSo snapshot tables and does not mutate manual or internal inventory.
- [ ] Overall live supplier acceptance is BLOCKED: no verified HitMeow account/API relationship or new safe credential; no authenticated supplier call or live purchase was made. Cost-change owner notification remains a source gap. Do not enable supplier purchase.
- [x] V11 Task 05 is implemented and staged in [Task 05 report](reports/V11_TASK05_CART_CUSTOMERS_ORDERS.md); deployment/live acceptance remains separately blocked.

## V11.0 Task 06 — Telegram Stars and automatic fulfillment — 2026-12-12

- [x] Verified current Telegram Stars requirements: digital goods use `XTR`, `sendInvoice` permits an empty provider token, `answerPreCheckoutQuery` must be answered within 10 seconds, only `successful_payment` authorizes delivery, and the Telegram charge ID must be stored.
- [x] Reused the existing Python `Stars`, `LiveCommerce`, `Fulfillment`, and append-only XTR ledger. Extended the mocked end-to-end regression to replay a successful payment and assert one XTR ledger sale, one supplier mock purchase, one completed Telegram delivery, and no second fulfillment. Focused Python suites pass 40/40.
- [x] Worker now answers a valid pre-checkout query promptly with a clear disabled-checkout rejection instead of leaving it to retry until Telegram times out; the authenticated webhook remains required. Worker tests 49/49, `npm run check`, and `git diff --check` pass.
- [ ] BLOCKED: the shared Worker/Supabase commerce path still has no Stars invoice-intent, `successful_payment` verification, or XTR ledger RPC. Paid updates remain HTTP 503 for retry; do not enable invoice dispatch. Existing website checkout remains disabled.
- [ ] NOT LIVE VERIFIED: no Telegram Stars dedicated test environment/session was available in this run. No Stars were spent, invoice sent, payment/refund made, or bot purchase executed. No staging migration or deployment was performed.
- [ ] Task 06 shared Worker/Supabase Stars integration remains open independently; keep checkout disabled and report the dedicated Stars test bot/access requirement as an owner blocker if live test acceptance is requested.

See [Task 06 report](reports/V11_TASK06_TELEGRAM_STARS.md).

## V11.0 Task 07 — Hybrid product management — 2026-12-12

- [x] Reused the canonical `web_store_products` table and approved Admin V2.4.2 UI. Added owner-only direct cost and validated promotional price; Admin supports explicit WEBSITE / TELEGRAM / BOTH channel selection and archive restore.
- [x] Kept create/edit/copy, categories, VI/EN, images, sorting, featured, duration, warranty, quantity limits and lifecycle on existing shared Admin/Worker/RPC paths. New items remain drafts; unverified supplier items cannot be published.
- [x] Local verification: Worker 49/49, Worker/Admin syntax and PostgreSQL 16 Worker integration 1/1. The fixture tests Admin create/publish/update/hide through the same catalog and Telegram RPC and asserts public catalog contains no cost fields.
- [x] Applied staging migration once as `20261212003108:hybrid_product_management_v2`; postflight verified columns/constraint, RLS, service_role-only Admin RPC and no direct Worker table writes.
- [x] Source commit `39fa5523dc418daa1d4f89d33be5344ee56886ce` is pushed to `main` and matches `origin/main`; exact-SHA GitHub Actions run [48906671577](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48906671577) passed.
- [ ] Cloudflare Worker deployment/live Telegram UI remains blocked by expired Wrangler authentication; do not mark live Telegram channel acceptance verified.
- [x] Promo price is used consistently by Telegram list/detail/search/cart/coupon/order snapshots; migration and PostgreSQL integration evidence are in the Task 07 report. Cloud deployment/live Telegram reflection remain blocked.

See [Task 07 report](reports/V11_TASK07_HYBRID_PRODUCTS.md) and [overnight progress register](reports/V11_OVERNIGHT_PROGRESS.md).

## V10.7 Telegram visible menu checkpoint — 2026-12-12

- [x] Add branded `/start` and `/menu` inline keyboards for products, categories, search, language, and direct support; catalog items open product detail buttons. Inline callback data is bounded/private-chat-only, callbacks are acknowledged, and outbound markup uses the existing durable outbox.
- [x] Add category browsing against active shared Admin categories, product search from the requested ForceReply, product detail, and VI/EN preference selection with 180-day expiry. Search input is accepted only once after an explicit search action; duplicate Telegram update IDs cannot enqueue duplicate replies.
- [x] PostgreSQL 16 isolated Worker E2E **1/1** covers migration, catalog/category/detail/search/language callbacks, permissions, RLS, outbox markup, replay protection and `/myid` redaction. Worker unit tests **46/46**, syntax checks and `git diff --check` pass. All test data is local/mock.
- [x] Applied migration `20261212000400_telegram_inline_store_menu.sql` to verified Supabase staging after read-only preflight found the schema objects absent. Migration history records `20261211211202` as `telegram_inline_store_menu`.
- [x] Postflight confirms `reply_markup`, pending-action and language-preference tables, RLS on both new tables, 12 security-definer RPCs, zero execute grants to `anon`/`authenticated`, and service-role execute grants. Commerce remains `MOCK`; checkout remains disabled.
- [x] Re-ran Worker tests **46/46**, syntax check, and isolated PostgreSQL E2E **1/1** after migration; no live payment or supplier action used.
- [x] Pushed source plus handoff updates to `main`; remote SHA matches `0c06a32b04ab3befdcfab2a2b012fbe23fd4c911`.
- [ ] Exact-SHA GitHub Actions run has not appeared yet. Wrangler is unavailable and dashboard browser access is unavailable in this chat, so Cloudflare source SHA, active version, and traffic allocation remain unverified. Public `/api/config` returns HTTP 200 and confirms MOCK/checkout-off only; it does not identify the deployed version.
- [ ] Verify actual `/start`, category, search, product detail and language replies on `@LHBAppPremiumAI_Bot` after rollout. Unit/PostgreSQL fixtures are not live Telegram evidence. Existing checkout remains disabled.
- [ ] Remaining Telegram journeys not included in this slice: customer cart/orders/account, warranty request/history, and richer owner controls. Direct support link works. Do not label the full V10.7 Telegram feature set complete.

## SePay Test Mode / Telegram 503 verification — 2026-12-12

Historical checkpoint from the earlier Codex session. Its statement that no SePay MCP was connected is superseded by V11 Task 13 below, where this session used the now-available read-only MCP for official documentation only.

- [x] SePay Skill v1.0.4 loaded. No SePay MCP is connected and the `sepay` CLI is unavailable; no package/MCP was installed.
- [x] Owner dashboard shows one active Test Mode API Access entry named `LHBAppPremiumAI Shop test mode`; only the masked value was observed. The setup checklist remains 7/8. Clicking **Thử kết nối API** returns to API Access and does not perform or display an authentication result.
- [x] SePay docs specify `GET https://userapi-sandbox.sepay.vn/v2/bank-accounts` with `Authorization: Bearer …` as the connection test. Worker Settings currently has no SePay API token secret, so actual API authentication and transaction listing remain blocked pending a safe owner-controlled credential path. Do not create another key.
- [x] No SePay MCP or CLI is available. The setup checklist’s **Thử kết nối API** link returns to API Access without a test result. Do not store an unused API key in the Worker; the source has no read-only SePay API adapter yet.
- [x] Read-only public runtime probe: `/api/config` = HTTP 200, `MOCK`, checkout/payments false; unauthenticated `/webhooks/telegram` = HTTP 401; unauthenticated `/webhooks/sepay` = HTTP 503. This confirms the observed 503 is the deliberate SePay MOCK guard, not evidence of Telegram 503. No Telegram token or webhook secret was read.
- [x] Local verification: Worker tests **45/45**, syntax check passes, PostgreSQL E2E **1/1**. These cover fixture HMAC validation/replay, dynamic local VietQR, payment verification, ledger and mock fulfillment idempotency only; no SePay API call or SePay Test Mode transaction was run.
- [ ] Remaining: owner-controlled API token storage if an approved server-side read-only adapter is added; matching fresh Test Mode HMAC must be safely configured before a signed SePay delivery; actual SePay API auth/query, webhook delivery, and cloud ledger acceptance are still NOT VERIFIED. Continue to keep payment mode MOCK.

## V10.7 Admin-only integration checkpoint — 2026-12-12

- [x] Integrate isolated Admin UI and owner-only Worker APIs on `main`; preserve the separate customer website branch.
- [x] Apply `20261212000100_admin_dashboard_core.sql` to verified staging project `LHBAppPremiumAI-Staging`; postflight confirms Admin tables/RLS, `anon` denied, and commerce remains `MOCK:false`. Do not rerun.
- [x] Deploy source checkpoint `75bee216afa05722e136ae1c21079e21837db791` as Worker version `085082fe` with 100% traffic. Live probe found `/admin` self-redirect due to `.html` Static Assets canonicalization.
- [x] Fix the redirect in `9f7898981b1b993ac47f7d780fcdfecb900c8da1` and verify the deployed response: `/admin` is HTTP 200 HTML, logged-out `/api/admin/session` is 401, and `/api/config` remains MOCK with checkout/payments false. Exact post-fix Worker version ID was not recorded.
- [ ] Complete live `authenticated`/`service_role` role checks; local PostgreSQL integration covers grants and RLS.
- [x] Fresh Telegram Web check: `/start`, `/admin`, and `/language` each received one actual bot-authored reply. `/language` clearly says selection is unavailable; web Admin login and protected actions remain unverified.
- [x] `TELEGRAM_START_VERIFIED` is PASS for the new `/start` observation. Prior historical silence was not reproduced; its cause remains undetermined.
- [x] Admin product panel now loads categories with products, lets draft/hidden items publish and published items hide, and blocks state changes for archived entries. Source contract, JavaScript syntax and diff checks pass.
- [x] Latest product-panel asset is rolled out: public `GET /admin.js` is HTTP 200 and contains category-loading plus publish/hide controls. This does not verify authenticated UI actions.
- [ ] Verify the real Telegram Login Widget owner session on the staging Worker hostname now registered through BotFather `/setdomain`.
- Worker tests after route fix: **45/45**, PostgreSQL integration **1/1**, `npm run check` passes; exact-SHA GitHub Actions `48841509401` passed on source SHA `84b67019c99c9c5ee88f4bcfdfbc9c35b1384b43`. Checkout remains disabled; no real payment/supplier transaction used.


# V10.4 — Telegram acceptance and credential register (2026-12-11)

- [x] Added opt-in `/language vi|en|off` persistence behind `TELEGRAM_LANGUAGE_PREFERENCES_ENABLED=1`; default-off behavior remains the currently verified staging response. New migration `20261211001000_telegram_language_preferences.sql` stores only chat ID/locale, expires choices after 180 days, protects the table with RLS, grants RPC execute only to `service_role`, and deduplicates replies by update ID. Local Worker tests **41/41**, source migration contracts **17/17**, syntax check, and isolated PostgreSQL 16 Worker/database integration **1/1** pass, including fallback, expiration, replay, `/off`, grants, and RLS. The migration has **not** been applied to Supabase staging, the flag is **not** set, and VI/EN selection is not live-verified; privacy/terms review is still required before retaining customer chat IDs. Checkout and supplier purchase remain disabled.

- [x] Deployed source commit `bcf0d3f0963ea6dcabd2963b5117d51ec44241ce` to the staging Worker as version `44f448c6`. Read-only canonical HTTPS checks return HTTP 200 for `/api/config` and `/api/products`; config remains `MOCK` with checkout/payments false, and the catalog contains only the labelled mock fixture. Cloudflare rollout history records the version at 100%; the active-deployment telemetry snapshot showed 0% observed traffic and 0 requests/sec, so traffic receipt is not claimed from that metric alone. Language migration/flag remain off. Exact verification is recorded in `reports/V10_CLOUD_STAGING_STATUS.md`.

- [x] Followed the documentation-only push `68f1feb2a27420397b889c2648f2ad5af552196e`: Cloudflare marked its Git build Ready but said it created no Worker version. The active panel showed `0ad56112` at 0% traffic and 0 requests/sec; direct version and canonical `/api/config` reads both remain MOCK with checkout/payments false. This was not a Telegram reply test.

- [x] Applied the reviewed additive migration `20261211000800_private_telegram_identity.sql` to the Supabase project `LHBAppPremiumAI-Staging` (`oniqwumjmixxfqxfkylj`) after a read-only preflight confirmed the identity RPC and redaction column were absent, outbox RLS was enabled, and commerce was `MOCK:false`. Supabase returned `Success. No rows returned`; follow-up checks confirm the RPC/column exist, only `service_role` can execute the RPC, `anon`/`authenticated` cannot, and checkout remains off.
- [x] Implemented private `/myid` for self-only numeric identity lookup. It rejects non-private chat identity mismatches, deduplicates by update ID, queues only a private reply, and redacts the numeric ID plus recipient/locale after send or review. Worker tests **40/40**, syntax check, migration contract tests **14/14**, and isolated PostgreSQL 16 integration **1/1** pass.
- [x] Verified the signed-in Telegram Web profile username is `@Lehoaibao09`; numeric identity was verified privately and is not copied into repository or logs. A fresh `/myid` reply and `/start` greeting were seen in Telegram. The migration aggregate showed one recent redacted reply and zero rows still flagged for redaction.
- [x] Owner explicitly authorized the verified identity for staging admin and owner notifications. Set `TELEGRAM_ADMIN_IDS` and `TELEGRAM_OWNER_CHAT_ID` as encrypted Secrets in the Production environment of the staging-named Worker; Cloudflare showed both as `Value encrypted`. They were used by the earlier live admin-help and fixture create/archive checkpoint. Later Worker version `44f448c6` is deployed from the source commit above; public `/api/config` still reports `MOCK`, `checkout_enabled=false`, and `payments_enabled=false`. This confirms configuration only; full Telegram admin actions and owner-notification workflows remain unaccepted.
- [x] Live owner command check on that deployment: Telegram showed bot-authored replies after `/admin_product_add` created `V10-OWNER-VERIFY-20261211` as an inactive `MANUAL_SERVICE` fixture with website/Telegram visibility off, then `/admin_product_state … archived` archived it. Public `/api/products` still returns only the pre-existing fixture; the test SKU is absent. This verifies the protected create/archive command path with mock-only data; order/service administration and owner notifications remain unverified. No checkout or supplier call occurred.
- [x] Added and applied `20261211000900_telegram_admin_help.sql` to the authorized Supabase staging project after preflight and local rollback testing. Postflight confirmed the `/admin` help definition and `/menu` branch, `service_role` execute, no `anon` execute, outbox RLS enabled, and `MOCK:false`. Live Telegram then returned owner allowlist command help for `/admin` and the existing catalog menu for `/menu`. Worker version `e5fa53c5` remained Ready at 100% traffic. PostgreSQL integration **1/1** (including rollback/reapply), contract tests **15/15**, Worker unit tests **40/40**, and Worker syntax check passed. This does not implement order/service admin actions or verify live owner notifications; checkout remains disabled.

- [x] **Latest staging acceptance (2026-12-11 22:30 Asia/Bangkok):** Worker version `fbb03036` for source commit `b934741ad00e18abed0a64f6455fb133adb2b8bb` is Ready at 100% traffic. Fresh Telegram Web messages received bot-authored replies for `/menu`, `/search V10`, `/product V10-MOCK-159K`, and `/products`; menu/search/detail/catalog are live-verified for the MOCK fixture only. The returned product is explicitly labelled `V10 Test Product (MOCK only)` / `LOCAL_INVENTORY`, SKU `V10-MOCK-159K`, price 180,000 VND, stock 1. Public `/api/config` and `/api/products` both returned HTTP 200; config remains `MOCK`, checkout/payments false. No purchase or payment was performed.
- [x] The previously reported 503 is not the Telegram command path: source returns `503 webhook_disabled` for `POST /webhooks/sepay` while `PAYMENT_MODE=MOCK`. This intentional payment guard was not changed. Telegram command deliveries are evidenced by the fresh replies above; no fresh direct `getWebhookInfo` or Cloudflare per-invocation log capture was performed in this check.
- [ ] Still open: enable and live-verify language selection after privacy/terms review; cart/orders/wallet, warranty/support workflows, Stars sandbox, verified HitMeow API, SePay sandbox, cloud admin/backup, confirm nonzero request traffic on the latest deployment, and final acceptance. See `reports/OWNER_ACTION_REQUIRED.md`; do not copy the owner ID to reports/source or use the previously disclosed HitMeow key.

- [x] Root cause found and corrected for the no-reply interval: Cloudflare had a Ready Worker version at 0% traffic while old `b38d5751` received 100%; version `f4324f71` was promoted to 100%, then the immediate outbox fix was deployed as `211f3b2c` at 100% traffic from source SHA `0e2f5c39f776b27aed20e75db4ebef3d05e6f48e`. Version-specific config confirms MOCK with checkout/payments off.
- [x] Live Telegram replies on the promoted staging Worker: `/admin` → explicit admin-disabled reply (21:55); `/language` → explicit language-unavailable reply (21:58); `/start` → greeting (21:59). One input each and no duplicate visible replies. The outbox query showed accepted rows and `sent` statuses for `/admin` and `/language`; `/start` was seen queued then delivered at the next scheduled interval.
- [x] Identify the observed HTTP 503: fake `POST /webhooks/sepay` returns `503 webhook_disabled`, while `/api/config` reports MOCK and checkout/payments off. This is the intentional SePay guard, separate from Telegram. No signature/payment was submitted.
- [x] Inventory encrypted Cloudflare secrets without reading values; Telegram token/webhook worked for the live command path. SePay validity remains unverified. Owner ID/chat are now configured for staging as recorded above; HitMeow replacement key remains unavailable due prior disclosure and is not used. See `reports/OWNER_ACTION_REQUIRED.md`.
- [x] Fix response delay at source: trigger the existing idempotent outbox sender in `ctx.waitUntil` immediately after a newly accepted update; Cron remains the recovery drain. Commit `0e2f5c39f776b27aed20e75db4ebef3d05e6f48e` is pushed; CI passed; Worker `211f3b2c` serves 100%. A fresh live `/start` received one bot reply; staging outbox moved to `sent` about 0.76 seconds after creation. Worker tests 39/39, check passes, PostgreSQL 16 integration 1/1.
- [x] Temporarily enabled Worker Logs with invocation capture and persistence disabled, then turned Logs back off. The live Events view showed no rows for the command checks; no per-update log correlation was claimed. Traces, issues, and exports remain off. This check did not capture a fresh direct `getWebhookInfo` response; historical results remain recorded separately.
- [x] `/admin` and `/language` previously fell back to a generic welcome. Added explicit non-privileged status replies through a service-role-only RPC and existing deduplicated outbox. Local PostgreSQL 16 verified migration, replay dedupe, and exactly-once mock sends; unit tests 38/38, source migration contracts 12/12, syntax check passed. Applied reviewed additive migration `20261211000600_telegram_command_replies.sql` to `LHBAppPremiumAI-Staging`; read-only checks verified RPC exists, RLS remains enabled, service_role can call, anon/authenticated cannot, and checkout stays MOCK/off. The Worker deploy and live `/admin` and `/language` replies were verified in the following checkpoint; admin tools and language selection remain unimplemented pending owner identity proof and implementation.

# V10.2 — Worker staging compatibility and Telegram catalog RPC (2026-12-11)

- [x] Verify latest source checkpoint before work: `d027f99b95f926f06ab4a46fb27598667276ddfc` on `main` and `origin/main`; preserve untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`.
- [x] Reproduce live `GET /api/products` failure on the active staging Worker: HTTP 503 because its hybrid-column query targets migration `20261211000400_hybrid_catalog_mock.sql`, which is not applied to staging. `GET /api/config` remains HTTP 200 and reports MOCK with checkout/payments disabled.
- [x] Add a fail-closed legacy-schema fallback for catalog reads, limited to recognized missing-column/schema-cache errors. Legacy rows are labelled `UNCLASSIFIED`, expose no supplier/cost metadata, and are marked website-only; no Telegram availability is inferred.
- [x] Route `/products`, `/catalog`, and `/categories` to `accept_telegram_catalog` when the hybrid RPC exists; if only that RPC is missing, queue the existing durable welcome instead of returning a retrying 503. Other missing Telegram business flows remain explicitly unimplemented.
- [x] Extend tests for schema fallback, catalog RPC, missing-RPC compatibility, replay dedupe, and a local PostgreSQL Worker → catalog outbox → one-time Telegram mock-send flow. Worker tests **37/37**, `npm run check` passed, PostgreSQL harness **1/1** passed; no external payment or purchase was used.
- [x] Diagnose the live fallback 403 from Supabase PostgREST logs: the pre-hybrid `service_role` grant omits `description`. Remove that column from the compatibility projection and return blank descriptions.
- [x] Deploy commit `4d922c86abd1778ebb7002c386e8b86196a71443`; Cloudflare active version `0421993d` receives 100% traffic. Live `/api/products` returns HTTP 200 with the base MOCK fixture marked `UNCLASSIFIED` and website-only.
- [x] Apply the already-authorized hybrid migration `20261211000400_hybrid_catalog_mock.sql` to `LHBAppPremiumAI-Staging` after confirming the project and reviewing its fixture-only activation changes. Read-only checks verified hybrid columns, RLS, narrow grants, catalog RPC, state constraints, manual-job primary key, notification dedupe, and the labelled mock fixture. Live `/products` returned one product message and its outbox row was `sent` with one attempt. See `reports/V10.2_TELEGRAM_RUNTIME.md`.
- [x] Superseded by the V10.4 addendum above: the Worker now has live MOCK replies for `/menu`, `/products`, `/search <keyword>`, and `/product <SKU>`; the old wider commerce features remain separately gated and unimplemented/unverified.

- [x] Add offline VietQR PNG renderer with OCB BIN 970448 check and webhook-account consistency guard; use mock receiver only in tests.
- [x] Pin `vietqr@1.2.0` (MIT), lock dependencies, audit production dependency tree.
- [x] Hardening: private replay helper, version-matched Terms on idempotent conflict, deterministic UUID stock locks, reject transaction timestamps before intent creation.
- [x] Focused tests: Worker 18/18; Storefront + SQL source contracts 13/13; migration source contracts 8/8; npm audit 0 vulnerabilities.
- [x] Full Python regression after migration fix: 432/432 in 151.727 s; focused migration tests 8/8; isolated PostgreSQL 16 integration pass.
- [x] Reusable Worker → PostgreSQL end-to-end harness: `npm run test:postgres --prefix cloudflare/worker` (catalog, checkout, fake HMAC webhook, ledger, scheduled mock fulfillment and retry).
- [x] Apply migration and run order/payment/replay/rollback/ledger/mock fulfillment tests on disposable local PostgreSQL 16.
- [x] Local PostgreSQL backup/restore rehearsal: fixture database → `pg_dump` → second temporary database; checkout disabled, order/ledger preserved, completed fulfillment not repeated. See [rehearsal report](reports/V10_POSTGRES_BACKUP_RESTORE_REHEARSAL.md); cloud backup remains pending.
- [x] Add Worker tests, syntax check, and PostgreSQL mock E2E/backup restore to GitHub Actions using the confirmed public-repository standard runner; YAML and local commands pass. Hosted run `48693754175` for SHA `686c82450c14e40b46090221e0b32498dc2d4015` passed the Python and Worker/PostgreSQL jobs, including the local admin-reader fixture.
- [x] Create separate Supabase Free staging project and apply the mock-only migration; read-only verification confirms fixture, RLS, and grants. Restored Worker catalog access by adding the staging `SUPABASE_URL`; active deployment `6d07f9b5` returns the fixture and remains MOCK with checkout/payments disabled.
- [x] Deploy Cloudflare Worker Assets staging preview using the owner's narrow deploy token; store the Supabase staging URL and replacement server key in Worker settings.
- [x] Deploy Pages project `lhbapp-premium-preview` from `main` (`cloudflare/` root, `storefront/` output); verify HTTPS storefront renders the fixture through `STOREFRONT_API` bound to the MOCK Worker, and `/api/config` confirms checkout/payments disabled.
- [ ] Finish SePay Test Mode E2E: Test Mode and fake OCB account configured, `LHB` + 16-character code saved, and QR preview generated; public mock Worker URL exists but no simulated transaction or webhook has passed.
- [x] Add authenticated loopback-only, read-only admin reconciliation for MOCK storefront snapshots; compares review orders to payment/cost ledger and expected fulfillment state, and redacts customer, delivery, and bank fields. PostgreSQL DSN remains unset by default.
- [x] Add optional localhost PostgreSQL reader for the loopback MOCK admin view. It requires a non-privileged RLS role with exact column SELECT grants, has no write path, and remains unconfigured by default; the isolated DB harness verifies it end to end.
- [x] Measure repeatable low-load local catalog, signed mock webhook, and authenticated admin/PostgreSQL fixture latency; record environment, sample counts, percentiles, reproduction commands, and cloud limitations in [V10 Local Performance Baseline](reports/V10_LOCAL_PERFORMANCE_BASELINE.md). No production performance defect found; no runtime change.
- [ ] Owner-authored Terms/privacy approval and cloud backup/restore rehearsal remain outstanding. Final acceptance reports are updated. Supabase schema/ACL and Worker read-only catalog connectivity are verified; no cloud order/payment writes have run.
- [ ] Cloud admin review remains blocked: the optional admin reader only permits loopback PostgreSQL and stays unset by default; no cloud `service_role` access or remote database reader is configured.

## V10.1 hybrid product source slice — 2026-12-11

- [x] Add a common Supabase-backed mock catalog schema for `SUPPLIER_API`, `MANUAL_SERVICE`, and `LOCAL_INVENTORY`, including VI/EN text, safe customer-field allowlist, channel flags, quantity limit and display metadata. Website `/api/products` and Telegram `/products` read the same catalog rows/contract.
- [x] Add owner-allowlisted Telegram `/admin_product_add <JSON>` through a service-role-only RPC with strict fields and update-ID replay protection. Supplier mappings are forced inactive pending a verified catalog sync. Mock local inventory uses only generated `MOCK:` values.
- [x] Add verified-payment-only manual-service queue and a deduplicated owner notification outbox. Owner delivery fails closed when `TELEGRAM_OWNER_CHAT_ID` is missing. Manual service and local inventory paths do not call HitMeow or debit a supplier balance; mixed-source carts go to review.
- [x] Add disposable PostgreSQL 16 integration fixtures for common catalog listing, admin create/replay, manual service payment-to-owner queue/notification, unpaid local stock hold, and mock local-stock allocation/delivery.
- [x] Verification: `npm run check`, Worker unit/proxy tests **33/33**, and `npm run test:postgres` **1/1** passed after the final migration revision; all DB/payment/message data in this run was local fixture/MOCK.
- [x] Migration `20261211000400_hybrid_catalog_mock.sql` was applied to Supabase staging and its catalog RPC returned a live Telegram product response. Numeric staging owner ID is still needed before admin product creation can be runtime-verified. Cloud Admin Dashboard management, edits/copy/hide, encrypted inventory import, owner service-state actions, trusted HitMeow sync/purchase, and the remaining V10 bot flows remain outstanding.

## V10 current checkpoint — 2026-12-11 (MOCK cloud catalog connected)

- Current cloud evidence and acceptance gates: [V10 Cloud Staging Status](reports/V10_CLOUD_STAGING_STATUS.md). Supabase staging project `oniqwumjmixxfqxfkylj` is Healthy; active Worker deployment `6d07f9b5` reads its labelled fixture in MOCK mode. Pages deployment `4f294984` renders the same fixture through the Worker binding. Checkout/payments remain disabled. SePay Test Mode has no successful webhook/event.
- This slice adds a VI/EN storefront and supplied logo, a disabled-by-default Cloudflare Worker, a Supabase mock-only schema, idempotent order/payment/fulfillment RPC source, and tests. Checkout requires a current terms version and explicit customer acceptance; its version and timestamp are stored on the order. Supplier mode is MOCK only. Telegram digital goods remain on Stars.
- GitHub Actions [48736355503](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48736355503) passed on SHA `59663b997a6bb1862035b9951cb37e20fa40d197`; Worker + Pages proxy tests **23/23**, syntax check, and local PostgreSQL mock E2E/backup/admin harness **1/1** pass. No SePay Test Mode event or authenticated HitMeow API call was executed.
- The supplier API credential disclosed in chat remains exposed and must be rotated. It was not used. Preserve all prior implementation and the existing untracked `work/` directory.

# LHBAppPremiumAI Shop — trạng thái nhiệm vụ hiện tại (source BWD Auto Shop)

## V10.3 — WEB V2.3 hybrid backend cross-reference (2026-12-11)

- [x] Extract owner-review ZIP to `work/references/lhb-web-lab-v2.3/` for read-only comparison; no archive script executed and no website branch/frontend/assets integrated.
- [x] Compare V2.3 `hybrid.js`, `hybrid-ui.js`, `models.ts`, API contract, handoff and tests against the current Worker/Supabase schema and call sites. Record verified endpoints separately from draft/proposed operations in [canonical hybrid API contract](docs/HYBRID_API_CONTRACT.md) and [cross-reference report](reports/V10.3_HYBRID_BACKEND_CROSS_REFERENCE.md).
- [x] Re-run backend acceptance suites: Worker **38/38**; isolated PostgreSQL 16 integration **1/1**, including fake webhook and MOCK fulfillment. No cloud payment or supplier purchase used.
- [x] Add explicit product publication lifecycle with draft/published/hidden/archived state, transactional audit, numeric Telegram admin allowlist, and update-ID replay protection. Local Worker/PostgreSQL and CI pass; migration `20261211000500_hybrid_product_lifecycle.sql` is applied to the authorized staging project; matching Worker is at 100% traffic. Public config/catalog verified MOCK with checkout disabled. Live owner admin-command behavior remains unverified. Publishing unverified supplier products is rejected.
- [ ] Implement a distinct manual-service capacity model. Current V2.3 active-workload cap differs from BWD `quantity_limit` (per-order) and the manual fulfillment branch consumes `stock_on_hand`; do not advertise concurrent capacity until transactional reserve/release behavior is implemented and tested.
- [ ] Cloud product edit/copy, category CRUD/order, owner-guarded manual service actions/state history, customer notification/history, encrypted inventory import/lifecycle, mixed-source parent/child orders, and cloud finance reporting remain unimplemented or review-locked. Preserve mixed-source review and owner-approved refund gates.
- [ ] Continue source changes on `main` in bounded groups; keep `website-ban-al-va-premium` isolated and require owner acceptance before any frontend integration.

## V10 — rebranding, QA and staging readiness

### Final integration/acceptance closure checkpoint (2026-12-11)

- [x] Re-check `HEAD == origin/main` at `c858ca76f0893440e09599f0e06c62b946739f7f`; preserve `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`.
- [x] Correct the `upgrade_account` contract interpretation: public API requires `customer_accounts`, not email substitution. Automatic eligibility and purchase are blocked; legacy queued work moves to review without a supplier call. Focused regression passed 52/52 and full Python regression 435/435. One full run hit a transient Web Admin socket 10053; isolated test and subsequent full run passed.
- [x] Update bilingual storefront hero slogan to the requested VI/EN wording; source test passed 6/6.
- [x] Run final local regression: Python 435/435 (101.986 s), focused supplier/purchase/checkout 52/52, migration contract 9/9, Worker 23/23, PostgreSQL integration 1/1, slogan source 6/6, Worker syntax check. A prior full run had transient Windows socket 10053; isolated test and subsequent full suite passed.
- [x] Commit/push checkpoint `1c4d722771f91cc383aa401fcecaab349b919e44`; fetch confirmed `HEAD == origin/main`. GitHub Actions run `48743217041` passed on the exact SHA. Pages now serves both hero slogans; HTTPS config remains MOCK with checkout/payments disabled and catalog returns only the fixture.
- [x] Validate `20261211000200_limit_staging_service_role.sql` in isolated PostgreSQL, apply to staging, and verify limited grants, required RPCs, MOCK mode, disabled checkout, and Worker read-only catalog. Docs-only acceptance checkpoint also passed GitHub Actions run `48743555030`.
- [ ] Configure and verify public endpoint rate limits after confirming Cloudflare plan/feature.
- [ ] Remaining external acceptance: rotate HitMeow and SePay credentials; verify HitMeow wallet relationship read-only; accept a SePay sandbox event; resolve Telegram username ownership; configure private cloud admin; validate cloud backup/restore; configure Cloudflare rate limits; owner-approve terms and confirm provider fees.

### SePay OCB continuation — source/mock only

- [x] Verify current `main` and `origin/main` at `0dd17b011b5ee40f38cb689df8af4c9d5e946ba3`; preserve every existing worktree and untracked `work/`.
- [x] Confirm SePay skill already installed; read-only dashboard check showed OCB API connected and owner VA active, with no received balance event and no OCB webhook configured.
- [x] Add isolated, disabled-by-default OCB HMAC/intents/event-store primitives and safe empty `.env.example` placeholders; retain Telegram Stars separation and live lock.
- [x] Focused mock suite: `test_sepay_payments` **13/13** passed, including duplicate/concurrent delivery, strict bank/account/VA/amount/time checks and database-failure retry.
- [x] Full regression **419/419 in 249.237 s**, `compileall`, `git diff --check`, and `docker compose config --quiet` pass; source commit `488d2aee6c0e55af3a341ba85f42b3b1707c4ded` is pushed and fetch-verified against `origin/main`.
- [ ] QR rendering, public webhook, SePay Test Mode, separate external storefront/order and supplier fulfillment integration, payment review dashboard, cloud staging, live payments and production readiness remain gated; see [SePay OCB report](reports/SEPAY_INTEGRATION_REPORT.md).

- [x] Inspect latest `main`/`origin/main` and preserve `work/`.
- [x] Apply owner-provided logo to authenticated local Admin UI and update central VI/EN brand strings.
- [x] Keep BWD internal schema/IDs and live purchase lock.
- [x] Inspect Cloudflare/Supabase/Vercel account state without accepting terms or creating resources.
- [x] Finish full regression (406/406), static checks, local performance evidence, reports.
- [x] Full regression 406/406 in 261.413 s; compileall, Compose config and diff check passed.
- [x] Commit source changes and verify fetched `origin/main` SHA (`16495b05e2359e2bcd9f879e6403d0ae3ea5baca`).
- [x] Push documentation checkpoint `1ea768ebe9cabbed7f32b540f62e2a77e48c36ca`; fetch verified `HEAD == origin/main`.
- [ ] Rotate exposed HitMeow API key before authenticated read-only supplier verification.
- [ ] Cloud staging awaits compatible webhook/database/queue boundary and owner terms/billing decision.
- [ ] Bot activation, Telegram test token, verified owner ID and customer-authored Terms/privacy remain pending.

See the exact gate register in [V10 Final QA](reports/V10_FINAL_QA_REPORT.md) and [deployment checklist](reports/DEPLOYMENT_CHECKLIST.md).

## V9.7 source follow-up — `upgrade_account` contract correction

- The public Buyer API requires `customer_accounts` identifiers for `upgrade_account`; the contract does not document email as a substitute. BWD does not collect those identifiers, so `upgrade_account` automatic catalog eligibility, checkout, and direct purchase are now blocked. Existing queued legacy cases move to `NEEDS_REVIEW` without calling the supplier. This corrects the earlier V9.7 implementation and keeps V91-04.01 partial; no denominator changes.
- Focused independent suite: **80/80**; final full regression: **405/405 in 104.270 s**. A prior full-suite run had a one-off local socket 10053; the failing test passed alone and the next full suite passed 404/404. Compileall, diff check and Compose config passed. Both source commits are pushed; latest fetched `origin/main` matched `e8bd3c0c6b45fcfefd9ea32924be30bcfe69e2bc`. Fixture/mock only; V91-04.01 stays PARTIAL and parity denominators/ratios remain unchanged. Preserve credentials, live lock, and `work/`.

## V9.6 — active core reseller comparison

- [x] Source checkpoints `02d4d5c805ad23a632fd338542ef09e7612d2b35` (evidence-bound expenses) and `10056cfea81ef4419999dc20e2b8b5c6089ceb0e` (paginated reconciliation queue) are pushed; fetch confirmed `HEAD` and `origin/main` match at `10056cf`. Queue tests 2/2, full regression 399/399 in 79.507 s, compileall, diff and Compose config checks passed. Acceptance, feature matrix, test results and handoff reflect the checkpoint.

- Comparison base is `55b63c9ed4bf3978916c90545a795a4bb4c7091d`; source checkpoints add mock slot input (`2e105d0998fe8129281125709dbe448939fae2b8`), Terms gate (`f04343d329f33b2374dff49300714e6ed826bbe2`) and automatic supplier order-history reconciliation (`ac2550bc6a5f1d56083cf2277fed489dc95b30fb`), all pushed. Preserve existing implementation and fixed V9.1 40/37 denominator. Direct source comparison with odhasu `9d92b271abb8eb3b27076a6b095b4aa7d6e7fc7e`, TonThong `d4d00bf8600432cc190502b50623f9d58763482f`, and Nexora `e850dcb948365dda1a9bafb6a53320504bf4c1bf` is in `reports/CORE_RESELLER_COMPARISON.md`.
- V9.6 report checkpoint `3cfc26164621c13c204a5aebc905286160019cb1` is pushed to `origin/main`; fetched remote SHA matched. `work/` remains untracked and preserved.
- Official CanBoSo Swagger HTML and its linked initialization script now verify the published OpenAPI 3.0.3 / Buyer API 2.3.0 schema, including slots. This is public-doc evidence only. HitMeow key-to-wallet identity remains unverified; no authenticated call or transaction was made.
- Locked V9.6 core matrix: 19/22 (86.4%) source/mock or public-contract checks verified, 20/22 (90.9%) with at least partial source, 0/22 live verified. Slot order-history recovery and Terms acceptance are mock-tested; actual owner Terms copy is missing. Requested >95% core parity is not reached. V9.1 overall remains 26/37 offline verified, 36/37 source-present, 0/37 live-verified; its denominator and offline numerator are unchanged.
- Slot path: private `/buy <id> 1 <email> [months]` keeps input encrypted and revalidates metadata; worker reconciles exact order history at a bounded cadence, honors persisted 429 `Retry-After`, and queues delivery only for matching completed+deliveredAt. Pending outcomes stay review-only and purchase is not replayed. Terms gate at `f04343d` requires current version acceptance; owner-authored terms must still be configured. HitMeow wallet/key mapping, live behavior, and complete net-profit basis remain P0 gaps.
- No reference code copied: odhasu and TonThong have no tracked reuse license; Nexora is MIT but is not a suitable direct port. Latest focused purchase/fulfillment/checkout tests 50/50 and full regression 399/399 passed in 75.930 s; compileall, diff check and Compose config passed.

# V9.7 source follow-up — `upgrade_account` contract correction

- The earlier email-singleton implementation was based on an incorrect reading of the public contract. `upgrade_account` requires `customer_accounts`; email is not a documented substitute. Current source blocks quote and purchase and moves any legacy queued case to review without a supplier call. V91-04.01 remains PARTIAL; 37-leaf and 22-item denominators remain unchanged.
- Run focused supplier/purchase/checkout/fulfillment/Telegram tests and full regression, then update source SHA and push status here. Preserve live lock, credentials, and `work/`.

## V9.4 — active priority continuation

- Thứ tự ưu tiên: P0 contract/catalog/tồn kho/giá/thanh toán/mua/giao/số dư/lợi nhuận/hỗ trợ-hoàn tiền; P1 Telegram/Admin/bảo hành/lịch sử đơn/restock/XLSX/VI-EN; P2 multi-supplier/PostgreSQL/Redis/kho nội bộ/API đại lý cấp dưới. Giữ nguyên mọi module, phase V9.1/V9.2 và mẫu số Feature Matrix.
- V9.6 đã đọc trực tiếp Swagger được nhúng: OpenAPI 3.0.3 / Buyer API 2.3.0 với routes products, balance, orders, purchase và schema slot. Đây là contract công khai, không chứng minh key/số dư được gắn với HitMeow. Không gọi API có xác thực hoặc giao dịch thật.
- Đã triển khai source/mock cho balance owner/API observation, ngưỡng và cảnh báo owner, quote/pre-checkout balance gate, hold/resume có audit, purchase charge/reconciliation, pricing đúng 13% và dashboard lợi nhuận theo dữ liệu cùng tiền tệ.
- V9.5 thêm báo cáo riêng chênh lệch giá niêm yết VND trừ giá nhập API VND đã xác nhận cho đơn thanh toán, không quy đổi Stars và không gọi đây là lợi nhuận ròng. Mock e2e kiểm tra tiền nhà cung cấp, cost, thanh toán, giao đúng khách, lịch sử, báo cáo và credit bồi thường owner duyệt. 159.000 VND với markup chuẩn 13% hiện cho giá 179.670 VND (spread 20.670); 180.000 là giá tham khảo trong prompt, không phải kết quả hiện tại.
- Chưa xác minh quan hệ HitMeow ↔ CanBoSo/key/số dư hoặc authenticated contract/live behavior. Slot/email/duration và đối soát exact-order `completed + deliveredAt` đã có mock flow; trạng thái thiếu bằng chứng vẫn review, warranty/replacement không có route công khai. Xem `reports/CORE_RESELLER_COMPARISON.md`.
- V9.5 regression: focused 44/44 payment/support/refund tests and full `unittest discover` 373/373 passed (78.436 s). Mock cases include low supplier balance, ambiguous network timeout, supplier success followed by local charge-write failure, delivery timeout, duplicate worker/delivery protection and owner-approved credit. `compileall`, `git diff --check`, and `docker compose config --quiet` passed. Source commit `4aee56b233f8f5a914b1c5afecd583d14b264753` is pushed and matches fetched `origin/main`.
- Telegram digital-goods support alias `/paysupport` routes to the existing VI/EN support/ticket path. XTR checkout and `refundStarPayment` are the payment mechanisms; compensation credit stays internal. The `/terms` and pre-purchase acceptance flow is implemented at `f04343d`; owner-authored content is still required before live opening.
- Tự động checkout bao phủ account VND và eligible slot theo mock flow; unsupported promotion/requirements, USD, upgrade-account và supplier result thiếu `deliveredAt` vẫn được hold. Phí thanh toán/chi phí bảo hành có thể ghi thủ công theo order với bằng chứng, nhưng không tự đối soát đủ nên net profit vẫn không khả dụng. Không xóa các mục khỏi backlog hoặc mẫu số.
- Current P0/P1 slice retains supplier promotions and purchase requirements in the catalog snapshot and blocks automated quote, pre-checkout, invoice replay, and worker purchase for products with unsupported metadata. Customer catalog shows VI/EN checkout-unavailable labels. Evidence-backed payment-fee and warranty expenses have typed, idempotent ledger events and appear by original currency per order, day, month and product; cost completeness and net profit remain unavailable. Admin warranty tracks supplier references with owner evidence and internal history; customer views hide the reference. Latest full regression **368/368**; focused warranty tests **4/4**; independent review passed. Commit `3e20511cc6a762b8ef7dba56db30cdeafc83986e` is pushed and matches fetched `origin/main`.
- Không thay credential/config hiện tại, không tạo bot, không mua/nạp tiền thật, không gửi Telegram thật, không sửa Docker Engine hoặc deploy. Giữ nguyên untracked `work/`.

## V9.2 — complete

- Base: `main` / `445badc32d6df287dbfd3cbcc4f67c8e06c6b001`, equal to fetched `origin/main`; preserve pre-existing untracked `work/`.
- Exit predicate and execution checklist: `GOAL.md` and `reports/v9/V9.2_PLAN.md`.
- Implemented: isolated typed credit ledger, manual refund approval state machine, configurable support contact, Telegram/Web Admin, notices, XLSX export, versioned migrations and updated docs/reports.
- Acceptance: no automatic refund decision from customer defect report; all balance/refund mutations authorize and confirm, are atomic/idempotent/audited, preserve Stars adapter/reconciliation, and never route internal credit to digital-goods payment.
- Verification: **324/324** full-suite tests pass; Python compile check, `git diff --check`, Dockerfile module-closure tests and `docker compose config --quiet` pass. No live transactions, credential changes, bot creation, Docker Engine changes or deployment.
- Shipping: source and documentation commits are pushed to `main`; fetch and exact `origin/main` comparison passed. The existing untracked `work/` remains untouched.

## V9.1 — active continuation

V9.1 is the active goal; older V9 “no remaining tasks” statements below are preserved history and are superseded until this run ships.

- Starting branch/HEAD/remote: `main` / `3f129a94155f9f67f5b9e1b85dd699f7c29a66b1` / remote was not compared at continuation; pre-existing `work/` remains untouched.
- Fixed denominator: 40 leaf requirements across all 20 V9.1 groups; 37 applicable after documented NOT_APPLICABLE exclusions. No 99% claim unless its strict verified ratio reaches the threshold.
- Implemented continuation slices include grouped per-item Stars invoice recovery, concrete CanBoSo/mock/internal-inventory provider adapters, append-only VND/XTR financial events, sales/refund integration, evidence-bound supplier expense entry, reseller expiry migration, warranty send guard and inventory EXPIRE audit correction. Warranty media captions now use bounded Telegram `getFile` ingress into encrypted owner-scoped storage.
- Final evidence: **292/292 tests passed in 94.358 s**; focused Admin Web/Telegram suites passed 48/48; customer localization suites passed 71/71; combined recovery journeys passed 2/2; attachment/Telegram-ingress/Compose checks passed 9/9; AST inventory 80 Python files/847 symbols; compileall, `git diff --check` and `docker compose config --quiet` passed.
- Current register: 40 leaves/20 groups, 37 applicable; 26/37 offline verified (70.3%), 36/37 with source present (97.3%), and 0/37 live verified. No 99% claim; private reference parity is not calculable.
- Remaining gaps: automatic supplier-cost/external-balance reconciliation, CanBoSo slot/upgrade workflows, registry-to-live-checkout and external terminal fencing, single aggregate Stars invoice, reseller live payment, and live service behavior. See `reports/v9/REMAINING_BLOCKERS.md`.
- Source commit `33043516cf6c15a90f1018a70c1408ce0d8be016` including the two combined journeys was pushed; fetch confirmed `HEAD` and `origin/main` matched. The final docs/register checkpoint completes delivery in a separate commit. No real tokens, purchases, payments, Docker Engine changes, or deployment.
- Limits retained: no live purchase/payment, bot creation, real credentials, production database edit, Docker Engine mutation, or deployment.

## V9 — active

Goal: `FEATURE_PARITY_UPGRADE_COMPLETE = TRUE` for assessed source scope; see `reports/v9/FINAL_AUDIT.md` for explicit live and proprietary-parity limits.

- Baseline branch/HEAD/remote: `main` / `f9fe1d8356e80ce268dfc3554ef7e8fa38535ee1` (remote matched).
- Baseline tests: 209/209 passed; only `work/` untracked and preserved.
- Source AST inventory is complete at `reports/v9/SOURCE_INVENTORY.md`.
- Research and AST inventory are complete; see reports/v9/REFERENCE_MATRIX.md, SOURCE_INVENTORY.md, LICENSE_AUDIT.md and GAP_ANALYSIS.md.
- G-01 internal inventory and G-02 stale Stars-send recovery are implemented; independent review verified worker quarantine, UTF-16 bounds, key separation and no-partial-reserve behavior.
- Final offline regression: 222/222 passed in 58.833 s; focused tests and static/config checks passed.
- Combined checkout remains per-SKU due missing order-item/refund/partial-failure semantics. Additional supplier/live payment, public reseller, and DB infra are contract or scale blockers, not falsely marked complete.
- Source shipped at `fb287807ee921a74b53f9bb571926c0d93c066f8`; the delivery documentation checkpoint `a56d953b0994dea564ee79f9c62015a953f77759` was also pushed and remote-verified. No independent implementation task remains in assessed source scope.
- Restrictions: no real purchase/payment, no new bot/token, no live supplier POST, no Docker Engine changes/deploy, and preserve all existing credentials, `work/`, databases and worktrees.

**Cập nhật:** 2026-12-10, Asia/Bangkok. Goal Mode đã đạt exit predicate; trạng thái/tiêu chí tại [GOAL.md](GOAL.md).

- Source commit `820beb0ba8e767c45f87f8d94b24f68e0ec4498d` đã push lên `main`; SHA `origin/main` đã đối chiếu khớp.
- Bộ docs và handoff đã push trong commit `8bc0b01ddfcd6e4c1f7f026553e12946416ade1e`; remote khớp tại thời điểm shipping.
- Hồi quy source: **209/209 đạt**; `py_compile`, `git diff --check` và `docker compose config --quiet` đạt. Không khởi động Docker Engine/container.
- Các nhánh khảo sát, billing/fulfillment, reseller API, Telegram Admin, Dashboard, warranty, restock, migrations, VI/EN, CSV và Feature Matrix đã được rà theo V5/V6. Hai lỗi từ review cuối đã sửa và test.
- **Giới hạn đã ghi rõ:** chưa gọi Telegram/CanBoSo có credential; chưa giao dịch, nạp ví, deploy hay chạy container. Đổi email slot được ghi nhận để admin xử lý thủ công do chưa có provider contract. Giỏ hỗ trợ checkout từng dòng; chưa có bằng chứng tham chiếu yêu cầu gộp SKU vào một hóa đơn.

## Trạng thái task

Không còn task implementation độc lập khả thi trong phạm vi được giao. Các kiểm thử Telegram/CanBoSo có credential, thanh toán/mua thật, container runtime và deploy là `LIVE_TEST_PENDING`; không cần để hoàn thiện source hiện tại. Tài liệu chỉ ghi hành vi tham chiếu quan sát được; các nút chưa dùng vẫn `UNKNOWN`.

## Các phase đã hoàn thành

Các ghi chú V4–V6 phía dưới là lịch sử theo thời điểm ghi; chúng được giữ để truy dấu và **đã bị trạng thái hiện tại ở đầu file thay thế**.

## V4

- Đã push baseline lên origin/main.
- Đã đọc hợp đồng GET products từ Swagger và tích hợp danh mục chỉ xem với tìm kiếm, phân trang.
- Chưa xác minh GET có xác thực vì không có CANBOSO_API_KEY trong biến môi trường hoặc .env.
- Phiên hiện tại không cung cấp tool REA hoặc Telegram riêng. Chrome có tab Telegram Web. Chưa tạo bot mới, chưa xác minh owner ID.
- Docker Desktop Linux Engine chưa phản hồi.

## V5
- Đã triển khai tài khoản khách và ticket hỗ trợ/bảo hành, với kiểm tra quyền trên đơn đã giao.
- Đã thêm CI, Dockerfile, Compose và START_HERE. SQLite vẫn là kho dữ liệu hiện tại.
- Chưa dùng REA MCP do phiên không có tool. Chưa tương tác trực tiếp với bot tham chiếu.
- Còn thiếu Stars, worker mua và giao thật, ví, API đại lý, dashboard, Telegram admin, thông báo nhập hàng và migration có phiên bản.

## Worker giả lập
- Đã tách xác nhận/trừ kho và tạo mã giao. Bảng mock_payments được bổ sung khi mở SQLite, giữ nguyên đơn cũ.
- Đã kiểm thử khởi động lại worker, sai số tiền, xác nhận lặp và trừ kho một lần.
- Worker chỉ lưu mã giả lập. Chưa có hàng đợi gửi Telegram hay gọi mua nhà cung cấp.

## V6
- Đang chạy Goal Mode. Tiêu chí đầy đủ trong GOAL.md.
- Migration cho schema shop đã có phiên bản và rollback. Cần nối các schema bổ sung.
- Nhánh song song: API đại lý, quản trị, thông báo tồn kho. Luồng chính tiếp tục Stars và hàng đợi giao.

- Admin web local và đóng ticket đã kiểm thử, chưa có Telegram admin hoặc quản lý giá/sản phẩm.
- API đại lý mock local có xác thực, thu hồi khóa, giới hạn lượt và idempotency. Còn OpenAPI, phân trang và kiểm thử live.
- Thông báo nhập hàng mock đã có đăng ký, hộp thư bền vững và chống trùng. Chưa có gửi chủ động qua Telegram.
- Tiếp theo: Stars, hàng đợi gửi Telegram, CanBoSo purchase và quan sát bot tham chiếu. SOURCE_CODE_COMPLETE = FALSE.

- Stars: đã có module hóa đơn XTR, xác thực pre-checkout và ghi giao dịch cùng job giao hàng. Kiểm thử qua update và transport giả lập. Chưa nối vào polling đang chạy, chưa mua qua CanBoSo và chưa có hoàn tiền. Nếu gửi bị timeout, job chuyển NEEDS_REVIEW; job SENDING sau khi tiến trình chết cũng cần đối soát trước khi gửi lại.
- Đại lý: phân trang và xoay khóa đã hợp nhất, hợp đồng tĩnh tại docs/reseller-openapi.yaml.

- CanBoSo: đã thêm adapter POST cho sản phẩm account thông thường theo Swagger, có Idempotency-Key, kiểm tra phản hồi và trạng thái cần đối soát. Mặc định khóa. Đã kiểm thử HTTP giả lập, chưa nối worker hoặc gọi POST thật.

- Fulfillment: ghép SKU cố định theo đơn Stars. Worker claim trước khi gọi, dùng mã đơn làm idempotency key và đưa kết quả hợp lệ vào hàng đợi giao. Timeout hoặc kết quả chờ chuyển NEEDS_REVIEW. Tiến trình chết khi PURCHASING để lại dấu vết và không tự mua lại. Chưa nối chế độ chạy thật. Dữ liệu giao tạm nằm trong SQLite đến khi gửi thành công; cần bảo vệ kho dữ liệu trước khi bật live.

- Queue Stars lưu payload AES-GCM theo mã đơn, chuyển dữ liệu cũ sang dạng mã hóa khi khởi tạo và xóa payload khi gửi thành công. Sai khóa hoặc lỗi gửi đưa job vào NEEDS_REVIEW. Các bản sao SQLite tạo trước khi mã hóa có thể còn dữ liệu cũ. Chưa nối cấu hình khóa vào bot hoặc worker chạy thật.

- STARS_TEST: polling endpoint test riêng của Telegram, hóa đơn XTR và adapter demo. Kiểm thử update-to-delivery bằng transport giả lập, chưa xác minh mạng Telegram test. Production purchase vẫn chưa nối. Còn đối soát, hoàn tiền và lịch sử trạng thái Stars cho khách.

- Stars sandbox có lịch sử XTR theo chủ đơn và lệnh đối soát local có nhật ký. Lỗi Telegram được hàng đợi bắt để ghi NEEDS_REVIEW. Còn hoàn tiền, đối soát mua nhà cung cấp và cấu hình live.

- Đã thêm hoàn tiền sandbox có quyền admin và chặn worker theo transaction. Kiểm thử refund trùng, timeout và cạnh tranh với giao hàng. Chưa kiểm thử API qua mạng hoặc làm màn hình đối soát hoàn tiền.

- Đối soát hoàn tiền: STARS_TEST nhận refunded_payment trong chat riêng, đối chiếu người mua, payload, XTR, số tiền và mã giao dịch. Sự kiện lặp không gửi yêu cầu refund lần nữa. Đơn đã hoàn bị chặn nếu còn chờ mua hoặc gửi. Sự kiện bên ngoài đến sau khi worker đã bắt đầu gọi mạng cần đối soát riêng.

- LIVE_READ_ONLY lưu ảnh chụp CanBoSo theo SKU, giữ ID khi sản phẩm quay lại, làm mới theo yêu cầu với cache 60 giây và ghi rõ dữ liệu cũ khi lỗi. Đã kiểm thử bằng fixture, chưa GET có xác thực và chưa dùng SKU trong checkout live.

- Checkout CanBoSo: đã có module ghép ID danh mục vào SKU, tạo báo giá XTR theo tỷ lệ cấu hình và kiểm tra snapshot còn mới, giá và tồn trước pre-checkout. Kiểm thử xuyên suốt đến worker với adapter giả lập. Chưa bật checkout trong polling live, chưa kiểm thử với nhà cung cấp thật.

- Đã nối đường chạy LIVE_PURCHASE với CanBoSo, Stars và worker. Mặc định khóa bằng BWD_ENABLE_LIVE_PURCHASE=0. Chưa kích hoạt. Giá VND/Star cấu hình riêng, DB live riêng và cần khóa mã hóa riêng. Pre-checkout từ chối nếu snapshot cũ từ 15 giây trở lên. Chưa có đồng bộ nền và đối soát mua CanBoSo.

- LIVE_PURCHASE làm mới danh mục và xử lý giao hàng trên hai luồng nền riêng. Polling không gọi CanBoSo khi xem hoặc tạo hóa đơn; snapshot quá hạn chặn tạo hóa đơn và pre-checkout. Lỗi refresh thử lại sau 60 giây. Chưa kiểm thử giới hạn API trên dịch vụ thật.

- Đối soát CanBoSo đã có GET chính xác theo mã đã lưu và nhật ký trạng thái, không phát sinh mua/giao. Đơn chưa biết mã nhà cung cấp vẫn cần đối chiếu thủ công. Fixture đạt, chưa gọi API có xác thực thật.

- Telegram Admin có allowlist theo ID, quản lý ticket, kho mock và nhật ký thao tác. Đơn Stars đã gửi và chưa hoàn tiền đủ điều kiện mở bảo hành. Chưa có quản lý giá và chưa bật live.

- Quản lý giá CanBoSo qua Telegram admin theo toàn shop, loại hàng của nhà cung cấp hoặc SKU. Có nhật ký, ưu tiên SKU và so lại giá khi pre-checkout. Chưa có giá mặc định tùy biến cho hàng mock hay quản lý quy tắc qua web.

- Web admin có xem/lưu quy tắc giá, bảo vệ bằng đăng nhập và CSRF. Shop mock và API đại lý áp dụng giá mới cho đơn mới.

- Worker gửi thông báo nhập kho mock theo opt-in, mặc định tắt, có dedupe khi restart và trạng thái NEEDS_REVIEW. Đã kiểm thử transport giả lập. Chưa có thông báo nền cho danh mục CanBoSo live.

- Thông báo CanBoSo tạo từ snapshot tăng tồn, tách khỏi inbox mock. LIVE_RESTOCK_PUSH mặc định tắt. Đã kiểm thử giả lập, chưa gửi qua Telegram thật.

- Thêm backup/restore SQLite sang tệp mới và script khởi động PowerShell/sh. Kiểm thử backup với WAL, khôi phục đọc lại đơn và lỗi dữ liệu nguồn.

- Đã thêm chi tiết sản phẩm và giỏ lưu theo chủ sở hữu, hỗ trợ checkout từng sản phẩm. Chưa hỗ trợ gộp nhiều SKU vào một hóa đơn.

- Menu Ví hiển thị tối đa 10 giao dịch của chủ đơn theo chế độ, gồm trạng thái hoàn Stars. Không giữ số dư nạp. Menu API dẫn tới hợp đồng BWD và luồng liên hệ hỗ trợ cấp khóa.

- Bot đã có /categories, /category và tìm kiếm/phân trang trên cả mock và CanBoSo. Tài liệu luồng BWD phân biệt phần thiết kế với hành vi tham chiếu chưa quan sát.

- API đại lý mock đã có bước xác nhận và giao, kiểm tra quyền theo khóa, số tiền và xử lý gọi lặp. Không có giao dịch tiền thật qua API đại lý.

- Dashboard hiển thị 50 đơn mới, tách giá trị XTR và VND, cho biết tình trạng mua/giao/hoàn. Không render mã charge hoặc nội dung giao. Chưa có thao tác quản trị nhà cung cấp từ dashboard.

- Migration: bảng khách/ticket, đại lý, schema thông báo và nhật ký update đã chuyển sang runner có phiên bản. Fixture DB cũ xác nhận giữ nguyên đăng ký, inbox và trigger nhập hàng.

- Dashboard local tạo/cập nhật sản phẩm mock có xác thực, CSRF và nhật ký. Tăng kho dùng trigger thông báo hiện có. Ở chế độ live không cho sửa dữ liệu nhà cung cấp qua form này.

- Đã khảo sát trực tiếp Telegram Web: /start, menu Mua hàng, danh mục và chi tiết trước nhập số lượng. Chưa khảo sát xác nhận thanh toán, ví, lịch sử, bảo hành và đổi ngôn ngữ.

- Đã quan sát thêm các màn khách qua Telegram Web. BWD đã bổ sung phân trang lịch sử 10 đơn và số đơn trong hồ sơ. Chưa xuất Excel, chưa triển khai lựa chọn ngôn ngữ và chưa xác minh bước sau khi nhập số lượng.
- [x] Telegram activation: confirmed the new `@LHBAppPremiumAI_Bot` identity and set its VI/EN branding/commands through BotFather before the owner revoked its token. The old token is treated as invalid and is not used.
- [x] Add token-free Worker source for authenticated private `/start`, bounded updates, durable `update_id` dedupe, server-only greeting outbox, and no automatic retry after uncertain Telegram send.
- [x] Deploy Worker source through Cloudflare Git integration; verify ready deployment and MOCK/checkout-off status, plus 503 when Telegram webhook secret is absent.
- [x] Verify the Telegram migration on Supabase staging: tables, RLS, constraints, RPC definitions, and least-privilege grants. Do not rerun the non-idempotent migration.
- [x] Seed the supplier low-balance warning threshold to 200,000 VND without overriding an owner setting; warn only below the threshold. Default boundary and owner alert behavior are covered by regression tests.
- [x] Owner entered replacement `TELEGRAM_BOT_TOKEN` and separate `TELEGRAM_WEBHOOK_SECRET` in the encrypted Production Worker secret store; values were not read or logged.
- [x] `TELEGRAM_START_VERIFIED` PASS for the narrow staging `/start` greeting path: fresh Telegram Web message at 21:26 received a new bot-authored greeting at 21:27; read-only staging aggregate showed 20 receipts and 20 `sent` outbox rows with timestamps matching that interval. Active Worker `b38d5751` serves 100% traffic from source commit `9b92872c3b12d2d7f8e54c36fc99889360bbcdeb`. This supersedes the earlier no-response checkpoint; see `reports/V10_TELEGRAM_ACTIVATION.md`. Other bot commands remain separate gates.
- [x] Reproduced the current SePay 503 safely: unauthenticated fake `POST /webhooks/sepay` returns `503 webhook_disabled`, while `/api/config` reports `PAYMENT_MODE=MOCK`, checkout/payments disabled. This is the intentional mode guard in `handleSePay`, not a Telegram incident. Do not switch to SANDBOX until the SePay test webhook/HMAC setup is verified.
- [x] Confirmed staging Telegram credential entries exist only as encrypted Cloudflare values without reading them; the new `/start` delivery verifies the current bot token and webhook path were usable for that interaction. Cloudflare Logs were temporarily enabled without invocation details or persistence for sanitized diagnosis, then turned off. No current Cloudflare invocation trace or fresh `getWebhookInfo` data was captured in this check.
- [x] Source already includes sanitized Cron entry, task outcomes, webhook setup/getMe/getWebhookInfo, and Telegram send outcomes; `worker.test.mjs` covers schedule diagnostics and secret-safe output. No extra diagnostics code was needed for this checkpoint.
- [x] Add distinct non-privileged `/admin` and `/language` status handlers through a service-role-only RPC; local E2E and staging migration/permission checks pass. Live verification after the new Worker deploy remains pending.
- [ ] Establish owner numeric ID through a protected private interaction before enabling admin operations. Do not infer it from `@Lehoaibao09`.
- [ ] Port and verify catalog/search, product detail, cart, orders, wallet, warranty, support, VI/EN menus, owner/admin, and Telegram Stars XTR flows. The existing Python bot remains separate.
- [ ] Confirm owner numeric Telegram ID from a verified private update before enabling any admin action; never authorize by username.
- [x] Regression checkpoint: Python 438/438; Worker 30/30, syntax checks, PostgreSQL 16 E2E/backup/admin harness 1/1, migration contracts previously 11/11. CI run [48760734773](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48760734773) passed for source commit `c33d5f2926bf37063427fac79bf035141e604fe7`; Cloudflare deployed the same commit as Ready version `0b02ae56`.

## V10.7 — Admin-only phase one continuation (2026-12-12)

- [x] Keep work on `main`; preserve the separate website branch and avoid importing customer storefront bundle into this checkpoint.
- [x] Add isolated `/admin` assets based on the approved V2.4.2 Command Center styling/navigation; use only same-origin Worker APIs; no browser localStorage auth/data or client secrets.
- [x] Add Telegram Login Widget verification, owner allowlist enforcement, short-lived signed HttpOnly cookie, same-origin mutation guard, restrictive CSP and fail-closed API routing.
- [x] Add shared catalog/category/dashboard/order RPC source plus create/edit/publish/hide operations, 13% supplier markup default and idempotent mutation records.
- [x] Add PostgreSQL 16 fixture integration for Admin category/product APIs, replay safety, lifecycle, ledger summary and shared catalog visibility.
- [x] Apply reviewed V10.7 migrations on authorized staging; verify schema, RLS and grants; deploy exact Worker SHA and verify `/admin` over HTTPS. Manual-service migration `20261212000200` has RPC permission proof and the Worker is live at 100%.
- [x] Register the staging Worker domain with BotFather `/setdomain` for `@LHBAppPremiumAI_Bot`; owner completed the Telegram Login Widget flow and reached the authenticated dashboard after the CSS hidden-state fix. Authenticated overview and read-only inventory returned/rendered successfully; other protected actions remain open.
- [ ] Reopen and pass `TELEGRAM_START_VERIFIED` only after a fresh owner-sent `/start` yields a bot-authored message. Current owner report says no reply; older success is not current evidence.
- [x] Add owner-only Admin manual-service queue and idempotent state transitions; local PostgreSQL fixture verifies redacted reads, state consistency, replay/conflict behavior, no supplier call, and no automatic refund. Staging migration and Worker deployment are verified; live authenticated UI action test remains open.
- [x] Add a read-only product audit panel over existing lifecycle audit records; PostgreSQL integration verifies owner gating, a 200-entry bound, event visibility, and redaction. Staging migration permission postflight passed; Worker `d6f462e3` is live at 100%; unauthenticated endpoint returns 401. Owner-authenticated UI acceptance remains open.
- [x] Add and deploy a read-only `LOCAL_INVENTORY` count panel over the shared catalog; exclude delivery payloads and supplier mappings. PostgreSQL fixture verifies on-hand/reserved/available counts. Exact source SHA `679b45940630cfbdc3aed30d95549dab28574e3c`; CI run `48850298538` passed; Cloudflare deployment row `71911107` is Ready at 100% traffic. Unauthenticated API access returns 401. Owner-authenticated UI acceptance and all stock writes remain open.
- [ ] Implement remaining Admin flows: customer, warranty, notifications, owner refund/compensation, financial/audit detail, HitMeow read-only sync/balance; inventory import/adjustment requires a separately designed and tested atomic ledger.
- [ ] Continue V10 Telegram functions (catalog/search/details, history, warranty/support, VI/EN preferences/admin and safe purchase/delivery mock acceptance) after runtime gate.
- [ ] Preserve P2/parity denominator and record cloud/live blockers without claiming mock tests as live verification.

## V10.9 checkpoint — 2026-12-12

- [x] Verified connected `supabase-lhb-staging` points to project `oniqwumjmixxfqxfkylj`; the previously approved inline menu migration is present. Staging remains `MOCK`, checkout disabled, and RLS enabled on the inspected `web_store_*` tables.
- [x] Added a Telegram MOCK cart source slice: private-chat callbacks for view/add/remove/clear, server-side stock/quantity checks, a 10-item bound, 7-day expiry, advisory locking, replay protection, and durable responses. It does not create orders, reserve stock, collect payment, or call a supplier.
- [x] Added an owner-session-only Admin Financial Ledger read view: service RPC only, newest 100 rows, no ledger metadata, idempotency keys, customer PII, or delivery payloads.
- [x] Local verification: Worker tests 48/48; PostgreSQL 16 integration 1/1; syntax and diff checks pass. The PostgreSQL test uses disposable local fixtures and fake webhook signing only.
- [ ] New migrations `20261212000500_telegram_mock_cart.sql` and `20261212000600_admin_financial_ledger_read.sql` are local-only and not yet applied to staging. Apply only with a compatible Worker release ready; otherwise the older Worker may display an unsupported cart button.
- [ ] Cloudflare deployment/version/traffic and fresh Telegram menu replies remain unverified in this session. Wrangler, Cloudflare token, dashboard/log connector are unavailable. Do not report `TELEGRAM_MENU_VERIFIED` or Admin live acceptance as PASS.
- [ ] SePay MCP is read-only; this does not verify Test Mode API authentication or complete the 7/8 API setup checklist. No sandbox key was read or used.

## V11 Task 13 — SePay OCB sandbox backend — 2026-12-12

- [x] Used the connected SePay MCP only for official developer documentation. Confirmed sandbox v2 auth/check endpoint, OCB Test Mode VA contract, VietQR receiver requirement, and webhook HMAC/timestamp contract. The dashboard API key remains masked; no key or HMAC was read.
- [x] Corrected OCB VietQR generation to use the OCB Test Mode virtual account rather than the numeric root account; malformed VA fails closed. Payment mode remains MOCK and checkout disabled.
- [x] Verification: Python SePay suite 13/13, Worker 51/51, `npm run check`, isolated PostgreSQL 16 Worker-to-DB E2E 1/1; `git diff --check` passed. The integration uses only fake OCB VA, fake HMAC and mock fulfillment.
- [x] Source commit `9f0d8ee845606e0c9506f3ec2049ab15b16c0192` is pushed and matches `origin/main`; exact-SHA GitHub Actions [48925725188](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48925725188) passed.
- [ ] Sandbox API authentication, transaction query, actual SePay Test Mode webhook/HMAC, and dashboard checklist step 8 remain NOT VERIFIED. No reviewed API adapter or encrypted token field exists; do not paste the existing key into chat, logs, plaintext config or GitHub. See [Task 13 report](reports/V11_TASK13_SEPAY_OCB_SANDBOX.md).
- Task 14 is recorded below. No live payment, production change, cloud deploy or secret mutation was performed in Task 13.

## V11 Task 14 — Security, cloud reliability and backup — 2026-12-12

- [x] Reviewed Worker/Admin security controls, webhook validation, authorization, CORS/CSRF, SQL/RPC access, public data exposure and retry/idempotency paths. Supabase staging advisor returned no critical/warning issues; read-only catalog inspection found RLS on all public tables, no browser-role direct table reads and no browser-role execution of public security-definer RPCs.
- [x] Local isolated PostgreSQL 16 backup/restore fixture passed 1/1, preserving checkout-off, order/ledger state and single delivery after restore. No backup artifact was retained.
- [x] Added security/cloud reliability and backup/restore reports, and a bilingual retention decision matrix to the Terms/Privacy draft. The draft remains unapproved and unpublished.
- [x] Documentation checkpoint `4e107d63676e3f9f2873bc9efadf8bb196e770d2` was pushed to `main`; exact-SHA GitHub Actions run [48927414075](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48927414075) passed Python, Worker, `npm run check`, and PostgreSQL mock jobs.
- [ ] BLOCKED: Wrangler auth expired, preventing verification of active Worker version, traffic, runtime logs, health, or rollback target. Supabase Free has no automated backup; cloud restore/offsite schedule remains unconfigured. Owner/counsel retention and policy decisions remain open. See [security report](reports/V11_TASK14_SECURITY_CLOUD_RELIABILITY.md) and [backup report](reports/V11_TASK14_BACKUP_RESTORE.md).
- [ ] No cloud mutation, migration, deploy, payment, purchase, refund, or checkout enablement.

## V11 Task 15 — final acceptance and morning handoff — 2026-12-12

- [x] Reconciled the 15 requested final gates and kept blockers inside the denominator. Final gate register: **2 scoped PASS / 15 (13.3%)**, 13 not passed. Task checkpoints: Task 01 VERIFIED; 14 checkpoints are not fully accepted.
- [x] Latest exact-SHA source regression at `6c8f6bbd03a5e45d7e4b335d5e1e02ef4e201a1b`, run [48931671511](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931671511): Python 456/456, Worker 51/51, PostgreSQL integration 1/1 (**508 total; 0 failures**). `npm run check` passed in CI. The separate Playwright static Admin layout check at 430×932, 768×1024 and 1440×900 found no document/body horizontal overflow, but login/API were not authenticated.
- [x] Added final acceptance, morning summary and current owner actions. Updated GOAL, HANDOFF, progress register and Admin/Hybrid/Website source contracts.
- [ ] NOT PASSED: current Cloudflare deployment/traffic, fresh Telegram replies, authenticated Admin staging, HitMeow account/key linkage, official Stars sandbox, SePay OCB sandbox, cloud backup and legal/privacy approval remain unverified or incomplete. Keep checkout MOCK and disabled; production is not ready.
- Reports: [Final Acceptance](reports/V11_FINAL_ACCEPTANCE.md), [Morning Summary](reports/V11_MORNING_SUMMARY.md), [Owner Actions](reports/OWNER_ACTION_REQUIRED.md).

Feature checkpoint: `56ae9d41a6b4ea42c2138c93139acf014c611545` is pushed to `main`; `origin/main` matches. GitHub Actions run [48882657360](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48882657360) passed for this SHA. See [V10.9 checkpoint report](reports/V10_9_CHECKPOINT.md) for local test results and the remaining staging/live gates.
## V11.0 Task 01 — overnight orchestration checkpoint — 2026-12-12

- [x] Confirmed `main`, local HEAD and `origin/main` at `5035c24f9d3beffed8630f6cb7c7f69b551efa5b`; preserved untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`.
- [x] Confirmed the approved inline store menu migration is already present; did not rerun it.
- [x] Applied the locally tested MOCK cart and read-only financial-ledger migrations to the verified staging Supabase project. Postflight confirms RLS and `service_role`-only RPC access; MOCK remains on and checkout remains disabled.
- [x] Verified the public staging Admin JavaScript asset matches the current source asset byte-for-byte; unauthenticated Admin ledger and Telegram webhook probes fail closed with HTTP 401.
- [x] Committed the V11 orchestration register as `70fa8d8544ebe23c808b0519829c447a4a764c71`; fetched `origin/main` matched and exact-SHA GitHub Actions run `48884877755` passed.
- [x] Added the independent review/CI checkpoint in `8dcb4c0b2d5fc0cb68ca860dd221ce5a51de483e`; remote matched and exact-SHA run `48885318395` passed. Reviewer found no SQL/grant issue; active Worker traffic remains a P1 verification gap.
- [x] Latest handoff update is `4861fa862972107f9f8c1cfba3ce15c8734aeb78`; pushed, remote-matched, and exact-SHA Actions run `48885597408` passed.
- [ ] Cloudflare active Worker version/traffic split and fresh live Telegram replies remain unverified; see [V11 overnight progress](reports/V11_OVERNIGHT_PROGRESS.md).
- [x] Later owner messages supplied Tasks 02–15; this earlier “not specified” status is superseded by the task-specific sections and current [V11 progress register](reports/V11_OVERNIGHT_PROGRESS.md).

## V11.0 Task 02 — Telegram runtime and cloud deployment — 2026-12-12

- [x] Supabase staging migration history checked read-only. `telegram_inline_store_menu` is recorded as version `20261211211202`; this corresponds to source file `supabase/migrations/20261212000400_telegram_inline_store_menu.sql`. Cart (`20261211215818`) and admin ledger (`20261211215838`) are also present. No migration was rerun.
- [x] Worker unit tests: 48/48 passed; `npm run check` passed; PostgreSQL 16 integration: 1/1 passed. Integration used local fixture data, fake webhook HMAC and mock fulfillment; it is not evidence of a live Telegram reply.
- [x] Source review confirms webhook authentication remains required, valid updates are queued durably, immediate dispatch is scheduled with `ctx.waitUntil`, and the every-minute Cron path performs stale-outbox review, webhook reconciliation and retry dispatch. Runtime exceptions/statuses are logged without secrets. No source defect was established by available live evidence.
- [x] Receipt/outbox aggregate on staging: 55 Telegram receipts, 55 sent outbox rows, 0 pending/sending/review at query time. This historical aggregate does not establish current webhook traffic or successful responses to messages sent now.
- [x] GitHub Actions for current SHA `3945fa9e21070204eac5ebc88da40770bf563c36` completed successfully: run [48885924519](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48885924519). Earlier feature-source CI runs for `0c06a32...` and `56ae9d4...` also completed successfully. Local `HEAD` matches fetched `origin/main` at `3945fa9e21070204eac5ebc88da40770bf563c36`.
- [ ] Cloudflare deployment version/Ready state, active version, allocation percentage and observed request counts cannot be inspected with the available session capabilities. Public asset/config and unauthenticated 401 probes do not identify the Worker version. Wrangler/API token and Cloudflare control-plane connector are unavailable. No deployment was attempted without a supported deployment path.
- [ ] Telegram `getWebhookInfo`, pending updates, current webhook errors, live receipts/outbox progression, and fresh bot-authored replies to `/start`, `/menu`, `/products`, `/search`, `/admin`, `/language` remain unverified. The Telegram browser window was inaccessible/minimized and cannot be safely operated in this session; no commands were sent blindly.
- [ ] `TELEGRAM_RUNTIME_VERIFIED` remains BLOCKED. Root cause of current no-response/slow/503 reports is undetermined; version traffic allocation is a plausible hypothesis only, not an observed finding. Keep Cron recovery and webhook authentication unchanged.
- No code change was needed based on evidence gathered; this checkpoint records verified status and limitations. Checkout, payments, supplier purchases and live transactions remain disabled.

## V11.0 Task 03 — Telegram customer interface — 2026-12-12

- [x] Add branded VI-default home menu with products, featured, categories, search, cart, language and direct support actions.
- [x] Add server-backed product/category/featured lists with six-item pagination, product detail, price, stock and duration.
- [x] Add private MOCK cart quantity controls with stock/max-10 validation, remove-to-zero, home/browse navigation and replay protection; no order or payment is created.
- [x] Add VI/EN preference selection and saved-preference lookup inside screen/cart/search RPCs.
- [x] Document safe dependencies for account/order/tracking, warranty, new-stock alerts and search-result pagination. No dead placeholder buttons were added.
- [x] Worker 49/49, `npm run check`, and PostgreSQL 16 integration 1/1 pass. The integration includes fake Telegram delivery/keyboard payloads and local MOCK fixtures only.
- [x] Applied additive migration `20261212000700_telegram_customer_store_navigation.sql` once to staging; history version `20261211225634`. Postflight confirms new RPCs exist, anon/authenticated execution is denied, service-role execution is granted, RLS remains enabled for private preference/pending tables, and checkout stays disabled in MOCK mode.
- [x] Commit `f654ce7a16a52038c5600e76a12e375c2de9d5f0` pushed to `main`; fetched `origin/main` matched. Exact-SHA GitHub Actions run [48893940163](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48893940163) passed.
- [ ] Deploy Worker staging and verify active traffic allocation. No Wrangler executable or Cloudflare API token/control-plane tool is available in this session.
- [ ] Test new buttons on `@LHBAppPremiumAI_Bot` and capture actual bot replies; local fixture tests are not live acceptance.
- [ ] Mark Task 03 VERIFIED only after deployment and real Telegram button replies pass. Until then `TELEGRAM_RUNTIME_VERIFIED` remains BLOCKED.

Report: [reports/TELEGRAM_CUSTOMER_INTERFACE.md](reports/TELEGRAM_CUSTOMER_INTERFACE.md). Progress: [reports/V11_OVERNIGHT_PROGRESS.md](reports/V11_OVERNIGHT_PROGRESS.md).

## V11.0 Task 05 — cart, customers and order management — 2026-12-12

- [x] Reuse Telegram cart, shared web-store order tables, receipt/outbox and Cron; add private customer mapping, server-priced mock checkout, limited-use test coupons, history/detail/cancel and automatic expiration.
- [x] Preserve source snapshots for `SUPPLIER_API`, `MANUAL_SERVICE`, and `LOCAL_INVENTORY`; check available mock inventory for local-stock products. No supplier call, payment intent, QR, fulfillment job or live transaction is created.
- [x] Worker 49/49, `npm run check`, PostgreSQL 16 Worker integration 1/1. Details and limitations: [Task 05 report](reports/V11_TASK05_CART_CUSTOMERS_ORDERS.md).
- [x] Applied staging migration once after local verification. Recorded migration version `20261211234906`; postflight confirms staging remains `MOCK` / checkout disabled, service-role-only RPCs, RLS, and preservation of existing manual-service order states.
- [ ] Cloudflare Worker deployment/active traffic and actual Telegram interaction are not verified; do not mark runtime acceptance as live.
- [ ] Variant/duration selection has no validated catalog/cart-line schema yet; coupon Admin UI and automatic-expiry Telegram notice are not implemented.
- Historical note superseded: Task 06 criteria were later supplied and its current partial status is recorded in the V11 progress register and `reports/V11_TASK06_TELEGRAM_STARS.md`.

## V11.0 Task 10 — Telegram Admin

- [ ] Complete conversational product/category create and edit forms and remaining owner workflows (customer, transaction, warranty, refund/credit, notices, supplier status and inventory mutation); do not add placeholder buttons.
- [x] Pass PostgreSQL integration for migration `20261212030000_telegram_admin_control_center.sql`, apply it once to authorized MOCK staging (recorded version `20261212023617`), and verify RLS/RPC grants.
- [ ] Deploy the Worker to staging and verify active version/traffic, then test `/admin` and callbacks in the real bot. Wrangler authorization is expired.
- [ ] Keep live Telegram runtime acceptance separate; local tests do not prove fresh bot replies.

Source commit `959438bb05e343b6ce57d620775fc4313a4995d0` is pushed and remote-matched; exact-SHA Actions run [48920404531](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48920404531) passed. Details: [Task 10 report](reports/V11_TASK10_TELEGRAM_ADMIN.md). Task 11 follow-up is recorded below.

## V11.0 Task 11 — Approved Admin Command Center integration

- [x] Inspect the owner ZIP and existing main assets; avoid duplicate imports/backend. The ZIP Admin page shares its app bundle with customer pages and mock `seed.js`/`hybrid.js`; direct import is not safe for authenticated Admin.
- [x] Improve the existing Admin mobile navigation to a left-opening vertical drawer at 430px, with keyboard focus, Escape close and internal table scrolling; verify responsive widths at 430px, 768px and 1440px. Correct logout behavior when the server request fails.
- [x] Verify local Admin/Telegram shared catalog scenarios through the existing PostgreSQL Worker integration; verify Admin auth/session/RPC protections through Worker/PostgreSQL tests.
- [x] Run Worker 51/51, `npm run check`, PostgreSQL 16 integration 1/1, Admin JS syntax check, `git diff --check`, and local Playwright fixture navigation/responsive checks.
- [ ] Import the approved V2.4.2 Admin presentation without its customer website or mock runtime; restore exact accepted chart/animation/layout parity.
- [ ] Implement the missing customer, transaction, supplier, warranty, inventory-write, notification, settings, full audit and profit APIs/RPCs, then connect only those panels to real staging backend.
- [ ] Deploy to protected staging after Cloudflare authorization is restored; verify active traffic and authenticated owner UI at 430×932. No live login or deploy was possible in this checkpoint.

Details and evidence limits: [Task 11 report](reports/V11_TASK11_ADMIN_INTEGRATION.md). Task 11 remains PARTIAL; Task 12 criteria have not yet been supplied. No Task 12 acceptance has been inferred.

## V12.4 checkpoint

V12.4 acceptance is open. See [the 15 acceptance gates](/reports/V12_FINAL_ACCEPTANCE.md), [integration checkpoint](/reports/V12_FINAL_SUMMARY.md), and [owner actions](/reports/V12_OWNER_ACTION_CHECKLIST.md).
