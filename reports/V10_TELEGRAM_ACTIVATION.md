# V10 Telegram activation status

## Latest source/deployment continuation — 2026-12-11

Source commit `bcf0d3f0963ea6dcabd2963b5117d51ec44241ce` passed GitHub Actions run `48827962236`; Cloudflare lists Ready Worker version `44f448c6` for that commit. Canonical HTTPS `/api/config` and `/api/products` returned HTTP 200 and the expected MOCK configuration and labelled fixture. The language preference migration and flag are not active in Supabase/Worker, so this does not verify live `/language vi|en` behavior. Rollout history lists 100%; the active-deployment telemetry snapshot showed 0% observed traffic and 0 requests/sec, so this continuation does not claim a new Telegram reply or prove traffic delivery. Existing live command acceptance below remains tied to its explicitly recorded earlier checkpoints.

The later docs-only commit `68f1feb2a27420397b889c2648f2ad5af552196e` produced a Ready Cloudflare Git build that did not create a Worker version. The active panel showed version `0ad56112` and 0% traffic; direct version and canonical `/api/config` reads both remained MOCK with checkout/payments disabled. No fresh Telegram message was sent or claimed for this docs-only build.

## V10.4 owner variables — 2026-12-11

After the owner authorized the verified private Telegram identity for staging, Cloudflare was updated with `TELEGRAM_ADMIN_IDS` and `TELEGRAM_OWNER_CHAT_ID` as encrypted Secrets on the Production environment of the staging-named Worker. The dashboard showed each value as encrypted. The resulting Worker deployment `e5fa53c5` is Ready and receives 100% of traffic. Public `/api/config` returned HTTP 200 with `mode=MOCK`, `checkout_enabled=false`, and `payments_enabled=false`; `/api/products` returned the single labelled fixture. No numeric identity or secret value is recorded here. No payment, purchase, or sale occurred.

The first deployment check established configuration only; the following migration and live command check verified the limited admin help path. Broader admin and owner notification acceptance remains open as listed in `TASKS.md` and `reports/OWNER_ACTION_REQUIRED.md`.


## V10.4 admin help migration — live verification

Source commit `7f75850760715535a44059c69f031edd4cb4f06b` adds migration `20261211000900_telegram_admin_help.sql` and the rollback script `supabase/rollback/20261211000900_telegram_admin_help.sql`. In the confirmed Supabase staging project, preflight confirmed the old reply, `service_role` execute only, outbox RLS enabled, and `MOCK:false`. The migration ran transactionally. Postflight confirmed the new help text, preserved `/menu` branch, `service_role` execute, no `anon` execute, RLS still enabled, and checkout still off. The local PostgreSQL integration exercised migration → rollback → reapply; the exact-SHA GitHub Actions run 48823614510 passed both jobs.

On live Telegram after the migration, `/admin` returned the bot-authored owner allowlist command help and `/menu` returned the existing catalog menu. Worker version `e5fa53c5` remained Ready at 100% traffic. The live create/archive fixture test above verifies only product create and state changes. Payment/order/service management and a real owner notification event remain unverified; no order was created because checkout remains disabled. A screenshot of the chat was not retained because the visible account pane included private contact information and the sanitized screenshot capture timed out. No payment, supplier purchase, or sale occurred.

## V10.4 private owner identity lookup — 2026-12-11 22:47 Asia/Bangkok

The new migration `20261211000800_private_telegram_identity.sql` was applied to the confirmed Supabase staging project `LHBAppPremiumAI-Staging` (`oniqwumjmixxfqxfkylj`). Before execution, read-only preflight confirmed the RPC and redaction column were absent, the `telegram_outbox` table had RLS enabled, and commerce mode was `MOCK:false`. The SQL editor reported success. Read-only verification confirmed the RPC and column exist, `service_role` can execute the RPC, `anon` and `authenticated` cannot, and RLS remains enabled.

Source adds `/myid`, which only accepts a private chat where Telegram's chat ID equals the sender ID, deduplicates on `update_id`, and marks the queued response for redaction. After send, failure, or stale-send review, the outbox clears its recipient/locale and replaces the numeric ID message with `[redacted after delivery]`. Local verification: Worker 40/40, `npm run check`, migration source tests 14/14, PostgreSQL 16 integration 1/1. Worker version `7e895dec` for source commit `b2e7dc1ef09028c193270a2de853e37c51f80be1` is deployed Ready at 100% traffic. The logged-in Telegram profile username matched `@Lehoaibao09`; a new private `/myid` received a bot-authored reply at 22:49 and a fresh `/start` reply at 22:51. A staging aggregate showed one recent redacted reply and zero pending redaction flags, with commerce still `MOCK:false`. The numeric ID is verified in that private interaction but intentionally not recorded in repository, logs, or this report. No admin allowlist or owner notification destination is configured pending action-time confirmation.

