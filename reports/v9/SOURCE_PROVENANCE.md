# V9 source provenance

| BWD change | Provenance | License | Attribution |
|---|---|---|---|
| Encrypted internal license inventory | New independent implementation in internal_inventory.py, based on BWD SQLite schema and existing cryptography dependency. Design was informed by comparison of inventory patterns in MIT/unlicensed references; no source text or function was ported. | BWD project | No third-party attribution required. |
| Stale Stars send recovery | New additive migration/transition in stars.py and test_stars.py, from BWD's observed SENDING state and external-send ambiguity. No reference code copied. | BWD project | None. |
| Admin route/UI and config wiring | New code in admin_web.py, shop.py, worker.py, Compose and env example, using existing BWD route/auth/migration conventions. | BWD project | None. |
| V9.1 order export | New `order_export.py` CSV/XLSX writer, filtered queries, typed workbook and safety tests using existing BWD DB conventions. `openpyxl` added as the XLSX dependency. | BWD project; openpyxl remains under its installed license | No reference source copied; dependency lock/range and CI install are explicit. |
| Reseller self-service lifecycle | New profile/application/events/scopes/expiry/usage records and Telegram/admin route integration in `reseller.py`, `care.py`, `admin_web.py`, and `telegram_admin.py`. | BWD project | Independent implementation; no external API key or key-management code copied. Legacy keys remain supported. |
| Warranty lifecycle/outbox | New warranty case/event/notification migrations, manual state transitions, evidence-backed expiry, protected delivery and operator review in `care.py`, `admin_web.py`, and `telegram_admin.py`. | BWD project | Supplier operation is not fabricated; no attachment payload code or reference code copied. |
| Supplier registry | New capability protocol, provider registry, health/priority, SKU mapping, quote comparison and durable attempt state in `supplier_registry.py`. | BWD project | New two-provider fixtures only; current live checkout is still CanBoSo-specific. No provider contract code copied. |
| Database benchmark | `reports/v9/benchmark_sqlite_workload.py` creates a private temporary database and deletes it after a sequential local workload. | BWD project | No production database or external DB server was accessed. |
| Reference research reports | Public repository URLs, inspected commit SHAs, source paths, license evidence and limits in REFERENCE_MATRIX.md and linked research reports. | Links/metadata | Code is not redistributed. |

Generated reference clones remain outside the BWD repository. No secret, customer data, reference database, token, archive, or unlicensed code was used.
