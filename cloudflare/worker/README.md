# LHBAppPremiumAI Shop Worker

This Worker serves the web storefront and a deliberately limited Telegram webhook starter. Telegram digital goods remain on Telegram Stars. It calls only server-side Supabase RPCs and never calls HitMeow; fulfillment must stay MOCK.

## Safety defaults

- `PAYMENT_MODE` is `MOCK` by default. The Worker accepts only `MOCK` or `SANDBOX`; `LIVE` is rejected.
- Checkout stays disabled unless explicit sandbox configuration, terms, an owner-confirmed payment reference prefix, a verified local QR renderer, and `SUPPLIER_MODE=MOCK` are present. The checked-in configuration sets `CHECKOUT_ENABLED=0`.
- The Supabase server secret key (`sb_secret_...`) or legacy `service_role` JWT, SePay HMAC secret, webhook encryption key, and OCB sandbox identifiers belong in Cloudflare Worker secrets/variables only. Supabase secret API keys are sent only in the `apikey` header; legacy service-role JWTs are sent in both `apikey` and `Authorization: Bearer`. Never place them in the storefront or Git.
- Configure a dedicated Supabase sandbox project/database for SePay Test Mode. Never direct sandbox events at production storage.
- Do not set a production bank account, live webhook secret, live payment code, or live supplier configuration in this Worker.

## Routes

- `GET /api/config` reports whether sandbox checkout is configured.
- `GET /api/products` returns active MOCK products on the website channel, in the shared VI/EN hybrid catalog contract. It omits cost and supplier secrets.
- `POST /api/orders` creates an external order using an `Idempotency-Key` header.
- `GET /api/orders/{id}` and `/payment` require the order access token as a Bearer token.
- `POST /webhooks/sepay` verifies the timestamped HMAC over the original body, bounds input, encrypts the event payload, then calls the atomic `confirm_sepay_payment` RPC. It returns 5xx when persistence fails so SePay can retry. It does not log request data.
- `POST /webhooks/telegram` requires the separate `TELEGRAM_WEBHOOK_SECRET` and caps JSON at 32 KiB. Private `/start` atomically queues a localized greeting; unsupported private commands currently queue the same idempotent welcome so they receive a response without wedging Telegram's retry queue. This fallback does not implement `/products`, `/catalog`, `/admin`, or `/language`. `/admin_product_add <JSON>` invokes the strict server-only product RPC only when the sender's numeric ID appears in `TELEGRAM_ADMIN_IDS`. Update IDs are durably deduplicated. Group messages and ordinary non-command messages are acknowledged without processing. Successful-payment and pre-checkout updates remain retryable until their handlers exist. Raw updates and submitted product JSON are not logged. Admin and owner ID variables are intentionally unconfigured until identities are verified.
- The scheduled task verifies `getMe` matches `TELEGRAM_BOT_USERNAME`, checks `getWebhookInfo`, and sets the fixed HTTPS `/webhooks/telegram` target only when Telegram has no webhook or it already points to that same target. A different existing webhook is preserved. Successful setup (including webhook-secret refresh) is rechecked every six hours per Worker isolate; failed checks are throttled for five minutes. It sends at most one message from the durable outbox and at most one owner-service notification when `TELEGRAM_OWNER_CHAT_ID` is explicitly configured. A failed or uncertain send becomes `review` and is not retried automatically because Telegram `sendMessage` has no idempotency key. Chat IDs are retained in server-only queues for delivery.
- A bot-targeted `/start@Username` is accepted only when the username matches the non-secret `TELEGRAM_BOT_USERNAME` Worker variable. The outbox clears chat ID and locale on sent/review transitions; only the update receipt remains for replay protection.
- The scheduled handler invokes `process_web_store_fulfillment()` only when the mode is MOCK or SANDBOX and the supplier mode is MOCK.

This is not the complete shop bot. `/products` reads the shared catalog; the protected admin product-creation command and manual-service notification queue are source/mock-only. Supplier mappings stay inactive until a trusted catalog sync; no HitMeow purchase path exists. Real inventory import/encryption, service-order owner controls, catalog edit/copy/hide, cloud Admin Dashboard management, search, cart, order history, wallet/credit, warranty, support, full VI/EN navigation, and Stars XTR checkout remain unported to the Worker. `supabase/migrations/20261211000400_hybrid_catalog_mock.sql` is not yet applied to cloud staging, and the staging Worker has not been deployed with this change. The existing Python/SQLite bot remains a separate runtime.

## Local checks

The Worker tests use Node's built-in test runner; no npm packages are needed:

```powershell
node --test cloudflare/worker/test/worker.test.mjs
node --check cloudflare/worker/src/index.mjs
```

No Wrangler CLI is installed in the current environment, so this folder has not been deployed from the CLI. The TOML file is configuration source only, not evidence of a live Worker. Before any deployment, review the SQL migration, configure the dedicated sandbox project and secrets in the owner-controlled dashboard, then use SePay Test Mode. Keep checkout locked until OCB sandbox QR generation, provider sandbox delivery, ledger transitions, mock fulfillment, and failure cases pass end to end.
