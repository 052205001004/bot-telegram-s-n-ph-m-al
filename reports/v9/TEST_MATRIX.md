# V9 test matrix

| Requirement / failure mode | Test evidence | Type | Result | Coverage boundary |
|---|---|---|---|---|
| Existing checkout, payment, refund, supplier, UI, admin and migration behavior | Existing 209-test baseline and full regression | Unit/component/mock integration | Pass; full suite 222 | No live credentials/services. |
| Unique digital stock import and duplicate rejection | test_internal_inventory | Unit/component | Pass | SQLite temp DB. |
| Secret-at-rest protection and purpose key separation | test_internal_inventory | Security/component | Pass | AES-GCM ciphertext excludes plaintext; HMAC fingerprint key is derived; no forensic host audit. |
| Payment-time reserve/allocation and insufficient stock | test_internal_inventory | Failure injection/component | Pass | SQLite transaction; no mock payment is committed when reserve cannot be fulfilled. |
| Duplicate and concurrent fulfillment | test_internal_inventory | Concurrency/idempotency | Pass | Local four-thread replay test; not multi-host. |
| Wrong-key quarantine and worker next-order processing | test_internal_inventory | Worker/recovery | Pass | Bad-key item is quarantined; next mock order is processed. |
| UTF-16 Telegram message length boundary | test_internal_inventory | Boundary | Pass | Oversized ASCII and non-BMP deliveries refused before mock payment/reservation. |
| Admin auth/CSRF, code non-echo, MOCK-only gating, audited retry | test_admin_web internal inventory cases | HTTP integration | Pass | In-process loopback fixture. |
| Worker restart with stale Stars SENDING state | test_stars stale recovery test | Recovery/state machine | Pass | Clock aged in local SQLite. |
| No automatic Telegram resend after stale claim | test_stars stale recovery and timeout tests | Failure/recovery | Pass | Fake transport proves no invocation. |
| Component migration, backup/restore | test_schema, test_db_copy | Migration/backup | Pass in full suite | SQLite only. |
| Docker module closure and Compose configuration | test_docker_config; docker compose config --quiet | Static/config | Pass | Docker Engine/container were not started. |
| Authenticated CanBoSo API and live Stars delivery | None (not authorized in this turn) | Live integration | NOT RUN | External blocker; not a failed mock test. |
| Performance/latency/load benchmark | None | Benchmark | NOT RUN | No SLO established; no third-party load. |

Final local regression: .venv\Scripts\python.exe -m unittest -q — 222 tests passed in 58.833 s. Static compilation, Compose config and diff checks are recorded in TEST_RESULTS.md.
