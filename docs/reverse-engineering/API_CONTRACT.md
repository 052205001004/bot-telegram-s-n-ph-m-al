# API contracts and data limits

This file separates the BWD local reseller API, the supplier interface expected by checked-in BWD code, and the API information visible in the supplied reference screenshot. The supplier fields below describe parser/adapter assumptions in source, not a fresh verification of the live service. Never put API keys or tokens in this document.

## Reference API surface observed

`IMG-03` shows an API help message linking to CanBoSo Swagger and describing:

- `GET /api/v2/telegram-buyer/products`: list available products.
- `POST /api/v2/telegram-buyer/purchase`: buy using a wallet balance.

The screenshot also says the buyer should fund the wallet before purchase. It does not show complete schemas, response bodies, authentication rules, idempotency behavior or order lookup. These details remain `UNKNOWN` from reference evidence. The visible API key value is intentionally omitted.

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

Source calls `POST /api/v2/telegram-buyer/purchase` with JSON `key`, `product_id`, and `quantity`, plus an `Idempotency-Key` header. Requests are disabled unless configured and current live purchase supports standard `account` products.

- A `paid` order response is mapped to pending and does not include delivery.
- A completed response must identify a safe-format `orderCode`, product type `account`, and the requested quantity. If `productId` is present, it must match the requested ID. The response must contain `delivery.accounts` with non-empty `user` and `password` values. `finalQuantity` must be an integer at least the requested quantity and equal the number of returned account entries.
- Invalid, oversized, timed-out, HTTP-error, or ambiguous responses require review. Credentials are not printed in logs or reverse-engineering documents.

These are BWD validation rules in [purchase.py](../../purchase.py), not a complete official CanBoSo schema.

### Reconciliation lookup

Source calls `GET /api/v2/telegram-buyer/orders?orderCode=<known-code>` with `x-buyer-key`. BWD accepts exactly one matching order and records only:

```text
OrderObservation(code, status, quantity)
```

The response contract used here contains **no description, duration, warranty policy, delivery accounts, credentials, or final quantity**. The lookup can verify code/status/quantity but cannot be used to reconstruct missing delivery content or mark a job delivered. See [purchase.py](../../purchase.py), [fulfillment.py](../../fulfillment.py).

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

## Evidence and implementation references

- Reference surface: [EVIDENCE.md](EVIDENCE.md) (`IMG-03`).
- BWD supplier catalog: [supplier.py](../../supplier.py).
- BWD supplier purchase and lookup: [purchase.py](../../purchase.py).
- BWD local reseller API: [reseller.py](../../reseller.py), [reseller-openapi.yaml](../reseller-openapi.yaml).
- Reference API internals and complete supplier schemas: `UNKNOWN` without authoritative documentation or additional authorized observation.
