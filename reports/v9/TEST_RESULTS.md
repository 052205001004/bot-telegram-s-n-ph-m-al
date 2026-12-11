# V9 test results

## V9.7 narrow upgrade-account follow-up

- The earlier single-email `upgrade_account` path was based on a mistaken contract interpretation; the current correction blocks it because the API requires `customer_accounts` identifiers. Focused `.venv\Scripts\python.exe -m unittest -q test_supplier test_purchase test_supplier_checkout test_fulfillment test_shop` passed **79/79 in 7.748 s**. Full `.venv\Scripts\python.exe -m unittest -q` passed **404/404 in 93.076 s**. `.venv\Scripts\python.exe -m compileall -q -x "^work\\" .`, `git diff --check`, and `docker compose config --quiet` passed. This was fixture/mock and local configuration validation only; no authenticated supplier API, Telegram service, live payment or purchase was run. The live purchase lock and credentials were unchanged.
- Independent test run initially hit a one-off Windows `ConnectionAbortedError [WinError 10053]` in `test_authenticated_admin_can_resume_only_balance_held_supplier_order`; that test passed alone **1/1**, and a full rerun passed **404/404 in 116.097 s**, so the socket issue did not reproduce. The independent review then identified and the follow-up source commit `e8bd3c0c6b45fcfefd9ea32924be30bcfe69e2bc` fixed an upgrade `paid` response missing payment evidence: pending now requires `finalQuantity=1` and valid payment amount/currency; incomplete responses remain review-only without retry. Focused independent suite passed **80/80 in 33.882 s**; final full regression passed **405/405 in 104.270 s**. Compileall, diff check, Compose config passed again. No external APIs were called.

## V9.4 HitMeow reseller core

- Paginated P0 reconciliation queue, source commit `10056cfea81ef4419999dc20e2b8b5c6089ceb0e`: focused queue and authenticated-route tests **2/2**; full `.venv\Scripts\python.exe -m unittest -q` **399/399 in 79.507 s**. Admin lists all durable in-progress/review supplier, delivery and refund jobs across pages; invalid page values return 400; sensitive payloads remain masked and no supplier call is triggered. Compileall, `git diff --check`, and `docker compose config --quiet` passed. Local/mock only; provider/payment reconciliation is not live verified.

- Evidence-bound operating expense continuation, source commit `02d4d5c805ad23a632fd338542ef09e7612d2b35`: focused ledger/Admin suite **45/45**; full `.venv\Scripts\python.exe -m unittest -q` **399 tests passed in 112.184 s**. Financial-ledger v4 preserves prior events and append-only protections; Admin lists operating expenses by order/day/month/product and in separate totals, retains currency and labels missing evidence rather than implying zero. `compileall`, `git diff --check`, and `docker compose config --quiet` passed. Mock/local only; net profit remains unavailable and V9.6/V9.1 ratios are unchanged.

- Manual warranty supplier-reference tracking: `.venv\Scripts\python.exe -m unittest -q` — **368 tests passed in 71.661 s**; focused warranty route, migration, privacy, and English Admin tests **4/4**. Admin records a bounded supplier reference with actor/evidence and append-only history; repeat submissions do not duplicate records, CSRF is enforced, and customer warranty history does not expose internal references. Independent review found no blockers; compile, diff and Compose validation pass.
- Admin expense/profit localization: `.venv\Scripts\python.exe -m unittest -q` — **367 tests passed in 79.393 s**; focused English-page, payments-page and report tests **3/3**. Fixed text nodes for the expense type selector and per-order/grouped cost reports are translated in English; dynamic data remains untouched. Independent review found no blockers; compile, diff and Compose validation pass.
- Periodic cost report continuation: `.venv\Scripts\python.exe -m unittest -q` — **367 tests passed in 188.570 s**; focused dashboard aggregation passed **1/1**. Payment-fee and warranty-expense totals now flow into per-order, UTC day/month, and product rows, separately by original currency; gross margin and net profit labels remain distinct. Independent review found no blockers; `py_compile`, `git diff --check`, and `docker compose config --quiet` pass.
- Per-order cost-detail continuation: `.venv\Scripts\python.exe -m unittest -q` — **367 tests passed in 122.013 s**; focused expense/order report tests passed **2/2**. Per-order rows now show recorded payment fees and warranty expenses by currency, and distinguish “Chưa ghi nhận” from confirmed zero costs. Changed modules compile, `git diff --check` passes, and `docker compose config --quiet` passes without starting the engine.
- Financial expense continuation: full `.venv\Scripts\python.exe -m unittest -q` — **367 tests passed in 66.857 s**. Focused ledger migration/validation, Admin expense route and profit report tests passed **4/4** before the full run; the subsequent report-label regression and ledger/Admin focused checks passed **10/10**. The v2→v3 ledger migration preserves existing rows and append-only triggers; manual payment-fee and warranty-cost events remain evidence-bound and idempotent. Changed modules compile, `git diff --check` passes, and `docker compose config --quiet` passes without starting the engine.

