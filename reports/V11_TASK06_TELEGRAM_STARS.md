# V11 Task 06 — Telegram Stars and automatic fulfillment

Date: 2026-12-12 (Asia/Bangkok)

## Acceptance status

Task 06 is **PARTIAL / BLOCKED**. The existing Python Stars pipeline has a mock end-to-end regression; the shared Cloudflare Worker/Supabase bot does not yet have a Stars invoice intent or verified-payment RPC. Public website checkout remains disabled, and this report does not claim live Stars acceptance.

## Contract checked

The official Telegram digital goods guide says digital goods and services must be sold in Telegram Stars (`XTR`). `sendInvoice` can use an empty `provider_token`; the bot must answer `pre_checkout_query` within 10 seconds; delivery must wait for a `successful_payment` update; and the bot should retain `telegram_payment_charge_id` for transaction reconciliation/refunds. The Bot API fields expose currency, integer total, invoice payload, and payment charge ID.

Sources: [Telegram Stars payments](https://core.telegram.org/bots/payments-stars) and [Telegram Bot API](https://core.telegram.org/bots/api).

## Source and changes

- Existing Python source: `stars.py` validates XTR invoice payload/amount/user, binds and records the Telegram charge ID, appends an idempotent XTR sale to `FinancialLedger`, and queues one encrypted delivery job. `live_commerce.py` and `fulfillment.py` route the verified payment to a supplier adapter and quarantine unknown supplier outcomes rather than automatically repeating a purchase.
- Added duplicate-success replay assertions to `test_supplier_checkout.py`: one charge yields one XTR sale, one supplier fixture purchase, one SENT Telegram delivery, and no second delivery.
- The Worker had been returning HTTP 503 for both pre-checkout and successful-payment updates. It now promptly answers pre-checkout with a localized `ok=false` while checkout remains disabled, preventing Telegram from waiting for its 10-second deadline. It does not approve or attempt a charge. Existing webhook authentication remains required.
- No Worker invoice intent, `successful_payment` verification, or XTR ledger RPC exists yet. Successful-payment updates remain retryable HTTP 503; do not enable `sendInvoice` until that integration exists.

## Verification

- `.venv\\Scripts\\python.exe -m unittest test_stars test_stars_sandbox test_supplier_checkout test_v91_e2e` — **40/40 passed**. Supplier and Telegram transports are mocked.
- `npm test --prefix cloudflare/worker` — **49/49 passed**.
- `npm run check --prefix cloudflare/worker` — passed.
- `git diff --check` — passed.
- No PostgreSQL migration was needed for this bounded change; no Supabase staging state was modified.

## Safety and remaining work

- `CHECKOUT_ENABLED=0` remains unchanged. The Worker does not issue invoices.
- No Telegram Stars were spent, no live invoice/payment/refund was made, no supplier API call was made, and no Worker was deployed.
- The official Telegram Stars test environment is documented, but no separate test bot/session was available in this run. The production bot was not used to attempt payment.
- Task 06 remains open. Implement and locally verify the shared Worker/Supabase XTR intent, pre-checkout validation, idempotent charge ledger, payment receipt, and mock fulfillment path before any invoice dispatch; then use the dedicated Telegram Stars test environment for live acceptance.
