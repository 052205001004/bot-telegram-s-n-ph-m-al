# V10.7 Phase One — Admin-only integration status

## Scope

This checkpoint integrates an Admin-only surface on `main`, reusing the V2.4.2 Command Center palette/navigation concept and the existing Worker/Supabase backend. It does not import the customer web bundle, `app.js`, demo role switching, or localStorage state. The separate website branch remains untouched. Payment and supplier modes remain mock/disabled.

## Implemented in source

| Requirement | Source | Verification | Status |
|---|---|---|---|
| Owner authentication | Telegram Login Widget signed-payload verifier; allowlist checked on every short-lived HttpOnly session request. | Forgery, stale payload, non-owner, cookie tamper, expiry and allowlist revocation tests. | Mock-tested; not live domain verified. |
| Admin shell | `cloudflare/storefront/admin.html`, `admin.css`, `admin.js`; separate `/admin` route and restrictive CSP. | Source contract test; unauthenticated APIs fail closed. | Source integrated; not staged/deployed. |
| Shared product catalog | `admin_save_product`, `admin_set_product_state`, `admin_list_hybrid_products`; product audit and request idempotency. | PostgreSQL 16 integration creates, replays, publishes and confirms same product appears in shared catalog. | Mock/database tested. |
| Category management | RLS-protected category table and owner Worker RPCs. | Local integration creates category and reads it back. | Mock/database tested. |
| Dashboard/order reads | `admin_dashboard_snapshot`, `admin_list_orders`; bounded projections omit customer credentials, delivery payload and PII. | Local Worker/PostgreSQL assertions. | Mock/database tested. |
| Supplier markup | Supplier-mapped products derive retail price from cost and markup (default 13%). Supplier publish remains blocked until contract verification. | PostgreSQL fixture asserts 159,000 VND cost → 179,670 VND at 13%, and rejects publish. | Mock/database tested; no HitMeow request. |
| Browser/database boundary | No service key in browser, no direct DB grants for category/idempotency storage; same-origin mutations; HttpOnly/Secure/SameSite cookie. | Unit/static and PostgreSQL privilege tests. | Source tested. |

## Commands and evidence

- Worker unit tests: `npm test` — **45/45 passed**.
- Worker source checks: `npm run check` — **passed**.
- Isolated PostgreSQL 16 worker integration: `npm run test:postgres` — **1/1 passed**. It exercised migration, Worker Admin category/product APIs, replay safety, lifecycle, 13% markup, overview and public shared catalog with fixture data only.
- Supabase migration source contracts: `.\\work\\v10_4_venv\\Scripts\\python.exe -m unittest test_supabase_migration -v` — **18/18 passed**.
- Full Python suite using repository venv: **446/446 passed** on rerun after the known Windows socket abort. The affected Admin request test passed alone; `10053` did not recur in the successful full rerun.
- One earlier full Python invocation used system Python without `cryptography` and failed import-dependent tests; this is an environment mismatch, not a product failure. The run is not counted as a pass.
- `node --check cloudflare/storefront/admin.js`, `git diff --check`, and targeted source-contract tests passed before the last UI/test edits; rerun before commit.

## Gates still open

1. Apply the reviewed migration to the authorized Supabase staging project and verify actual schema/RLS/RPC grants.
2. Deploy the exact Worker source SHA and verify `/admin`/API over HTTPS while checkout remains disabled.
3. Register the staging Worker hostname with BotFather `/setdomain`; verify Telegram Login Widget against the owner account.
4. Reopen `TELEGRAM_START_VERIFIED`: the latest owner report says `/start` currently receives no response. Verify current `getMe`, `getWebhookInfo`, active traffic and a new bot-authored reply before PASS.
5. Complete and connect admin operations for inventory, manual-service jobs, customer directory, warranty, refunds/compensation, notifications, financial audit, HitMeow read-only catalog/balance, and Telegram workflow parity. Those are not implemented by this slice.
6. SePay test mode, HitMeow read-only and any live behavior remain unverified. No payment, supplier purchase, secret readout or opening was performed.

## Handoff

- [Admin API contract](../docs/ADMIN_API_CONTRACT.md)
- [Website integration handoff](../docs/WEBSITE_INTEGRATION_HANDOFF.md)
- [Hybrid shared API contract](../docs/HYBRID_API_CONTRACT.md)
