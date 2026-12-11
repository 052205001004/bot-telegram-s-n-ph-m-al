# V11 Task 04 — HitMeow reseller core audit

Updated: 2026-12-12 (Asia/Bangkok)

## Verification boundary

The official public [CanBoSo Buyer API Swagger](https://canboso.com/api/swagger/) was fetched without credentials on 2026-12-12. Its embedded OpenAPI document identifies itself as **Buyer API 2.3.0**, serves at `https://canboso.com`, and describes public API access for Telegram buyer keys. It publishes `GET /api/v2/telegram-buyer/products`, `GET /api/v2/telegram-buyer/balance`, `GET /api/v2/telegram-buyer/orders`, and `POST /api/v2/telegram-buyer/purchase`. Product and balance GETs require a `key` query parameter; purchase requires an `Idempotency-Key` header and a body with `key` and `product_id`, with optional quantity, customer email, customer account identifiers and slot months. The spec says the wallet type is inferred from the buyer key and purchase is wallet payment.

The spec's default limits are 60 requests/minute per key across endpoints, 120/minute per source IP, 30/minute per key for each read endpoint, and 60/minute for purchase. It directs clients to honor `Retry-After`; repeated excess can cause escalating temporary blocks. BWD's bounded refresh/cache and no-tight-retry behavior remain necessary.

This documentation does **not** name HitMeow, `@Premikey_bot`, or establish that HitMeow issues these keys, that the previously exposed key maps to the owner's reseller wallet, or that the CanBoSo wallet is the HitMeow reseller balance. No authenticated request was made, and no supplier key was read or sent. The API schema does not publish a supplier warranty/replacement contract. Consequently no live supplier identity, authentication, wallet, purchase, delivery, warranty, or order lookup claim is made.

## Requirement status

| Requirement | Current BWD source/evidence | Status |
|---|---|---|
| Supplier/API identity and auth | `supplier.py`, `docs/reverse-engineering/API_CONTRACT.md`; public Swagger confirms only a Telegram Buyer API; no verified HitMeow key | BLOCKED — HitMeow relationship and owner wallet mapping unproven; no authenticated call |
| Catalog, products, VND cost and stock | `supplier.fetch_products`, `supplier.parse_products`, `catalog_snapshot.py`; fixture tests preserve bounded promotions/requirements | MOCK/CONTRACT tested; live sync not verified |
| Supplier-only sync boundary | `CatalogSnapshot.store` updates `canboso_products` only; local products/internal stock tables are separate | IMPLEMENTED and fixture tested |
| Default 13% retail pricing | `pricing.py`; integer-VND rounding and SKU/category/kind/shop precedence | IMPLEMENTED; exact 13% fallback retained |
| Percent, additive VND, fixed retail price | `Pricing.set_strategy` / `resolve`, pricing schema v3; owner Admin form `/pricing` | IMPLEMENTED; 135 focused supplier/pricing/Admin tests pass, plus 1 audit-view regression test |
| Product variants, slot/email/duration | Supplier parser and private checkout preserve documented type/requirement fields; slot metadata is validated and encrypted | PARTIAL / fixture tested; API-specific values must match current listing; no live call |
| Supplier balance and low threshold | `supplier_balance.py`, `supplier_balance_alert.py`, `supplier.py`; default warning below 200,000 VND | IMPLEMENTED for observations/mock; live balance remains unverified |
| Cost-change owner notification | No authenticated HitMeow cost-change feed or verified owner notification path tied to supplier catalog cost updates | GAP — report/alert implementation remains open |
| Purchase/delivery/idempotency | `purchase.py`, `supplier_providers.py`, `fulfillment.py`; mock purchase is durable/idempotent; live ambiguous result is not retried | MOCK/CONTRACT tested; live purchase prohibited/unverified |
| Order lookup/reconciliation | GET `/orders` documented; known order code lookup is source-supported; unknown purchase without supplier fence remains quarantined | PARTIAL; no live reconciliation |
| Warranty | BWD has owner-reviewed warranty cases (`care.py`); public Buyer API spec has no supplier warranty operation | Owner support implemented; supplier warranty contract unavailable |

## Safety and next gate

- No authenticated supplier read, supplier purchase, wallet deduction, top-up, live payment, or deployment occurred in this task.
- Do not use the previously exposed API key. Obtain a newly issued key through the verified HitMeow owner channel, then confirm in writing/API documentation that the key belongs to the intended HitMeow reseller account before testing read-only endpoints.
- Keep purchase disabled until HitMeow's identity, wallet, purchase/delivery payload, idempotency, and reconciliation behavior are verified. Never retry a purchase whose remote outcome is unknown.
- The V11 Task 05 prompt is not present in the repository/context supplied with this task; it remains TODO rather than inventing acceptance criteria.
