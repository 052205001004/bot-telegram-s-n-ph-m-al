# SePay OCB integration — V10 continuation

Updated: 2026-12-11 (Asia/Bangkok)
Source base: `0dd17b011b5ee40f38cb689df8af4c9d5e946ba3` (`main`, equal to `origin/main` at start of this slice). Source checkpoint: `488d2aee6c0e55af3a341ba85f42b3b1707c4ded` (pushed and fetch-verified against `origin/main`).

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
| `OCB_WEBHOOK_DEPLOYED` | BLOCKED | No public HTTPS webhook/runtime is deployed. The local Python app uses polling, threads, and SQLite; existing local Admin HTTP is loopback-bound. No SePay webhook was created. |
| `PAYMENT_RECONCILIATION_PASS` | PARTIAL (mock) | A separate SePay intent/event store supports exact reference/amount matching, late/unknown events, encrypted raw payload retention, atomic SQLite state transitions, and provider retries after database failure. There is no transaction API poll/reconciliation worker or manual-review UI. |
| `DUPLICATE_PAYMENT_PROTECTION_PASS` | PASS (fixture/mock only) | Unique provider transaction ID, immutable payment-reference terms, payload-digest conflict detection, SQLite `BEGIN IMMEDIATE`, and a one-payment-per-intent conditional update. Concurrent fixture events result in one paid intent. |
| `SEPAY_SANDBOX_VERIFIED` | NOT RUN | No SePay Test Mode account/payload was used. Synthetic tests do not count as provider sandbox verification. |
| `SEPAY_ADMIN_DASHBOARD_VERIFIED` | NOT RUN | No OCB payment/event/exception dashboard or export view was added. Existing Admin pages were not changed to expose personal bank transactions. |
| `OCB_COST_QUOTA_VERIFIED` | PARTIAL | Dashboard showed the Free plan. Public SePay pricing currently lists 50 transactions/month and allows overage billing; OCB is listed among supported banks. This does not verify an OCB-specific connection/VA fee or guarantee a zero-cost monthly total. No checkout is enabled. |
| `HITMEOW_MOCK_FULFILLMENT_PASS` | NOT RUN for SePay | Existing Stars/supplier mock suites do not prove a SePay-to-order-to-HitMeow path. This isolated adapter intentionally does not write Telegram order rows, call supplier purchase, or deliver goods. |
| `FINAL_REGRESSION_PASS` | PASS (offline) | Focused SePay suite **13/13** and full `unittest discover -q` **419/419 in 249.237 s** passed. `compileall`, `git diff --check`, and `docker compose config --quiet` passed. Fixture/mock only. |
| `CLOUD_STAGING_VERIFIED` | BLOCKED | No cloud project/resources were created; the prior compatibility audit found the current source does not directly fit the proposed Worker/Pages + SQLite/threaded polling model. |
| `OCB_LIVE_PAYMENT_VERIFIED` | NOT RUN | No real transfer or live webhook was made/received. The dashboard showed no received balance event. |
| `PRODUCTION_READY` | NO | QR, public webhook, independent external checkout, provider sandbox, order/fulfillment integration, Admin review, and cloud/runtime gates are incomplete. |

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
5. Add provider Test Mode evidence, HTTP ingress authentication/response contract, durable retry/reconciliation, owner exception review, and an independent external-order/fulfillment bridge before any checkout can be enabled.
6. Keep account/bank fields and keys in a local secret store only. No production values are needed for the current mock tests.

No real payment, bank transfer, supplier purchase, refund, bot activation, webhook creation, cloud resource, paid service, or deployment was performed in this slice.
