# CORE_RESELLER_WORKFLOW_READY

## Decision

**Not ready for live opening.** The public CanBoSo Buyer API contract is compatible with the endpoints shown in the user's HitMeow Shop screenshot, but this does not establish that a specific API key or balance belongs to the user's HitMeow reseller account. No authenticated request or live transaction was made.

The implementation and test statuses below distinguish public contract evidence from local mock behavior and account-specific live verification. They must not be read as a claim that real supplier purchases or deliveries have been verified.

## Supplier contract evidence

The supplied Telegram screenshot shows HitMeow Shop directing users to `https://canboso.com/api/swagger/` and names the Buyer API product-list and purchase routes. The public Swagger UI's embedded OpenAPI document identifies itself as **Buyer API 2.3.0**, served at `https://canboso.com`. It documents:

- `GET /api/v2/telegram-buyer/products` with the buyer `key` query parameter. Products include ID, name, type, price/currency, availability, promotions and purchase requirements.
- `GET /api/v2/telegram-buyer/balance` with buyer key; returns currency, balance and update time.
- `GET /api/v2/telegram-buyer/orders` with an order code and buyer key; returns order status/amount metadata.
- `POST /api/v2/telegram-buyer/purchase` with `Idempotency-Key` and a body containing the key, product ID and optional quantity, customer email/accounts and slot months. Purchase responses can include payment amount/currency/balance and delivered account fields.

The current published schema contains no warranty or replacement operation. Slot, upgrade, email and account fields are represented in the public purchase contract, but each flow's live eligibility and supplier response remain account-dependent.

**Provider relationship:** the screenshot and documentation support reusing the CanBoSo Buyer API transport for the advertised HitMeow integration. They do not establish wallet ownership, account linkage, key scope, or whether the existing `CANBOSO_API_KEY` is the user's HitMeow key. Keep provider identity (CanBoSo API) separate from supplier account identity (HitMeow reseller); do not silently substitute credentials.

## Acceptance status

| Step | Current status | Evidence / limitation |
|---|---|---|
| HitMeow API contract | **PUBLIC CONTRACT VERIFIED; ACCOUNT LINK UNVERIFIED** | Screenshot points to CanBoSo Swagger; public Buyer API 2.3.0 includes products, balance, orders and purchase. No credential was used. |
| Product synchronization | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED** | Existing CanBoSo catalog adapter/snapshot path exists. Authenticated supplier synchronization was not run. |
| Stock synchronization | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED** | Public product schema supplies availability; cached snapshot freshness applies. No live stock was checked. |
| Pricing | **SOURCE PRESENT; V9.4 TEST PENDING** | Existing markup rules exist. Final acceptance must verify 13% default and owner SKU/category overrides, including rounding. |
| Customer payment | **MOCK TESTED; LIVE UNVERIFIED** | Existing Stars confirmation gates fulfillment. No customer charge was taken. |
| Supplier balance | **PUBLIC CONTRACT VERIFIED; ACCOUNT BALANCE UNVERIFIED** | API documents buyer balance; implementation must identify key/account scope and represent unknown/stale separately from zero. No balance request was sent. |
| Supplier purchase | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED** | Existing purchase adapter supports idempotency and ambiguous-result review. No supplier POST was sent. |
| Product delivery | **MOCK TESTED; LIVE UNVERIFIED** | Existing successful-response path queues encrypted delivery; no real supplier payload or Telegram delivery was exercised. |
| Order tracking | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED** | Public order lookup exists. A timeout without a saved supplier order code still requires manual review. |
| Profit reporting | **PARTIAL; V9.4 TEST PENDING** | Quote/catalog cost is an estimate, not confirmed supplier spend. Net profit requires comparable currencies and recorded payment/support costs. |
| Owner support | **SOURCE PRESENT; OWNER CONTROL RETAINED** | V9.2 direct support and warranty review stay owner-managed. Supplier warranty automation is not documented. |
| Refund management | **MOCK TESTED; OWNER APPROVAL REQUIRED** | V9.2 ordinary refunds require an explicit owner/admin decision; a customer request does not trigger a refund. No real refund was issued. |

## Live-opening blockers

1. The supplier must confirm through its normal account channel that the buyer key and returned balance belong to the intended HitMeow reseller account. Do not infer this from the shared API hostname.
2. An owner must configure the correct credential through the existing secret-management procedure; source code and reports must not contain the value.
3. A separately authorized live verification is needed for product/stock refresh, supplier purchase, order response/delivery, balance deduction and reconciliation. This report does not authorize it.
4. Supplier warranty/replacement behavior and live payment fees are not available in the public contract reviewed here. Report net profit as unavailable until relevant costs are recorded.

## Evidence classification

- **Public contract verified:** public Swagger/OpenAPI fields and routes; no authenticated access.
- **Mock tested:** deterministic local test fixtures and fake transports; not provider behavior.
- **Live verified:** none for HitMeow account authentication, balance, purchase, delivery, refund or customer payment.

Supplier reference: [CanBoSo Buyer API Swagger](https://canboso.com/api/swagger/).
