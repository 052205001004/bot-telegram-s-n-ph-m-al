# V12 execution progress

## Phase 01 · Core backend and customer bot

Baseline `bbb1cabf50cbf3e29005e52a1b71fad778852b3f` matched `origin/main` on 12 December 2026. Work continues on the existing Telegram bot, Worker and Supabase project.

### Staging reconciliation

- Supabase recorded 10 migrations for the 23 source files at baseline. The latest ledger name, `telegram_customer_account`, maps to source `20261212032000`. The 13 early source files lack ledger entries. The staging catalog had 25 public tables with RLS, 215 public columns, 153 public constraints, 39 indexes and 53 routines. Counts verify inventory, and exact definitions still need comparison for full schema equivalence.
- The deployed cart action, quantity, order action, order expiry and store screen signatures match the Worker call sites. Each grants execution to `service_role`, with execution denied to `anon` and `authenticated`. Staging is MOCK with checkout disabled. The planned migration anchors each match exactly once in the staging order function. Older migrations do not need to be replayed for this change.
- Before V12, Cloudflare Worker `be703b9a` had 100% staging traffic. SePay HMAC passed for a 1,000 VND simulated OCB event. Payment reference matching was outside that test. HitMeow GET operations stopped at Worker fetch without an upstream HTTP status, so wallet comparison and live supplier catalog sync remain open.

### Implementation

- `/categories`, `/featured` and `/search` without a query use the same screens as their Telegram buttons. A search command with a query still goes directly to product search.
- An additive migration claims the Telegram update before mutating the customer profile. It preserves the existing order engine, promotion rules, signature and grants.
- Order details can open a support request. Fulfilled orders can also open a warranty request. The Worker accepts these callbacks in the customer's private chat and the RPC checks order ownership. Repeat taps reuse the open request, and a repeated update cannot create another request. This workflow stores the order reference and request type, with no customer text or secrets.

### Phase 01 remaining acceptance at its checkpoint

- Persisted support/warranty requests need an owner review and closure flow. Warranty eligibility currently checks fulfillment only; verified coverage dates and proof of delivery still need a business rule.
- Variants, verified subscription expiry, receipt/delivery history, order list pagination, and full customer journey acceptance still need work. Automated fixtures cover nonempty carts, coupon rules, reservations, order ownership, cancellation and simultaneous checkout against PostgreSQL.
- At the Phase 01 checkpoint, Telegram Stars XTR invoice/payment handling was unfinished on the Worker. No payment or supplier purchase was enabled.

## Phase 02 · Telegram Stars and SePay

### Implementation

- Added explicit owner-controlled integer XTR prices, Telegram invoice intents, opaque payloads, pre-checkout ownership/amount/currency/expiry/capacity checks, authenticated `successful_payment` recording, XTR ledger entries, deduplication, MOCK fulfillment, and customer/owner notifications.
- Added customer payment history and refund requests, owner review/audit, and a `refundStarPayment` adapter that is hard-disabled for V12.1. Owner approval does not issue a refund. The Admin can idempotently record an externally verified refund or keep an uncertain result in review; this reconciliation never calls Telegram and is gated to MOCK with checkout off.
- Added bounded SePay manual reconciliation for signed, reviewed OCB incoming events with exact amount, timestamp, order-state, inventory and idempotency checks. Its SANDBOX gate is independent of checkout and requires supplier MOCK while checkout remains off. The legacy WEB order path now records the current product source on new order-line snapshots.
- Post-review hardening uses one lock order (order → Stars intent → products), locks products before reading current stock/capacity, counts the current expired manual-service reservation, and serializes distinct webhook updates by Stars charge ID to prevent unique-constraint retry failures.
- Extended the existing V2.4.2 Admin finance area with XTR ledger values, owner Stars prices/refund review and SePay review. Python `stars.py` remains intact; its existing SQLite runtime is separate from the deployed Worker/Supabase webhook. The Worker port follows that existing behavior without creating another backend or bot.

### Verification

