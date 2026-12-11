# V10 Telegram activation status

## Status at source and staging checkpoint `c33d5f2926bf37063427fac79bf035141e604fe7`

The previous BotFather token was revoked and must not be reused. The bot `@LHBAppPremiumAI_Bot` was created and branded before revocation. The owner entered replacement bot and webhook secrets in Cloudflare's encrypted Production settings. Their values were not read. The current Worker was deployed successfully and a real private `/start` returned the branded greeting. This proves the configured bot token and webhook path work for that update; raw Bot API responses and `getWebhookInfo` were not captured.

| Acceptance | Result | Evidence / limit |
|---|---|---|
| Bot identity created | PASS (previously verified) | BotFather creation and `getMe` were verified before token revocation. Bot ID is treated as internal and omitted here. |
| Branding and VI/EN command menu | PASS (configured before revocation) | BotFather descriptions and command list were set; logo upload remains pending. |
| Previous token revoked | PASS (owner confirmed) | Do not use or reproduce it. A replacement must be entered directly in Cloudflare encrypted Worker secrets. |
| Authenticated Worker webhook source | PASS (local fixtures) | Separate secret-header validation, streaming 32 KiB body cap, private-chat `/start` only, malformed update rejection. |
| Durable update replay protection | PASS (hosted PostgreSQL 16 harness) | Unique `update_id` receipt and outbox insertion share one RPC transaction. Duplicate IDs do not enqueue again. Bot-targeted commands must match the configured username; terminal outbox rows clear private chat identity. |
| Greeting delivery | PASS (mock transport only; hosted PostgreSQL integration) | Scheduler sends one localized brand greeting; ambiguous/failed sends move to `review` and are not retried automatically. |
| Supabase migration applied | PASS (staging schema verified) | Project `LHBAppPremiumAI-Staging`, ref `oniqwumjmixxfqxfkylj`, matches the Worker staging URL. Both tables exist with RLS enabled; the four functions match the source signatures and `SECURITY DEFINER`/empty `search_path`; all expected PK/FK/check constraints exist. `anon`/`authenticated` have no table or checked RPC access; `service_role` has no direct table access and can execute the four Telegram RPCs. SQL Editor reports duplicate `telegram_update_receipts` if the non-idempotent migration is run again, so it was not rerun after verification. |
| Worker deployed with handler | PASS (staging-named Worker; Production environment) | Cloudflare deployed commit `c33d5f2926bf37063427fac79bf035141e604fe7`; dashboard shows Ready version `0b02ae56`, 100% traffic. This is the Production environment of service `lhbapp-premium-shop-staging`. `CHECKOUT_ENABLED=0`, `PAYMENT_MODE=MOCK`, and `SUPPLIER_MODE=MOCK`. |
| Replacement token and webhook secret configured | PASS (encrypted names visible in Cloudflare Production settings) | Owner entered both secrets in Cloudflare. Only names and encrypted-presence indicators were inspected; values were not read or emitted. The real `/start` reply verifies the current bot route is functional. |
| Telegram webhook and live `/start` | PASS (staging end-to-end) | After the guarded source deployed, a private `/start` in Telegram Web returned the configured branded greeting and support alias. The code only registers the fixed Worker HTTPS URL, checks `getMe`, and refuses to overwrite a different existing hook. Raw `getMe`/`getWebhookInfo` responses were not captured. |
| Catalog, search, cart, orders, wallet/credit, warranty, support, VI/EN menus, Stars, admin | NOT IMPLEMENTED in Worker | The Cloudflare Worker currently handles private `/start` only. The existing Python/SQLite bot remains separate and unconnected to Cloudflare. No checkout or Stars payment was initiated. |
| Owner Telegram ID | BLOCKED | Verify from a protected private interaction before any admin actions. Do not infer from username. |
| Checkout / supplier purchase | DISABLED / MOCK | No payment, supplier purchase, live fulfillment, or charge was performed. |

## Source boundary

The first Worker phase stores no raw Telegram update, message body, username, or user ID. It retains `update_id` for replay protection and a private chat ID in the server-only outbox until delivery/review; terminal transitions clear the chat ID and locale. Bot-targeted `/start@Username` must match the configured `TELEGRAM_BOT_USERNAME`. RLS is enabled, browser roles have no access, service role receives only execution of the narrow RPCs, and direct table access remains revoked. If Telegram `sendMessage` returns an ambiguous result or the network fails, the row is marked for review instead of automatic retry because the Telegram method has no idempotency key.

The implementation does not claim full bot functionality. Catalog/search, product detail, cart, order history, wallet/credit, warranty, support, admin, and Stars XTR checkout are still separate Python/SQLite workflows. Group messages are ignored; unsupported private messages, callbacks, and payments receive a retryable error and are not acknowledged as processed.

## Owner steps after source review

1. Migration is already present and verified in the staging schema. Do not rerun the non-idempotent file; the SQL Editor's duplicate relation response is consistent with the existing objects.
2. Both secret names appear encrypted in Cloudflare Production settings. Their values were not read. The successful `/start` confirms the current bot route works; do not repeat the secret entry.
3. A private `/start` was sent after the guarded source deployed and the bot returned its branded greeting. To independently inspect `getWebhookInfo`, use an owner-controlled protected method; do not expose the bot token.
4. Obtain the owner numeric Telegram ID from a protected private update, then implement and verify admin authorization before enabling any admin route.
5. Port remaining bot flows to the Worker data model (or choose a compatible Python runtime separately) and test Stars XTR independently. Do not use the VND storefront ledger for Stars.

## Verification record

At base checkpoint `297ebc9752239bf731d0e86036921c1029801b13`, the Worker tests passed **28/28**, migration contract tests passed **11/11**, and hosted run [48752109177](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48752109177) passed. The follow-up source is commit `c33d5f2926bf37063427fac79bf035141e604fe7`; hosted run [48760734773](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48760734773) passed. Local evidence for this change: Worker **30/30**, syntax check, PostgreSQL 16 E2E/backup/admin harness **1/1**. Cloudflare shows Ready version `0b02ae56` from that commit. Telegram Web returned the branded greeting to a private `/start`. This does not verify catalog, cart, orders, warranty, support, admin, or Stars in the Worker; those flows remain unported.

Latest source implementation commit: `c33d5f2926bf37063427fac79bf035141e604fe7`.
