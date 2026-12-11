# V10.7 Phase One — Admin-only integration status

## Scope

This checkpoint integrates an Admin-only surface on `main`, reusing the V2.4.2 Command Center palette/navigation concept and the existing Worker/Supabase backend. It does not import the customer web bundle, `app.js`, demo role switching, or localStorage state. The separate website branch remains untouched. Payment and supplier modes remain mock/disabled.

## Implemented in source

| Requirement | Source | Verification | Status |
|---|---|---|---|
| Owner authentication | Telegram Login Widget signed-payload verifier; allowlist checked on every short-lived HttpOnly session request. | Forgery, stale payload, non-owner, cookie tamper, expiry and allowlist revocation tests. | BotFather registered the staging domain; live widget button now renders. The user must complete Telegram authorization before authenticated flows can be verified. |
| Admin shell | `cloudflare/storefront/admin.html`, `admin.css`, `admin.js`; separate `/admin` route and restrictive CSP. | Source contract test; unauthenticated APIs fail closed. | Redirect fix deployed: live `GET /admin` returns HTTP 200 `text/html`; post-fix Worker version ID was not captured. |
| Shared product catalog | `admin_save_product`, `admin_set_product_state`, `admin_list_hybrid_products`; product audit and request idempotency. | PostgreSQL 16 integration creates, replays, publishes and confirms same product appears in shared catalog. | Backend mock/database tested; deployed `/admin.js` HTTP 200 contains category-loading and publish/hide actions. Authenticated UI flow still awaits Telegram Login Widget setup. |
| Category management | RLS-protected category table and owner Worker RPCs. | Local integration creates category and reads it back. | Backend mock/database tested; live UI actions remain gated on Admin login setup. |
| Dashboard/order reads | `admin_dashboard_snapshot`, `admin_list_orders`; bounded projections omit customer credentials, delivery payload and PII. | Local Worker/PostgreSQL assertions. | Mock/database tested. |
| Manual-service owner queue | `admin_list_manual_service_jobs`, `admin_set_manual_service_state`; state changes transact across manual job/order/mock fulfillment with mutation replay protection. | PostgreSQL 16 fixture exercises queue redaction, owner_processing → completed, safe replay, idempotency conflict, zero refund ledger writes, and anonymous execute denial. | Applied on staging and Worker source deployed; owner login still pending. |
| Product audit log | `admin_list_product_audit` exposes the latest 200 product lifecycle events through an owner-only Worker route; actor IDs and customer fields are omitted. | PostgreSQL 16 test verifies create/state events, redacted projection, and service_role-only RPC grants. | Migration applied to staging and postflight checked: anon/authenticated denied; service_role allowed. Worker `d6f462e3` at 100%; `/admin` and `/admin.js` return 200, unauthenticated audit returns 401. Owner login remains pending. |
| Supplier markup | Supplier-mapped products derive retail price from cost and markup (default 13%). Supplier publish remains blocked until contract verification. | PostgreSQL fixture asserts 159,000 VND cost → 179,670 VND at 13%, and rejects publish. | Mock/database tested; no HitMeow request. |
| Browser/database boundary | No service key in browser, no direct DB grants for category/idempotency storage; same-origin mutations; HttpOnly/Secure/SameSite cookie. | Unit/static and PostgreSQL privilege tests. | Migration applied to staging; live read-only checks saw both tables and RLS enabled, and `anon` cannot execute the dashboard RPC. Full live role audit is pending; local PostgreSQL assertions cover the complete grant set. |

## Supabase staging and first Worker rollout