- Previous core full regression: `.venv\Scripts\python.exe -m unittest -q` — **354 tests passed in 133.671 s**.
- Priority continuation full regression: `.venv\Scripts\python.exe -m unittest -q` — **365 tests passed in 67.788 s**.
- Focused metadata/UI/checkout suite passed **63/63**; independent reviewer runs over supplier/catalog/checkout/fulfillment passed **47/47**, then the final full-diff review suite passed **79/79** with no blocking findings. Architect review passed for mock/source scope. Changed-module `py_compile`, `git diff --check`, and `docker compose config --quiet` passed. Compose config validation only; no Docker Engine or container was started.
- The continuation retains supplier promotions and purchase requirements, rejects missing required metadata, fails closed across quote/replay/pre-checkout, revalidates the paid job before purchase, and labels unsupported products “automatic checkout unavailable” in VI/EN. Existing catalog schema upgrades preserve old rows but mark unseen metadata unknown until refresh.
- Shipping: commit `bca6b44a6c13dce817dfd3ac23bd9969fcd11c55` was pushed to `main`; fetch confirmed exact equality with `origin/main`.
- Tests use temporary SQLite databases, synthetic supplier responses and fake HTTP/Telegram transports. No authenticated supplier request, live payment/refund/purchase, or live Telegram send occurred.
- Source commits: `d5e6d66`, `fa718bd`, `786f411`, `f80279f`; compatibility test fixtures: `ee4e32a`. Independent source review passed at `cd6740a6806b2d031102f3e2b26e99d3708d588c`.
- The source/documentation checkpoint `611e2d2f62978ca7d90609e4adb71f1fa8d3f97f` and final handoff checkpoint `e46cc9a7d42118342a667d70218058f25222d587` were pushed to `main`; fetch confirmed exact equality with `origin/main` at the final checkpoint.

## V9.2 integration

- Focused integration/regression: 100 tests passed across customer credit, refund approvals, support contact, Telegram/Web Admin, migrations and support callbacks.
- Full offline regression: `.venv\\Scripts\\python.exe -m unittest -q` — **324 tests passed in 65.007 s** after correcting Dockerfile module closure and legacy support wording expectations.
- Changed Python modules passed `py_compile`; `git diff --check`, Dockerfile runtime module-closure test, and `docker compose config --quiet` passed.
- Fake/local transports only. No Telegram/CanBoSo API, live payment/refund, Docker Engine/container, or deployment was used.
- Delivery: source commit `7f69a26943ec8c1ab4757a4a2d81703c4bf4c1f5` and the documentation checkpoint were pushed to `main`; fetched remote comparison passed after both pushes.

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

## V9.1 continuation verification

