# SePay OCB integration — V10 continuation

## V11 Task 13 superseding checkpoint — 2026-12-12

The historical notes below describe earlier sessions and may say the SePay MCP was unavailable, no local QR renderer existed, or the Worker used a different runtime configuration. For the current Task 13 evidence, use [V11 Task 13 report](V11_TASK13_SEPAY_OCB_SANDBOX.md): SePay MCP is available for read-only developer documentation, the OCB VietQR source now uses the documented Test Mode VA, and API-key/HMAC/live Sandbox acceptance remains explicitly unverified. No account or transaction data was fetched through MCP, and no production or staging configuration was changed.

## Fresh Test Mode / Telegram 503 check — 2026-12-12

- SePay Skill v1.0.4 is loaded. No SePay MCP is connected and the `sepay` CLI is not installed. No package or MCP was installed.
- The owner-controlled Test Mode API Access page displayed one active key named `LHBAppPremiumAI Shop test mode`; the value remained masked. The setup checklist is still 7/8. Selecting **Thử kết nối API** returned to the API Access page without displaying a connection result.
- Current SePay documentation defines the connection test as `GET https://userapi-sandbox.sepay.vn/v2/bank-accounts` with a Bearer token. Cloudflare Worker Settings contains no SePay API token secret. API authentication and transaction listing therefore remain **NOT VERIFIED**; do not create a duplicate key or copy the token into chat/repo.
- Public staging probe (no credentials supplied): `/api/config` returned HTTP 200 with `mode=MOCK`, checkout false, payments false; unauthenticated `/webhooks/telegram` returned 401; unauthenticated `/webhooks/sepay` returned 503. Source confirms the latter is the deliberate `PAYMENT_MODE=MOCK` guard. This probe did not reproduce a Telegram 503, and does not establish authenticated Telegram delivery.
- Worker tests **45/45**, `npm run check` passed, and PostgreSQL Worker integration **1/1** passed. Fixture coverage includes HMAC validation/replay protection, local dynamic VietQR, payment checks, ledger persistence, mock fulfillment and duplicate suppression. These are **mock/local only**, not SePay API or Test Mode evidence.
- `SEPAY_WEBHOOK_SECRET` exists as an encrypted Worker secret, but its value and match against the Test Mode webhook were not read or verified. The historical handoff requires a fresh matching sandbox HMAC through owner-controlled secret entry before a signed delivery. `PAYMENT_MODE` remains MOCK.

Updated: 2026-12-12 (Asia/Bangkok)
Source base: `0dd17b011b5ee40f38cb689df8af4c9d5e946ba3` (`main`, equal to `origin/main` at start of this slice). Source checkpoint: `488d2aee6c0e55af3a341ba85f42b3b1707c4ded` (pushed and fetch-verified against `origin/main`).

## V10 staging continuation — current checkpoint

An earlier deployed Worker snapshot was connected to the separate Supabase staging project and returned `mode=SANDBOX`, with checkout and payments disabled. The latest public probe after SHA `63d6c83985950832a693769b40f96a88762785f1` instead returned `mode=MOCK` and an empty product list. Treat the current cloud catalog connection as unresolved. No customer order, supplier purchase, Telegram delivery, or live transfer was enabled. The staging Worker has encrypted Supabase and webhook secrets; neither value is included in source or reports. The previously exposed staging key was rotated and revoked after the dashboard accessibility output exposed it.

An authenticated SePay **Test Mode** webhook was configured for only the fake OCB account/VA, incoming transfers, JSON, HMAC-SHA256, and payment verification. Automatic retry on non-2xx is enabled. One simulated 1,000 VND test event used an unissued `LHB...` reference because checkout is disabled. SePay reached the Worker over HTTPS and received HTTP 200 in 2.387 seconds, but rejected the response because the committed review result was `{ "success": false }`; the simulator marked that webhook delivery failed. The database review row was not independently queried, so durable cloud persistence is not yet claimed. SePay documentation requires HTTP 200/201 with `{"success": true}` and says a 200 response with a different body is not retried.

The source fix now separates transport acknowledgment from payment confirmation: only after the atomic RPC returns a recognized durable result will the Worker return exactly `{"success": true}`; database errors, invalid/unrecognized results, and missing results still return retryable 503. A `review` outcome remains unpaid and does not create a fulfillment job. Unit coverage includes this unmatched-payment behavior. Commit `a95b6f60949dba173760a4df46e78c6e9328db5b` was observed at 100% traffic, and `/api/config` then reported SANDBOX with checkout/payments disabled. A second fake event received HTTP 503 with `{"error":"webhook_disabled"}`. After SHA `63d6c83985950832a693769b40f96a88762785f1`, a fresh public probe returned `mode=MOCK`, checkout/payments disabled, and an empty product list. The newer runtime result supersedes the earlier SANDBOX/catalog check; runtime configuration and catalog binding need reconciliation before further cloud acceptance. The owner deferred credential/browser changes. This is not a BWD order payment. PostgreSQL integration and CI run [48732212782](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48732212782) passed on SHA `63d6c83985950832a693769b40f96a88762785f1`. No successful SePay sandbox webhook is claimed.

