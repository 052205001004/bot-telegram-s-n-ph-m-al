# V10 Telegram activation status

## Status at this source checkpoint

The owner reports that the BotFather token was revoked. The old token is invalid and must not be reused. The bot was created as `@LHBAppPremiumAI_Bot`; its display/short descriptions and VI/EN command menu were configured before revocation. No current `getMe` call is possible without a replacement token. The existing Chrome BotFather session was handed back to the owner.

| Acceptance | Result | Evidence / limit |
|---|---|---|
| Bot identity created | PASS (previously verified) | BotFather creation and `getMe` were verified before token revocation. Bot ID is treated as internal and omitted here. |
| Branding and VI/EN command menu | PASS (configured before revocation) | BotFather descriptions and command list were set; logo upload remains pending. |
| Previous token revoked | PASS (owner confirmed) | Do not use or reproduce it. A replacement must be entered directly in Cloudflare encrypted Worker secrets. |
| Authenticated Worker webhook source | PASS (local fixtures) | Separate secret-header validation, streaming 32 KiB body cap, private-chat `/start` only, malformed update rejection. |
| Durable update replay protection | PASS (hosted PostgreSQL 16 harness) | Unique `update_id` receipt and outbox insertion share one RPC transaction. Duplicate IDs do not enqueue again. Bot-targeted commands must match the configured username; terminal outbox rows clear private chat identity. |
| Greeting delivery | PASS (mock transport only; hosted PostgreSQL integration) | Scheduler sends one localized brand greeting; ambiguous/failed sends move to `review` and are not retried automatically. |
| Supabase migration applied | BLOCKED / NOT RUN | `20261211000300_telegram_webhook_mock.sql` is source only at this checkpoint. Existing staging tables do not contain Telegram outbox state. |
| Worker deployed with handler | PASS (fail-closed staging source) | Cloudflare auto-deployed source from `ac79cf2514f9200f63261f78dde8cee09a27293b`; dashboard shows ready version `2d690288`. Public `/api/config` reports MOCK with checkout/payments false. A POST to `/webhooks/telegram` without the webhook secret returned 503 as expected. |
| Replacement token and webhook secret configured | BLOCKED / OWNER ACTION | Owner must enter both distinct secrets directly in Cloudflare encrypted Worker secret storage. Never paste them into chat or source. |
| Telegram webhook registered | NOT RUN | Do not call `setWebhook` until migration and Worker runtime are verified and both secrets are present. |
| `/start`, catalog, orders, Stars, admin live UI | PARTIAL / NOT VERIFIED | Only a local mock `/start` adapter is implemented. The Python/SQLite bot remains separate and unconnected to Cloudflare. |
| Owner Telegram ID | BLOCKED | Verify from a protected private interaction before any admin actions. Do not infer from username. |
| Checkout / supplier purchase | DISABLED / MOCK | No payment, supplier purchase, live fulfillment, or charge was performed. |

## Source boundary

The first Worker phase stores no raw Telegram update, message body, username, or user ID. It retains `update_id` for replay protection and a private chat ID in the server-only outbox until delivery/review; terminal transitions clear the chat ID and locale. Bot-targeted `/start@Username` must match the configured `TELEGRAM_BOT_USERNAME`. RLS is enabled, browser roles have no access, service role receives only execution of the narrow RPCs, and direct table access remains revoked. If Telegram `sendMessage` returns an ambiguous result or the network fails, the row is marked for review instead of automatic retry because the Telegram method has no idempotency key.

The implementation does not claim full bot functionality. Catalog/search, product detail, cart, order history, wallet/credit, warranty, support, admin, and Stars XTR checkout are still separate Python/SQLite workflows. Group messages are ignored; unsupported private messages, callbacks, and payments receive a retryable error and are not acknowledged as processed.

## Owner steps after source review

1. Confirm at action time before running the staged migration; the browser policy requires confirmation because it grants `service_role` execute access to narrow database RPCs. The SQL Editor has the reviewed migration loaded and has not run it.
2. After migration succeeds, verify the four RPCs, RLS and no direct table grants in staging. Keep checkout MOCK/disabled.
3. Create a replacement BotFather token after the revoked one; enter it only in Cloudflare encrypted Worker secrets. Configure a separate high-entropy Telegram webhook secret there.
4. Verify `/start` through Telegram only after the migration and both secrets are present; only then register the real bot webhook.
5. Obtain the owner numeric Telegram ID from a private owner update, then implement and verify admin authorization before enabling any admin route.
6. Port remaining bot flows to the Worker data model (or choose a compatible Python runtime separately) and test Stars XTR independently. Do not use the VND storefront ledger for Stars.

## Verification record

`npm test --prefix cloudflare/worker` passed **28/28**, `npm run check --prefix cloudflare/worker` passed, `.venv/Scripts/python.exe -m unittest test_supabase_migration -v` passed **11/11**, and the full local Python regression passed **437/437**. The local PostgreSQL attempt stalled because Docker CLI did not respond; no Docker Engine changes were made. Hosted GitHub Actions run [48750033301](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48750033301) passed both jobs on source SHA `aed1509ec1e3ec06386014e441bfcc9cee73bdb3`, including the PostgreSQL 16 migration + Worker E2E/backup harness. The Worker was then deployed by Cloudflare Git integration and verified as MOCK/checkout-off; its unauthenticated Telegram route returns 503. A read-only independent review confirmed the username-matching and recipient-retention fixes. The new Supabase migration has not run; live `/start`, replacement-token validity, webhook registration, and end-to-end Telegram delivery remain unverified.

Source implementation commit: `aed1509ec1e3ec06386014e441bfcc9cee73bdb3`.
