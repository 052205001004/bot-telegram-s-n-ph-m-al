# LHBAppPremiumAI Shop Worker

This Worker is a separate non-Telegram storefront boundary. Telegram digital goods remain on Telegram Stars. It calls only server-side Supabase RPCs and never calls HitMeow; fulfillment must stay MOCK.

## Safety defaults

- `PAYMENT_MODE` is `MOCK` by default. The Worker accepts only `MOCK` or `SANDBOX`; `LIVE` is rejected.
- Checkout stays disabled unless explicit sandbox configuration, terms, an owner-confirmed payment reference prefix, a verified local QR renderer, and `SUPPLIER_MODE=MOCK` are present. The checked-in configuration sets `CHECKOUT_ENABLED=0`.
- The Supabase server secret key (`sb_secret_...`) or legacy `service_role` JWT, SePay HMAC secret, webhook encryption key, and OCB sandbox identifiers belong in Cloudflare Worker secrets/variables only. Supabase secret API keys are sent only in the `apikey` header; legacy service-role JWTs are sent in both `apikey` and `Authorization: Bearer`. Never place them in the storefront or Git.
- Configure a dedicated Supabase sandbox project/database for SePay Test Mode. Never direct sandbox events at production storage.
- Do not set a production bank account, live webhook secret, live payment code, or live supplier configuration in this Worker.

## Routes

- `GET /api/config` reports whether sandbox checkout is configured.
- `GET /api/products` returns active MOCK products only.
- `POST /api/orders` creates an external order using an `Idempotency-Key` header.
- `GET /api/orders/{id}` and `/payment` require the order access token as a Bearer token.
- `POST /webhooks/sepay` verifies the timestamped HMAC over the original body, bounds input, encrypts the event payload, then calls the atomic `confirm_sepay_payment` RPC. It returns 5xx when persistence fails so SePay can retry. It does not log request data.
- The scheduled handler invokes `process_web_store_fulfillment()` only when the mode is MOCK or SANDBOX and the supplier mode is MOCK.

## Local checks

The Worker tests use Node's built-in test runner; no npm packages are needed:

```powershell
node --test cloudflare/worker/test/worker.test.mjs
node --check cloudflare/worker/src/index.mjs
```

No Wrangler CLI is installed in the current environment, so this folder has not been deployed from the CLI. The TOML file is configuration source only, not evidence of a live Worker. Before any deployment, review the SQL migration, configure the dedicated sandbox project and secrets in the owner-controlled dashboard, then use SePay Test Mode. Keep checkout locked until OCB sandbox QR generation, provider sandbox delivery, ledger transitions, mock fulfillment, and failure cases pass end to end.