This report records the OCB-specific continuation. The OCB account and VA replace the earlier VPBank payment configuration request. Telegram digital goods remain on Telegram Stars; a SePay channel is allowed only for a separate non-Telegram storefront. No bank details, QR data, transaction payloads, tokens, or account holder data are committed here.

## Acceptance gates

| Gate | Status | Evidence / limit |
|---|---|---|
| `SEPAY_SKILLS_VERIFIED` | PASS | Official SePay Codex skill 1.0.4 is already installed locally (MIT); no duplicate installation. |
| `SEPAY_MCP_VERIFIED_IF_USED` | NOT USED | No SePay MCP connector or CLI is available in this session. No new connector was configured. |
| `OCB_ACCOUNT_LINKED` | PASS (read-only dashboard) | The authenticated SePay dashboard showed an OCB API connection. No account mutation was made. |
| `OCB_VA_VERIFIED` | PASS (dashboard status only) | The owner-provided OCB virtual-account entry appeared active. Dashboard indicated no balance event received yet; that is not a live payment verification. |
| `OCB_VIETQR_GENERATION_PASS` | BLOCKED | Read-only SePay QR page showed OCB with the VA selected, but no order amount or payment reference in the current preview; it displayed a hosted `vietqr.app` image URL. The URL was not opened separately or downloaded. No order-specific QR is generated in BWD. No local QR encoder is installed, and using the hosted URL would disclose bank/VA details to a third party. A payment-code prefix/template still needs confirmation; source will not invent one. |
| `OCB_WEBHOOK_AUTHENTICATION_PASS` | PASS (fixture/mock only) | `SePayPayments.verify_signature` checks HMAC-SHA256 over `timestamp + b'.' + raw_body`, constant-time comparison, and the documented ±300 second timestamp window. Exact OCB account, VA, incoming direction, code, amount, expiry, and transaction time are validated before payment state changes. |
| `OCB_WEBHOOK_DEPLOYED` | PASS (staging config) | HTTPS Cloudflare Worker and authenticated SePay Test Mode webhook are configured for only the mock OCB account/VA. The Worker response guard still returns `webhook_disabled`; delivery acceptance is not verified. |
| `PAYMENT_RECONCILIATION_PASS` | PARTIAL (mock) | A separate SePay intent/event store supports exact reference/amount matching, late/unknown events, encrypted raw payload retention, atomic SQLite state transitions, and provider retries after database failure. There is no transaction API poll/reconciliation worker or manual-review UI. |
| `DUPLICATE_PAYMENT_PROTECTION_PASS` | PASS (fixture/mock only) | Unique provider transaction ID, immutable payment-reference terms, payload-digest conflict detection, SQLite `BEGIN IMMEDIATE`, and a one-payment-per-intent conditional update. Concurrent fixture events result in one paid intent. |
| `SEPAY_SANDBOX_VERIFIED` | PARTIAL / BLOCKED | First fake event reached the pre-fix Worker (HTTP 200, rejected body). A second fake event got HTTP 503 `webhook_disabled`. The latest public probe after SHA `63d6c83985950832a693769b40f96a88762785f1` reports MOCK with an empty product list, so the earlier SANDBOX result is stale. Owner deferred credential/browser changes. No event is a confirmed order and no live transfer occurred. |
| `SEPAY_ADMIN_DASHBOARD_VERIFIED` | NOT RUN | No OCB payment/event/exception dashboard or export view was added. Existing Admin pages were not changed to expose personal bank transactions. |
| `OCB_COST_QUOTA_VERIFIED` | PARTIAL | Dashboard showed the Free plan. Public SePay pricing currently lists 50 transactions/month and allows overage billing; OCB is listed among supported banks. This does not verify an OCB-specific connection/VA fee or guarantee a zero-cost monthly total. No checkout is enabled. |
| `HITMEOW_MOCK_FULFILLMENT_PASS` | NOT RUN for SePay | Existing Stars/supplier mock suites do not prove a SePay-to-order-to-HitMeow path. This isolated adapter intentionally does not write Telegram order rows, call supplier purchase, or deliver goods. |
| `FINAL_REGRESSION_PASS` | PASS (CI) | Worker suite **20/20**, `npm run check`, `npm run test:postgres`, and Python `unittest` passed. CI [48732212782](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48732212782) completed successfully on SHA `63d6c83985950832a693769b40f96a88762785f1`. Earlier Python/SePay totals refer to the historical isolated Python adapter. |
| `CLOUD_STAGING_VERIFIED` | PARTIAL / BLOCKED | Separate Supabase staging schema and Cloudflare Worker exist, but the latest public Worker probe reports MOCK with an empty product list. Runtime catalog binding and the SePay webhook path remain unverified; the separate direct-upload Pages project is still empty. |
| `OCB_LIVE_PAYMENT_VERIFIED` | NOT RUN | No real transfer or live webhook was made/received. The dashboard showed no received balance event. |
| `PRODUCTION_READY` | NO | Terms/consent approval and actual checkout remain disabled; successful SePay sandbox acknowledgment, cloud order/ledger, mock fulfillment, Admin review, and live-provider gates remain incomplete. |

