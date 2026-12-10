# V9 source provenance

| BWD change | Provenance | License | Attribution |
|---|---|---|---|
| Encrypted internal license inventory | New independent implementation in internal_inventory.py, based on BWD SQLite schema and existing cryptography dependency. Design was informed by comparison of inventory patterns in MIT/unlicensed references; no source text or function was ported. | BWD project | No third-party attribution required. |
| Stale Stars send recovery | New additive migration/transition in stars.py and test_stars.py, from BWD's observed SENDING state and external-send ambiguity. No reference code copied. | BWD project | None. |
| Admin route/UI and config wiring | New code in admin_web.py, shop.py, worker.py, Compose and env example, using existing BWD route/auth/migration conventions. | BWD project | None. |
| Reference research reports | Public repository URLs, inspected commit SHAs, source paths, license evidence and limits in REFERENCE_MATRIX.md and linked research reports. | Links/metadata | Code is not redistributed. |

Generated reference clones remain outside the BWD repository. No secret, customer data, reference database, token, archive, or unlicensed code was used.
