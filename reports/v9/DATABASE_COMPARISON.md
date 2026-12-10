# V9 database comparison

BWD uses SQLite with component versions in schema.py; Shop.connect and component migrations create tables. Existing orders(product,qty,total) are single-product. Other tables cover Stars, supplier jobs, restock, support, reseller and audit.

| Topic | BWD | Reference | Action |
|---|---|---|---|
| Transactions | BEGIN IMMEDIATE for checkout, Stars and mock payment; unique constraints protect idempotency/charges. | MIT interlumpen has PostgreSQL/Alembic transaction tests; MIT JumpCodeFrog has SQLite/Redis workers. | No DB migration without SLO/scale evidence. |
| Multi-item order | Cart persists multiple products, but each purchase is a separate order/invoice. | Several references use cart/order-item models with different wallet and refund behavior. | Defer combined payment; no schema change that masks partial-failure semantics. |
| Internal inventory | New component tables internal_inventory_products/items/deliveries plus mock_delivery_reviews/log; unique HMAC fingerprint, AES-GCM payload, AVAILABLE/RESERVED/DELIVERED and order FK. | No compatible licensed module merited porting. | MOCK-only config; payment-time reservation and delivery state share SQLite transactions. |
| Stars worker crash | stars_jobs.sending_at added by migration; stale SENDING becomes NEEDS_REVIEW. | Recovery references support quarantine/review over blind replay. | Do not auto-repeat external message. |
| Backup | Existing SQLite backup copies main/WAL state to a new target. | Other repos use PostgreSQL-specific tools. | Keep db_copy.py; offline migration/backup tests. |

## V9.1 local workload evidence (2026-12-10)

`benchmark_sqlite_workload.py` creates and deletes its own temporary database. It ran three independent runs of 250 sequential `checkout` + `confirm_mock` pairs, a 50-row recent-orders read, and a 250-row XLSX export using the installed project venv. Across the three runs: median of per-run write medians 17.895 ms (range 16.977–20.234); median sampled p95 28.630 ms (range 26.348–42.015); median query time 0.915 ms; median export time 31.668 ms (about 20.6 KB each). This is a single-process local MOCK benchmark on this Windows workstation, not a production SLO or a concurrency/load forecast.

| Option | Evidence available here | Decision |
|---|---|---|
| SQLite | BWD uses short transactions, `BEGIN IMMEDIATE`, unique idempotency constraints, WAL-safe backup and local benchmark above. Source migrations and current data remain SQLite-native. | Retain for the current single-node bot because the measured local workload has no demonstrated bottleneck and no scale/SLO requirement was supplied. Keep backups and migration compatibility. |
| PostgreSQL | Existing V9 references (`interlumpen/Telegram-shop`, `AiogramShopBot`) show PostgreSQL/Alembic patterns. No PostgreSQL server, driver (`psycopg`) or BWD repository adapter is installed/configured in this workspace. There is no comparable BWD-on-PostgreSQL runtime measurement. | Do not claim parity or begin a speculative backend migration. Revisit with concurrent-write, availability and recovery targets, then benchmark both backends on the same workload before selecting. |
| Redis | References show optional cache/queue/rate-limit uses. `redis` package/server is absent; current BWD queue state and reseller rate limits are transactional SQLite state. Redis alone cannot replace durable payment/order state. | Not needed for this single-process source scope. Add only for a measured distributed coordination/cache requirement, retaining SQLite/PostgreSQL as durable ledger. |

The result supports only a narrow decision: SQLite is adequate for the measured local sequential workflow. It does not prove production capacity, concurrent Telegram load, multi-process safety, availability or latency targets. New schemas are additive; existing payment/order records are not rewritten. Back up DB before importing mock inventory, and back up the encryption key separately.
