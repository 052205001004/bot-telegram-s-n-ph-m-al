# V11 Task 13 — SePay OCB sandbox backend

**Status:** source/mock coverage improved; SePay API authentication and Test Mode delivery remain blocked/unverified. No deployment, migration, credential access, or payment was performed.

## SePay MCP and official contract

The SePay MCP is available in this Codex session. It was used only for official developer documentation (`list_docs` / `fetch_content`); no account/transaction data was fetched and no write tool, webhook replay, or permission change was used. This read-only MCP connection does not run requests with the owner's separate Test Mode API Access token.

Source checkpoint `9f0d8ee845606e0c9506f3ec2049ab15b16c0192` was pushed to `main`; the fetched remote branch SHA matches. Exact-SHA GitHub Actions run [48925725188](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48925725188) passed both the Worker/PostgreSQL mock job and Python test job.

Official SePay documentation establishes:

- Test Mode API v2 uses `https://userapi-sandbox.sepay.vn/v2`; the documented connection check is `GET /bank-accounts` with `Authorization: Bearer <Test Mode token>`. Test and live tokens/hosts are isolated. The token must not be copied into chat or GitHub. Sources: [Sandbox API v2](https://developer.sepay.vn/vi/sepay-api/v2/sandbox), [Test Mode API Access](https://developer.sepay.vn/vi/tien-ich-khac/test-mode/api-access).
- OCB is supported for official Test Mode virtual accounts. An official sandbox VA uses `SBSEPAY` followed by 12 uppercase letters/digits. OCB requires the VA for VietQR. Source: [Test Mode virtual accounts](https://developer.sepay.vn/vi/tien-ich-khac/test-mode/tao-va).
- HMAC signs `{timestamp}.{raw_body}` and sends `X-SePay-Signature: sha256=…` plus `X-SePay-Timestamp`; reject timestamps outside ±5 minutes. Source: [Webhook authentication](https://developer.sepay.vn/vi/sepay-webhooks/xac-thuc), [Webhook security](https://developer.sepay.vn/vi/sepay-webhooks/bao-mat).
- Test Mode has its own fake OCB account, VA, webhook, payment-code rule, API token, transaction simulator, and VietQR simulation. Test Mode simulation is not a real bank transfer. Sources: [Test Mode quickstart](https://developer.sepay.vn/vi/sepay-webhooks/test-mode/bat-dau-nhanh), [Simulated transactions](https://developer.sepay.vn/vi/tien-ich-khac/test-mode/mo-phong-giao-dich), [VietQR simulation](https://developer.sepay.vn/vi/tien-ich-khac/test-mode/mo-phong-tao-ma-vietqr).

The dashboard screenshot/report on record shows the existing Test Mode API key is active but masked and the setup checklist remains 7/8 at **Thử kết nối API**. Its value was not read. No SePay Test Mode API request or actual sandbox webhook delivery was made.

## Source change

The local OCB QR generator previously placed the bank's main account number in VietQR's receiver field even when an OCB VA was configured. The OCB Test Mode contract requires the virtual account there. The Worker now:

- requires an official `SBSEPAY` + 12-character sandbox VA before considering OCB dynamic QR ready;
- builds VietQR with that VA, the OCB BIN (`970448`), server-owned exact integer amount, and the order's payment reference;
- keeps the linked numeric bank account only as a consistency check against OCB configuration;
- retains the existing payment-mode, HMAC, and checkout safety gates.

Python's separate disabled-by-default mock adapter now applies the same OCB Test Mode VA shape validation. No real owner bank or VA value is in source. QR tests use fictitious sandbox fixture values only.

## Acceptance matrix

| Requirement | Result | Evidence / limit |
|---|---|---|
| SePay sandbox API authentication and transaction query | **BLOCKED** | No credential value is exposed to Codex or stored in a reviewed server-side secret field; no read-only SePay API client exists in this source. MCP docs access is not API Access token verification. Exact owner step: use only the existing Test Mode API key, entered into a reviewed encrypted secret field after such a field/adapter exists; never paste it into chat or repo. |
| OCB Test Mode VA contract | **CONTRACT VERIFIED** | Official docs confirm OCB VA support and official sandbox `SBSEPAY` + 12 alphanumeric shape. Actual owner sandbox VA was not fetched or recorded. |
| Dynamic VietQR | **MOCK TESTED** | Local PNG generation accepts the OCB sandbox VA and encodes that VA, exact VND integer amount, and payment reference. No SePay QR page or bank app scan was performed. |
| Payment intent, code, amount and expiry | **MOCK TESTED** | Existing PostgreSQL RPC creates server-side unique payment references with bounded prefix and 16 hex characters, integer amount, and expiry. No public checkout was enabled. |
| HMAC, timestamp and replay protection | **MOCK TESTED** | Worker fixture verifies documented raw-body HMAC and ±300-second freshness. Postgres harness covers duplicate transaction ID and changed-payload conflict; durable RPC controls acknowledgment. |
| Exact amount / underpayment / overpayment | **MOCK TESTED** | PostgreSQL harness asserts under/over payments remain review-only and do not add customer-payment ledger rows or fulfillment jobs. |
| Late payment | **MOCK TESTED** | Harness asserts a transfer after intent expiry expires the intent/order, creates no payment ledger row, and does not fulfill. |
| Ledger and mock fulfillment | **MOCK TESTED** | The integrated Worker→temporary PostgreSQL path verifies an accepted fake HMAC event creates one VND ledger payment and one MOCK fulfillment; cost is recorded once; duplicate delivery cannot create another payment or job. This is not SePay Test Mode. |
| Reconciliation | **PARTIAL** | Database events, hashed identifiers, review outcomes, encrypted raw event, order ledger, and local review data are present. No authenticated SePay v2 poller/cursor or cloud reconciliation UI exists. |
| Live/Test Mode acceptance | **NOT VERIFIED** | No API auth, simulated transaction, SePay webhook delivery, live banking action, refund, or supplier action was performed. `PAYMENT_MODE=MOCK` and checkout-off remain in place; no cloud change was made. |

## Verification commands

Commands run for this checkpoint:

```powershell
.venv\Scripts\python.exe -m unittest test_sepay_payments
npm test --prefix cloudflare/worker
npm run check --prefix cloudflare/worker
npm run test:postgres --prefix cloudflare/worker
```

Results:

- `.venv\Scripts\python.exe -m unittest test_sepay_payments` — **13/13 passed**.
- `npm test --prefix cloudflare/worker` — **51/51 passed**.
- `npm run check --prefix cloudflare/worker` — passed.
- `npm run test:postgres --prefix cloudflare/worker` — **1/1 passed** on disposable PostgreSQL 16. It ran the Worker checkout → signed fixture webhook → atomic database ledger → mock fulfillment chain and underpayment, overpayment, late payment, exact duplicate, changed-payload duplicate, and second-transfer cases. The harness reports explicitly that no SePay sandbox/live payment occurred; all values are local fixtures and all outbound network is mocked.

## Owner actions and boundaries

1. The existing SePay Test Mode API key remains masked and must not be recreated. To verify the dashboard's final **Thử kết nối API** step, the existing token needs to be used by a reviewed server-side sandbox API check; this repository currently has neither the encrypted `SEPAY_TEST_API_TOKEN` field nor that client. Do not place it in plaintext variables, GitHub, logs, or chat.
2. Actual signed webhook acceptance requires a newly confirmed matching Test Mode HMAC secret in SePay and the staging Worker encrypted-secret store. The current stored secret's match/validity remains unverified. Keep `PAYMENT_MODE=MOCK` until that is verified.
3. Use only the fake OCB Test Mode account and VA from SePay's Test Mode. Do not configure the owner's live OCB account or publish a real VietQR.

Task 14 remains TODO until its acceptance criteria are supplied. Telegram/Admin work proceeds independently.
