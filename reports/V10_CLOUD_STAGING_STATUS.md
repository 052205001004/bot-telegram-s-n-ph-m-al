# V10 Cloud staging and OCB status

Updated: 2026-12-11 (Asia/Bangkok)
Source base at kickoff: `45f04deebd5fb85079f29e2fd98294e6b1ed1a77` (`main` = `origin/main`). All measurements below are source/mock unless explicitly labelled cloud dashboard.

## Current result

The source now contains a separate, disabled-by-default storefront boundary for Cloudflare Workers and a Supabase PostgreSQL mock schema. This is source and local fixture evidence only. The Worker has not been deployed, the migration has not been applied to the cloud database, and no SePay Test Mode event has passed through a public staging runtime. A source review found and fixed a Worker product query selecting stale stock column names; a regression assertion now pins the request to the migration schema. Do not treat the storefront as open for sales.

The authenticated Supabase dashboard shows project `dncznikfkuqdbtgmdmer` (LHBAppPremiumAI) in **Healthy** status, region Mumbai (`ap-south-1`), with no applied migrations and no backups. The default dashboard branch is labelled production; it is not a separate staging branch. The Cloudflare Workers & Pages dashboard still shows **no projects**. The upload flow is available but no files have been uploaded. No webhook, project secret, database secret, GitHub integration, or production setting was changed. Checkout remains disabled by source and database defaults.

## Acceptance gates

| Gate | State | Evidence / limit |
|---|---|---|
| `CLOUDFLARE_WORKER_DEPLOYED` | BLOCKED | Worker source and `wrangler.toml` exist; dashboard still has no Worker. Wrangler dry-run was attempted via npm but CLI resolution stalled and was stopped. No deploy occurred. |
| `SUPABASE_DATABASE_VERIFIED` | PARTIAL | The project dashboard reports Healthy. Migration source and contract tests exist; PostgreSQL has not executed the migration. |
| `DYNAMIC_VIETQR_VERIFIED` | PARTIAL (mock) | Added pinned MIT `vietqr@1.2.0` local PNG generation. Node tests verify an OCB BIN 970448 fixture, amount and bounded transfer reference. No dedicated sandbox OCB account/VA or prefix is configured, and no real bank app scanned it. Checkout remains disabled. |
| `SEPAY_WEBHOOK_CONFIGURED` | BLOCKED | No public Worker URL and no Test Mode webhook exist. |
| `TERMS_CONSENT_AUDIT_TRAIL` | PASS (source/contract only) | Checkout requires an affirmative checkbox, current terms version and HTTPS terms URL; accepted version and timestamp are stored per order. SQL has not run in PostgreSQL. |
| `WEBHOOK_AUTHENTICATION_VERIFIED` | PASS (local fixture only) | Worker HMAC, timestamp window, strict transaction time, exact account/VA comparison, AES-GCM payload handling, and bounded request streaming pass Node fixture tests. This is not a SePay delivery. |
| `SEPAY_SANDBOX_END_TO_END_PASS` | NOT RUN | No SePay Test Mode webhook, sandbox event, or public endpoint has been used. |
| `FINANCIAL_LEDGER_VERIFIED` | PARTIAL (source tests) | Migration defines an append-only VND ledger and a single payment transition; contract tests pass, but the SQL has not run on PostgreSQL. |
| `STOREFRONT_STAGING_DEPLOYED` | BLOCKED | VI/EN responsive storefront and supplied logo exist locally. No public URL is deployed. |
| `HITMEOW_MOCK_FULFILLMENT_PASS` | PARTIAL (source only) | SQL includes mock inventory, at-most-once fulfillment jobs and cost entries. Runtime DB/Worker flow has not been exercised. |
| `TELEGRAM_BOT_VERIFIED` | BLOCKED | No bot token was entered and no bot was activated. Telegram digital goods remain on Stars. |
| `ADMIN_DASHBOARD_VERIFIED` | BLOCKED | The external storefront has no owner-authenticated payment review UI. Existing Telegram Admin/Dashboard modules are separate. |
| `FINAL_REGRESSION_PASS` | PASS (source) | This continuation: Python 432/432 in 96.838 s; Worker 18/18; Storefront + SQL source tests 13/13; production dependency audit 0 vulnerabilities. No PostgreSQL or deployed Worker was exercised. |
| `FREE_TIER_COST_VERIFIED` | PARTIAL | Cloudflare dashboard showed the free daily request allowance and Supabase project is newly created; SePay's Free quota can incur overage and OCB/VA-specific charges were not confirmed. Zero monthly cost is not proven. |
| `PRODUCTION_READY` | NO | Checkout is locked; no live bank event, supplier purchase, refund, sales opening, or production deployment occurred. |

