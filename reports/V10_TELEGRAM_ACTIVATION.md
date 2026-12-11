# V10 Telegram activation status

## Status at source and staging checkpoint `005551e2be58636ce930be654384fe74568dad01`

The previous BotFather token was revoked and must not be reused. The bot `@LHBAppPremiumAI_Bot` was created and branded before revocation. The owner entered replacement bot and webhook secrets in Cloudflare's encrypted Production settings. Their values were not read. The earlier report that a live `/start` received a greeting was incorrect: the owner’s Telegram Web checks showed no bot reply. The acceptance gate is reopened and remains FAIL until a fresh bot-authored message is observed. At source base `8582752`, Cloudflare Real-time Logs showed no invocation during `/start`; read-only Supabase aggregates showed zero Telegram receipts and an empty outbox. The unauthorized webhook probe returned 401, confirming the route and auth guard are active, not that Telegram is reaching it. The first source correction was pushed as `005551e` (GitHub CI passed, Cloudflare Ready version `7e1ac007`) and reconciles an old hook URL, but a fresh `/start` still produced no reply. The log stream showed no events and Cloudflare reports Workers Observability disabled. Root cause is therefore still unconfirmed. This checkpoint adds sanitized Cron guard/task diagnostics to determine whether the trigger runs and whether configuration is missing; it does not change checkout, payment, or supplier mode.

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
| Replacement token and webhook secret configured | PARTIAL (encrypted names visible in Cloudflare Production settings) | Owner entered both secrets in Cloudflare. Only names and encrypted-presence indicators were inspected; values were not read or emitted. Current `getMe` and webhook validity remain to be rechecked by sanitized runtime logs. |
| `TELEGRAM_START_VERIFIED` / live `/start` | FAIL (staging) | Owner sent `/start` repeatedly, including a fresh check during the live Worker log stream; no bot-authored reply appeared. No Worker invocation appeared, Supabase aggregate receipt count remained 0, and outbox was empty. This is not a pass. |
| Webhook URL reconciliation and runtime diagnostics | PARTIAL; live verify pending | Deployed version `7e1ac007` has the URL reconciliation and sanitized `getWebhookInfo` summary. A new `/start` still did not get a reply. The log page returned no events; persistent Workers Observability is disabled. Next source adds sanitized Cron guard/task outcomes; Worker tests 30/30 and syntax check pass locally. A successful invocation and bot reply are still required. |
| Catalog, search, cart, orders, wallet/credit, warranty, support, VI/EN menus, Stars, admin | NOT IMPLEMENTED in Worker | The Cloudflare Worker currently handles private `/start` only. The existing Python/SQLite bot remains separate and unconnected to Cloudflare. No checkout or Stars payment was initiated. |
| Owner Telegram ID | BLOCKED | Verify from a protected private interaction before any admin actions. Do not infer from username. |
| Checkout / supplier purchase | DISABLED / MOCK | No payment, supplier purchase, live fulfillment, or charge was performed. |

## Source boundary

The first Worker phase stores no raw Telegram update, message body, username, or user ID. It retains `update_id` for replay protection and a private chat ID in the server-only outbox until delivery/review; terminal transitions clear the chat ID and locale. Bot-targeted `/start@Username` must match the configured `TELEGRAM_BOT_USERNAME`. RLS is enabled, browser roles have no access, service role receives only execution of the narrow RPCs, and direct table access remains revoked. If Telegram `sendMessage` returns an ambiguous result or the network fails, the row is marked for review instead of automatic retry because the Telegram method has no idempotency key.

The implementation does not claim full bot functionality. Catalog/search, product detail, cart, order history, wallet/credit, warranty, support, admin, and Stars XTR checkout are still separate Python/SQLite workflows. Group messages are ignored; unsupported private messages, callbacks, and payments receive a retryable error and are not acknowledged as processed.

## Owner steps after source review

1. Migration is already present and verified in the staging schema. Do not rerun the non-idempotent file; the SQL Editor's duplicate relation response is consistent with the existing objects.
2. Both secret names appear encrypted in Cloudflare Production settings. Their values were not read. The existing credentials should be verified through the sanitized `getMe` result after deployment; do not print or re-enter them unless runtime diagnostics show they are invalid.
3. `getWebhookInfo` is not captured verbatim. After deployment, sanitized Real-time Logs will report whether the URL matches, pending count, whether a last error exists, and its timestamp, without printing the URL, error text, or token.
4. Obtain the owner numeric Telegram ID from a protected private update, then implement and verify admin authorization before enabling any admin route.
5. Port remaining bot flows to the Worker data model (or choose a compatible Python runtime separately) and test Stars XTR independently. Do not use the VND storefront ledger for Stars.

## Verification record

At source base `005551e2be58636ce930be654384fe74568dad01`, Worker tests **30/30**, syntax check, GitHub Actions run [48766715690](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48766715690), and Cloudflare deployment version `7e1ac007` passed. The deployed fix did not yet produce a Telegram response. The live log page showed no invocations and Workers Observability remains disabled. Source adds safe scheduler diagnostics for the next checkpoint. The previous live-success claim is withdrawn. Before `TELEGRAM_START_VERIFIED` can pass, evidence must show Cron/registration, Worker update receipt and outbox delivery, exactly one bot-authored reply, and replay deduplication. Catalog, cart, orders, warranty, support, admin, and Stars remain unported.

Latest previously deployed source implementation commit: `005551e2be58636ce930be654384fe74568dad01`.
