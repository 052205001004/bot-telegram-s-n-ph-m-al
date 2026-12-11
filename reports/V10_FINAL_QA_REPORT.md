# Current continuation amendment — 2026-12-11

Baseline source checkpoint: `d0b8ab6fc4a206bb037e73b287177b6f21dbe95f` (`main` matched `origin/main` at follow-up start). This follow-up executes the mock migration on isolated PostgreSQL 16; it does not apply it to the Supabase cloud project. The Cloudflare Worker remains undeployed and checkout remains disabled.

A fresh local PostgreSQL database applied the migration successfully with only fake roles/data. Runtime checks passed for RLS and RPC grants, default checkout lock, order creation and Terms/idempotency, transaction rollback, OCB mock payment, exact duplicate replay, changed-payload conflict review, one-time mock fulfillment, 180,000 VND payment plus 159,000 VND cost ledger, no redelivery on retry, and append-only ledger rejection. The first attempt found the inventory `created_at` column missing; the migration and source assertion were fixed, and all checks passed on a clean database afterward. The disposable container and image were removed.

Focused migration source tests pass **8/8**; reusable Worker-to-local-PostgreSQL integration passes **1/1** via `npm run test:postgres --prefix cloudflare/worker` (57.881 s). It covers catalog, checkout/local QR, fake HMAC payment webhook, SQL ledger, scheduled MOCK inventory fulfillment, replay, and order lookup. It is not SePay Test Mode and does not call HitMeow API. Full Python regression after this fix passes **432/432 in 151.727 s**; Worker tests remain **18/18**, storefront/SQL source contracts **13/13**, and npm production audit **0 vulnerabilities**. No Supabase cloud application, Worker deployment, public webhook, SePay sandbox event, Telegram bot, supplier API call or live payment occurred. See [cloud staging](V10_CLOUD_STAGING_STATUS.md), [owner actions](OWNER_ACTION_REQUIRED.md), and [overnight report](V10_FINAL_OVERNIGHT_REPORT.md).
---

# V10 Final QA Report

Date: 2026-12-11 (Asia/Bangkok). Base source: `e223bbb73ca72081aa9f0aefc33367e040a7425d` on `main`.

Current cloud continuation is tracked in [V10 Cloud Staging Status](V10_CLOUD_STAGING_STATUS.md): the MOCK Worker Assets preview is deployed and its read-only Supabase staging catalog/config checks pass. This does not change the report's local-only payment/ledger evidence or mark SePay, checkout, admin cloud, supplier, or production gates complete.

Shipped source checkpoint: `16495b05e2359e2bcd9f879e6403d0ae3ea5baca`; final report checkpoint `1ea768ebe9cabbed7f32b540f62e2a77e48c36ca`. Both were pushed to `origin/main` and fetch-verified equal at their respective checkpoints.

## OCB / SePay continuation (current source slice)

The earlier VPBank addendum was superseded by the owner's OCB information. Read-only SePay dashboard inspection showed an OCB API connection and active VA; no incoming balance event had been received and no OCB webhook was present. No external dashboard settings were changed.

An isolated, disabled-by-default mock/sandbox verifier now exists in `sepay_payments.py`. It keeps bank transfers separate from Telegram Stars, checks documented HMAC raw-body signatures, exact OCB account/VA/reference/amount/incoming direction, transaction expiry/time, duplicate IDs and atomic payment state, and encrypts raw payloads at rest. It does not provide QR rendering, an HTTP endpoint, public storefront/order integration, provider reconciliation, admin review, supplier purchase, or delivery. The supplied account details are not included in source or docs. `SEPAY_ENABLED=0` in `.env.example`.

Focused SePay fixtures: **13/13 passed**. Full `unittest discover -q`: **419/419 in 249.237 s**; `compileall`, `git diff --check`, and `docker compose config --quiet` pass. Source checkpoint `488d2aee6c0e55af3a341ba85f42b3b1707c4ded` was pushed and fetch-verified against `origin/main`. Gate-by-gate status and limits are in `SEPAY_INTEGRATION_REPORT.md`. OCB/VA dashboard status is not a sandbox transaction or live payment verification. The app remains not production-ready.

## Current status