- `test_supplier_providers`: **8 passed** using fake CanBoSo responses, local mock provider and synthetic encrypted inventory. No live provider call was made.
- `test_reseller test_care`: **26 passed**, including legacy expiry migration and active warranty notification send guard/heartbeat.
- `test_internal_inventory`: **12 passed**, including the corrected EXPIRE audit action.
- `test_shop test_stars test_telegram_ui test_fulfillment test_supplier_checkout test_refunds`: **66 passed**, covering group checkout, sequential Stars invoice coordination and resume.
- `test_financial_ledger test_admin_web test_refunds test_stars`: **46 passed**, covering atomic sales/refunds, masked charge references, and CSRF/idempotent evidence-bound expense entry.
- `test_supplier_registry`: **9 passed** after quarantine was changed to ignore in-process active provider calls.
- Last complete full run after provider adapter, group checkout, ledger integration and reseller/warranty fixes: **277 tests passed in 57.879 s**. After adding the expense route, one full run passed 277 before the final test was added; the next run reached 278 tests but exposed the active-call quarantine race. The fix is now covered by the focused 9-test suite; record the final full-run result below after rerun.
- AST scan: **75 root Python files and 798 symbols**. `test_docker_config test_schema` passed 4 tests. `compileall` and `git diff --check` passed before the final supplier race fix; rerun before shipping.
- After that run, Admin Web received the VI/EN cookie selector/common payment translation, encrypted warranty attachment storage/configuration, and authenticated multipart upload/download. Final complete regression: `.venv\Scripts\python.exe -m unittest -q` — **283 tests passed in 58.058 s**.
- Final static/config checks: `.venv\Scripts\python.exe -m compileall -q -x "^work\\" .`, `git diff --check`, and `docker compose config --quiet` all passed. Current AST inventory: **77 root Python files, 817 class/function/method symbols**.
- Encrypted attachment tests use synthetic PNG bytes and temporary SQLite. Telegram `getFile`, live bot, supplier POST, real payment, Docker Engine, and deploy were not exercised.
- Shipping SHA and remote comparison are appended below after push.

## V9.1 continuation final verification

- Full regression after Telegram warranty ingress and Admin locale/audit changes: `.venv\Scripts\python.exe -m unittest -q` — **290 passed in 104.890 s**.
- Focused Admin Web and Telegram Admin suites: **48 passed in 24.662 s**. The HTTP audit checks eight primary admin pages; exact-node translation preserves user-entered product/message text. Telegram Admin English tests cover help, fixed errors, localized warranty actions and customer/order summaries.
- Focused customer localization run: `.venv\Scripts\python.exe -m unittest -q test_bot_locale test_care test_telegram_ui test_wallet test_order_export` — **71 passed in 41.920 s**, covering language persistence, menu/catalog/cart, Stars and order history, wallet, restock, reseller API, support/warranty and generic English errors.
- Warranty attachment/storage/Telegram ingress plus Docker closure tests: **9 passed**. Fake Bot API file metadata/download transports verified owner isolation, explicit caption opt-in, signature/size checks and safe duplicate persistence.
- Focused combined customer/reseller/Admin/payment-review/restart journeys: `.venv\Scripts\python.exe -m unittest -q test_v91_e2e` — **2 passed**. It covers Telegram UI callbacks through MOCK payment, worker restart, delivery, order history and warranty; plus reseller mock checkout, Admin review visibility and Stars stale-send review after restart.
- Final full regression after adding both journey tests: `.venv\Scripts\python.exe -m unittest -q` — **292 passed in 94.358 s**.
- Current AST inventory: **80 root Python files and 847 class/function/method symbols**. Regenerated `FUNCTION_LEVEL_COMPARISON.md` and the fixed 40-row/20-group register: 37 applicable, 26 offline-verified, 36 source-present, 0 live-verified.
- `.venv\Scripts\python.exe -m compileall -q -x "^work\\" .`, `git diff --check`, and `docker compose config --quiet` passed. Compose config was validated without starting Docker Engine or a container.
- Telegram docs checked against Bot API **10.5** (changelog dated 2026-11-22) and official `getFile`: the documented download limit is 20 MB; BWD intentionally enforces 5 MiB. The bot uses Python's standard-library HTTPS adapter, not an installed Telegram client library.
- No live Telegram `getFile`, supplier POST, payment, deployment, Docker Engine or production database operation occurred.
- Source implementation and integrated E2E commit: `33043516cf6c15a90f1018a70c1408ce0d8be016`; pushed to `origin/main`, then `git fetch origin` confirmed `HEAD` and `origin/main` matched at that SHA. A follow-up documentation commit records this source SHA in the fixed register.
