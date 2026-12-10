# V10 Cloud staging and OCB status

Updated: 2026-12-11 (Asia/Bangkok)
Base: `f0d97a82140c44aabea1a87393fb2477c8d23e9b` (`main` = `origin/main` at start of this work).

## Current result

The source now contains a separate, disabled-by-default storefront boundary for Cloudflare Workers and a Supabase PostgreSQL mock schema. This is source and local fixture evidence only. The Worker has not been deployed, the migration has not been applied to the cloud database, and no SePay Test Mode event has passed through a public staging runtime. A source review found and fixed a Worker product query selecting stale stock column names; a regression assertion now pins the request to the migration schema. Do not treat the storefront as open for sales.

The authenticated Supabase dashboard now shows the newly created LHBAppPremiumAI project in **Healthy** status. It has no applied migrations and no backups. The Cloudflare Workers & Pages dashboard shows **no projects** and 0 of 100,000 free requests used on the observed UTC day. The static upload flow is available but no files have been uploaded. No webhook, project secret, database secret, GitHub integration, or production setting was changed.

## Acceptance gates

| Gate | State | Evidence / limit |
|---|---|---|
| `CLOUDFLARE_WORKER_DEPLOYED` | BLOCKED | Worker source and `wrangler.toml` exist; dashboard still has no Worker. Wrangler is not installed, and no deployment credential or repo integration is configured. |
| `SUPABASE_DATABASE_VERIFIED` | PARTIAL | The project dashboard reports Healthy. Migration source and contract tests exist; PostgreSQL has not executed the migration. |
| `DYNAMIC_VIETQR_VERIFIED` | BLOCKED | No local QR encoder is present. Payment-code prefix and sandbox OCB VA/credentials have not been confirmed. Checkout remains disabled in both Worker config and database defaults. |
| `SEPAY_WEBHOOK_CONFIGURED` | BLOCKED | No public Worker URL and no Test Mode webhook exist. |
| `TERMS_CONSENT_AUDIT_TRAIL` | PASS (source/contract only) | Checkout requires an affirmative checkbox, current terms version and HTTPS terms URL; accepted version and timestamp are stored per order. SQL has not run in PostgreSQL. |
| `WEBHOOK_AUTHENTICATION_VERIFIED` | PASS (local fixture only) | Worker HMAC, timestamp window, strict transaction time, exact account/VA comparison, AES-GCM payload handling, and bounded request streaming pass Node fixture tests. This is not a SePay delivery. |
| `SEPAY_SANDBOX_END_TO_END_PASS` | NOT RUN | No SePay Test Mode webhook, sandbox event, or public endpoint has been used. |
| `FINANCIAL_LEDGER_VERIFIED` | PARTIAL (source tests) | Migration defines an append-only VND ledger and a single payment transition; contract tests pass, but the SQL has not run on PostgreSQL. |
| `STOREFRONT_STAGING_DEPLOYED` | BLOCKED | VI/EN responsive storefront and supplied logo exist locally. No public URL is deployed. |
| `HITMEOW_MOCK_FULFILLMENT_PASS` | PARTIAL (source only) | SQL includes mock inventory, at-most-once fulfillment jobs and cost entries. Runtime DB/Worker flow has not been exercised. |
| `TELEGRAM_BOT_VERIFIED` | BLOCKED | No bot token was entered and no bot was activated. Telegram digital goods remain on Stars. |
| `ADMIN_DASHBOARD_VERIFIED` | BLOCKED | The external storefront has no owner-authenticated payment review UI. Existing Telegram Admin/Dashboard modules are separate. |
| `FINAL_REGRESSION_PASS` | PASS (offline/source) | Full Python regression 432/432 in 248.816 s; Worker Node tests 15/15; Storefront + SQL source tests 13/13; Node syntax checks and `git diff --check` pass. No PostgreSQL or deployed Worker was exercised. |
| `FREE_TIER_COST_VERIFIED` | PARTIAL | Cloudflare dashboard showed the free daily request allowance and Supabase project is newly created; SePay's Free quota can incur overage and OCB/VA-specific charges were not confirmed. Zero monthly cost is not proven. |
| `PRODUCTION_READY` | NO | Checkout is locked; no live bank event, supplier purchase, refund, sales opening, or production deployment occurred. |

## Source delivered in this slice

- `cloudflare/storefront/`: responsive VI/EN catalog/cart/order tracking/support/terms shell; affirmative current-terms checkbox; local logo asset; no remote QR renderer.
- `cloudflare/worker/src/index.mjs`: bounded HTTP API, HMAC webhook verification, exact OCB and VA comparison, no plaintext account/VA sent to Supabase, encrypted payload persistence, retry-safe order creation and MOCK-only scheduled fulfillment/expiry.
- `cloudflare/worker/wrangler.toml`: Workers Assets binding and one-minute scheduled task, defaults `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`.
- `supabase/migrations/20261211000100_web_store_mock_sandbox.sql`: separate mock storefront tables, RLS/revokes, idempotent order/payment RPCs, per-order terms consent audit, append-only ledger, encrypted events, mock inventory and fulfillment. It accepts an authenticated on-time transfer after a delayed webhook only if the expired order's stock can be reserved again; otherwise it records review and does not fulfill.
- `test_storefront_source.py`, `test_supabase_migration.py`, and `cloudflare/worker/test/worker.test.mjs`: local contract and handler tests. These do not execute PostgreSQL functions or a live Cloudflare Worker.

## Remaining owner / provider gates

1. Configure a **dedicated SePay Test Mode** OCB account/VA, webhook secret, and exact payment-code prefix. Do not reuse the live OCB account in the sandbox or route sandbox events into any live database.
2. Confirm any OCB VA fee and SePay overage exposure; the free-plan label alone does not guarantee 0 VND per month.
3. Approve a local QR encoder dependency or another non-third-party QR rendering method. Until it is implemented and verified, no order QR or checkout is enabled.
4. Configure customer terms/privacy text and the dedicated staging database connection through owner-controlled secret fields. The Worker service-role key, HMAC secret, encryption key, OCB identifiers, and payment prefix are not in source or chat.
5. Deploy the reviewed Worker and storefront to a public staging URL, apply the migration to the dedicated staging database, then run SePay Test Mode and the complete order → ledger → mock fulfillment → order lookup path, including duplicates, delayed delivery, wrong account/VA, amount mismatch, expiry, DB failure, and mock inventory shortage.
6. Add an owner-authenticated payment exception/reconciliation dashboard before checkout is enabled.

Until those gates pass, the acceptance status remains **source/mock ready, cloud/provider staging pending**. No stage is represented as live verified.
