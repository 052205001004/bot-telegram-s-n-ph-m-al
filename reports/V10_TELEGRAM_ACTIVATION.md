# V10 Telegram activation status

## Status at this source checkpoint

The previous BotFather token was revoked and must not be reused. The bot `@LHBAppPremiumAI_Bot` was created and branded before revocation. The owner has now entered replacement bot and webhook secrets in Cloudflare's encrypted Production settings. Their values were not read; current token validity remains unverified until `getMe` succeeds.

| Acceptance | Result | Evidence / limit |
|---|---|---|
| Bot identity created | PASS (previously verified) | BotFather creation and `getMe` were verified before token revocation. Bot ID is treated as internal and omitted here. |
| Branding and VI/EN command menu | PASS (configured before revocation) | BotFather descriptions and command list were set; logo upload remains pending. |
| Previous token revoked | PASS (owner confirmed) | Do not use or reproduce it. A replacement must be entered directly in Cloudflare encrypted Worker secrets. |
| Authenticated Worker webhook source | PASS (local fixtures) | Separate secret-header validation, streaming 32 KiB body cap, private-chat `/start` only, malformed update rejection. |
| Durable update replay protection | PASS (hosted PostgreSQL 16 harness) | Unique `update_id` receipt and outbox insertion share one RPC transaction. Duplicate IDs do not enqueue again. Bot-targeted commands must match the configured username; terminal outbox rows clear private chat identity. |
| Greeting delivery | PASS (mock transport only; hosted PostgreSQL integration) | Scheduler sends one localized brand greeting; ambiguous/failed sends move to `review` and are not retried automatically. |
| Supabase migration applied | PASS (staging schema verified) | Project `LHBAppPremiumAI-Staging`, ref `oniqwumjmixxfqxfkylj`, matches the Worker staging URL. Both tables exist with RLS enabled; the four functions match the source signatures and `SECURITY DEFINER`/empty `search_path`; all expected PK/FK/check constraints exist. `anon`/`authenticated` have no table or checked RPC access; `service_role` has no direct table access and can execute the four Telegram RPCs. SQL Editor reports duplicate `telegram_update_receipts` if the non-idempotent migration is run again, so it was not rerun after verification. |
| Worker deployed with handler | PASS (staging-named Worker; Production environment) | Cloudflare auto-deployed source from `297ebc9752239bf731d0e86036921c1029801b13`; dashboard shows ready version `ee58cf4b`. This is the Production environment of service `lhbapp-premium-shop-staging`. `CHECKOUT_ENABLED=0`, `PAYMENT_MODE=MOCK`, and `SUPPLIER_MODE=MOCK`. |
| Replacement token and webhook secret configured | PASS (encrypted names visible in Cloudflare Production settings) | Owner entered both secrets in Cloudflare. Only names and encrypted-presence indicators were inspected; values were not read or emitted. This does not verify token validity. |
| Telegram webhook registered | PENDING guarded Worker deployment | New source will call `getMe`, require the configured username, check `getWebhookInfo`, refuse to overwrite a different webhook, then set and verify only the fixed Worker HTTPS endpoint. No Bot API result has yet been observed. |
| `/start`, catalog, orders, Stars, admin live UI | PARTIAL / NOT VERIFIED | Only a local mock `/start` adapter is implemented. The Python/SQLite bot remains separate and unconnected to Cloudflare. |
| Owner Telegram ID | BLOCKED | Verify from a protected private interaction before any admin actions. Do not infer from username. |
| Checkout / supplier purchase | DISABLED / MOCK | No payment, supplier purchase, live fulfillment, or charge was performed. |

## Source boundary

The first Worker phase stores no raw Telegram update, message body, username, or user ID. It retains `update_id` for replay protection and a private chat ID in the server-only outbox until delivery/review; terminal transitions clear the chat ID and locale. Bot-targeted `/start@Username` must match the configured `TELEGRAM_BOT_USERNAME`. RLS is enabled, browser roles have no access, service role receives only execution of the narrow RPCs, and direct table access remains revoked. If Telegram `sendMessage` returns an ambiguous result or the network fails, the row is marked for review instead of automatic retry because the Telegram method has no idempotency key.

The implementation does not claim full bot functionality. Catalog/search, product detail, cart, order history, wallet/credit, warranty, support, admin, and Stars XTR checkout are still separate Python/SQLite workflows. Group messages are ignored; unsupported private messages, callbacks, and payments receive a retryable error and are not acknowledged as processed.

## Owner steps after source review

1. Migration is already present and verified in the staging schema. Do not rerun the non-idempotent file; the SQL Editor's duplicate relation response is consistent with the existing objects.
2. Both secret names now appear encrypted in Cloudflare Production settings. The owner-entered values were not read. Do not repeat the entry; the next Worker deployment validates them without exposing them.
3. After deployment, the scheduled setup checks `getMe`, verifies the configured username, checks the current webhook, registers the fixed endpoint only if there is no conflicting webhook, then verifies `getWebhookInfo`.
4. If the scheduled check succeeds, test private `/start` through Telegram Web. If there is no reply, inspect the token in BotFather; keep checkout disabled.
5. Obtain the owner numeric Telegram ID from a private owner update, then implement and verify admin authorization before enabling any admin route.
6. Port remaining bot flows to the Worker data model (or choose a compatible Python runtime separately) and test Stars XTR independently. Do not use the VND storefront ledger for Stars.

## Verification record

At source checkpoint `297ebc9752239bf731d0e86036921c1029801b13`, Worker tests passed **28/28**, syntax checks passed, and migration contract tests passed **11/11**. Hosted run [48752109177](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48752109177) passed Python, Worker, syntax, and PostgreSQL 16 integration. The supplier threshold change was committed as `1a7f3552a8d0ffc9aa049cfea2ebdb1ba2432924`, exactly matched `origin/main`, and hosted run [48756477609](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48756477609) passed both jobs; Python passed **438/438**. Owner has since entered replacement Telegram bot and webhook secrets in encrypted Cloudflare Production settings; values were not read. This continuation adds guarded webhook setup: Worker tests **30/30**, syntax check, and PostgreSQL 16 E2E/backup/admin harness **1/1** pass locally. It is not yet committed or deployed. No `getMe`, webhook info, or live `/start` result has been observed; catalog, cart, orders, warranty, support, admin, and Stars remain unported to the Worker.

Source implementation commit: `aed1509ec1e3ec06386014e441bfcc9cee73bdb3`.