## Implemented source

- `sepay_payments.py` is an isolated, disabled-by-default payment-intent and webhook-verification primitive. It accepts only `MOCK` or `SANDBOX` mode; there is no `LIVE` switch.
- `sepay_payment_intents` stores unique reference, exact integer VND amount, expiry and state. Reusing a reference for changed terms is rejected.
- `sepay_webhook_events` stores the event digest and an AES-GCM encrypted raw payload, plus only account last-four digits outside the encrypted payload. Database errors propagate before success is acknowledged, leaving the intent pending for safe provider retry.
- Only exact `gateway == OCB` after case/space normalization is accepted; account, official VA, incoming direction, extracted payment code and exact amount must match. Unknown, under/overpayment, wrong-account, wrong-VA, late, duplicate and invalid-time cases do not mark an intent paid.
- This module has no HTTP route, QR renderer, public checkout, supplier purchase, Telegram delivery, refund, bank API client, or background reconciliation worker. It is not wired to Telegram Stars or the customer order schema.
- `.env.example` includes empty placeholders with `SEPAY_ENABLED=0` and `SEPAY_MODE=MOCK`; no owner-provided bank value is present.

## Verification

Focused command:

```powershell
.venv\Scripts\python.exe -m unittest -v test_sepay_payments
```

Result: **13/13 passed**. Coverage includes successful HMAC fixture, encryption-at-rest check, duplicate and concurrent delivery, account/VA/bank/direction/amount rejection, future transaction time, unknown reference, expiry, stale/bad signature, configuration fail-closed, immutable terms, and database failure followed by retry.

These are source/fixture tests only. They are not a SePay sandbox test, OCB transfer, live webhook, or supplier fulfillment acceptance.

## Official contract evidence

- SePay HMAC signs `{timestamp}.{raw_body}` and uses `X-SePay-Signature: sha256=...`, `X-SePay-Timestamp`, and a five-minute replay window: [SePay HMAC authentication](https://developer.sepay.vn/vi/sepay-webhooks/xac-thuc).
- Webhook payment matching fields include `accountNumber`, optional `subAccount`, `code`, `transferType`, and `transferAmount`: [SePay webhook integration](https://developer.sepay.vn/vi/sepay-webhooks/tich-hop-webhook).
- API-connected OCB without SMS is VA-only, and the VA appears in `subAccount`: [SePay supported bank accounts](https://developer.sepay.vn/vi/sepay-webhooks/tai-khoan-ngan-hang). The authenticated dashboard showed the OCB connection and active VA; its status said no balance event had arrived. The QR page required selecting the VA.
- OCB VietQR requires an official VA; official-VA QR uses the VA as `acc`. The sample hosted QR endpoint is not used because it would disclose account data to the QR host: [SePay VietQR generation rules](https://developer.sepay.vn/vi/tien-ich-khac/tao-qr-code).
- Test Mode has its own simulated VietQR flow and is not equivalent to a production payment: [SePay Test Mode VietQR simulation](https://developer.sepay.vn/en/tien-ich-khac/test-mode/mo-phong-tao-ma-vietqr).
- Current public plan table lists Free at 50 transactions/month and states overage can be billed; OCB is among the supported banks. OCB-specific fees/eligibility still need owner confirmation: [SePay pricing](https://sepay.vn/bang-gia.html).
- Telegram digital goods continue to use Stars: [Telegram Stars payments](https://core.telegram.org/bots/payments-stars).

## Owner actions / remaining work

1. Keep the API key shared in chat revoked/replaced as already requested in `reports/OWNER_ACTION_REQUIRED.md`; never paste its replacement into chat or this repository.
2. In the owner-controlled SePay dashboard, confirm the payment-code template/prefix and any OCB/VA charges or overage exposure before enabling checkout. Current dashboard plan is Free, but public terms permit overage billing.
3. Decide on an independently hosted non-Telegram storefront and a compatible public HTTPS runtime/database/queue before creating a webhook. Do not route Telegram digital goods to SePay/VietQR.
4. Generate/serve QR locally from the confirmed OCB VA and payment-code contract; do not use a hosted QR service with private account data.
5. The source acknowledgment fix is deployed, but the latest public runtime reports MOCK with an empty product list. The owner deferred credential/browser work; first reconcile runtime configuration read-only. Do not change credentials or treat the retrying event as success evidence. After the runtime guard is resolved within approved boundaries, send a newly signed Test Mode event and independently verify the review row has no paid order or fulfillment job.
6. Before any checkout is enabled, obtain owner-approved terms and add provider Test Mode evidence for an actual mock order through payment, ledger, fulfillment and order lookup, plus durable retry/reconciliation and owner exception review.
7. Keep account/bank fields and keys in encrypted staging secret stores only. No production values are needed for the current mock tests.

No real payment, bank transfer, supplier purchase, refund, bot activation, or production deployment was performed. This continuation created only a SePay Test Mode webhook and fake transaction, stored staging secrets in encrypted Cloudflare bindings, and did not enable customer checkout.
