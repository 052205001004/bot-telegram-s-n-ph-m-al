# Business requirements

## Core product and routing

One canonical catalog supports three source types:

- `SUPPLIER_API`: intended HitMeow reseller source, but account/API/wallet linkage is not verified. Default retail markup is 13%; owner pricing modes include percent, additive VND, and fixed price in local source.
- `MANUAL_SERVICE`: owner-delivered services; no supplier purchase or wallet deduction. Do not collect passwords, OTPs, cookies, or session tokens. Customer value intake/storage is not implemented in shared Worker and needs a privacy-safe design.
- `LOCAL_INVENTORY`: owner-managed encrypted inventory in the Python/local system with mock import preview, batch cost/expiry, expiry-first allocation, quarantine, and aggregate export. Shared cloud inventory writes are incomplete.

Products should be created as drafts. Supplier products must remain unpublished until their supplier source is verified. Public catalog must never return cost fields. Channel flags are WEBSITE, TELEGRAM, or BOTH.

## Customer and Telegram journeys

Intended bot features include localized VI/EN home/menu, catalog/category/search/detail, prices/stock/duration, cart, orders, account/history, support/warranty, new-stock notices, and owner-only Admin. Source contains a useful catalog/cart/order subset, but complete business functions and actual current bot behavior are not accepted live. Unsupported flows must not be presented as completed buttons.

## Payments, supplier, and fulfillment

- Telegram digital goods must use Telegram Stars (`XTR`). Worker pre-checkout explicitly rejects while disabled; `successful_payment` currently returns HTTP 503 because the Worker/Supabase XTR intent/ledger/fulfillment path is missing.
- SePay OCB Test Mode uses only the official sandbox VA and fixture HMAC in local mock tests. API-key authentication and actual Test Mode event delivery are unverified.
- A supplier purchase may happen only after verified payment, with an idempotent, known supplier state. Never retry an uncertain purchase.
- No live Stars spending, bank transfer, supplier purchase, refund, or store sale. Keep checkout disabled.

## Owner decisions

Owner controls refunds and compensation; ordinary refunds are not automatically decided. Warranty policy starts unknown until explicitly verified. Keep VND, XTR, and credit separate. Report net profit only when all relevant costs are complete.

See [Task 04](../../reports/V11_TASK04_HITMEOW_RESELLER.md), [Task 06](../../reports/V11_TASK06_TELEGRAM_STARS.md), [Task 09](../../reports/V11_TASK09_MANUAL_SERVICES.md), and [Task 12](../../reports/V11_TASK12_FINANCIAL_WARRANTY_SUPPORT.md).