## V10.4 latest runtime acceptance — 2026-12-11 22:30 Asia/Bangkok

Cloudflare Deployments showed Worker version `fbb03036` Ready at **100% traffic**, linked to source commit `b934741ad00e18abed0a64f6455fb133adb2b8bb` on `main`. Fresh messages in the logged-in Telegram Web chat for `@LHBAppPremiumAI_Bot` received bot-authored replies for `/menu`, `/search V10`, `/product V10-MOCK-159K`, and `/products`. The catalog replies expose only the staging fixture: `V10 Test Product (MOCK only)`, `LOCAL_INVENTORY`, 180,000 VND, available quantity 1. No purchase, payment, or supplier call occurred.

Read-only HTTPS checks returned `/api/config` HTTP 200 with `mode=MOCK`, `checkout_enabled=false`, `payments_enabled=false`, and `/api/products` HTTP 200 with the same labelled fixture. In this check, neither a direct fresh `getWebhookInfo` response nor a per-invocation Cloudflare log trace was captured; the visible Telegram replies and current deployment allocation are the runtime evidence. The `503 webhook_disabled` response is reserved for `POST /webhooks/sepay` while payment mode is MOCK, and is the intended guard rather than a Telegram webhook failure.

This closes the live acceptance gate only for these four read-only Telegram commands. `/admin` remains a truthful disabled-tools response; `/language` reports that selection is unavailable. Owner ID proof/admin authorization, cart, order history, wallet/credit, warranty/support workflows, Stars sandbox, payment/purchase/delivery, and full V10 acceptance remain open.

## Previous runtime report — 2026-12-11 (superseded by V10.4 latest runtime acceptance above)

### V10.4 follow-up — 22:05 Asia/Bangkok

Cloudflare initially showed Worker version `b38d5751` at 100% traffic while the newer version was Ready at 0%. The Ready version `f4324f71` was promoted to 100%; Cloudflare then linked it to source commit `4377148c8b08c5dffb1997d71130235e1eb89e43`. Its version-specific `/api/config` returned `mode=MOCK`, `checkout_enabled=false`, and `payments_enabled=false`. GitHub CI for source SHA `4377148…` completed successfully. The active version and traffic allocation now match the reviewed command-reply source.

Fresh Telegram Web messages on that active version received bot-authored replies: `/admin` → “Admin tools are not enabled yet. Please contact the shop owner.” at 21:55; `/language` → “Language selection is not available yet. The bot is using your Telegram language.” at 21:58; `/start` → the shop greeting at 21:59. These are actual Telegram chat messages, not BotFather text. Each command was sent once; no duplicate reply was observed. Staging aggregate queries showed the new update and outbox rows; status rows moved to `sent` for the admin/language replies. `/start` was first observed `queued`, then its bot reply appeared on the next scheduled delivery interval.

That delay exposed a second runtime gap: new replies were drained only by the once-per-minute Cron. The webhook durably queued the update; the next scheduled run claimed and sent it. The source now schedules the existing atomic outbox sender immediately via `ctx.waitUntil` after a newly accepted RPC result; Cron remains the recovery path. Commit `0e2f5c39f776b27aed20e75db4ebef3d05e6f48e` is on `main`, CI passed, and Cloudflare Worker `211f3b2c` is Ready at 100% traffic. A fresh Telegram Web `/start` at 22:05 received one new bot-authored greeting. A read-only staging aggregate showed exactly one new outbox row with `sent` status; `sent_at` followed `created_at` by about 0.76 seconds. This verifies prompt delivery for this check, not a general latency SLA.

The visible, reproducible `503 {"error":"webhook_disabled"}` remains the intentional `POST /webhooks/sepay` guard while `PAYMENT_MODE=MOCK`; it is separate from Telegram. No payment/supplier call was made. The current staging Telegram `/start`, `/admin`, and `/language` paths are live-verified. The Telegram `getWebhookInfo` evidence below is from the preceding sanitized active-version diagnostics; this turn confirmed active-route delivery and the successful outbox records but did not re-read `getWebhookInfo` or enable persistent logs.

### Earlier same-day verification (superseded where deployment versions differ)

`TELEGRAM_START_VERIFIED` is **PASS for the staging `/start` greeting path**. A fresh `/start` was sent from Telegram Web at 21:26 Asia/Bangkok, and the chat displayed a new bot-authored greeting at 21:27. The active staging Worker was `b38d5751`, Ready with 100% traffic, built from `main` at source commit `9b92872c3b12d2d7f8e54c36fc99889360bbcdeb`. A read-only aggregate on Supabase staging showed 20 receipts and 20 outbox rows with status `sent`; the latest receipt timestamp was 14:26:33 UTC and latest outbox update 14:27:16 UTC, consistent with the visible reply. The aggregate intentionally did not read update IDs, chat IDs, or message contents.

