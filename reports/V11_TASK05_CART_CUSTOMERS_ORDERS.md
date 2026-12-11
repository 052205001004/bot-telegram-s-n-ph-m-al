# V11.0 Task 05 — Cart, customers and orders

Date: 2026-12-12 (Asia/Bangkok)

## Implemented

- Reused the existing Telegram mock cart, shared `web_store_orders` / `web_store_order_items`, Telegram update receipts, customer outbox, and Worker Cron. No parallel order system was introduced.
- Added a private Telegram customer profile keyed by the numeric Telegram user/chat ID. The RPC rejects a mismatch and direct table access is denied by RLS/grants.
- Added `/checkout [COUPON]`, `/orders`, `/order <uuid>`, `/cancel_order <uuid>`, and inline checkout, history, detail, and cancellation callbacks. All order queries scope to the calling private chat.
- Checkout reads current product price and stock from PostgreSQL, enforces per-product quantity limits, locks the customer's chat and product rows, reserves stock, snapshots product source and cost fields, assigns a UUID order ID, sets a 15-minute expiry, and clears the cart atomically.
- Supports test coupons configured in `telegram_test_coupons`: percent (basis points) and fixed VND, max-use limits, optional product allowlists, activation and expiry. Discount is bounded so the payable order total remains positive.
- `LOCAL_INVENTORY` additionally checks available mock inventory rows. `SUPPLIER_API`, `MANUAL_SERVICE`, and `LOCAL_INVENTORY` source types are preserved in order-item snapshots for downstream routing.
- Customer cancellation is limited to that customer's unpaid Telegram order, releases reserved stock and coupon usage, and is replay-safe. Cron expiry marks pending orders expired and releases stock/coupon reservations with `SKIP LOCKED`.
- Telegram test orders intentionally create no payment intent, QR code, supplier purchase, fulfillment job, or live transaction. The response says payment and delivery are disabled.

## Verification

- Worker unit suite: 49/49 passed.
- `npm run check --prefix cloudflare/worker`: passed.
- PostgreSQL 16 Worker integration: 1/1 passed. It exercises a changed server-side price (cart quantity 2 repriced to VND 400,000 before a 10% coupon), fixed coupon, replay, concurrent checkout, ownership isolation, order history/detail, cancellation and reservation release, expired-order cleanup, source snapshot, stock validation, and absence of payment/fulfillment records. All data is local MOCK fixture data; fake Telegram and webhook calls are used only by the harness.
- Staging migration `telegram_customer_orders` was applied once after local integration passed. Supabase recorded version `20261211234906`. Postflight: mode `MOCK`, checkout `false`; order and expiry RPCs exist; `service_role` can execute; `anon` and `authenticated` cannot; profile and coupon tables have RLS; anon profile reads are denied. The order-state constraint retains all existing manual-service states as well as `cancelled`.

## Acceptance limits

- This is MOCK-only. No Worker deployment, traffic-allocation check, real Telegram interaction, payment, or delivery acceptance is claimed.
- Variants and duration selection are not yet persisted as cart-line choices: the existing catalog has a display duration label but no validated variant/options schema. Add that contract before collecting variant inputs.
- Coupon configuration currently requires trusted server-side database configuration; there is no Admin UI for coupon management.
- Expiry updates order state and releases reservations; a separate customer notification for automatic expiry is not implemented. Creation/cancel confirmations are sent through the existing durable Telegram outbox.
- Source snapshots cover all three source enum values. This task does not activate supplier purchases or manual/local fulfillment; those remain governed by their existing paid-order workflow and live gates.

## Release state

- Feature commit `482b74d6eaa76feceeb97a575025bec7043dbce0` is pushed to `main` and remote-matched. Exact-SHA GitHub Actions [run 48901697503](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48901697503) passed Python and Worker/PostgreSQL jobs. Source, migration and staging postflight are complete. Keep Cloudflare deployment and live Telegram acceptance blocked until an authorized deployment path is available.
- No website branch, secret, credential, live payment, supplier API, or production project was changed.
