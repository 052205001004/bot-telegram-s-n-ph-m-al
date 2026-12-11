# API contracts and data limits

This file separates the BWD local reseller API, the supplier interface expected by checked-in BWD code, and the API information visible in the supplied reference screenshot. The supplier fields below describe parser/adapter assumptions in source, not a fresh verification of the live service. Never put API keys or tokens in this document.

## Reference API surface observed

`IMG-03` shows an API help message linking to CanBoSo Swagger and describing:

- `GET /api/v2/telegram-buyer/products`: list available products.
- `POST /api/v2/telegram-buyer/purchase`: buy using a wallet balance.

The screenshot also says the buyer should fund the wallet before purchase. It does not itself show complete schemas, response bodies, authentication rules, idempotency behavior or order lookup. The current public Swagger was separately read from its embedded OpenAPI document on 2026-12-11: OpenAPI 3.0.3, Buyer API 2.3.0. The visible API key value is intentionally omitted.

### Published Buyer API 2.3.0 operations

The current Swagger documents four operations: `GET /products`, `GET /orders`, `GET /balance`, and `POST /purchase`. The balance endpoint requires a `key` query parameter and returns exactly `success`, `lang`, `currency` (`VND` or `USD`), `balance` (number), and nullable date-time `updatedAt`. It defines 400/401 errors and 429 rate-limit guidance. BWD now has a bounded, schema-validating `parse_balance`/`fetch_balance` adapter, with fixture tests; no live balance call was made and the credential is never stored in this document.

The product schema requires `productId`, `name`, `productType`, `price`, `availability`, `promotions`, and `purchaseRequirements`. Types are `account`, `slot`, or `upgrade_account`; purchase requirements can request email, account identifiers, a fixed quantity, or allowed slot months. The BWD catalog parser requires a VND wallet and VND price currency, permits missing `productType`, and retains bounded promotion/requirement JSON in the supplier snapshot. Automatic purchase supports standard account products and eligible slots. `upgrade_account` requires `customer_accounts` identifiers; the public contract does not document email as a substitute. Since BWD does not collect those identifiers, this product type is not eligible for automatic purchase. Missing, ambiguous, or other non-empty metadata remains unsupported.

The published purchase contract supports VND/USD and documents `customer_email`, `customer_accounts`, and `slot_months` fields, with a required `Idempotency-Key`. `slot_chatgpt_business` needs email and an allowed month value; other `slot` products require email, quantity one, and must omit `slot_months`. For `upgrade_account`, the request requires `customer_accounts` identifiers; email is not documented as a substitute. BWD does not collect account identifiers, so it blocks this product type at catalog eligibility, checkout, and direct purchase. Existing legacy queued cases enter review without a supplier call. Live supplier behavior and HitMeow wallet mapping remain unverified. Warranty/replacement APIs are not documented; automatic supplier warranty actions remain `UNKNOWN` / externally blocked.

## CanBoSo interface expected by BWD source

### Catalog

Source calls `GET /api/v2/telegram-buyer/products` with a query key. The parser expects a JSON object with:

| Field | Expected type / rule |
|---|---|
| `success` | Boolean `true` |
| `walletCurrency` | String `VND` |
| `products` | Array |
| `products[].productId` | Unique, non-empty string |
| `products[].name` | Non-empty string |
| `products[].price.amount` | Non-negative integer-valued numeric amount |
| `products[].price.currency` | `VND` |
| `products[].availability.available` | Non-negative integer or null/absent |
| `products[].productType` | Optional; if present, `account`, `slot`, or `upgrade_account` |

This contract does **not** expose `description`, `duration`, or `warranty_policy`. BWD does not fabricate these from product type or name. Optional values displayed for these fields come from separate BWD-managed metadata.

### Purchase

Source calls `POST /api/v2/telegram-buyer/purchase` with JSON `key`, `product_id`, and `quantity`, plus an `Idempotency-Key` header. Requests are disabled unless configured. Current source supports standard account products and eligible catalog slots. `upgrade_account` is blocked because the contract requires customer account identifiers that BWD does not collect; legacy queued cases go to review without a purchase call. Live purchase remains locked unless the existing configuration explicitly enables it.

- A `paid` order response is mapped to pending and does not include delivery.
- A completed response must identify a safe-format `orderCode`, product type `account`, and the requested quantity. If `productId` is present, it must match the requested ID. The response must contain `delivery.accounts` with non-empty `user` and `password` values. `finalQuantity` must be an integer at least the requested quantity and equal the number of returned account entries.
- Invalid, oversized, timed-out, HTTP-error, or ambiguous responses require review. Credentials are not printed in logs or reverse-engineering documents.

These are BWD validation rules in [purchase.py](../../purchase.py), not a complete official CanBoSo schema.

### Reconciliation lookup

Source calls `GET /api/v2/telegram-buyer/orders?orderCode=<known-code>` with `x-buyer-key`. BWD accepts exactly one matching order and records:

```text
OrderObservation(code, status, quantity, delivered_at)
```

The published order item contains `orderCode`, `status`, `quantity`, payment and timestamps including nullable `deliveredAt`. It contains **no description, duration, warranty policy, delivery accounts, credentials, or final quantity**. The lookup cannot reconstruct missing account credentials. For a slot order whose original response said `paid + waiting_seller`, BWD requires the exact order to become `completed` and provide a valid `deliveredAt` before it queues an invitation notice to the original customer; it never uses order history to reissue the purchase. A 429 response publishes `Retry-After`; background polling honors and persists the delay, with a 12-second minimum cadence. See [purchase.py](../../purchase.py), [fulfillment.py](../../fulfillment.py), and [live_commerce.py](../../live_commerce.py).

