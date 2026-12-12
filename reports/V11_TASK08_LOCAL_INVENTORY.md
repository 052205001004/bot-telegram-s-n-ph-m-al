# V11 Task 08 — Local Inventory

Date: 2026-12-12 (Asia/Bangkok)

## Implemented

- Extended the existing encrypted SQLite `InternalInventory` module; no second inventory store or alternate catalog was introduced.
- Inventory schema v3 preserves existing encrypted items, adds per-batch cost and received timestamp, and supports `QUARANTINED` and `DEFECTIVE` item states.
- Manual, CSV and XLSX imports accept cost per item and optional expiry. Admin now requires a server-side preview before enabling import; preview reports counts, duplicate status and masked samples only. XLSX stays static-text-only and rejects formulas.
- Duplicate checks remain HMAC-fingerprint based. The preview and export paths select no delivery payload or ciphertext.
- Allocation selects non-expired stock by earliest expiry, reserves inside the caller's SQLite transaction, and records batch cost to the existing append-only MOCK financial ledger when the order is delivered.
- Admin shows batch counts by state, per-item cost/date/expiry, a low-stock alert at three items, quarantine/defect actions, and aggregate CSV export. Routes remain authenticated and MOCK-only.

## Verification

| Check | Result |
|---|---|
| `test_internal_inventory` | PASS, 15 tests: encryption, migrations, committed expiry before payment reservation, expiry-priority allocation, concurrent same-order replay, no partial allocation, duplicate import and cost ledger. |
| `test_admin_web` | PASS, 41 tests. Includes CSV text preview, XLSX preview, protected import, aggregate CSV export, no payload leakage, and non-MOCK denial. |
| `python -m py_compile internal_inventory.py admin_web.py test_internal_inventory.py` | PASS. |
| `git diff --check` | PASS before final commit. |
| GitHub Actions | PASS on exact source commit `cef68893cebc5fa09fa3cc5b3a0f7806e736ef73`; [run 48909433495](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48909433495) passed Python, Worker and PostgreSQL mock jobs. |
| Cloud Worker / shared Supabase integration | NOT CHANGED in this task. The separate Admin V2.4.2 Worker inventory API remains read-only; this implementation completes the existing Python Admin/local inventory module. |
| Staging / live inventory | NOT TESTED. Only isolated temporary SQLite fixtures were used. |

## Limits and safety

- All imported payloads and costs in tests were fake. No real license or activation data was imported or exported.
- Local inventory reservations are created only after the mock payment-confirmation step in the existing flow. There is no pending-payment reservation to expire; stock expiry is committed before reservation/payment is attempted. Paid reservations remain attached to their order for delivery or owner review and are not automatically released on a timer.
- Cloud Admin V2.4.2 is still read-only for inventory and is not connected to this local SQLite module. Do not claim shared cloud inventory or live fulfillment acceptance from these results.
- No supplier API, HitMeow wallet, checkout, live payment, or deployment was used.

## Checkpoint

Commit `cef68893cebc5fa09fa3cc5b3a0f7806e736ef73` is pushed to `main` and matches `origin/main`. Exact-SHA GitHub Actions run [48909433495](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48909433495) passed.
