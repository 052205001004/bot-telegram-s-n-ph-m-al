# LHBAppPremiumAI Shop Worker

This Worker serves the web storefront and the current Telegram webhook slice. Telegram digital goods remain on Telegram Stars. It calls only server-side Supabase RPCs and never calls HitMeow; fulfillment must stay MOCK.

## Safety defaults

- `PAYMENT_MODE` is `MOCK` by default. The Worker accepts only `MOCK` or `SANDBOX`; `LIVE` is rejected.
- Checkout stays disabled unless explicit sandbox configuration, terms, an owner-confirmed payment reference prefix, a verified local QR renderer, and `SUPPLIER_MODE=MOCK` are present. The checked-in configuration sets `CHECKOUT_ENABLED=0`.
- The Supabase server secret key (`sb_secret_...`) or legacy `service_role` JWT, SePay HMAC secret, webhook encryption key, and OCB sandbox identifiers belong in Cloudflare Worker secrets/variables only. Supabase secret API keys are sent only in the `apikey` header; legacy service-role JWTs are sent in both `apikey` and `Authorization: Bearer`. Never place them in the storefront or Git.
- Configure a dedicated Supabase sandbox project/database for SePay Test Mode. Never direct sandbox events at production storage.
- Do not set a production bank account, live webhook secret, live payment code, or live supplier configuration in this Worker.

## Routes

- `GET /api/config` reports whether sandbox checkout is configured.
- `GET /api/products` returns active MOCK products and omits cost/provider secrets. With the hybrid migration it returns the shared VI/EN/channel contract. Against the older base schema it falls back to base columns and marks rows `UNCLASSIFIED`, website-only; it does not imply Telegram eligibility.
- `POST /api/orders` creates an external order using an `Idempotency-Key` header.
- `GET /api/orders/{id}` and `/payment` require the order access token as a Bearer token.
- `POST /webhooks/sepay` verifies the timestamped HMAC over the original body, bounds input, encrypts the event payload, then calls the atomic `confirm_sepay_payment` RPC. It returns 5xx when persistence fails so SePay can retry. It does not log request data.
- `POST /webhooks/telegram` requires the separate `TELEGRAM_WEBHOOK_SECRET` and caps JSON at 32 KiB. Private `/start` atomically queues a localized greeting. `/products`, `/catalog`, and `/categories` use the durable localized catalog RPC when the hybrid migration exists; if that single RPC is absent, they queue the greeting so an older staging database does not wedge Telegram retries. `/admin` returns owner-command help; `/language` saves an explicit VI/EN choice only when `TELEGRAM_LANGUAGE_PREFERENCES_ENABLED=1` and migration `20261211001000_telegram_language_preferences.sql` exists. That flag is intentionally unset on cloud staging pending privacy/terms review; with the flag unset, `/language` reports that selection is unavailable. The migration stores only chat ID and locale with a 180-day expiry, is RLS protected, and exposes service-role RPCs only. `/admin_product_add <JSON>` invokes the strict server-only product RPC only when the sender's numeric ID appears in `TELEGRAM_ADMIN_IDS`. Update IDs are durably deduplicated. Group messages and ordinary non-command messages are acknowledged without processing. A valid Stars pre-checkout query receives an explicit disabled-checkout rejection; a `successful_payment` update remains retryable with HTTP 503 because the Worker/Supabase XTR ledger/fulfillment pipeline is not implemented. Raw updates and submitted product JSON are not logged.
- The scheduled task verifies `getMe` matches `TELEGRAM_BOT_USERNAME`, checks `getWebhookInfo`, and sets the fixed HTTPS `/webhooks/telegram` target only when Telegram has no webhook or it already points to that same target. A different existing webhook is preserved. Successful setup (including webhook-secret refresh) is rechecked every six hours per Worker isolate; failed checks are throttled for five minutes. It sends at most one message from the durable outbox and at most one owner-service notification when `TELEGRAM_OWNER_CHAT_ID` is explicitly configured. A failed or uncertain send becomes `review` and is not retried automatically because Telegram `sendMessage` has no idempotency key. Chat IDs are retained in server-only queues for delivery.
- A bot-targeted `/start@Username` is accepted only when the username matches the non-secret `TELEGRAM_BOT_USERNAME` Worker variable. The outbox clears chat ID and locale on sent/review transitions; only the update receipt remains for replay protection.
- The scheduled handler invokes `process_web_store_fulfillment()` only when the mode is MOCK or SANDBOX and the supplier mode is MOCK.

This is not the complete shop bot. The hybrid catalog RPC, protected admin product creation and manual-service notification queue are covered by local PostgreSQL tests but require `supabase/migrations/20261211000400_hybrid_catalog_mock.sql`, which is not applied to cloud staging. Supplier mappings stay inactive until a trusted catalog sync; no HitMeow purchase path exists. Real inventory import/encryption, service-order owner controls, catalog edit/copy/hide, cloud Admin Dashboard management, search, cart, order history, wallet/credit, warranty, support, full VI/EN navigation, and Stars XTR checkout remain unported to the Worker. The existing Python/SQLite bot remains a separate runtime.

## Local checks

The Worker tests use Node's built-in test runner; no npm packages are needed:

```powershell
node --test cloudflare/worker/test/worker.test.mjs
node --check cloudflare/worker/src/index.mjs
```

The Wrangler CLI can be invoked through `npx`, but its saved authorization is expired in the current checkpoint, so this folder has not been deployed. The TOML file is configuration source only, not evidence of a live Worker. Before any deployment, review the SQL migration, configure the dedicated sandbox project and secrets in the owner-controlled dashboard, then use SePay Test Mode. Keep checkout locked until OCB sandbox QR generation, provider sandbox delivery, ledger transitions, mock fulfillment, and failure cases pass end to end.
