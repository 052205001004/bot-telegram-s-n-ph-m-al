# V10 Cloud staging and OCB status

Updated: 2026-12-11 (Asia/Bangkok)
Source base at kickoff: `45f04deebd5fb85079f29e2fd98294e6b1ed1a77` (`main` = `origin/main`). All measurements below are source/mock unless explicitly labelled cloud dashboard.

## Current result

The source now contains a separate, disabled-by-default storefront boundary for Cloudflare Workers and a Supabase PostgreSQL mock schema. The migration has also been executed against an isolated disposable PostgreSQL 16 database using Supabase role stubs. This is local database runtime evidence, not evidence from the Supabase cloud project. The Worker has not been deployed, the migration has not been applied to the cloud database, and no SePay Test Mode event has passed through a public staging runtime. A source review found and fixed a Worker product query selecting stale stock column names; a regression assertion now pins the request to the migration schema. Do not treat the storefront as open for sales.

The authenticated Supabase dashboard shows project `dncznikfkuqdbtgmdmer` (LHBAppPremiumAI) in **Healthy** status, region Mumbai (`ap-south-1`), with no applied migrations and no backups. The default dashboard branch is labelled production; it is not a separate staging branch. The Cloudflare Workers & Pages dashboard still shows **no projects**. The upload flow is available but no files have been uploaded. No webhook, project secret, database secret, GitHub integration, or production setting was changed. Checkout remains disabled by source and database defaults.

## Acceptance gates

| Gate | State | Evidence / limit |
|---|---|---|
| `CLOUDFLARE_WORKER_DEPLOYED` | BLOCKED | Worker source and `wrangler.toml` exist; dashboard still has no Worker. Wrangler dry-run was attempted via npm but CLI resolution stalled and was stopped. No deploy occurred. |
| `SUPABASE_DATABASE_VERIFIED` | PARTIAL | The migration and order/payment/replay/rollback/fulfillment path pass on disposable local PostgreSQL 16. The cloud project dashboard reports Healthy, but its database has not received the migration. |
| `LOCAL_POSTGRES_MIGRATION_PASS` | PASS | Fresh PostgreSQL 16 container with `anon`, `authenticated`, `service_role` stubs and `extensions`; migration applied. RPC grants/RLS, disabled default, terms/idempotency, payment rollback/replay/conflict, revenue/cost ledger, mock fulfillment, no duplicate delivery, and append-only rejection passed. Container and downloaded image removed afterward. |
| `LOCAL_WORKER_POSTGRES_E2E_PASS` | PASS (fixture only) | Reusable Worker-to-PostgreSQL harness verifies catalog → checkout/local QR → fake signed webhook → payment ledger → scheduled MOCK fulfillment → authorized order lookup, plus duplicate webhook and second fulfillment pass. The adapter blocks external network requests. This is not SePay Test Mode and never calls HitMeow API. |
| `DYNAMIC_VIETQR_VERIFIED` | PARTIAL (mock) | Added pinned MIT `vietqr@1.2.0` local PNG generation. Node tests verify an OCB BIN 970448 fixture, amount and bounded transfer reference. No dedicated sandbox OCB account/VA or prefix is configured, and no real bank app scanned it. Checkout remains disabled. |
| `SEPAY_WEBHOOK_CONFIGURED` | BLOCKED | No public Worker URL and no Test Mode webhook exist. |
| `TERMS_CONSENT_AUDIT_TRAIL` | PASS (local PostgreSQL + source) | A local DB order records consent and rejects an idempotent retry with a different Terms version. Cloud PostgreSQL remains untouched. |
| `WEBHOOK_AUTHENTICATION_VERIFIED` | PASS (local fixture only) | Worker HMAC, timestamp window, strict transaction time, exact account/VA comparison, AES-GCM payload handling, and bounded request streaming pass Node fixture tests. This is not a SePay delivery. |
| `SEPAY_SANDBOX_END_TO_END_PASS` | NOT RUN | No SePay Test Mode webhook, sandbox event, or public endpoint has been used. |
| `FINANCIAL_LEDGER_VERIFIED` | PARTIAL (local PostgreSQL) | Local DB test verified one 180,000 VND customer payment and one 159,000 VND mock cost, rollback, and rejected ledger mutation. No Supabase cloud runtime. |
| `STOREFRONT_STAGING_DEPLOYED` | BLOCKED | VI/EN responsive storefront and supplied logo exist locally. No public URL is deployed. |
| `HITMEOW_MOCK_FULFILLMENT_PASS` | PARTIAL (local mock DB) | Isolated PostgreSQL delivered the fixture inventory exactly once and recorded cost; no HitMeow API or deployed Worker was involved. |
| `TELEGRAM_BOT_VERIFIED` | BLOCKED | No bot token was entered and no bot was activated. Telegram digital goods remain on Stars. |
| `ADMIN_DASHBOARD_VERIFIED` | BLOCKED | The external storefront has no owner-authenticated payment review UI. Existing Telegram Admin/Dashboard modules are separate. |
| `FINAL_REGRESSION_PASS` | PASS (source/local) | Python 432/432 in 151.727 s; Worker 18/18; migration source tests 8/8; isolated PostgreSQL 16 migration/integration checks pass. No deployed Worker was exercised. |
| `FREE_TIER_COST_VERIFIED` | PARTIAL | Cloudflare dashboard showed the free daily request allowance and Supabase project is newly created; SePay's Free quota can incur overage and OCB/VA-specific charges were not confirmed. Zero monthly cost is not proven. |
| `PRODUCTION_READY` | NO | Checkout is locked; no live bank event, supplier purchase, refund, sales opening, or production deployment occurred. |