The earlier 21:26 `/start` verification was performed on version `b38d5751`; it is retained as historical evidence only. `/products`, `/catalog`, and `/categories` have a separate prior live fixture check; this turn did not retest those commands. The additive command-reply migration was applied to staging at 21:47 Asia/Bangkok, with service-role-only grants and RLS verified. Admin tools, actual language selection, search, cart, customer order history, wallet/credit, warranty, support, Stars, checkout, and customer purchase/delivery still lack functional acceptance.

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
| Fresh bot-authored `/start` reply | PASS | Fresh Telegram Web `/start` at 22:05 on Worker `211f3b2c` at 100% traffic; one new bot-authored greeting appeared. One corresponding staging outbox row reached `sent` in about 0.76 seconds. |
| `/admin` command behavior | LIVE REPLY PASS; ADMIN ACTIONS BLOCKED | At 21:54–21:55, `/admin` received the explicit bot reply “Admin tools are not enabled yet. Please contact the shop owner.” Current admin actions are not implemented; numeric `TELEGRAM_ADMIN_IDS` remains unverified. |
| `/language` command behavior | LIVE REPLY PASS; LANGUAGE SELECTOR NOT IMPLEMENTED | At 21:58, `/language` received the explicit bot reply “Language selection is not available yet. The bot is using your Telegram language.” |
| Staging receipt/outbox | PASS | Earlier aggregate had 20 receipts / 20 sent rows. Latest `/start` check showed exactly one new sent outbox row; only aggregate status and timestamps were inspected, not update IDs, chat IDs, or message content. |
| Duplicate-update protection | PASS (local PostgreSQL integration) | The same fixture `update_id` was submitted twice; RPC returned `queued`, then `duplicate`; DB contained one receipt and one outbox row; repeated scheduler runs resulted in one mock send. This was not a manual replay of the live Telegram update. |
| Delivery to Telegram | PASS for tested commands | `/start`, `/admin`, and `/language` each had one visible bot-authored reply in Telegram Web. The latest `/start` used immediate background dispatch; duplicates are covered by local PostgreSQL replay tests, not by replaying the live update. |
| Checkout and supplier mode | DISABLED / MOCK | `CHECKOUT_ENABLED=0`, `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`. No payment, supplier purchase, live fulfillment, or charge was made. |
| Cloudflare diagnostic logs | OFF | Logs, traces, issues, and exports were not enabled in this follow-up. Prior real-time view returned no event rows. |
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

Current source HEAD and `origin/main`: `0e2f5c39f776b27aed20e75db4ebef3d05e6f48e`. Cloudflare Worker `211f3b2c` is Ready at 100% traffic and maps to this source. Previous versions `f4324f71` and `b38d5751` are historical. GitHub Actions run `48809407857` completed successfully. The version-specific public config remains `MOCK` with checkout and payments disabled.

Commands run from `cloudflare/worker`:

- Earlier `/start` checkpoint: Worker 30/30, PostgreSQL integration 1/1, and `npm run check` passed.
- Added migration `20261211000600_telegram_command_replies.sql`; `python -m unittest test_supabase_migration` — 12/12 passed.
- `npm test` — 39/39 passed; `npm run check` passed; `npm run test:postgres` — 1/1 passed with command reply, replay dedupe, immediate mock send, and no duplicate send. The test uses local PostgreSQL 16 and intercepts Telegram fetches; no external payment/provider was contacted.

Telegram documentation was checked with the installed `telegram-bot-development` skill scripts: current Bot API 10.5 (2026-11-22), `setWebhook`, and `sendMessage`. The staging live verification is not evidence of a real payment, supplier purchase, or complete commerce bot.

## Follow-up source checkpoint — language preference (local only)

Implemented `/language vi|en|off` using a service-role-only preference RPC, plus locale resolution for later command replies. New migration `20261211001000_telegram_language_preferences.sql` stores only private chat ID and locale with a 180-day expiry; it has RLS enabled, no direct role access, and replay-safe receipt/outbox writes. The opt-in Worker variable `TELEGRAM_LANGUAGE_PREFERENCES_ENABLED` is not configured on cloud staging. Migration `010` was not run against Supabase; therefore live staging still has the prior `/language` unavailable response and this report does not claim live VI/EN preference acceptance. Enabling retention remains gated on privacy/terms review. Local evidence: Worker tests 41/41, migration contract tests 17/17, `npm run check`, and isolated PostgreSQL 16 integration 1/1; the integration applied the migration to a disposable local DB and verified language selection, subsequent English menu, `/off`, expiry cleanup, RLS, grants, and duplicate-update handling. No Telegram live message or customer data was used for this feature.
