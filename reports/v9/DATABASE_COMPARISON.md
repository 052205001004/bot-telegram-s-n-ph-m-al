# V9 database comparison

BWD uses SQLite with component versions in schema.py; Shop.connect and component migrations create tables. Existing orders(product,qty,total) are single-product. Other tables cover Stars, supplier jobs, restock, support, reseller and audit.

| Topic | BWD | Reference | Action |
|---|---|---|---|
| Transactions | BEGIN IMMEDIATE for checkout, Stars and mock payment; unique constraints protect idempotency/charges. | MIT interlumpen has PostgreSQL/Alembic transaction tests; MIT JumpCodeFrog has SQLite/Redis workers. | No DB migration without SLO/scale evidence. |
| Multi-item order | Cart persists multiple products, but each purchase is a separate order/invoice. | Several references use cart/order-item models with different wallet and refund behavior. | Defer combined payment; no schema change that masks partial-failure semantics. |
| Internal inventory | New component tables internal_inventory_products/items/deliveries plus mock_delivery_reviews/log; unique HMAC fingerprint, AES-GCM payload, AVAILABLE/RESERVED/DELIVERED and order FK. | No compatible licensed module merited porting. | MOCK-only config; payment-time reservation and delivery state share SQLite transactions. |
| Stars worker crash | stars_jobs.sending_at added by migration; stale SENDING becomes NEEDS_REVIEW. | Recovery references support quarantine/review over blind replay. | Do not auto-repeat external message. |
| Backup | Existing SQLite backup copies main/WAL state to a new target. | Other repos use PostgreSQL-specific tools. | Keep db_copy.py; offline migration/backup tests. |

New schemas are additive and opt-in; existing payment/order records are not rewritten. Back up DB before importing actual mock inventory, and back up the encryption key separately.