- Confirmed the dashboard project was `LHBAppPremiumAI-Staging` (`oniqwumjmixxfqxfkylj`). Preflight showed the Admin tables were absent and commerce was `MOCK:false`.
- Applied `supabase/migrations/20261212000100_admin_dashboard_core.sql`; Supabase returned `Success. No rows returned`. The migration is transactional and fixture-only/additive for the Admin surface. Its SHA-256 is `d42dce3ce1cd4ab37a06d14dfa8c4c738a70d187b6653a89e62622994ad47501`.
- Applied `supabase/migrations/20261212000200_admin_manual_services.sql` to the verified staging project. Supabase returned `Success. No rows returned`. Read-only postflight showed both RPCs exist, `anon` and `authenticated` cannot execute the functions, `service_role` can execute the list RPC, commerce is `MOCK:false`, and the staging order count remains zero. A matching rollback drops only these functions. No fixture order or payment was created in cloud.
- Read-only postflight confirmed both Admin tables exist, both have RLS enabled, `anon` RPC execute is false, and checkout remains disabled in MOCK mode. Local PostgreSQL integration additionally verifies the full intended privileges and workflows.
- Cloudflare initially showed Worker version `085082fe` for source commit `75bee216afa05722e136ae1c21079e21837db791` at 100% traffic. The public `/admin` and `/admin.html` requests returned `307 Location: /admin`; `/api/admin/session` returned the expected unauthenticated `401`. The cause was rewriting `/admin` to `/admin.html` before the Static Assets binding, which canonicalizes `.html` back to `/admin`. Commit `9f7898981b1b993ac47f7d780fcdfecb900c8da1` removes that rewrite; the follow-up live `GET /admin` now returns HTTP 200 `text/html`, `/api/admin/session` remains `401`, and `/api/config` remains `MOCK` with checkout/payments false. The exact post-fix Worker version ID was not recorded.
- Cloudflare automatically deployed commit `c85b6b29ebdde7635dde2632923884a993b4a78a` as Worker version `c6d73e6e` with 100% traffic. Live `/admin` and `/admin.js` return HTTP 200, the JS includes the manual-service routes, logged-out Admin session returns 401, and `/api/config` is `MOCK` with checkout/payments disabled. Commit `36fe818a5b46833909f1f2718d17dc1176ec602c` then deployed as Worker version `c3532e8c` with 100% traffic. It scopes the Telegram widget `unsafe-eval` exception to the Admin-document CSP; runtime now renders the login button. Owner authorization is not yet complete.

## Fresh Telegram live check

- On the currently deployed `@LHBAppPremiumAI_Bot`, Telegram Web showed one new bot-authored greeting after `/start`, one owner-allowlist guidance response after `/admin`, and one explicit “language selection is not available yet” response after `/language`. No duplicate reply was visible for these single inputs.
- `TELEGRAM_START_VERIFIED` is PASS for this fresh `/start` observation. The prior silence is not reproduced; its historical root cause is still unknown. This does not verify VI/EN selection or owner-only Admin operations.
- Evidence screenshot: `telegram-staging-live-replies-2026-12-12.jpg` (saved in the Codex outputs folder). No token or secret was read or recorded.

## Commands and evidence

- Worker unit tests: `npm test` — **45/45 passed** after manual-service routes and Admin-only CSP adjustment.
- Worker source checks: `npm run check` — **passed**.
- Admin storefront source contract: `python -m unittest test_storefront_source -v` — **7/7 passed**; `node --check cloudflare/storefront/admin.js` passed after the product publish/category-loading change.
- Isolated PostgreSQL 16 worker integration: `npm run test:postgres` — **1/1 passed**. It exercised migrations, Worker Admin category/product/manual-service APIs, redaction, replay safety, lifecycle, 13% markup, overview and public shared catalog with fixture data only.
- GitHub Actions run `48839950102` passed Python and Worker/PostgreSQL jobs for commit `9f7898981b1b993ac47f7d780fcdfecb900c8da1`; run `48841509401` passed on exact follow-up source commit `84b67019c99c9c5ee88f4bcfdfbc9c35b1384b43`.
- Supabase migration source contracts: `.\\work\\v10_4_venv\\Scripts\\python.exe -m unittest test_supabase_migration -v` — **18/18 passed**.
- Full Python suite using repository venv: **446/446 passed** on rerun after the known Windows socket abort. The affected Admin request test passed alone; `10053` did not recur in the successful full rerun.
- One earlier full Python invocation used system Python without `cryptography` and failed import-dependent tests; this is an environment mismatch, not a product failure. The run is not counted as a pass.
- `node --check cloudflare/storefront/admin.js`, `git diff --check`, and targeted source-contract tests passed before the last UI/test edits; rerun before commit.

## Gates still open

1. Owner Telegram Login Widget session is verified on the registered staging hostname; dashboard and inventory reads were exercised. Authenticated product/category/manual-service mutations still need live UI acceptance.
2. Complete the live authenticated role audit for `authenticated` and `service_role`; local PostgreSQL tests already cover grants and RLS.
3. Owner-authenticate the deployed read-only inventory and product-audit UI; then complete Admin operations for customer directory, warranty, refunds/compensation, notifications, financial detail, HitMeow read-only catalog/balance, and Telegram workflow parity. Manual-service queue is deployed but awaits an authenticated owner UI test.
4. `/language` responds safely but selection remains unavailable; implement/enable it only after privacy/terms review and the required migration/flag checks.
5. SePay test mode, HitMeow read-only and any live supplier behavior remain unverified. No payment, supplier purchase, secret readout or opening was performed.
6. Customer directory, warranty, refund/compensation, notifications, financial detail, and expanded Telegram workflows remain unimplemented or gated; audit search is currently limited to 200 product events.
7. The inventory view is deployed as a read-only `LOCAL_INVENTORY` count projection. Stock adjustment/import and payload handling remain disabled until ledger and storage controls are designed and tested. Owner-authenticated UI acceptance remains open.