| Gate | Status | Evidence |
|---|---|---|
| SOURCE_CODE_COMPLETE | PARTIAL | Existing V9.7 feature/source matrix retained; this slice updates visible identity only. |
| REBRANDING_COMPLETE | PARTIAL | LHB name, VI/EN slogan, invoice, catalog heading, support default, Admin headers, Excel heading/filename and authenticated logo route are implemented. Telegram profile/commands and remaining historical docs need owner/runtime configuration or a later sweep. |
| FINAL_REGRESSION_PASS | PASS | Final `python -m unittest discover -v`: 406/406 in 261.413 s. `compileall`, `docker compose config --quiet`, and `git diff --check` also pass. |
| END_TO_END_MOCK_PASS | PASS (existing) | `test_v95_core_business.py`, V9.7 tests, and existing mock payment/fulfillment recovery suites. No new live behavior asserted. |
| HITMEOW_CONTRACT_VERIFIED | PARTIAL | Public CanBoSo Buyer API schema is documented in prior V9.6/V9.7 evidence; the exposed key is not used and HitMeow wallet identity remains unverified. |
| LIVE_SUPPLIER_READ_VERIFIED | BLOCKED | Current API key was exposed in chat. It must be revoked and replaced; no authenticated calls were made. |
| LIVE_TELEGRAM_VERIFIED | BLOCKED | No bot token was configured or used. |
| ADMIN_DASHBOARD_VERIFIED | PARTIAL (LOCAL POSTGRES MOCK FIXTURE ONLY) | Authenticated loopback-only read route optionally uses `WEB_STORE_LOCAL_ADMIN_DSN`, restricted to localhost and a dedicated RLS/column-SELECT-only role. Default is unconfigured. The local PostgreSQL E2E test drives fixture data through the actual admin route; PII/secrets/delivery payload are excluded, write privileges are denied, and POST is not routed. Supabase/cloud access remains unconfigured. |
| PAYMENT_SANDBOX_VERIFIED | PARTIAL | Source mock/test coverage exists; no Telegram test bot/token was configured this run. |
| DATABASE_MIGRATION_VERIFIED | PARTIAL | Existing SQLite migration suite remains the local source of truth; no Supabase project/schema was created. |
| FREE_CLOUD_STAGING_DEPLOYED | BLOCKED | An empty Cloudflare Pages project `lhbapp-premium-preview` exists, but no assets were uploaded and no public URL is live. Upload was stopped at the Chrome local-file permission boundary; no terms or extension permissions were accepted. |
| CLOUD_RUNTIME_VERIFIED | NOT RUN | No cloud deployment. |
| BACKUP_RESTORE_VERIFIED | PARTIAL | Local PostgreSQL 16 fixture logical dump/restore now verified between two temporary databases, preserving checkout lock, order, ledger, and one-time fulfillment. Cloud backup, encryption, retention, role/ACL recovery, and RPO/RTO remain unverified; no cloud backup was created. See `V10_POSTGRES_BACKUP_RESTORE_REHEARSAL.md`. |
| GITHUB_ACTIONS_WORKER_POSTGRES_CI | PASS | Public repo standard runner verified free; hosted run `48693754175` for SHA `686c82450c14e40b46090221e0b32498dc2d4015` passed Python plus Worker/PostgreSQL mock tests. `contents: read`; no secrets or deploy. |
| LOCAL_POSTGRES_ADMIN_READER_PASS | PASS (fixture only) | Disposable PostgreSQL 16 harness exercised the optional Python reader via the authenticated loopback admin endpoint. Reader role has RLS, exact column SELECT grants, no table/column writes or writer-RPC execution, and a literal-loopback/Unix-socket DSN guard. No cloud/live database used. |
| LOCAL_PERFORMANCE_BASELINE_PASS | PASS (serial local fixtures only) | 50 catalog samples: mean 0.238 ms / P95 0.568 ms; 25 signed mock webhook samples: 0.661 / 1.104 ms; 30 authenticated admin reads with local PostgreSQL: 50.693 / 70.390 ms. Reproducible harness, environment and limitations: [V10 Local Performance Baseline](V10_LOCAL_PERFORMANCE_BASELINE.md). Does not represent Cloudflare/Supabase latency or capacity. |
| CONTROLLED_LIVE_PURCHASE_VERIFIED | NOT AUTHORIZED | Live purchase remains locked. |
| PRODUCTION_READY | NO | Live integration, durable cloud runtime, customer terms and owner identity remain unverified. |

## Changes in this checkpoint

- Added centralized public-facing brand constants and VI/EN slogans in `brand.py`.
- Added the owner-provided logo at `assets/brand/logo.png` and an authenticated same-origin Dashboard image route.
- Updated Telegram welcome/catalog/invoice text, Admin labels and support defaults; internal BWD database/repository identifiers remain unchanged.
- Added `brand.py` to the bot container module closure.
- Retained the live purchase lock and existing credentials; the API key disclosed in chat was not copied into files or sent to any service.

## Remaining acceptance work

See `CORE_RESELLER_WORKFLOW.md`, `CLOUD_COMPATIBILITY_AUDIT.md`, `SECURITY_AUDIT.md`, `OWNER_ACTION_REQUIRED.md`, and `DEPLOYMENT_CHECKLIST.md`.