Because the lookup requires an already-known supplier order code, it cannot resolve every timeout/unknown purchase. BWD does not automatically replay an ambiguous purchase when the first result or supplier code is unknown; that could duplicate a purchase that actually completed. Such cases remain for review.

## BWD local reseller API

The full schema is [reseller-openapi.yaml](../reseller-openapi.yaml). It is a local BWD mock server bound to loopback by its implementation; it is separate from the supplier API and from the reference bot API.

| Method and path | Contract purpose |
|---|---|
| `GET /api/v1/products` | List BWD products with pagination. |
| `GET /api/v1/products/{product_id}` | Read one product. |
| `GET /api/v1/orders` | List only authenticated reseller's orders. |
| `POST /api/v1/orders` | Create or replay an idempotent order using product ID and quantity. |
| `GET /api/v1/orders/{order_id}` | Read an owned reseller order. |
| `POST /api/v1/orders/{order_id}/mock-confirm` | In mock mode, confirm matching VND total and return simulated delivery. |

All paths require reseller bearer authentication as described by the OpenAPI document. Order creation requires an `Idempotency-Key`; using the same key with different inputs is rejected. Mock confirmation can be disabled and is not a real purchase or payment. Key issue/rotate/revoke is managed by BWD operator controls, not by these API paths.

## Shared hybrid catalog — V10.1 mock slice

Website `GET /api/products` and the Worker Telegram `/products` command read the same
`public.web_store_products` rows. The canonical record contains:

| Field | Meaning |
|---|---|
| `id`, `sku` | Stable product identity and unique shop SKU |
| `source_type` | `SUPPLIER_API`, `MANUAL_SERVICE`, or `LOCAL_INVENTORY` |
| `title.vi`, `title.en`; `description.vi`, `description.en` | Bilingual catalog text |
| `price_vnd`, `stock_count` | Retail price and sellable stock/capacity |
| `category_key`, `image_url`, `processing_window`, `duration_label`, `warranty_policy` | Optional display/service metadata |
| `quantity_limit`, `customer_fields` | Per-order cap and an allowlisted request-field set (`email`, `display_name`, `order_note`) |
| `channels.website`, `channels.telegram`, `sort_order`, `featured` | Shared channel visibility and ordering |

Example:

```json
{
  "id": "<uuid>",
  "sku": "MOCK-SERVICE-1",
  "source_type": "MANUAL_SERVICE",
  "title": { "vi": "Dịch vụ hỗ trợ", "en": "Support service" },
  "description": { "vi": "Mô tả", "en": "Description" },
  "price_vnd": 25000,
  "stock_count": 20,
  "quantity_limit": 1,
  "customer_fields": ["email", "order_note"],
  "channels": { "website": true, "telegram": true }
}
```

The current storefront also receives compatibility aliases `name`, `name_vi`,
`name_en`, `description_vi`, and `description_en`. Cost and supplier credentials are
not included in the public catalog response.

The staging Worker accepts an owner product command only when `TELEGRAM_ADMIN_IDS`
contains the sender's numeric Telegram ID:

```text
/admin_product_add {"source_type":"MANUAL_SERVICE","sku":"MOCK-SERVICE-1","title_vi":"Dịch vụ hỗ trợ","title_en":"Support service","price_vnd":25000,"cost_vnd":0,"stock_on_hand":20,"quantity_limit":1,"sort_order":0}
```

The JSON is validated against a strict field allowlist and persisted through the
service-role-only `create_hybrid_product` RPC. Product creation and the Telegram
update receipt are atomic and replay-safe. Unknown fields are rejected; customer
credentials, OTPs, cookies, and arbitrary form fields are not accepted. The
`TELEGRAM_ADMIN_IDS` allowlist is intentionally unset in the current staging
environment, so Telegram product administration fails closed until the owner's ID
is securely verified and configured.

`SUPPLIER_API` products require a stable `source_product_key` and are forced inactive
until a trusted supplier catalog synchronization confirms their price and stock. This
slice has no HitMeow purchase route and does not deduct supplier balance.
`MANUAL_SERVICE` products enter `waiting_owner` and create one unique owner-notification
row only after a verified mock payment. Sending that notification requires a verified
`TELEGRAM_OWNER_CHAT_ID`; with it unset the row remains queued. Mixed-source carts are
held for review. `LOCAL_INVENTORY` uses only synthetic `MOCK:` payloads in this slice;
real delivery material needs a separate encrypted inventory import path. Mock
inventory is allocated only after a verified mock payment and each item/order pairing
is unique.

Migration `supabase/migrations/20261211000400_hybrid_catalog_mock.sql` is source-only
and has been applied only to disposable PostgreSQL integration fixtures. It has not
been applied to Supabase staging or deployed to Cloudflare. The cloud catalog remains
on its previous schema until an owner-approved staging migration/deployment
checkpoint. The Admin Dashboard does not yet manage these new central Supabase fields.

## Evidence and implementation references

- Reference surface: [EVIDENCE.md](EVIDENCE.md) (`IMG-03`).
- BWD supplier catalog: [supplier.py](../../supplier.py).
- BWD supplier purchase and lookup: [purchase.py](../../purchase.py).
- BWD local reseller API: [reseller.py](../../reseller.py), [reseller-openapi.yaml](../reseller-openapi.yaml).
- Reference API internals and complete supplier schemas: `UNKNOWN` without authoritative documentation or additional authorized observation.
