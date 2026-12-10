# CORE_BUSINESS_CODE_AUDIT

Audit scope: BWD Auto Shop V9.6, continuation from the existing main source and V9.1/V9.2/V9.4 records. This is a source, public-spec and mock audit. No supplier credential was read or sent, no live purchase/payment was made, and no Telegram message was sent to a real customer.

## Result

**Source/mock path: partially ready. Live HitMeow reseller readiness: not verified.** The catalog → quote → verified Telegram Stars payment → durable supplier job → purchase result → encrypted Telegram delivery chain exists and now has a focused end-to-end mock test. Unknown supplier purchase outcomes and Telegram send failures are quarantined for review rather than automatically repeated.

### V9.6 operating-expense follow-up

`02d4d5c805ad23a632fd338542ef09e7612d2b35` adds evidence-bound `OPERATING_EXPENSE` to `financial_ledger.FinancialLedger` and SQLite financial-ledger migration v4. Authenticated Admin expense entry and `admin_web.gross_contribution_section` now report it by order, UTC day/month and product, retain currency, and distinguish recorded expenses from missing entries. English Admin labels are included. Focused ledger/Admin tests passed **45/45**; full regression passed **399/399 in 112.184 s**; compileall, diff and Compose configuration checks passed. This adds a way to record operational costs but does not establish completeness, realized Stars-to-VND proceeds, or net profit. V9.6 core score and V9.1 parity numerator/denominator remain unchanged.

The supplier relationship remains a blocker for live opening. The supplied screenshot shows HitMeow publishing a link to CanBoSo Swagger, while public CanBoSo documentation describes Buyer API endpoints. Neither proves that a particular CanBoSo buyer key reads or spends the user's HitMeow reseller wallet. No authenticated request or direct HitMeow account confirmation was available.

