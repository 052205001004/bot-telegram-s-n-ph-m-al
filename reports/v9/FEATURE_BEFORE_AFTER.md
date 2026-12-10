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

No percentage score is assigned because feature requirements vary and live evidence is outside this task.
