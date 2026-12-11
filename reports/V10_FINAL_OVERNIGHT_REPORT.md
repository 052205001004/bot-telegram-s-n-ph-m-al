# V10 Final Overnight Report — source and staging continuation

Date: 2026-12-11 (Asia/Bangkok)

## Current outcome

**Cloud continuation update — 2026-12-11:** The later staging checkpoint supersedes the historical cloud-blocked status in this overnight snapshot. Source commit `5831553d50c4396899ac98b523bbb7f65a7a0c59` is pushed and CI passed. The Cloudflare Worker Assets preview is live at [workers.dev](https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/), connected to the separate Supabase staging project with an encrypted replacement server key. Read-only `/api/products` returned the mock fixture; `/api/config` reports MOCK with checkout and payments disabled. See [current cloud staging status](V10_CLOUD_STAGING_STATUS.md) for acceptance gates. No SePay event, cloud order/payment write, live supplier call, or real transaction is claimed.

Baseline source checkpoint: `d0b8ab6fc4a206bb037e73b287177b6f21dbe95f`. Tested migration/runtime source commit: `f1a1c1e2eff86e79801d3e96395937495e052630`, pushed and fetch-verified against `origin/main`.

The mock migration now passes on an isolated PostgreSQL 16 instance. The first end-to-end attempt exposed a missing `created_at` column in mock inventory; the migration and source assertion were fixed, then the clean database was rebuilt and the complete order/payment/replay/rollback/fulfillment/ledger path passed. Cloud staging acceptance remains blocked. The temporary container and downloaded image were removed; `work/` remains untouched.

## Delivered source changes

- Added local offline dynamic VietQR PNG generation via pinned MIT `vietqr@1.2.0`; tests use fictitious receiver data and OCB BIN `970448`. The receiver must match the OCB webhook account. No live account details were reused.
- Replaced a forgeable QR-ready environment flag with actual required bank/account/name validation. Source requires sandbox and MOCK supplier/payment modes. Cloudflare config still sets `CHECKOUT_ENABLED=0`.
- Hardened Supabase migration: replay RPC execute permission removed for public roles; conflict replay checks the stored Terms version and affirmative consent; product inventory locks follow UUID order; pre-intent payment timestamps go to review; reference prefix limited to 9 characters so generated reference fits NAPAS payment-reference length.
- Added isolated mock product/cost fixture (180,000 VND retail, 159,000 VND cost) and fixed tests for its source presence.

## Verification

- Cloudflare Worker Node suite: **18/18 passed** (local fixtures, including QR generation, pending retry, and paid/expired retry protection).
- Storefront + Supabase SQL source contracts: **13/13 passed**. These inspect source only.
- npm production dependency audit: **0 vulnerabilities**.
- Node syntax and `git diff --check`: passed at focused checkpoint.
- Full Python regression after the migration fix: **432/432 passed in 151.727 seconds**.
- Worker unit suite: **18/18 passed**; migration source contracts: **8/8 passed**.
- Reusable `npm run test:postgres --prefix cloudflare/worker`: **1/1 passed in 57.881 seconds**. It starts a disposable PostgreSQL 16 container, applies the migration, routes Worker PostgREST requests through a local `psql` adapter, and removes its temporary container/image.

## Cloud state and actual-runtime evidence

- Supabase project `dncznikfkuqdbtgmdmer`: dashboard Healthy, Mumbai (`ap-south-1`), no cloud migrations/backups; not a separate staging branch. The migration and the Worker checkout → signed fake webhook → SQL ledger → scheduled MOCK fulfillment → order lookup path pass against disposable local PostgreSQL 16 with Supabase role stubs and the `extensions` schema. The Worker adapter blocks non-local requests. This is not a SePay Test Mode event and does not call HitMeow. The SQL Editor migration was not applied to the cloud project, so cloud runtime remains unverified.
- Cloudflare: authenticated dashboard showed no Worker/Pages project or URL. Wrangler dry-run was attempted via npm but package resolution/install stalled and was stopped; no deployment was invoked.
- SePay: no Test Mode webhook, sandbox OCB receiver, sandbox secrets, reference prefix, or inbound sandbox event confirmed. No real payment occurred.
- VietQR: local generated PNG and payload path are mock-tested only, not bank-scanned or live verified.
- Telegram bot was not created or activated; no token used.
- HitMeow API was not called; exposed reseller key must be rotated. No supplier purchase.

