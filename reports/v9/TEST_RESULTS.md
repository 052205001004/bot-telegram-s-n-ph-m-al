# V9 test results

## Baseline

- SHA: f9fe1d8356e80ce268dfc3554ef7e8fa38535ee1
- Command: .venv\Scripts\python.exe -m unittest -q
- Result: 209 tests passed in 54.137 s.

## V9 implementation checks

- test_stars targeted recovery/replay cases: 3 passed.
- test_internal_inventory: 9 passed in the final focused run.
- Inventory/admin HTTP review, settings and Stars recovery checks passed in focused runs; latest combined focused command passed 17 tests.
- Full suite after final implementation/review: 222 tests passed in 58.833 s.
- py_compile on all 69 root Python files: passed.
- test_docker_config: included in full suite; module closure and Compose variable presence checked.
- docker compose config --quiet: passed. This validates configuration only; no engine/container started.
- git diff --check: passed during implementation review.

Test data used temporary SQLite databases and synthetic codes. No Telegram transport, CanBoSo purchase, real payment, or supplier endpoint was contacted. No performance benchmark was run.

## V9.1 worktree checks (not yet committed)

- Baseline at `36e2f44293f899b8b619fd84f85e3f034d3f67bd`: `.venv\Scripts\python.exe -m unittest -q` passed 222 tests in 58.822 s before V9.1 source changes.
- After export implementation: `.venv\Scripts\python.exe -m unittest -q test_order_export test_admin_web` passed 40 tests in 15.046 s.
- After balance adapter implementation: `.venv\Scripts\python.exe -m unittest -q test_supplier` passed 5 tests.
- First follow-up combined run exposed one test-fixture Mock context-manager issue; the fixture was corrected and the focused supplier suite rerun successfully.
- Full regression has not yet been rerun after V9.1 changes. `python` from the global PATH lacks repository dependencies; all test evidence above uses the project `.venv`.
- No live Telegram, supplier, payment, Docker Engine or production database was touched. Spreadsheet readback uses `openpyxl` against generated fixture files.

## V9.1 final offline verification (worktree before shipping)

- Complete regression: `.venv\Scripts\python.exe -m unittest -q` — **246 tests passed** (37.369 s). This includes the inherited 222-test suite plus 24 added assertions/tests. An earlier full run exposed three failures (new API text expectation, notification fixture isolation, Docker runtime import closure); each was corrected and the full suite passed without removing assertions.
- Focused warranty/admin/Telegram/localization/Docker/supplier-registry check: **62 tests passed** (22.373 s); the separate provider-registry suite passed 3 tests, including two-provider ranking and ambiguous-timeout failover prevention.
- Python syntax/compile pass: **71 root Python files** compiled using the project venv.
- Local HTTP tests exercised authenticated dashboard export and warranty notification review; review replay returned conflict and generated one audit/review row.
- Three repeatable temporary SQLite workload runs (250 sequential checkout/payment pairs, 50-row read and XLSX export) are recorded in `DATABASE_COMPARISON.md`; the script cleans up its own temporary DB. No production DB was opened.
- `git diff --check` passed before final docs. Dockerfile runtime module closure is covered by `test_docker_config`; no Docker Engine/container was started.
- No live Telegram update, CanBoSo request/purchase, payment/refund, second-provider call, production migration, or deployment was performed.

## V9.1 final supplier safety review

- Independent reviews identified late-response, cross-registry stale-lease, and malformed terminal-claim failover risks. The implementation now blocks review while an in-process provider call remains active and requires the supplier outcome to carry a literal boolean `terminal=True` before enabling failover. That contract means the supplier has fenced/closed the operation so a delayed request cannot be accepted later; no production adapter currently implements or verifies it.
- A nonterminal “not found” response, timeout, unknown result, or absent supplier adapter leaves the order quarantined. Outcomes update only their original attempt. Regression coverage uses an active call and a second registry sharing the same temporary SQLite database.
- Focused supplier/warranty tests after the final malformed-claim regression: **26 passed**.
- Final full regression after the order-group schema/model draft and payment filters: `.venv\Scripts\python.exe -m unittest -q` — **254 passed in 44.882 s**.
- Focused affected suites: supplier/warranty 26 passed; Admin Web 28 passed; shop/order export 26 passed; checkout/Stars/fulfillment 29 passed. Compile-all and `git diff --check` are rerun during the final shipping check. No Docker Engine, live API, payment or supplier was used.
