# V10 Final Overnight Report — source and staging continuation

Date: 2026-12-11 (Asia/Bangkok)

## Current outcome

Source checkpoint: `eec623cb378a17668a2163515e591d431b27897f` (`main`, pushed and fetch-verified against `origin/main`). The follow-up report commit will also be pushed and verified.

Source work is complete for this checkpoint, but cloud staging acceptance is blocked. Current branch started at `45f04deebd5fb85079f29e2fd98294e6b1ed1a77` with `main` equal to `origin/main`. Changes are ready for a source checkpoint after current regression; cloud staging acceptance remains blocked. Existing `work/` remains untouched.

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
- Full Python regression after this continuation: **432/432 passed in 96.838 seconds** using the project virtual environment.

## Cloud state and actual-runtime evidence

- Supabase project `dncznikfkuqdbtgmdmer`: dashboard Healthy, Mumbai (`ap-south-1`), no migrations and no backups. It is not a separate staging branch. The SQL Editor is open. The agent could not transfer the migration text through the browser UI; migration was not executed. No PostgreSQL runtime assertion is claimed.
- Cloudflare: authenticated dashboard showed no Worker/Pages project or URL. Wrangler dry-run was attempted via npm but package resolution/install stalled and was stopped; no deployment was invoked.
- SePay: no Test Mode webhook, sandbox OCB receiver, sandbox secrets, reference prefix, or inbound sandbox event confirmed. No real payment occurred.
- VietQR: local generated PNG and payload path are mock-tested only, not bank-scanned or live verified.
- Telegram bot was not created or activated; no token used.
- HitMeow API was not called; exposed reseller key must be rotated. No supplier purchase.

## Acceptance snapshot

| Gate | State | Evidence
|---|---|---|
| `DYNAMIC_VIETQR_VERIFIED` | PARTIAL (mock) | Offline PNG generated with fixture; no provider scan.
| `SUPABASE_DATABASE_VERIFIED` | BLOCKED | Project healthy, migration not applied.
| `CLOUDFLARE_WORKER_DEPLOYED` | BLOCKED | No Worker URL; Wrangler dry-run did not start.
| `SEPAY_SANDBOX_END_TO_END_PASS` | NOT RUN | No sandbox webhook/event.
| `HITMEOW_MOCK_FULFILLMENT_PASS` | PARTIAL (source) | SQL/Worker source only; DB runtime not exercised.
| `SECURITY_REVIEW_PASS` | PARTIAL | Two independent source reviews found and guided fixes; full release review pending.
| `FINAL_REGRESSION_PASS` | PASS (source) | Current full Python regression 432/432; Worker 18/18; source contract suites 13/13. No PostgreSQL/deployed Worker exercised.
| `PRODUCTION_READY` | NO | No live or staging runtime acceptance.

No parity denominator was changed. No 95%, 99%, or 100% parity claim is made. The V9.1 denominator remains as-is.

## Owner actions

See [`OWNER_ACTION_REQUIRED.md`](OWNER_ACTION_REQUIRED.md): rotate the exposed supplier key; configure dedicated SePay OCB sandbox receiver/VA and secrets; apply the mock-only migration to the existing healthy empty Supabase project; provide owner-authored Terms/privacy; and authenticate a supported Wrangler deployment route. No card, paid service, resource deployment, real transfer, purchase, refund or sales opening occurred.
