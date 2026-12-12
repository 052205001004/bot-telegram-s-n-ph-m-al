# Feature and acceptance matrix

Status meanings are evidence-specific: source presence does not mean tested; mock tests do not mean staging/live acceptance.

| V11 task | Current state | Main evidence / remaining gap |
|---|---|---|
| 01 Orchestration | VERIFIED | Repo, scope, migration/status and task register reconciled. |
| 02 Telegram runtime/cloud deploy | BLOCKED | Wrangler expired; active Worker allocation and fresh bot replies unknown. |
| 03 Telegram customer interface | PARTIAL | Menu/catalog/search/cart source and fixture tests exist; account/history/warranty/support completeness and actual button replies not verified. |
| 04 HitMeow reseller | BLOCKED | Public CanBoSo contract researched; HitMeow identity/wallet linkage and safe authenticated credential absent. No Worker supplier purchase. |
| 05 Cart/customer/orders | MOCK_TESTED | Python/Worker order, ownership, price/stock/coupon/replay paths; payment and actual commerce remain disabled. |
| 06 Stars/fulfillment | PARTIAL / BLOCKED | Python Stars flow has mock tests. Worker rejects precheckout while disabled and 503s successful payments; no shared XTR intent/ledger/fulfillment RPC or Stars test session. |
| 07 Hybrid products | SOURCE + STAGING_SCHEMA VERIFIED | Canonical schema, channels, private cost, promo consistency, staging grants tested; current Worker deploy and Telegram reflection unverified. |
| 08 Local inventory | MOCK_TESTED | Encrypted local inventory import preview, batch costing, expiry-first allocation and exports; shared cloud inventory write path incomplete. |
| 09 Manual services | PARTIAL / SCHEMA VERIFIED | Owner transitions, queue, capacity and notifications tested/applied; no safe customer field value intake/storage. |
| 10 Telegram Admin | PARTIAL | Owner ID checks and read views tested; interactive create/edit forms and customer/warranty/refund/credit/supplier flows incomplete; no current live runtime. |
| 11 Admin V2.4.2 | PARTIAL | Same-origin Worker backend and shell exist; exact approved UI and full required panels not integrated/accepted. |
| 12 Finance/warranty/support | PARTIAL | Local append-only ledger, exports, owner refunds/credit and recent store-level operating expense tested; cloud ledger/warranty and full cost reconciliation remain incomplete. |
| 13 SePay OCB | MOCK_TESTED / SANDBOX BLOCKED | Official API/VA/HMAC contract and local fixtures; API key auth and actual sandbox event not verified. |
| 14 Security/reliability/backup | PARTIAL | Source review and isolated PostgreSQL restore passed; Cloudflare runtime, cloud backup/RPO/RTO and legal/privacy sign-off missing. |
| 15 Final acceptance | PARTIAL | Final report maintained; strict gate count remains 2/15 scoped PASS, 13 not passed. Not production ready. |

## Strict final gates

- Scoped PASS only: `SECURITY_REVIEW_COMPLETE` (source/read-only staging scope) and `BACKUP_RESTORE_VERIFIED` (isolated local fixture only).
- Not passed: Telegram runtime, Telegram menu/business completion, HitMeow contract/account linkage, complete hybrid/live inventory/service/Admin, cloud financial ledger, Stars sandbox, SePay sandbox, and full final acceptance.
- Exact gate descriptions and limits: [V11 Final Acceptance](../../reports/V11_FINAL_ACCEPTANCE.md).

## Evidence bundle

Per-task reports: [04 HitMeow](../../reports/V11_TASK04_HITMEOW_RESELLER.md), [05 Orders](../../reports/V11_TASK05_CART_CUSTOMERS_ORDERS.md), [06 Stars](../../reports/V11_TASK06_TELEGRAM_STARS.md), [07 Hybrid](../../reports/V11_TASK07_HYBRID_PRODUCTS.md), [08 Inventory](../../reports/V11_TASK08_LOCAL_INVENTORY.md), [09 Manual services](../../reports/V11_TASK09_MANUAL_SERVICES.md), [10 Telegram Admin](../../reports/V11_TASK10_TELEGRAM_ADMIN.md), [11 Admin integration](../../reports/V11_TASK11_ADMIN_INTEGRATION.md), [12 Finance/support](../../reports/V11_TASK12_FINANCIAL_WARRANTY_SUPPORT.md), [13 SePay](../../reports/V11_TASK13_SEPAY_OCB_SANDBOX.md), [14 Security](../../reports/V11_TASK14_SECURITY_CLOUD_RELIABILITY.md), [14 Backup](../../reports/V11_TASK14_BACKUP_RESTORE.md).
