# V9.6 Direct Reseller Source Comparison

Audit date: 2026-12-10. Current BWD source: `55b63c9ed4bf3978916c90545a795a4bb4c7091d` (`main`). The three reference checkouts are pinned below. This is source inspection plus public-contract review; no provider key was read, no authenticated API call or transaction was made, and no reference tests were run.

## Decision and measured coverage

The code is not ready to claim the requested greater-than-95% core parity. The fixed V9.1 denominator remains **37 applicable leaves out of 40**, and the previously recorded overall offline acceptance remains **26/37 (70.3%)**, source present **36/37 (97.3%)**, and live verified **0/37 (0%)**. These are separate measures: source presence and mock tests do not establish live parity. Strict parity with the private HitMeow bot remains uncalculable from the screenshots and published materials.

For V9.6, the following **22-item core acceptance set** is fixed in this report to make the business-core calculation auditable. “Source/mock verified” means BWD source and local fixtures support the behavior; “contract verified” means only that the public CanBoSo OpenAPI page documents it. Neither means HitMeow live verified.

| Core requirement | Result | Counted as source/mock verified? |
|---|---|---:|
| Current public CanBoSo buyer contract exposes product, balance, order lookup and purchase operations | CONTRACT VERIFIED (public specification only) | Yes |
| HitMeow API key maps to the intended reseller identity and wallet | BLOCKED: supplier-side confirmation needed | No |
| Catalog products synchronize into a bounded local snapshot | MOCK TESTED | Yes |
| Stock synchronizes and is revalidated before checkout | MOCK TESTED | Yes |
| Supplier price is retained as cost basis | MOCK TESTED | Yes |
| Default retail markup is 13% | MOCK TESTED | Yes |
| Owner can override product/category pricing | MOCK TESTED | Yes |
| Supplier balance adapter validates currency, amount and timestamp | MOCK TESTED; live key mapping unverified | Yes |
| Fresh sufficient balance is required; confirmed insufficiency blocks checkout | MOCK TESTED | Yes |
| Low-balance warning is owner-scoped and deduplicated | MOCK TESTED | Yes |
| Customer payment is verified as Telegram Stars XTR | MOCK TESTED; no live Telegram payment | Yes |
| Supplier purchase is queued only after verified customer payment | MOCK TESTED | Yes |
| Account purchase request/response and supplier cost are validated | MOCK TESTED; CanBoSo contract has not been authenticated with HitMeow | Yes |
| Duplicate confirmation and unknown purchase outcome cannot trigger an automatic repurchase | MOCK TESTED | Yes |
| Account delivery is encrypted and scoped to the paying Telegram user | MOCK TESTED | Yes |
| Customer can inspect owner-scoped order history | MOCK TESTED | Yes |
| Actual supplier purchase cost is persisted separately from catalog estimate | MOCK TESTED | Yes |
| Profit reporting is complete, including realized VND revenue, fees, refunds, warranty and operating cost | PARTIAL: gross VND quote spread and recorded costs exist; complete net profit is unavailable | No |
| Automatic slot purchase collects email and allowed duration, then tracks supplier fulfillment | NOT IMPLEMENTED in BWD automatic checkout | No |
| Owner contact, refund decision and compensation credit remain owner-controlled | MOCK TESTED; no refund/payment network operation | Yes |
| Full customer → Stars → HitMeow wallet debit → supplier delivery is live verified | BLOCKED: no authenticated supplier relationship or live acceptance | No |
| Live digital-goods sale records buyer acceptance of owner-provided Terms | NOT IMPLEMENTED; terms text and acceptance flow are prerequisites | No |

**Core result:** 17/22 (77.3%) source/mock or public-contract checks pass; 18/22 (81.8%) have at least partial source coverage if the partial profit reporting row is included. **Live-verified core:** 0/22 (0%). The 95% threshold is not met. The 22-item denominator is frozen for this report and is not used to alter the V9.1 denominator.

## Direct reference comparison and implementation evidence

