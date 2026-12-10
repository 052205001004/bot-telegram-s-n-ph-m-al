# Core Reseller Workflow — V10

The V9.6/V9.7 mock and public-contract evidence remains in [CORE_RESELLER_COMPARISON.md](CORE_RESELLER_COMPARISON.md), [CORE_BUSINESS_CODE_AUDIT.md](CORE_BUSINESS_CODE_AUDIT.md), and [V9 core readiness](v9/CORE_RESELLER_WORKFLOW_READY.md). The fixed V9.1 denominator and prior ratios are preserved.

| Step | Source/mock evidence | Contract/live status |
|---|---|---|
| Catalog, price, stock | Supplier adapter, parser and snapshots are covered by tests. | Public CanBoSo docs only; HitMeow account/key linkage is unverified. |
| 13% pricing | Pricing engine and product/category override tests exist. | Source verified; not live-priced. |
| Customer payment | Stars invoice/pre-checkout/paid gates and mock event recovery are covered. | No Telegram sandbox bot configured this run. |
| Supplier purchase | Idempotent purchase/reconciliation, payment gate and review-only unknown outcomes exist. | Mock-tested; no supplier POST. |
| Delivery/history | Durable fulfillment and owner-scoped history tests exist. | Mock-tested; no real customer delivery. |
| Balance/profit | Supplier observation, owner threshold, ledger and same-currency gross spread source exists. | Supplier wallet not live-verified; net profit incomplete where fees/warranty cost are missing. |
| Support/refund | Owner-controlled support/refund/compensation workflows are tested. | Contact default is `@Lehoaibao09`; no Telegram send was made. |

No key, token, payment, purchase, top-up, refund, or customer message was sent during this checkpoint. The newly disclosed supplier key must be rotated before any authorized read-only live verification.
