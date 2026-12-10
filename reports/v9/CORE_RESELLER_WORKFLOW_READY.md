# CORE_RESELLER_WORKFLOW_READY

> **V9.6 reassessment (2026-12-11):** The official Swagger HTML and linked `swagger-ui-init.js` were fetched directly; the embedded OpenAPI says Buyer API 2.3.0 and documents product, balance, order-lookup and purchase operations. This confirms the published contract version/schema, not authenticated server behavior or HitMeow key/wallet linkage. See [`CORE_RESELLER_COMPARISON.md`](../CORE_RESELLER_COMPARISON.md).

## Decision

**Not ready for live opening.** The public CanBoSo Buyer API documents routes also referenced by the supplied HitMeow screenshot, but this does not establish that a specific API key or balance belongs to the user's HitMeow reseller account. No authenticated request or live transaction was made.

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
| HitMeow API contract | **PUBLIC CANBOSO CONTRACT VERIFIED; HITMEOW ACCOUNT LINK UNVERIFIED** | Public Buyer API 2.3.0 includes products, balance, orders and purchase. No credential was used. |
| Product synchronization | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED; PARTIAL TYPES** | VND product name, cost, stock, type, promotions and `purchaseRequirements` are retained in the catalog snapshot. Eligible slot email/duration metadata is supported; promotions and unsupported purchase requirements fail closed. No authenticated synchronization was run. |
| Stock synchronization | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED** | Public product schema supplies availability; cached snapshot freshness applies. No live stock was checked. |
| Pricing | **MOCK TESTED; LIVE UNVERIFIED** | Default is 1,300 basis points, rounded only to an integer VND amount. SKU/category/kind/shop rule precedence remains available. No sales were made. |
| Customer payment | **MOCK TESTED; LIVE UNVERIFIED** | Stars payment confirmation gates fulfillment. A fresh sufficient supplier-balance observation is required at quote and pre-checkout. Products with unsupported supplier promotions/requirements cannot receive an automatic quote. Eligible slot inputs are validated and encrypted before payment. No customer charge was taken. |
| Supplier balance | **PUBLIC CONTRACT + MOCK TESTED; ACCOUNT LINK UNVERIFIED** | Admin can request a read of the configured CanBoSo buyer key or enter an owner-verified manual observation, set a threshold, and see low-balance status. Missing, stale, mismatched-currency and insufficient balances are distinct. An owner-only alert is queued by the background loop and tested with a fake send callback. No authenticated request or live Telegram message was sent. |
| Supplier purchase | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED** | Supplier purchase remains after verified payment with the BWD order idempotency key; ambiguous results are not retried. The paid worker revalidates the latest snapshot, quote cost, stock, type and metadata immediately before calling the supplier; changed or unsupported terms enter owner review without a supplier call. Actual charge/balance evidence is recorded separately; pending charges are promoted only after exact order lookup confirms `completed`. Fresh confirmed insufficient balance creates a balance-only hold that an authenticated owner can resume after a fresh sufficient observation. No supplier POST was sent. |
| Product delivery | **MOCK TESTED; LIVE UNVERIFIED** | Account success queues encrypted delivery. Slot checkout stores encrypted email/duration; a matching completed+invited purchase response or exact order-history `completed + deliveredAt` result queues a notice to the paying Telegram user. The worker polls within a persisted rate limit and honors supplier `Retry-After`. Pending, missing-timestamp or ambiguous supplier results stay held. No live supplier payload or Telegram delivery was exercised. |
| Order tracking | **MOCK/CONTRACT TESTED; LIVE UNVERIFIED** | Public order lookup matches the saved supplier order code and quantity. It does not return delivery credentials; a timeout without a saved supplier order code remains for owner review. |
| Profit reporting | **MOCK TESTED; LIVE UNVERIFIED; NET UNAVAILABLE** | Dashboard shows per-order/day/month/product revenue and supplier charges. Gross is calculated only for complete same-currency order pairs; XTR is not silently converted to VND/USD. Recorded payment fees, warranty costs and operating expenses appear separately by original currency on per-order, daily, monthly and product reports; unrecorded categories say “Chưa ghi nhận.” These manual entries do not prove completeness, so net profit remains unavailable. Catalog quote cost is not treated as actual supplier spend. Focused and full regression tests passed. |
| Terms and buyer acceptance | **MOCK TESTED; OWNER COPY REQUIRED; LIVE PENDING** | `/terms` displays the currently configured owner-authored text; private-chat acceptance is versioned and recorded. Admin Web edits are authenticated and CSRF-protected. Live invoice, quote and pre-checkout require current acceptance. Empty configuration blocks live checkout. No owner copy is configured or live transaction tested. |
| Owner support | **SOURCE PRESENT; OWNER CONTROL RETAINED** | V9.2 direct support and warranty review stay owner-managed. Admin can store and audit a manual supplier warranty reference, status and evidence; supplier replacement automation is not documented. Supplier references remain owner/Admin-only and are not shown in customer warranty history. |
| Refund management | **MOCK TESTED; OWNER APPROVAL REQUIRED** | V9.2 ordinary refunds require an explicit owner/admin decision; a customer request does not trigger a refund. No real refund was issued. |

V9.6 direct reference comparison and fixed coverage measures are recorded in [`CORE_RESELLER_COMPARISON.md`](../CORE_RESELLER_COMPARISON.md): 19/22 core checks source/mock-or-contract verified (86.4%), 20/22 at least partially sourced (90.9%), 0/22 live verified. V9.1 remains 26/37 offline verified / 36/37 source-present / 0/37 live verified. The requested greater-than-95% threshold has not been reached.

## Live-opening blockers

The local paid-worker guard rechecks current BWD catalog metadata immediately before submitting a supplier purchase. It cannot atomically lock the remote supplier catalog; a remote change immediately after this check remains outside BWD's control and is not live-verified.

1. The supplier must confirm through its normal account channel that the buyer key and returned balance belong to the intended HitMeow reseller account. Do not infer this from the shared API hostname.
2. An owner must configure the correct credential through the existing secret-management procedure; source code and reports must not contain the value.
3. A separately authorized live verification is needed for product/stock refresh, supplier purchase, order response/delivery, balance deduction and reconciliation. This report does not authorize it.
4. Supplier warranty/replacement behavior and live payment fees are not available in the public contract reviewed here. Product promotions, unsupported `purchaseRequirements`, USD pricing and upgrade-account purchases remain unsupported. A `paid + waiting_seller` slot stays held until exact order history says `completed` with `deliveredAt`; other supplier-specific pending flows remain unverified. Report net profit as unavailable until relevant costs are recorded.

## Evidence classification

- **Public contract verified:** public Swagger/OpenAPI fields and routes; no authenticated access.
- **Mock tested:** deterministic local test fixtures and fake transports; not provider behavior. Latest slot reconciliation continuation passed **50/50 focused** and **399/399 full regression**; no provider behavior is inferred from those tests. The implementation is `ac2550bc6a5f1d56083cf2277fed489dc95b30fb`.
- **Live verified:** none for HitMeow account authentication, balance, purchase, delivery, refund or customer payment.

Supplier reference: [CanBoSo Buyer API Swagger](https://canboso.com/api/swagger/).