## Source delivered in this slice

- `cloudflare/storefront/`: responsive VI/EN catalog/cart/order tracking/support/terms shell; affirmative current-terms checkbox; local logo asset; no remote QR renderer.
- `cloudflare/worker/src/index.mjs`: bounded HTTP API, HMAC webhook verification, exact OCB and VA comparison, no plaintext account/VA sent to Supabase, encrypted payload persistence, retry-safe order creation, locally rendered VietQR PNG and MOCK-only scheduled fulfillment/expiry. The QR receiver is configured separately and must match the OCB webhook account.
- `cloudflare/worker/wrangler.toml`: Workers Assets binding and one-minute scheduled task, defaults `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`.
- `supabase/migrations/20261211000100_web_store_mock_sandbox.sql`: separate mock storefront tables, RLS/revokes, idempotent order/payment RPCs, per-order terms consent audit, append-only ledger, encrypted events, mock inventory and fulfillment. It accepts an authenticated on-time transfer after a delayed webhook only if the expired order's stock can be reserved again; otherwise it records review and does not fulfill.
- `cloudflare/worker/package.json` pins `vietqr@1.2.0` (MIT); npm audit found 0 vulnerabilities in production dependencies. `test_storefront_source.py`, `test_supabase_migration.py`, and `cloudflare/worker/test/worker.test.mjs` cover local contracts and handlers. The migration functions and Worker-to-PostgreSQL adapter path have additionally been exercised on disposable local PostgreSQL 16; the adapter is test-only and does not exercise Cloudflare deployment, the live Supabase project, SePay Test Mode, or HitMeow API.

## Remaining owner / provider gates

1. Configure a **dedicated SePay Test Mode** OCB account/VA, webhook secret, and exact payment-code prefix. Do not reuse the live OCB account in the sandbox or route sandbox events into any live database.
2. Confirm any OCB VA fee and SePay overage exposure; the free-plan label alone does not guarantee 0 VND per month.
3. Configure a dedicated, non-live OCB sandbox receiver account/VA and SePay Test Mode credentials, then verify the generated QR with the bank/test provider. The QR encoder is implemented locally; the owner-provided live OCB account image was not reused.
4. Apply `supabase/migrations/20261211000100_web_store_mock_sandbox.sql` to the empty Supabase cloud project through the SQL Editor or an authenticated Supabase CLI session. It passed on isolated PostgreSQL 16 with fake data and only creates MOCK tables, leaving checkout disabled. The cloud migration was not applied because the prior browser paste attempt failed. Configure customer terms/privacy text and the dedicated staging database connection through owner-controlled secret fields. The Worker service-role key, HMAC secret, encryption key, OCB identifiers, and payment prefix are not in source or chat.
5. Install/authenticate Wrangler, deploy the reviewed Worker and storefront to a public staging URL, then run SePay Test Mode and the complete order → ledger → mock fulfillment → order lookup path, including duplicates, delayed delivery, wrong account/VA, amount mismatch, expiry, DB failure, and mock inventory shortage.
6. Add an owner-authenticated payment exception/reconciliation dashboard before checkout is enabled.

Until those gates pass, the acceptance status remains **source/mock ready, cloud/provider staging pending**. The SQL Editor tab remains open on the correct project. Local QR integration is mock-tested only. The migration has passed local PostgreSQL 16 execution, but still needs controlled application and verification in the separate cloud project. No claim of runtime deployment or live payment is made. No stage is represented as live verified.
