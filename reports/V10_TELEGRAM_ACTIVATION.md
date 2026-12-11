# V10 Telegram activation status

## Current result — 2026-12-11

`TELEGRAM_START_VERIFIED` is **PASS for the staging `/start` path**. At 18:29 local time, a fresh `/start` was sent from Telegram Web to `@LHBAppPremiumAI_Bot`. At 18:30, Telegram Web showed the bot-authored localized greeting. The Cloudflare screenshot was captured in the task conversation.

This verifies only the `/start` greeting path. The remaining catalog, search, cart, order, warranty, support, admin, and Stars flows are still not implemented in the Cloudflare Worker.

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
| Fresh bot-authored `/start` reply | PASS | Fresh Telegram Web `/start` at 18:29; a bot-authored reply appeared at 18:30. Screenshot is shown in the task conversation. |
| Staging receipt/outbox | PASS | Read-only Supabase aggregate: `receipt_count=1`, outbox status `{"sent":1}`, one latest receipt/outbox timestamp. No update IDs, chat IDs, or message contents were selected. |
| Duplicate-update protection | PASS (local PostgreSQL integration) | The same fixture `update_id` was submitted twice; RPC returned `queued`, then `duplicate`; DB contained one receipt and one outbox row; repeated scheduler runs resulted in one mock send. This was not a manual replay of the live Telegram update. |
| Delivery to Telegram | PASS | The outbox records `sent` only after Telegram `sendMessage` returns `ok`; the corresponding bot-authored message was visible in Telegram Web. |
| Checkout and supplier mode | DISABLED / MOCK | `CHECKOUT_ENABLED=0`, `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`. No payment, supplier purchase, live fulfillment, or charge was made. |
| Cloudflare diagnostic logs | OFF | Logs were disabled after collecting the sanitized evidence. |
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

Source HEAD during runtime verification: `1db32fc87d79a0d9d6da37ad9b7edbd5a56f8022` (no source-code change was needed to resolve the incident). Cloudflare version `388be074` carried the encrypted secret and was promoted to 100% traffic before the live test.

Commands run from `cloudflare/worker`:

- `npm test` — 30/30 passed.
- `npm run test:postgres` — 1/1 integration passed on local PostgreSQL 16; this also exercised same-update deduplication and one-time mock delivery. No external payment/provider was contacted.
- `npm run check` — passed.

Telegram documentation was checked with the installed `telegram-bot-development` skill scripts: current Bot API 10.5 (2026-11-22), `setWebhook`, and `sendMessage`. The staging live verification is not evidence of a real payment, supplier purchase, or complete commerce bot.