- Python regression: `.venv\Scripts\python.exe -m unittest` — 456 tests passed.
- Worker unit/proxy suite: `npm test` — 56 passed. Worker/test syntax checks and Admin JS syntax check passed; `git diff --check` passed.
- Isolated PostgreSQL 16 Worker E2E: 1 passed. Fixtures covered invoice creation and checkout lock, invalid payload/amount/currency/owner, pre-checkout timeout, transactional ledger rollback and retry, late `successful_payment` acceptance after lock, concurrent duplicate/conflicting charge IDs, XTR ledger idempotency, MOCK inventory delivery, refund adapter hard-off, owner refund review/reconciliation idempotency and audit, signed fake OCB unknown-reference matching, checkout-off SANDBOX reconciliation, and backup/restore. Synthetic events stayed inside temporary PostgreSQL; no external payment, refund or purchase occurred.
- Supabase staging records `telegram_stars_payment_engine` as `20261212122208`, `sepay_manual_reconciliation` as `20261212122242`, and `payment_lock_and_reconciliation_safety` as `20261212125811`. Postflight confirmed the new capacity helper and both reconciliation RPCs exist; `service_role` can execute required payment/reconciliation RPCs, `anon` cannot, and database settings remain `mode=MOCK`, `checkout_enabled=false`.
- Commit `7b247009d4862bc06db092938b3c5807c7187a9b` was pushed to `main`. GitHub Actions run `48976874763` passed Python, Worker, and PostgreSQL mock jobs.
- A later CI run found clock skew in a synthetic Stars timestamp fixture; commit `9d136aa1728fb0409472730e792525f65d0b9838` now derives that timestamp from the persisted invoice. Local PostgreSQL E2E and GitHub Actions run `48977973225` both passed. The Worker source was unchanged by this test-only correction, so staging remains on the already verified deployed version.
- Wrangler deployed Worker version `2884901c-1a4f-4b25-a667-0539043da3cb`; Cloudflare reports 100% staging traffic on that version. Public `/api/config` returned `MOCK`, `checkout_enabled=false`, and `payments_enabled=false`. The Admin page and updated script returned HTTP 200 and included the new reconciliation wording. A short error-filtered Wrangler tail during the smoke check showed no Worker errors.
- Cloudflare secret names were checked without reading values. No keys or secret values were changed or printed.

### Acceptance gates

- `STARS_MOCK_INTEGRATION_VERIFIED`: PASS in disposable local PostgreSQL only.
- `STARS_IMPLEMENTATION_COMPLETE`: PASS for source, migration, CI, staging rollout and runtime configuration. This does not claim a live payment.
- `STARS_LIVE_PAYMENT_NOT_TESTED`: true. Owner does not use Telegram Test Server; no Stars were charged and no invoice was created on the real bot.
- `SEPAY_HMAC_VERIFIED`: prior 1,000 VND Test Mode evidence remains historical. The real staging 1,000 VND event still has no accepted order match. `SEPAY_ORDER_RECONCILIATION_VERIFIED`: local fixture only; no real staging event was reconciled.
- Staging remains `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`; Stars and refund feature flags are `0`. No sale, real purchase, real refund or cost was created.
- Phase 03 scope is now defined by the owner’s V12.2 prompt. Phase 04 has not been supplied in this session; continue only after its scope is available or use explicit remaining V12.0 requirements.

## Phase 03 · Hybrid supplier and fulfillment engine

### Contract and safety boundary