## Product audit rollout — 2026-12-12

- Commit `113820ce2982bae2409a0a569d752fefce26c293` is pushed; `origin/main` matches. GitHub Actions run `48848477265` passed on the exact SHA.
- Migration `20261212000300_admin_product_audit_read.sql` was applied to verified staging project `LHBAppPremiumAI-Staging` (`oniqwumjmixxfqxfkylj`). Read-only postflight returned `rpc_exists=true`, `anon_execute=false`, `authenticated_execute=false`, `service_role_execute=true`, and `commerce_state=MOCK:false`.
- Cloudflare deployed the matching source as Worker version `d6f462e3` at 100% traffic. Live probes: `/admin` 200 HTML; `/admin.js` 200 and includes `/api/admin/audit`; logged-out session and audit endpoints return 401; config remains MOCK with checkout/payments false.
- Local verification: Worker tests 45/45; `npm run check`; Admin JavaScript syntax; `git diff --check`; isolated PostgreSQL 16 integration 1/1. One first harness run failed because the local RPC adapter lacked the new case; after adding it, the end-to-end test passed. No cloud fixtures or transactions were created.

## Read-only inventory projection — deployed checkpoint — 2026-12-12

- Added owner-gated `GET /api/admin/inventory`, backed by the existing shared catalog RPC. It returns only `LOCAL_INVENTORY` SKU/title, on-hand/reserved/available counts, and timestamp; no delivery payload, customer information or supplier mapping.
- Admin UI replaces the unavailable inventory placeholder with a count-only table. Refresh remains read-only; stock import/adjustment is not exposed until an atomic inventory ledger and payload handling are implemented.
- Source checkpoint `679b45940630cfbdc3aed30d95549dab28574e3c` is pushed to `main`; `origin/main` matched. GitHub Actions run `48850298538` passed for this exact SHA.
- Cloudflare dashboard showed deployment row `71911107` (“Add read-only Admin inventory view”) in `Ready` state at **100% traffic**, linked to the exact source SHA above. This dashboard row is the available deployment identifier; no separate version UUID was exposed in the row.
- Live probes: `/admin.js` returns 200 and includes `/api/admin/inventory`; unauthenticated inventory access returns 401; `/api/config` remains `MOCK` with checkout and payments disabled. Owner-authenticated rendering is recorded in the login-fix checkpoint below.
- Local checks on this source: Worker tests **45/45**, `npm run check`, `node --check cloudflare/storefront/admin.js`, `git diff --check`, and isolated PostgreSQL 16 integration **1/1**. The database fixture verifies 3 on hand, 1 reserved, 2 available, with response redaction. No staging schema change, cloud fixture, or transaction was needed.
- Inventory writes remain unavailable pending a separately designed and tested atomic ledger.

## Admin Login Widget runtime fix — 2026-12-12

- Reproduction: owner clicked the Telegram `Log in as` button, but the sign-in card stayed over the dashboard. Browser Network events showed `POST /api/admin/session` **200** and the authenticated overview request **200**; there were no browser console errors.
- Root cause: the login callback successfully set `#sign-in[hidden]` and revealed `#app`, but `.login-wrap { display:grid }` overrode the browser's default hidden styling. The dashboard was loaded behind a still-visible login card.
- Fix: `admin.css` now explicitly applies `display:none!important` to `#sign-in[hidden]` and `#app[hidden]`. A source regression test failed before the change and passes afterward.
- Source commit `595b45d6bea3fe5bf79da9cce7bb55f8e11d5c0d` is pushed and matches `origin/main`; GitHub Actions run `48855395602` passed on the exact SHA. Cloudflare deployment row `11d32072` is Ready at **100% traffic** and links to this SHA.
- Post-deploy browser verification: reload sent authenticated `GET /api/admin/session` **200** and overview **200**; the login card disappeared and the owner dashboard rendered. The authenticated inventory screen then requested `GET /api/admin/inventory` **200** and displayed the staging fixture `V10-MOCK-159K`: 1 on hand, 0 reserved, 1 available. This verifies login plus those reads only; protected mutations and other Admin flows remain separate acceptance gates.
- Safety state stayed `MOCK`; checkout and payments remained disabled. No supplier call, purchase, real transaction, migration, or cloud data fixture was used for this fix.

## Handoff

- [Admin API contract](../docs/ADMIN_API_CONTRACT.md)
- [Website integration handoff](../docs/WEBSITE_INTEGRATION_HANDOFF.md)
- [Hybrid shared API contract](../docs/HYBRID_API_CONTRACT.md)