The V9.6 check directly fetched the public Swagger HTML and linked `swagger-ui-init.js`. The embedded OpenAPI 3.0.3 identifies **Buyer API 2.3.0**, server `https://canboso.com`, and routes `GET /api/v2/telegram-buyer/products`, `GET /api/v2/telegram-buyer/balance`, `GET /api/v2/telegram-buyer/orders`, and `POST /api/v2/telegram-buyer/purchase`. It specifies slot email/duration inputs. A search index showing 2.2.0 is stale relative to this embedded document. No standalone warranty/replacement/slot-provisioning operation is documented. The public schema still does not prove authenticated behavior or HitMeow key/wallet linkage. See [the public CanBoSo Swagger UI](https://canboso.com/api/swagger/) and [`CORE_RESELLER_COMPARISON.md`](CORE_RESELLER_COMPARISON.md).

## Function-to-source audit

| Requested function | Current source / behavior | Evidence and status |
|---|---|---|
| `supplier.fetch_products()` / `supplier.parse_products()` | Fetches and parses the CanBoSo Buyer catalog into bounded product metadata, price, stock, type, promotion and purchase-requirement fields. | `supplier.py`; `test_supplier.py`; mock/parser verified. Public schema version 2.3.0 confirmed; authenticated/live behavior unresolved. |
| `Pricing.resolve()` | Resolves SKU, category, type, then shop markup; default 1300 bps (13%) with integer rounding. | `pricing.py`; `test_pricing.py`; source/mock verified. 159,000 VND resolves to 179,670 VND. |
| `SupplierCheckout.quote()` / `.precheckout()` | Requires a fresh catalog snapshot, supported account product with no unsupported promotion/requirements, adequate stock, fresh sufficient VND supplier-balance observation, and a matching invoice before accepting payment. | `supplier_checkout.py`; `test_supplier_checkout.py`; source/mock verified. |
| `Stars.invoice()` / `.paid()` | Creates XTR invoice payload and records only a matching, pre-checkout-approved successful payment; charge id and sale ledger entry are idempotent. | `stars.py`; `test_stars.py`, `test_supplier_checkout.py`; mock transport verified. |
| `CanBoSoPurchase.buy()` / `lookup_order()` | Purchase adapter is opt-in and default-locked; validates account/slot response and retains supplier reference/charge/balance facts. Exact order history validates matching code, quantity, status and optional RFC3339 `deliveredAt`. A `429 Retry-After` is surfaced for persisted poll backoff. | `purchase.py`; `test_purchase.py`; mock HTTP only. Not contract-tested against HitMeow credentials or live CanBoSo. |
| `Fulfillment.bind()` / `.process_one()` / `.reconcile()` | Pins the paid order to one supplier SKU; claims before purchase; stores confirmed supplier charge separately from catalog estimate; unknown/interrupted outcomes are never automatically bought again. Pending slot orders poll exact order history; only completed with a valid delivery timestamp queues an encrypted notice to the paying Telegram user. Admin operations lists the complete in-progress/review queue across pages without exposing provider/payment payloads or making provider calls. | `fulfillment.py`, `admin_web.operations`; `test_fulfillment.py`, `test_supplier_checkout.py`, `test_v95_core_business.py`, `test_admin_web.py::test_operations_shows_review_queue_beyond_recent_orders_without_payloads`, `test_admin_web.py::test_dashboard_routes_categories_and_payment_pages_are_authenticated_and_bounded`; mock/local verified. |
| `Stars.deliver_one()` | Decrypts the stored delivery for that order owner, sends to that owner's Telegram ID, and marks sent; failures/stale sends require operator evidence before a retry. | `stars.py`; `test_stars.py`, new `test_v95_core_business.py`; mock sender verified. No real Telegram send. |
| `LiveCommerce.work()` | Runs supplier fulfillment with balance/catalog guards, then processes one Telegram delivery. | `live_commerce.py`; `test_supplier_checkout.py` mock Telegram route covers the surrounding flow. No live work loop was enabled. |
| `Refunds.request()` / `.reconcile_event()` | Automatic Stars refund adapter is for eligible paid-but-not-started orders; confirmed/refunded events are reconciled idempotently. Ordinary after-delivery requests go through owner/admin approval and are not auto-refunded. | `refunds.py`, `refund_approval.py`; `test_refunds.py`, `test_refund_approval.py`, `test_v92_admin_workflows.py`; mock/event tests. |
| `wallet_reply()` | Customer wallet/history reply is backed by internal, typed customer-credit ledger; owner balance adjustments and compensation use audited/admin workflows. It does not query or change the supplier wallet. | `wallet.py`, `customer_credit.py`, `telegram_admin.py`; `test_wallet.py`, `test_customer_credit.py`, `test_telegram_admin.py`; local/mock verified. |
| `SupplierHealth.snapshot()` | Reports unknown/fresh/stale/failed refresh status and persists only bounded exception class names. | `supplier_health.py`; `test_supplier_health.py`; offline verified. |
| `OrderCostSnapshots` | Captures immutable catalog quote cost at order insertion. It is an estimate, not a supplier charge. Confirmed API cost is separately stored in `supplier_purchase_charges`. | `order_costs.py`, `fulfillment.py`; `test_order_costs.py`, `test_fulfillment.py`; offline/mock verified. |

## Supplier contract boundary

| Question | Evidence / conclusion |
|---|---|
| Does HitMeow use CanBoSo? | HitMeow screenshot supplied by the user links to CanBoSo Swagger and names buyer products/purchase routes. This is evidence of an advertised integration path, not proof of the account/key relationship or the current runtime contract. **Not independently confirmed.** |
| Does the supplied HitMeow key spend the owner's HitMeow reseller balance? | **Unverified.** No key was available for an authorized balance read; do not infer shared account identity from the API name. |
| Base URL and public routes | Embedded public spec identifies `https://canboso.com` and the four routes listed above, with query/body/header authentication placement. Existing BWD request construction matches fixtures; no authenticated server contract test was made. |
| Product price and stock | Buyer `Product` schema and products operation are listed publicly; current index did not expose field details. BWD parser/quote use a VND `price.amount` and `availability.available` shape based on the previously captured spec and local fixtures. Live field contract is not re-certified. |
| Purchase/order history/balance | Current exact-order schema publishes order code, status, quantity, payment and timestamps including `deliveredAt`; it excludes delivered credentials and seller costs. No authenticated call was made. BWD stores supplier references and, when returned in a valid purchase fixture, actual charge/currency/balance-after facts. |
| Delivery and product variants | Standard account delivery remains unchanged. Eligible slot metadata uses encrypted email/duration input and strict response matching. For `paid + waiting_seller`, the background worker polls exact order status at a bounded interval, honors persisted `Retry-After`, and notifies the correct Telegram user only after matching `completed + deliveredAt`; unresolved results remain held without another purchase. Promotions and unsupported purchase requirements fail closed. Warranty/replacement remains absent from the published contract. |
| Balance and warning | Owner/manual observation and buyer-key balance observation, freshness, threshold, low-balance warning, checkout gate and post-payment balance update exist. The display is explicitly the configured CanBoSo buyer-key balance until HitMeow linkage is verified. No auto top-up exists. |

## V9.5 core mock acceptance

`test_v95_core_business.py` uses only fixtures and mock adapters. With mock supplier balance 5,000,000 VND, cost 159,000 VND, 13% default markup, successful Stars pre-checkout/payment, and supplier purchase result 159,000 VND / 4,841,000 VND after purchase, it verifies:

- customer invoice and verified payment precede the supplier call;
- one supplier purchase for the expected SKU/order, actual supplier cost and balance-after persisted;
- encrypted fulfillment reaches the correct Telegram user and order history becomes `SENT`;
- repeat worker/delivery calls do not buy or send again;
- VND quote-spread report is 20,670 VND under the current 13% price (179,670 retail less 159,000 actual cost);
- an owner-approved post-delivery compensation request is written to the customer credit ledger;
- insufficient balance, supplier timeout, supplier-success/database-write failure, and Telegram delivery timeout leave the order blocked or needing review instead of issuing an automatic repeat purchase/send.

The prompt's 180,000 VND retail is explicitly a reference value. The current exact 13% rule computes 179,670 VND, so the current source does **not** produce the prompt's 21,000 VND price spread. Stars receipts remain XTR and are not converted into VND by this report. It is a list-price spread estimate only; payment fees, refunds, conversion and complete warranty/operating costs are not included in net profit. Evidence-backed manual operating expense entry exists, but the entries do not establish complete cost capture. **Net profit remains unavailable.**

## Telegram digital-goods payment requirements

Telegram's current [Bot Payments API guidance](https://core.telegram.org/bots/payments-stars) says digital goods sold inside Telegram apps must use Telegram Stars (`XTR`), supports Stars refunds through `refundStarPayment`, calls for a `/paysupport` route (or equally clear support route), and asks the bot owner to provide clear Terms and Conditions accessible through `/terms` or an equivalent path, accepted before purchase. BWD checkout uses XTR and its existing ordinary refund path calls `refundStarPayment`; V9.5 maps `/paysupport` to the existing owner/support-ticket flow and lists it in the VI/EN FAQ. `COMPENSATION_CREDIT` remains an internal ledger balance, not a checkout payment tender. Commit `f04343d329f33b2374dff49300714e6ed826bbe2` adds the `/terms` surface, authenticated Admin Web editor, immutable versioned acceptance and live checkout/pre-checkout gating. Focused Terms/payment tests and the full suite pass. The owner still must author and configure the actual Terms before live sales; no legal text was invented.

## Reference source and reuse

The five previously cloned comparison repositories were rechecked by local HEAD and matched the existing audit snapshots; no full re-review was needed and no code was copied:

| Repository | License record | Decision |
|---|---|---|
| [odhasu/tgbot](https://github.com/odhasu/tgbot) | No repository license in the existing audit | Do not copy. Its CanBoSo request shapes are not official contract evidence. |
| [TonThong/BotTelegram](https://github.com/TonThong/BotTelegram) | No repository license in the existing audit | Do not copy. Its payment/provider flow differs. |
| [paliparsa/nexora-telegram-commerce-bot](https://github.com/paliparsa/nexora-telegram-commerce-bot) | MIT | No portable behavior selected over BWD's current provider/ledger source. |
| [interlumpen/Telegram-shop](https://github.com/interlumpen/Telegram-shop) | MIT | Comparison only; PostgreSQL/Redis architecture is not needed for this P0 gap. |
| [ilyarolf/AiogramShopBot](https://github.com/ilyarolf/AiogramShopBot) | MIT | Comparison only; no missing implementation justified a port. |

See [`reports/v9/REFERENCE_COMMERCE.md`](v9/REFERENCE_COMMERCE.md) and [`reports/v9/LICENSE_AUDIT.md`](v9/LICENSE_AUDIT.md) for pinned revisions and prior source observations. No third-party source, assets or dependencies were added.

## Verification and shipping record

| Item | Status |
|---|---|
| Focused V9.5 acceptance/payment/support/refund | `.venv\Scripts\python.exe -m unittest test_care test_v95_core_business test_stars test_refunds test_refund_approval`: **44/44 passed** in 4.659 s. Earlier supplier/admin focus: **72/72 passed**. |
| Full source regression | `.venv\Scripts\python.exe -m unittest discover`: **373/373 passed** in 78.436 s on the final source version. |
| Earlier V9.6 slot checkpoint regression | Focused slot/supplier/payment/catalog suite **95/95 passed**; `.venv\Scripts\python.exe -m unittest discover -q`: **381/381 passed** in 227.260 s. Superseded by the Terms-gate regression row below. |
| V9.6 Terms gate regression | Focused Terms/supplier/payment suite **38/38 passed**; full `.venv\Scripts\python.exe -m unittest discover -q`: **393/393 passed** in 75.142 s. Superseded by the slot-reconciliation regression below. |
| V9.6 slot-reconciliation baseline | Focused purchase/fulfillment/checkout suite **50/50 passed**; full `.venv\Scripts\python.exe -m unittest discover -q`: **399/399 passed** in 75.930 s; `compileall`, `git diff --check`, and `docker compose config --quiet` passed. |
| V9.6 operating-expense continuation | Focused ledger/Admin **45/45**; full `.venv\Scripts\python.exe -m unittest -q`: **399/399 passed** in 112.184 s; compileall, diff and Compose config passed. Source commit `02d4d5c805ad23a632fd338542ef09e7612d2b35`; remote verification is recorded in `CORE_RESELLER_COMPARISON.md`. |
| Static checks | `compileall`, `git diff --check`, and `docker compose config --quiet` passed. Docker Engine was not started or modified. |
| Independent accounting review | No blocker. Product aggregation uses stable supplier SKU plus product name; report separates quoted VND spread from XTR proceeds. |
| Source commit / fetched remote SHA | Slot implementation checkpoint `2e105d0998fe8129281125709dbe448939fae2b8`, pushed to `origin/main`; fetched local and remote SHA matched. Earlier supplier source checkpoint `4aee56b233f8f5a914b1c5afecd583d14b264753` remains in history. |
| Terms gate source commit / fetched remote SHA | `f04343d329f33b2374dff49300714e6ed826bbe2`; fetched local `HEAD` and `origin/main` matched. |
| Slot reconciliation source commit / fetched remote SHA | `ac2550bc6a5f1d56083cf2277fed489dc95b30fb`; fetched local `HEAD` and `origin/main` matched. |
| Public API contract | Embedded OpenAPI 3.0.3 / Buyer API 2.3.0 directly read from official Swagger initialization script; no authenticated operation was called. |
| Live HitMeow/CanBoSo verification | Not performed. |
| V9.6 source comparison | See [`CORE_RESELLER_COMPARISON.md`](CORE_RESELLER_COMPARISON.md); direct reference SHAs and 22-item core ratio are recorded there. |

## Remaining P0/P1 work

- Obtain supplier-side confirmation from HitMeow owner/support that the provided buyer key maps to the intended reseller wallet and confirm the public contract is enabled for this account before live enablement.
- Slot checkout now supports eligible email/duration requirements, direct completed+invited responses, and background order-history reconciliation for exact `completed + deliveredAt` supplier results. Polling is bounded and honors persisted `Retry-After`; unresolved cases remain review-only and no live behavior was exercised. Warranty/replacement remains absent. HitMeow key/wallet mapping remains unverified.
- Net profit cannot be computed until Stars-to-VND cash realization, payment fees, refunds and complete warranty/operating cost evidence are defined and recorded.
- Owner-authored Terms copy still must be configured before live digital-goods sales. The `/terms` display, acceptance record and checkout gate are source-complete and mock-tested; no live verification occurred. See the official [payment guidance](https://core.telegram.org/bots/payments-stars).
- P1/P2 backlog and the V9.1 fixed denominator are preserved; this audit does not mark proprietary functional parity or live readiness complete.
