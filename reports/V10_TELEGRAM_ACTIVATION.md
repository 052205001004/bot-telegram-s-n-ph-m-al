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
| Supabase migration applied | PASS (staging schema verified) | Project `LHBAppPremiumAI-Staging`, ref `oniqwumjmixxfqxfkylj`, matches the Worker staging URL. Both tables exist with RLS enabled; the four functions match the source signatures and `SECURITY DEFINER`/empty `search_path`; all expected PK/FK/check constraints exist. `anon`/`authenticated` have no table or checked RPC access; `service_role` has no direct table access and can execute the four Telegram RPCs. SQL Editor reports duplicate `telegram_update_receipts` if the non-idempotent migration is run again, so it was not rerun after verification. |
| Worker deployed with handler | PASS (staging-named Worker; Production environment) | Cloudflare auto-deployed source from `297ebc9752239bf731d0e86036921c1029801b13`; dashboard shows ready version `ee58cf4b`. This is the Production environment of service `lhbapp-premium-shop-staging`. `CHECKOUT_ENABLED=0`, `PAYMENT_MODE=MOCK`, and `SUPPLIER_MODE=MOCK`. |
| Replacement token and webhook secret configured | BLOCKED / OWNER ACTION | Cloudflare has encrypted Supabase/SePay secrets but no `TELEGRAM_BOT_TOKEN` or `TELEGRAM_WEBHOOK_SECRET`. A protected token field is prepared in Worker settings with no value entered. The owner must create a replacement BotFather token and enter it there; never paste it into chat or source. Wrangler CLI auth is expired, so no CLI secret write was made. |
| Telegram webhook registered | NOT RUN | Do not call `setWebhook` until migration and Worker runtime are verified and both secrets are present. |
| `/start`, catalog, orders, Stars, admin live UI | PARTIAL / NOT VERIFIED | Only a local mock `/start` adapter is implemented. The Python/SQLite bot remains separate and unconnected to Cloudflare. |
| Owner Telegram ID | BLOCKED | Verify from a protected private interaction before any admin actions. Do not infer from username. |
| Checkout / supplier purchase | DISABLED / MOCK | No payment, supplier purchase, live fulfillment, or charge was performed. |

## Source boundary

The first Worker phase stores no raw Telegram update, message body, username, or user ID. It retains `update_id` for replay protection and a private chat ID in the server-only outbox until delivery/review; terminal transitions clear the chat ID and locale. Bot-targeted `/start@Username` must match the configured `TELEGRAM_BOT_USERNAME`. RLS is enabled, browser roles have no access, service role receives only execution of the narrow RPCs, and direct table access remains revoked. If Telegram `sendMessage` returns an ambiguous result or the network fails, the row is marked for review instead of automatic retry because the Telegram method has no idempotency key.

The implementation does not claim full bot functionality. Catalog/search, product detail, cart, order history, wallet/credit, warranty, support, admin, and Stars XTR checkout are still separate Python/SQLite workflows. Group messages are ignored; unsupported private messages, callbacks, and payments receive a retryable error and are not acknowledged as processed.

## Owner steps after source review

1. Migration is already present and verified in the staging schema. Do not rerun the non-idempotent file; the SQL Editor's duplicate relation response is consistent with the existing objects.
2. The owner must create a replacement BotFather token because credential creation/entry requires owner handoff. Paste it only into the prepared `TELEGRAM_BOT_TOKEN` encrypted-secret field in Cloudflare; never paste it into chat.
3. Add a separate high-entropy `TELEGRAM_WEBHOOK_SECRET` in encrypted Worker secrets. Do not register the webhook until both secrets and the deployed Worker are verified.
4. Verify `getMe`, register the webhook with the separate secret, inspect `getWebhookInfo`, then test private `/start`. This cannot be completed with the revoked token.
5. Obtain the owner numeric Telegram ID from a private owner update, then implement and verify admin authorization before enabling any admin route.
6. Port remaining bot flows to the Worker data model (or choose a compatible Python runtime separately) and test Stars XTR independently. Do not use the VND storefront ledger for Stars.

## Verification record

At the last source checkpoint, `npm test --prefix cloudflare/worker` passed **28/28**, `npm run check --prefix cloudflare/worker` passed, and `.venv/Scripts/python.exe -m unittest test_supabase_migration -v` passed **11/11**. Hosted GitHub Actions run [48752109177](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48752109177) passed Python, Worker, syntax, and PostgreSQL 16 integration on commit `297ebc9752239bf731d0e86036921c1029801b13`. Cloudflare deployed that commit as ready version `ee58cf4b`; live config remains MOCK with checkout off. Supabase staging schema, checked RPC privileges, RLS and constraints were verified read-only. This continuation added a default 200,000 VND supplier alert threshold, preserving owner overrides and warning only below the threshold; focused supplier-balance/alert tests passed **11/11** and full Python regression passed **438/438**. This change is source-only and is not deployed yet. The BotFather token is revoked; no replacement token is configured, so `getMe`, webhook registration, `/start`, live menu, and Telegram delivery remain unverified.

Source implementation commit: `aed1509ec1e3ec06386014e441bfcc9cee73bdb3`.