Reference SHAs: [odhasu/tgbot](https://github.com/odhasu/tgbot) `9d92b271abb8eb3b27076a6b095b4aa7d6e7fc7e`; [TonThong/BotTelegram](https://github.com/TonThong/BotTelegram) `d4d00bf8600432cc190502b50623f9d58763482f`; [Nexora](https://github.com/paliparsa/nexora-telegram-commerce-bot) `e850dcb948365dda1a9bafb6a53320504bf4c1bf`. Reference observations below were read from source files, not just README files. Reference test names are inspected definitions and are not claimed as executed.

| Requirement / comparison | Reference source path and function | Current BWD function(s) | Gap and actual implementation | Acceptance evidence | Commit / status |
|---|---|---|---|---|---|
| Buyer catalog, stock and price contract | odhasu `services/canboso_api.py`: `CanbosoAPI.list_products`, `get_product`; `tests/test_canboso_storefront.py` parsing fixture | `supplier.py:parse_products`, `fetch_products`; `catalog_snapshot.py:CatalogSnapshot.refresh/read`; `supplier_checkout.py:purchase_guard` | BWD parses documented VND product schema, retains stock and requirements, snapshots the catalog, and blocks stale/changed checkout. TonThong `app/canboso_client.py:Product.from_api/list_products` instead assumes legacy route/fields and is not authoritative. | `test_supplier.py`, `test_catalog_snapshot.py`, `test_supplier_checkout.py` | `55b63c9...`; MOCK TESTED |
| Current official published routes and API version | odhasu `services/canboso_api.py` route constants; official [CanBoSo Swagger](https://canboso.com/api/swagger/) embedded `swagger-ui-init.js` | `supplier.fetch_products/fetch_balance`, `purchase.CanBoSoPurchase.buy/lookup_order` | Directly fetched the public Swagger HTML and its linked initialization script. Embedded OpenAPI is 3.0.3, Buyer API **2.3.0**, server `https://canboso.com`; documents GET `/api/v2/telegram-buyer/products`, GET `/balance`, GET `/orders`, POST `/purchase`. Search-index snippets reporting 2.2.0 are stale relative to this embedded spec. This verifies published docs, not server behavior or HitMeow affiliation. | `test_supplier.py`, `test_purchase.py` fixture/request tests; public document inspection only | `55b63c9...`; CONTRACT VERIFIED, no authenticated contract test |
| Supplier balance and wallet relation | odhasu `services/canboso_api.py:CanbosoAPI.get_balance`, `handlers/admin/provider.py:show_provider_status` | `supplier.parse_balance/fetch_balance`; `supplier_balance.SupplierBalanceBook`; `supplier_health.SupplierHealth.snapshot`; `admin_web.supplier_balance_section` | BWD validates and records currency-scoped observations, sufficiency, health and low-balance episodes. Public docs say wallet is inferred from buyer key but list Telegram/Telegram 2nd/Binance/Bybit flows; they do not identify HitMeow. The reference also cannot prove this user's key/wallet mapping. | `test_supplier.py`, `test_supplier_balance.py`, `test_supplier_balance_alert.py`, `test_admin_web.py` | `55b63c9...`; MOCK TESTED / HitMeow mapping BLOCKED |
| Pricing and overrides | odhasu `services/order_service.py:OrderService.purchase`; Nexora `src/index.ts:providerSellPrice/updateLinkedProviderProduct`; migration `0009_provider_engine.sql` | `pricing.Pricing.resolve`; admin pricing handlers; `SupplierCheckout.quote` | BWD's configured default stays 13%; owner SKU/category rules are applied to new quotes and rechecked before pre-checkout and supplier purchase. Nexora is MIT but TypeScript/Cloudflare/D1-specific and its 30% default is not this business rule; no code port was justified. | `test_pricing.py`, `test_supplier_checkout.py`, `test_admin_web.py` | `55b63c9...`; MOCK TESTED |
| Verified payment before supplier purchase | odhasu `handlers/shop.py:execute_purchase`, `services/order_service.py:OrderService.purchase`; TonThong `main.py:mark_paid/fulfill_and_notify` | `stars.Stars.precheckout/paid`; `fulfillment.Fulfillment.process_one`; `live_commerce.LiveCommerce.work` | References use local shop wallet or Binance/USDT flows. BWD retains Telegram Stars XTR and only queues after verified payment. | `test_stars.py`, `test_supplier_checkout.py::test_snapshot_to_stars_and_supplier_worker`, `test_v95_core_business.py::test_verified_payment_purchase_actual_cost_delivery_history_profit_and_owner_compensation` | `55b63c9...`; MOCK TESTED |
| Supplier purchase contract and actual cost | odhasu `services/canboso_api.py:CanbosoAPI.purchase`; TonThong `app/canboso_client.py:CanbosoClient.purchase`; Nexora `src/index.ts:fulfillProviderOrder` | `purchase.CanBoSoPurchase.buy/parse_purchase`; `fulfillment.Fulfillment.process_one`; `order_costs.OrderCostSnapshots` | BWD validates the account response and stores returned supplier charge separately from estimated catalog cost. CanBoSo's current public spec requires unique `Idempotency-Key`; a retry of the exact same request with the same key is documented. No hitmeow credential used to exercise it. TonThong lacks an idempotency header; odhasu retries timed-out POSTs. Nexora's generic adapter may replay an ambiguous request without applying its stored idempotency key. BWD's quarantine remains safer for unknown results. | `test_purchase.py::test_documented_request_and_response`, `test_completed_response_captures_supplier_charge_without_currency_conversion`, `test_timeout_and_mismatched_response_fail_closed`; `test_fulfillment.py::test_unknown_or_interrupted_purchase_is_not_replayed` | `55b63c9...`; MOCK TESTED / contract is public-doc-only |
| Delivery and order history | odhasu `services/order_service.py:OrderService.purchase`, `handlers/shop.py:execute_purchase`; TonThong `app/database.py` | `fulfillment.Fulfillment.process_one`; `stars.Stars.deliver_one/history` | BWD encrypts delivery and scopes history/delivery to the order owner; uncertain send is held for review. The reference code performs supplier purchase before local commit and its inspected tests do not prove equivalent replay protection. | `test_fulfillment.py`, `test_stars.py`, `test_order_export.py`, V9.5 end-to-end test above | `55b63c9...`; MOCK TESTED |
| Slot email, duration and delivery status | TonThong `main.py:select_slot_months/receive_slot_email`; odhasu `CanbosoAPI.purchase`; official Swagger `PurchaseRequest/PurchaseResponse` | `supplier.automatic_purchase_supported`; `SupplierCheckout.quote/precheckout/purchase_guard`; `CanBoSoPurchase.buy`; `Fulfillment.process_one` | Official docs define catalog slot email without `slot_months`, and special `slot_chatgpt_business` email plus allowed `slot_months`. BWD intentionally rejects requirements and non-account products; adapter only parses account credentials. Swagger examples show slot `fulfillmentStatus=invited` (provider sends invitation), not account credentials. Supporting this safely needs a customer input flow, encrypted persistence, slot-specific purchase/result tracking and delivery/history semantics. No behavior is inferred from the references; remains a concrete source gap. | `test_supplier.py::test_supplier_promotions_and_purchase_requirements_are_preserved`; `test_supplier_checkout.py` rejects unsupported requirements; no positive slot acceptance test | `55b63c9...`; GAP / not implemented |
| Supplier reconciliation and safe failure | odhasu `services/order_service.py:OrderService.purchase`; TonThong `CanbosoClient.purchase`; Nexora `src/index.ts:fulfillProviderOrder/pollProviderOrders` | `purchase.lookup_order`; `fulfillment.Fulfillment.reconcile/process_one`; `supplier_registry.SupplierRegistry` | BWD does exact-order read and records observations; unknown outcomes are quarantined with no automatic second purchase. References have missing or weaker no-duplicate guarantees. | `test_purchase.py::test_exact_lookup_uses_read_only_header`; `test_fulfillment.py`; `test_supplier_registry.py` | `55b63c9...`; MOCK TESTED |
| Profit, owner support and compensation | odhasu `services/admin_service.py:AdminService.get_stats`, `handlers/support.py:show_support`; Nexora `src/index.ts:refreshProviderBalance/fulfillProviderOrder` | `admin_web.gross_contribution_section`; `financial_ledger`; `care.CustomerCare`; `refunds.Refunds`; `refund_approval.RefundApprovals`; `customer_credit` | BWD pairs confirmed supplier costs with VND gross quote spread; fee/warranty expenses are evidence-bound and net profit remains unavailable when data is incomplete. Support/refund and compensation decisions remain owner-controlled. Nexora's primary-only alert and automatic failure refund are not an appropriate replacement. | `test_admin_web.py::test_profit_dashboard_pairs_confirmed_supplier_cost_per_order_and_currency`; `test_refund_approval.py`; `test_support_contact.py`; `test_v95_core_business.py` | `55b63c9...`; MOCK TESTED / net profit PARTIAL |

## Reference licenses and reuse decision

At pinned revisions, odhasu/tgbot and TonThong/BotTelegram have no tracked repository LICENSE/COPYING file, so their code was not copied. Nexora contains an MIT license, but its Worker/D1 design does not map directly to this Python/SQLite application and no pattern was found that improves BWD's uncertainty handling. No reference source, asset or dependency was added. Comparisons are behavioral evidence only; they do not establish HitMeow's supplier contract.

## Exact supplier contract evidence and limits

The public Swagger page currently embeds Buyer API 2.3.0 (OpenAPI 3.0.3). It documents key-based product/balance/order reads, wallet purchase, VND/USD balance currency, purchase idempotency, and product `account`, `slot`, and `upgrade_account` types. Slot input rules are in the published schema. An order lookup returns limited order status/history; it is not a delivery-secret or profit feed. Public docs do not prove that the key displayed to the user belongs to HitMeow, which account/wallet it maps to, or that HitMeow publicly delegates through CanBoSo. No live contract claim is made.

## Validation and shipping

| Check | Status |
|---|---|
| Reference comparison | Direct source review complete for all three pinned revisions; reference test files/functions inspected but not run. |
| Public contract | CanBoSo embedded Swagger directly inspected; docs say Buyer API 2.3.0. Authenticated contract test not run. |
| HitMeow API/key/wallet relationship | UNVERIFIED; requires supplier-side confirmation or owner-authorized authenticated read-only verification. |
| Live purchase, payment or delivery | NOT PERFORMED. |
| V9.1 parity denominator | Preserved: 40 total / 37 applicable / 3 not applicable. Previously recorded current result: 26/37 offline verified, 36/37 source present, 0/37 live verified. |
| V9.6 core acceptance | 17/22 source/mock or public-contract verified (77.3%); 18/22 have at least partial source (81.8%); 0/22 live verified. The requested >95% is not met. |
| Regression evidence | `.venv\Scripts\python.exe -m unittest discover -q`: 373/373 passed in 96.725 s for this report checkpoint. `compileall`, `git diff --check`, and `docker compose config --quiet` passed; executable source was unchanged. |
| Source SHA audited | `55b63c9ed4bf3978916c90545a795a4bb4c7091d`; report/documentation checkpoint is recorded in the repository history and handoff. |

## Remaining blockers / next source work

1. Confirm with HitMeow support the official buyer API base, key issuance, wallet mapping/currency, and whether the key shown in the bot is accepted by CanBoSo. Do not enable purchase based solely on public Swagger.
2. Implement and mock-test a slot checkout only after deciding how to persist/erase encrypted email and how the `invited` supplier state is shown and reconciled. The public spec supplies input fields but the current customer UI and BWD fulfillment model are account-credential based.
3. Complete profit reporting only after realized Stars-to-VND proceeds, fees and complete warranty/refund expense data have a supported accounting basis.
4. Add owner-provided terms and recorded buyer acceptance before live digital-goods sales.
