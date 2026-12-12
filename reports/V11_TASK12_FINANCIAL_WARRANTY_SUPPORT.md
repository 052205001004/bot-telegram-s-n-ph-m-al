# V11 Task 12 — Financial ledger, warranty, and customer support

Date: 2026-12-12 (Asia/Bangkok)

## Result

**PARTIAL — local Python/Admin functionality verified; shared cloud Admin/Worker finance integration remains incomplete.**

Added owner-authenticated CSV and XLSX export for the existing append-only financial event ledger in the loopback Admin. Exports use the payment page's date, customer, search, and event-type filters, are bounded to 10,000 rows, keep currencies on separate rows, redact Telegram Stars charge references and idempotency keys, and neutralize spreadsheet formulas in untrusted text.

## Existing implementation reused and verified

- `financial_ledger.py` provides append-only `SALE`, `REFUND`, supplier expense, payment fee, warranty expense, operating expense, and balance adjustment events. Event currency is explicitly `VND`, `XTR`, or `USD`; amounts remain denominated in their original currency. Idempotency-key replay with changed facts is rejected. Expense and adjustment events require an actor and evidence note.
- `customer_credit.py` is a separate non-cash credit journal, with reason, actor, order ownership validation, idempotency, atomic balance updates, and append-only transaction records. It is not connected to checkout and cannot substitute for Telegram Stars payment.
- `refund_approval.py` and the Stars refund flow keep customer requests separate from owner decisions and provider reconciliation. No ordinary refund is auto-approved. Tests cover customer ownership, duplicate requests/transitions, actor authorization, changed-key replay, pending/unknown Stars outcomes, and compensation credit as a distinct event.
- `care.py`, `support_contact.py`, and the Telegram support handler reuse customer-owned tickets and warranty cases. New warranty cases start with `UNKNOWN` eligibility; the owner must record a verified policy/expiry before the system can consider it eligible. Customer history hides internal supplier references. Support is configured to `@Lehoaibao09` and asks for an order identifier and issue details.
- The Admin's existing profit screens show revenue, confirmed costs, expense classes, and by-order/day/month/product views. Gross contribution is unavailable when revenue/cost pairing is incomplete, and net profit is explicitly unavailable while fees or operational costs are incomplete.

## Change

- Added `GET /payments/export.csv` and `GET /payments/export.xlsx` to the loopback Admin. Both remain behind the existing Admin authentication. The UI links preserve filters from `/payments`.
- Spreadsheet output escapes formula-like values. Stars charge references remain redacted. Exports fail with a filter suggestion when the bounded row limit is exceeded.
- This export reads the existing local SQLite Admin ledger. It does not create a second ledger and does not claim that the Worker/Supabase Admin is connected to these SQLite records.
- Added owner-authenticated recording of store-level `OPERATING_EXPENSE` events without a fabricated order ID. Other order-scoped expense types still require a real order. The entry requires actor/evidence, uses an idempotency key, writes an append-only ledger row, and records a `shop_expense` audit event targeting `STORE`.

## Verification

- `.venv\Scripts\python.exe -m unittest test_admin_web test_financial_ledger` — **50 passed** after the operating-expense change.
- Previous focused Task 12 suites: `.venv\Scripts\python.exe -m unittest test_admin_web test_financial_ledger test_refund_approval test_care test_customer_credit test_warranty_telegram test_support_contact` — **94 passed** before this latest change.
- Current checkpoint `6c8f6bbd03a5e45d7e4b335d5e1e02ef4e201a1b` is pushed and remote-matched. Exact-SHA Actions [48931671511](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931671511) passed Python 456, Worker 51 and PostgreSQL integration 1 (508 total; zero failures).
- `.venv\Scripts\python.exe -m py_compile admin_web.py financial_ledger.py test_admin_web.py test_financial_ledger.py` — passed.
- `git diff --check` — passed.
- Feature commit `af58e0eb0a7b5a0e261888a25bb3415f914d6c43` is pushed to `main`; GitHub Actions run [48923877517](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48923877517) passed Python, Worker, syntax and isolated PostgreSQL jobs for that exact SHA.
- Fixtures were local and synthetic. No staging migration, deployment, payment, Stars refund, credit issuance, supplier call, or customer data operation occurred.

The updated Task 07 and Task 12 progress/status entries are recorded in the current main checkpoint. Task 12 remains partial because the shared cloud ledger and Admin workflows are incomplete.

## Remaining gaps and limits

- The V2.4.2 shared Worker/Supabase Admin currently exposes a bounded recent-ledger read; its canonical ledger schema is VND-only and its RPC does not expose the detailed local ledger projection or CSV/XLSX exports. The Worker dashboard does not yet provide a completeness-qualified net profit report across supplier, inventory, manual-service, fees, warranty and operating costs.
- Shared Worker/Supabase customer ownership and warranty-case workflow remain incomplete. Prior progress records that `web_store_orders` lacks a customer principal relation; do not expose cross-customer history or warranty details until that link exists and is authorized.
- Local warranty/support/finance features and their tests are not evidence of cloud Admin integration, staging migration, deployment, or live Telegram interaction.
- No database schema change was needed for this local export slice. Cloudflare credentials are unavailable in this checkpoint; no Worker deployment is claimed.

The Task 12 acceptance is therefore **not complete**. The new store-level expense path is local Python/Admin mock functionality, not the shared Worker/Supabase ledger. Preserve the cloud integration gaps in the queue.
