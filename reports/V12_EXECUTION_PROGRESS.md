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
- The V12.1 prompt says to continue Phase 03 but supplies no Phase 03 tasks; the V12.0 attachment also only contains Phase 01 requirements. Do not infer Phase 03 scope from this checkpoint.