## Acceptance snapshot

| Gate | State | Evidence
|---|---|---|
| `DYNAMIC_VIETQR_VERIFIED` | PARTIAL (mock) | Offline PNG generated with fixture; no provider scan.
| `LOCAL_POSTGRES_MIGRATION_PASS` | PASS (isolated local PostgreSQL 16) | Migration applied to a disposable DB; mock order, payment, exact replay, changed-payload review, transaction rollback, fulfillment, ledger cost, append-only rejection, RLS and RPC grants passed. Not Supabase cloud.
| `LOCAL_WORKER_POSTGRES_E2E_PASS` | PASS (fixture only) | Worker catalog/checkout, locally generated QR, fake signed webhook, DB payment ledger, repeat webhook, scheduled mock inventory fulfillment and order lookup passed. No SePay Test Mode or HitMeow API call.
| `LOCAL_POSTGRES_BACKUP_RESTORE_PASS` | PASS (fixture only) | Logical dump from a temporary source DB restored into a second temporary DB; disabled checkout, fulfilled order, payment/cost ledger, and one-time delivery state persisted. Re-running fulfillment made no change. This does not verify cloud backup, globals/ACLs, encryption, retention, RPO or RTO; see [rehearsal report](V10_POSTGRES_BACKUP_RESTORE_REHEARSAL.md).
| `GITHUB_ACTIONS_WORKER_POSTGRES_CI` | PASS | Run [48683842417](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48683842417) for SHA `6937ce3d367c14edee0d6869a6cc9f2e46095579` passed Python and Worker/PostgreSQL mock tests on a standard public-repository runner. Only `contents: read`; no secrets or deployment.
| `SUPABASE_DATABASE_VERIFIED` | BLOCKED | Cloud project is healthy, but migration remains unapplied there.
| `CLOUDFLARE_WORKER_DEPLOYED` | BLOCKED | No Worker URL; Wrangler dry-run did not start.
| `SEPAY_SANDBOX_END_TO_END_PASS` | NOT RUN | No sandbox webhook/event.
| `HITMEOW_MOCK_FULFILLMENT_PASS` | PARTIAL (local mock DB) | Database-level MOCK inventory delivery is exercised; no HitMeow adapter/API or Cloudflare Worker was involved.
| `SECURITY_REVIEW_PASS` | PARTIAL | Two independent source reviews found and guided fixes; full release review pending.
| `FINAL_REGRESSION_PASS` | PASS (source/local) | Python 432/432 in 151.727 s; Worker 18/18; focused migration tests 8/8; PostgreSQL 16 isolated migration and E2E mock path pass. No deployed Worker was exercised.
| `PRODUCTION_READY` | NO | No live or staging runtime acceptance.

No parity denominator was changed. No 95%, 99%, or 100% parity claim is made. The V9.1 denominator remains as-is.

## Owner actions

Rerun the isolated integrated check with `npm run test:postgres --prefix cloudflare/worker` (requires Docker Desktop; first run may fetch `postgres:16-alpine`). See [`OWNER_ACTION_REQUIRED.md`](OWNER_ACTION_REQUIRED.md): rotate the exposed supplier key; configure dedicated SePay OCB sandbox receiver/VA and secrets; apply the mock-only migration to the existing healthy empty Supabase project; provide owner-authored Terms/privacy; and authenticate a supported Wrangler deployment route. No card, paid service, resource deployment, real transfer, purchase, refund or sales opening occurred.
