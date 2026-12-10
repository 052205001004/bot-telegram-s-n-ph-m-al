# V9 gap analysis

This is the evidence-backed requirement denominator for this review, not a percentage claim or proprietary-bot parity claim.

| ID | Requirement/current behavior | Weakness/impact | Decision | Priority | Status and acceptance evidence |
|---|---|---|---|---|---|
| G-01 | Internal per-unit digital stock was absent at baseline; numeric stock could not ensure unique delivery. | Credential exposure, partial reserve, duplicate allocation, bad-key worker exit, oversized delivery. | Independent encrypted inventory, reserve-before-confirm, bounded UTF-16 message, durable quarantine/retry admin path, MOCK-only. | P0 | CLOSED for MOCK: encryption/key separation, import dedupe, transaction/concurrency, wrong-key and insufficient-stock rollback, message boundary, worker continuation, CSRF and review tests. |
| G-02 | Stars job may remain SENDING after process death. | Stuck hidden work; automatic resend could double-deliver. | Persist sending_at; timeout to NEEDS_REVIEW; manual review only. | P0 | CLOSED: stale-worker test proves no automatic replay. |
| G-03 | Combined multi-SKU invoice. | Single-product schema cannot atomically allocate, fulfill, partially refund or recover. | Continue one invoice per product; defer until cross-item state model is designed. | P1 | Deferred with explicit trade-off. |
| G-04 | Multiple verified suppliers. | Only one CanBoSo account contract is available; reference clients do not prove contract. | Keep current adapter; do not invent capabilities. | P0 | EXTERNAL_BLOCKER until another authorized provider/contract exists. |
| G-05 | Live Stars/CanBoSo/payment/delivery verification. | Requires external credentials/state and was excluded. | Keep mock/contract tests; no external transaction. | P0 | EXTERNAL_BLOCKER; not reported as pass. |
| G-06 | Public multi-tenant reseller service. | Current reseller API is MOCK loopback; production/deployment contract is absent. | Preserve security boundary and key lifecycle. | P1 | MOCK_ONLY; production requirement not specified. |
| G-07 | PostgreSQL/Redis. | No measured SQLite bottleneck or deployment requirement. | Retain SQLite and existing migrations/backups. | P2 | NOT_APPLICABLE pending evidence. |
| G-08 | SePay/VietQR for Telegram digital goods. | In-app digital goods require Stars under current Telegram rules. | No bank-QR implementation. | P0 | NOT_APPLICABLE. |
| G-09 | Exact reference-bot backend parity. | Backend private and user-visible evidence incomplete. | Report only observed behaviors. | P1 | UNVERIFIED. |
| G-10 | Latency/load baseline. | No SLO or benchmark. | No speculative optimization/benchmark claims. | P2 | UNVERIFIED, follow-up only if required. |

G-01 and G-02 were independent source gaps in the assessed P0 scope and are implemented/tested. Other rows are deferred for an external contract, unsafe state-model expansion, or non-applicability.
