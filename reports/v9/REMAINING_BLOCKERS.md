# V9 remaining blockers

| ID | Blocker | Why it remains | What would unblock it |
|---|---|---|---|
| B-01 | Live CanBoSo catalog/purchase/reconciliation | Requires authorized credentials, verified current API contract and a real controlled environment; no supplier POST was allowed/performed. | Owner authorizes a bounded sandbox/live validation and provides approved credentials/contract. |
| B-02 | Telegram Stars live delivery/refund | Requires Telegram test/live bot credentials and external payment lifecycle. | Owner-authorized Telegram test-bot session; no real charge needed for test endpoint. |
| B-03 | Production internal inventory | V9 implementation is intentionally MOCK-only; real inventory requires explicit production product mapping and operational key backup/rotation policy. | Define production inventory source, access policy, key custody and delivery acceptance. |
| B-04 | Combined multi-item invoice | Current schema/order state models one product per order. Partial supplier fulfillment, per-item refund and retries need a coherent state model. | Approve product requirements and design/migration plan. |
| B-05 | Additional supplier/provider | No other authoritative API contract or approved account exists. | Provide chosen supplier and official API contract/credential scope. |
| B-06 | Public reseller API | Current server intentionally binds loopback and only runs in MOCK. | Define deployment, tenant isolation, scopes, expiry, quota and support requirements. |
| B-07 | PostgreSQL/Redis/performance | No measured bottleneck, SLO or deployment demand was identified. | Provide scale target and measured SQLite baseline. |
| B-08 | Exact proprietary bot parity | Only ordinary user-visible screenshots are available; private backend and unobserved actions remain inaccessible. | Additional non-sensitive user-visible documentation/screenshots for normal flows. |

These limitations are not concealed as COMPLETE. See GAP_ANALYSIS.md and FINAL_AUDIT.md.
