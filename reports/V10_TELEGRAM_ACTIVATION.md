# V10 Telegram activation status

## Current result — 2026-12-11 (latest staging check)

`TELEGRAM_START_VERIFIED` is **PASS for the staging `/start` greeting path**. A fresh `/start` was sent from Telegram Web at 21:26 Asia/Bangkok, and the chat displayed a new bot-authored greeting at 21:27. The active staging Worker was `b38d5751`, Ready with 100% traffic, built from `main` at source commit `9b92872c3b12d2d7f8e54c36fc99889360bbcdeb`. A read-only aggregate on Supabase staging showed 20 receipts and 20 outbox rows with status `sent`; the latest receipt timestamp was 14:26:33 UTC and latest outbox update 14:27:16 UTC, consistent with the visible reply. The aggregate intentionally did not read update IDs, chat IDs, or message contents.

This verifies only the `/start` greeting path on the currently active Worker. `/products`, `/catalog`, and `/categories` have a separate prior live fixture check; this turn did not retest those commands. At the old active version, `/admin` and `/language` fell back to generic welcomes. Local source now routes those two commands to a new static-reply RPC. The additive migration was applied to staging at 21:47 Asia/Bangkok, and post-migration checks verified the RPC/grants and that checkout remains MOCK/off. The source change is not yet deployed, so the new command-specific messages still require Worker deploy and live Telegram verification. Admin tools, actual language selection, search, cart, customer order history, wallet/credit, warranty, support, Stars, checkout, and customer purchase/delivery still lack functional acceptance.

The exact current HTTP 503 was reproduced on `POST /webhooks/sepay` with a fake empty JSON body: `503 {"error":"webhook_disabled"}`. At the same time, `GET /api/config` returned `mode=MOCK`, `checkout_enabled=false`, and `payments_enabled=false`. This 503 is the intentional payment-mode guard in `handleSePay`, not evidence of a Telegram webhook failure. The request did not contain a signature or payment and did not reach payment confirmation. A Telegram route probe without its secret returned 401, and the fresh Telegram message traversed the authenticated webhook/RPC/outbox/send path. No broader cause can be assigned to an earlier unspecified 503 without its endpoint and timestamp.

For the 21:37 checks, Cloudflare Logs were enabled temporarily with Invocation logs and persistence off. The Real-time Events view stayed at “Waiting for events”; it exposed no event row that could be correlated to those two command tests. Logs were then disabled and applied; traces, issues, and exports remained off. This means the latest `/admin` and `/language` checks have Telegram UI evidence but no fresh Worker log/receipt correlation. No secret values were read or emitted. Current deployment settings show the Telegram token, webhook secret, Supabase service key, SePay HMAC key, and webhook event encryption key as encrypted entries; presence is not treated as proof that payment sandbox configuration is valid. No Telegram ID was inferred from a username.

## Root cause and resolution

Cloudflare had a newer encrypted `TELEGRAM_WEBHOOK_SECRET` version marked Ready, while the older Worker version was still serving 100% of traffic. Scheduled logs from that active version repeatedly reported `webhook_setup/config/invalid_secret_format`; saving a replacement secret created another Ready version but did not switch traffic. The cause was the inactive configuration version, not a missing Cron trigger: the Cron schedule was configured and its run history showed successful executions each minute.

The latest staging secret version (`388be074`) was promoted to 100% traffic. Sanitized logs from that version then showed `getMe` verified, `getWebhookInfo` received with no pending updates and no reported last error, webhook registration completed, and `verify_webhook/ready`. After the new `/start`, the staging database contained one Telegram receipt and one sent outbox row. The subsequent visible bot message confirms delivery to the Telegram chat.

The webhook secret is validated according to Telegram's current `setWebhook` contract (Bot API 10.5, 2026-11-22): 1–256 characters limited to ASCII letters, digits, `_`, and `-`. `sendMessage` returned success through the Worker outbox path. The token and secret values were never included in this report or the sanitized logs.

## Acceptance

