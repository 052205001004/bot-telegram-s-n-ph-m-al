# V9 before / after

| Capability | Before V9 | After V9 | Verification |
|---|---|---|---|
| Digital key stock | Numeric product stock only; no per-unit inventory model. | Optional encrypted internal inventory in MOCK; duplicate-resistant import and atomic one-time allocation. | New inventory/service/admin tests. |
| Mock key privacy | No storage path for imported keys. | AES-GCM ciphertext for item values and persisted delivery body; HMAC fingerprints avoid storing plaintext dedupe values. | Ciphertext assertions in tests. |
| Stars worker crash during send | SENDING could remain stale after process exit; automatic retry unsafe. | sending_at migration and stale transition to NEEDS_REVIEW; operator reconciles before retry/confirmation. | Crash/restart simulation. |
| Cart billing | Persistent cart, separate per-product invoices/orders. | Unchanged; one invoice per SKU remains a stated limitation. | Existing cart/checkout tests. |
| Supplier count | One CanBoSo adapter using current contract. | Unchanged; reference clients do not establish another supplier contract. | Mock contract tests only. |
| Reseller deployment | Mock-only loopback API and key lifecycle. | Unchanged; no public production use case. | Existing reseller tests. |
| Payment methods | Stars for digital goods; mock VND path for tests. | Unchanged; SePay/VietQR not added. | Stars and mock payment tests. |
| Customer/admin order export | Customer CSV and basic listing only. | Customer and admin CSV/XLSX with date/status/product filters, typed values, revenue summary, timestamp migration, authorization and formula defense. | XLSX reload and HTTP/ownership/filter tests. |
| Reseller key lifecycle | Operator issue/revoke/rotate; no owner profile. | Self-service application, admin approval/suspension, one-time protected key, scope/expiry/usage audit and profile lifecycle events; runtime remains MOCK/loopback. | Customer lifecycle, Telegram admin and dashboard tests. |
| Warranty | Owner-checked ticket, simple OPEN/CLOSED and manual email request. | Structured case/event/eligibility/assignment/state machine, warranty history, protected notification outbox and evidence-gated review. | Lifecycle, expiry, no-duplicate/reopen conflict and admin notification review tests; attachments and supplier replacement API remain incomplete. |
| Supplier abstraction | CanBoSo-specific checkout and purchase. | Added a reusable provider protocol/registry with capability/health/priority/SKU mapping/offer ranking and durable per-order attempt tracking; ambiguous outcomes block failover. | Two independent fake-provider tests; live CanBoSo checkout is not yet routed through registry and a second official provider is unavailable. |
| Database selection | SQLite topology with no measured workload. | Added 250-order local temporary DB benchmark and documented measured local sequential results; selected SQLite only for present single-node scope. | No PostgreSQL/Redis runtime comparison; no production SLO is implied. |

No percentage score is assigned because feature requirements vary and live evidence is outside this task.