## Source delivered in this slice

- `cloudflare/storefront/`: responsive VI/EN catalog/cart/order tracking/support/terms shell; affirmative current-terms checkbox; local logo asset; no remote QR renderer.
- `cloudflare/worker/src/index.mjs`: bounded HTTP API, HMAC webhook verification, exact OCB and VA comparison, no plaintext account/VA sent to Supabase, encrypted payload persistence, retry-safe order creation, locally rendered VietQR PNG and MOCK-only scheduled fulfillment/expiry. The QR receiver is configured separately and must match the OCB webhook account.
- `cloudflare/worker/wrangler.toml`: Workers Assets binding and one-minute scheduled task, defaults `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`.
- `supabase/migrations/20261211000100_web_store_mock_sandbox.sql`: separate mock storefront tables, RLS/revokes, idempotent order/payment RPCs, per-order terms consent audit, append-only ledger, encrypted events, mock inventory and fulfillment. It accepts an authenticated on-time transfer after a delayed webhook only if the expired order's stock can be reserved again; otherwise it records review and does not fulfill.
- `cloudflare/worker/package.json` pins `vietqr@1.2.0` (MIT); npm audit found 0 vulnerabilities in production dependencies. `test_storefront_source.py`, `test_supabase_migration.py`, and `cloudflare/worker/test/worker.test.mjs` cover local contracts and handlers. They do not execute PostgreSQL functions or a live Cloudflare Worker.

## Remaining owner / provider gates

1. Configure a **dedicated SePay Test Mode** OCB account/VA, webhook secret, and exact payment-code prefix. Do not reuse the live OCB account in the sandbox or route sandbox events into any live database.
2. Confirm any OCB VA fee and SePay overage exposure; the free-plan label alone does not guarantee 0 VND per month.
3. Configure a dedicated, non-live OCB sandbox receiver account/VA and SePay Test Mode credentials, then verify the generated QR with the bank/test provider. The QR encoder is implemented locally; the owner-provided live OCB account image was not reused.
4. Apply `supabase/migrations/20261211000100_web_store_mock_sandbox.sql` to the empty Supabase project through the SQL Editor or an authenticated Supabase CLI session. The migration only creates MOCK tables and leaves checkout disabled. This deployment attempt could not paste the migration through the browser tool, so no migration was executed. Configure customer terms/privacy text and the dedicated staging database connection through owner-controlled secret fields. The Worker service-role key, HMAC secret, encryption key, OCB identifiers, and payment prefix are not in source or chat.
5. Install/authenticate Wrangler, deploy the reviewed Worker and storefront to a public staging URL, then run SePay Test Mode and the complete order → ledger → mock fulfillment → order lookup path, including duplicates, delayed delivery, wrong account/VA, amount mismatch, expiry, DB failure, and mock inventory shortage.
6. Add an owner-authenticated payment exception/reconciliation dashboard before checkout is enabled.

Until those gates pass, the acceptance status remains **source/mock ready, cloud/provider staging pending**. The SQL Editor tab remains open on the correct project. Local QR integration is mock-tested only. No claim of runtime deployment or live payment is made. No stage is represented as live verified.