| Gate | Result | Evidence / limit |
|---|---|---|
| `getMe` matches `@LHBAppPremiumAI_Bot` | PASS | Sanitized Cloudflare log from active version `388be074`: `webhook_setup/get_me/verified`. No token or bot ID recorded. |
| `getWebhookInfo` | PASS | Sanitized active-version log: webhook info received, no last error, pending count 0. Before registration, the configured URL did not match; `setWebhook` then succeeded and the follow-up check logged `verify_webhook/ready`. The URL and any error text were not logged. |
| Scheduled Worker | PASS | Cloudflare Cron history showed successful `* * * * *` runs. |
| Webhook secret authentication | PASS | Telegram delivered the update to the protected endpoint after secret version `388be074` became active; the Worker accepted it into the durable receipt/outbox flow. Secret values were not read back. |
| Fresh bot-authored `/start` reply | PASS | Fresh Telegram Web `/start` at 21:26; a new bot-authored reply appeared at 21:27. |
| `/admin` command behavior | CODE + MIGRATION PASS; LIVE PENDING | Local source calls `accept_telegram_command` and queues an explicit admin-disabled notice. PostgreSQL 16 fixture verified one receipt, replay returns `duplicate`, and the outbox sends once. Migration is applied to staging with service-role-only RPC execution and RLS still on. Active Worker has not yet been redeployed with this code. No admin menu/action is implemented; `TELEGRAM_ADMIN_IDS` has no verified owner ID. |
| `/language` command behavior | CODE + MIGRATION PASS; LIVE PENDING | Local source calls the same RPC for a clear language-unavailable notice; fixture verified replay and one mock delivery. Migration is applied to staging, but the active Worker has not yet been redeployed. This does not implement language selection. |
| Staging receipt/outbox | PASS | Read-only Supabase aggregate: 20 receipts, outbox status `{"sent":20}`, latest receipt 14:26:33 UTC and latest outbox update 14:27:16 UTC. No update IDs, chat IDs, or message contents were selected. |
| Duplicate-update protection | PASS (local PostgreSQL integration) | The same fixture `update_id` was submitted twice; RPC returned `queued`, then `duplicate`; DB contained one receipt and one outbox row; repeated scheduler runs resulted in one mock send. This was not a manual replay of the live Telegram update. |
| Delivery to Telegram | PASS | The outbox records `sent` only after Telegram `sendMessage` returns `ok`; the corresponding bot-authored message was visible in Telegram Web. |
| Checkout and supplier mode | DISABLED / MOCK | `CHECKOUT_ENABLED=0`, `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`. No payment, supplier purchase, live fulfillment, or charge was made. |
| Cloudflare diagnostic logs | OFF | Temporarily enabled for the latest command check with invocation capture and persistence off, then disabled and applied. Real-time Events showed no rows. Traces/issues/exports remained off. |
| Staging RPC permissions and checkout guard | PASS | Read-only staging query after migration: RPC exists; both receipt/outbox RLS are enabled; `service_role` execute=true, `anon`/`authenticated` execute=false; settings remain `MOCK` and checkout disabled. |
| Owner Telegram ID / admin authorization | BLOCKED | No numeric Telegram ID was inferred. Admin actions remain unavailable until securely established and implemented. |
| Remaining bot features | NOT IMPLEMENTED in Worker | Catalog, search, product detail, cart, order history, wallet/credit, warranty, support, admin, and Stars XTR are not connected to this Cloudflare Worker. |

## Duplicate and delivery behavior

Telegram webhooks are at-least-once. The Worker persists `update_id` through the atomic `accept_telegram_start` RPC before returning success. A unique receipt key prevents the same update from queuing another reply. The integration harness also ran the scheduled sender twice after the fixture had reached `sent`; it made no second send. If Telegram's `sendMessage` outcome is ambiguous, the Worker marks the outbox item for review instead of retrying automatically because `sendMessage` has no idempotency key.

The live check used one fresh Telegram `/start`, and the accepted update produced one receipt, one `sent` outbox entry, and one visible reply. The same live update was not replayed manually; duplicate semantics are verified with the local PostgreSQL fixture instead.

## Security and runtime notes

- The bot token and webhook secret remain encrypted in the Cloudflare Worker secret store; their values are absent from this report.
- During an earlier secret-entry operation, the dashboard accessibility output briefly exposed a replacement webhook secret. That value was rotated again before the final secret version was promoted. Do not reuse the exposed value.
- Cloudflare logs were enabled only for diagnosis, inspected with sanitized fields, then turned off. Traces and exports remained disabled.
- Terminal outbox entries clear private chat identity and locale. The initial greeting uses no customer account credential or personal profile data.
- The worker remains in its staging-named Cloudflare service's Production environment. Checkout remains disabled and both payment and supplier modes remain MOCK.

## Verification record

Source HEAD during the earlier `/start` runtime verification: `1db32fc87d79a0d9d6da37ad9b7edbd5a56f8022` (no source-code change was needed to resolve that incident). Before this checkpoint, Cloudflare showed version `b38d5751` at 100% traffic from source commit `9b92872c3b12d2d7f8e54c36fc99889360bbcdeb`; the `/admin` and `/language` code change is not included in that deployed version yet. Cloudflare version `388be074` carried the encrypted secret and was promoted to 100% traffic before the earlier `/start` live test.

Commands run from `cloudflare/worker`:

- Earlier `/start` checkpoint: Worker 30/30, PostgreSQL integration 1/1, and `npm run check` passed.
- Added migration `20261211000600_telegram_command_replies.sql`; `python -m unittest test_supabase_migration` — 12/12 passed.
- `npm test` — 38/38 passed; `npm run test:postgres` — 1/1 passed with the new command RPC, replay dedupe, static replies, and one-time mock delivery. The test uses local PostgreSQL 16 and intercepts Telegram fetches; no external payment/provider was contacted.

Telegram documentation was checked with the installed `telegram-bot-development` skill scripts: current Bot API 10.5 (2026-11-22), `setWebhook`, and `sendMessage`. The staging live verification is not evidence of a real payment, supplier purchase, or complete commerce bot.