- Reviewed the official [CanBoSo Buyer API Swagger](https://canboso.com/api/swagger/). It documents the https://canboso.com origin, Buyer API key authentication, GET products and balance, GET order history, and POST purchase with idempotency. Product responses carry IDs, VND price, stock/availability, type, promotions, and purchase requirements; purchase responses can carry delivery data. The contract has no documented warranty field or supplier category endpoint.
- The balance response identifies a buyer-key balance, but does not provide a separate agent wallet/account identifier. The owner’s actual HitMeow wallet linkage therefore remains BLOCKED_WALLET_VERIFICATION. Current Worker secret metadata confirms HITMEOW_BUYER_API_KEY exists; its value was never read. No supplier request was made, no key was sent, and no purchase or order-history call was made.
- The Worker adapter pins requests to the documented HTTPS origin and GET catalog/balance paths, sends the key only in x-buyer-key, validates bounded response schemas, and applies per-resource cache/rate limits, one bounded transient retry, timeout, and circuit breaker. A separate HITMEOW_WALLET_VERIFIED=1 gate is required before even read-only live GETs; mode remains MOCK.

### Implementation

- Added an additive PostgreSQL migration for supplier mappings/sync history, category markup and fixed-price settings, supplier stock/price/cost change tracking, local inventory batches/units/movements, FEFO reservation/expiry/release, quarantine/restore, fulfillment jobs and one-shot delivery outbox.
- Extended the existing Admin Command Center and Worker APIs for product/category CRUD and lifecycle, supplier status and sync, local inventory manual/CSV/XLSX preview/import, encrypted payload storage, and owner-visible batch/unit state. Supplier snapshots only create drafts; local and manual products are preserved.
- Added source-aware mock fulfillment and financial ledger entries for supplier, local inventory, and manual-service fixtures. Delivery retries do not resend an uncertain Telegram message: the order moves to owner review to avoid duplicate delivery. Purchase remains unsupported by the Worker.

### Verification

- Python regression in the repository virtual environment: 456 tests passed.
- Worker unit suite: 65 tests passed. Worker, supplier, inventory, Admin JavaScript syntax checks and git diff check passed.
- Commit `3ba61c7` adds owner-only inventory movement history and fulfillment status, plus bounded Telegram rate-limit retry using the provider's delay. Uncertain sends go to owner review, and exhausted attempts go to dead letter. The final isolated PostgreSQL replay passed for both outcomes.
- Isolated PostgreSQL 16 Worker end-to-end: 1 passed (226 seconds). Fixtures covered supplier mock checkout/ledger/delivery, local inventory preview/import/deduplication/encryption/FEFO/cancellation/expiry/quarantine, concurrent reservation of the last unit, manual-service capacity/state/ledger/notifications, and one-shot delivery. All provider/payment/Telegram transport fixtures were local; there were no external requests.
- Wrangler dry-run bundled the existing staging Worker configuration (226.89 KiB, 8 storefront assets). It retained PAYMENT_MODE=MOCK, SUPPLIER_MODE=MOCK, CHECKOUT_ENABLED=0, Stars flags 0, and traces disabled. The current deployed version before Phase 03 is 33ed0e61-9dc5-475c-8461-2dfa092d05d2 at 100% traffic; public /api/config reports MOCK, checkout false, payments false.
- Supabase currently records 15 migrations, latest 20261212125811 payment_lock_and_reconciliation_safety. Source filenames/history differ from the staging ledger, so no earlier source migrations were replayed. The Phase 03 migration is additive and was tested from the full source migration sequence in disposable PostgreSQL. Staging still reports mode=MOCK, checkout_enabled=false; required pre-existing function signatures and service-role-only grants were inspected. Applied only the Phase 03 migration. Supabase ledger version: 20261212153834. Verified MOCK settings, inventory table, and service-only access to the fulfillment listing.
- Cloudflare Wrangler is authenticated and lists only secret names. Existing HitMeow and SePay encrypted secrets remain untouched. Provisioned the dedicated INVENTORY_ENCRYPTION_KEY staging secret. Its Windows DPAPI recovery copy is outside the repository.

### Acceptance gates at this checkpoint

- V12_2_OFFICIAL_BUYER_API_CONTRACT: PASS for documented base URL, key auth, product/balance/order/purchase shapes. Warranty contract: NOT DOCUMENTED.
- V12_2_HITMEOW_WALLET_LINKAGE: BLOCKED; no account identifier in the documented balance response and no independent owner-wallet proof.
- V12_2_SUPPLIER_READ_ONLY_LIVE: NOT RUN; blocked until wallet linkage is verified. No supplier key was sent.
- V12_2_HYBRID_MOCK_E2E: PASS in disposable PostgreSQL only; not staging/live acceptance.
- V12_2_INVENTORY_CLOUD_ENCRYPTION: LOCAL E2E PASS; staging secret provisioned; authenticated cloud import pending.
- V12_2_STAGING_MIGRATION_DEPLOY: PASS. CI run 48992477626 passed. Worker version 2a1a39ae-8802-4063-b721-59b5ebc25777 received 100% traffic. Smoke checks returned HTTP 200 for Admin and HTTP 401 for unauthenticated inventory and fulfillment requests. Staging remains PAYMENT_MODE=MOCK, SUPPLIER_MODE=MOCK, CHECKOUT_ENABLED=0; no sale, real payment, supplier purchase, refund, or cost was created.

## V12.4 checkpoint

V12.4 acceptance is open. See [the 15 acceptance gates](/reports/V12_FINAL_ACCEPTANCE.md), [integration checkpoint](/reports/V12_FINAL_SUMMARY.md), and [owner actions](/reports/V12_OWNER_ACTION_CHECKLIST.md).
