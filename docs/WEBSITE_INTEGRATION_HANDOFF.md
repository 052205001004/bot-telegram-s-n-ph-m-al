# Website integration handoff — Phase One backend

## V11 final acceptance snapshot — 2026-12-12

This document is a source/API handoff only. It does not mean the current Cloudflare Worker is deployed or receiving traffic: Wrangler authorization expired during final acceptance. The last verified staging settings were MOCK with checkout/payments disabled; recheck before use. Existing migration history and local/PostgreSQL contracts are documented, but active Worker version, live Telegram behavior, authenticated Admin, payment and supplier fulfillment remain separate blocked gates. Some legacy paragraphs below retain historical status and must not override the [V11 Final Acceptance](../reports/V11_FINAL_ACCEPTANCE.md), [Morning Summary](../reports/V11_MORNING_SUMMARY.md), and [current Owner Actions](../reports/OWNER_ACTION_REQUIRED.md).

Phase Two website work belongs in the separate Codex session and branch `website-ban-al-va-premium`. This document describes the main-branch backend contract only. Do not copy the Admin shell as the customer website and do not deploy the customer website as part of V10.7.

## Shared service

- Cloudflare Worker owns HTTP routes and server-only Supabase access.
- Supabase PostgreSQL owns catalog, orders, payment intents, fulfillment, ledger and Admin catalog state.
- Telegram and storefront catalog share `web_store_products`; Admin writes once and `/api/products` returns only published/channel-visible records.
- New Admin migration source: `supabase/migrations/20261212000100_admin_dashboard_core.sql`.
- Worker source entry: `cloudflare/worker/src/index.mjs`.
- Worker and storefront UI APIs are documented in [HYBRID_API_CONTRACT.md](HYBRID_API_CONTRACT.md) and [ADMIN_API_CONTRACT.md](ADMIN_API_CONTRACT.md).

## Website integration points

1. `GET /api/config`: safe public environment flags. Staging must remain MOCK and checkout/payments false until a separately approved acceptance gate.
2. `GET /api/products`: published shared catalog. Public projection excludes supplier cost, owner markup and private mappings; `channels.website` identifies website visibility.
3. `POST /api/orders`: currently gated off by configuration. When later enabled in an authorized sandbox, include idempotency key, order lines, locale, terms version/acceptance and a high-entropy access token. Do not call the supplier from the browser.
4. `GET /api/orders/{uuid}` and `/payment`: require the order's bearer access token; otherwise respond not-found. Never store or log it in analytics.
5. `GET /admin`: owner-only Admin shell and `/api/admin/*` routes are for management; do not use Admin cookie for customer login.

## Not a live integration claim

Earlier V10.7 Admin migrations through product audit have staging evidence; the V10.9 cart and financial ledger migrations/source are local-only at this checkpoint. Telegram live response remains separately gated because the owner most recently reported no reply; the earlier greeting evidence is stale and does not prove current traffic. HitMeow credentials/wallet association, SePay Test Mode and real deliveries are not verified. The website session must independently confirm current main SHA and cloud deployment before consuming Admin APIs.

## V10.9 backend source update

The local source now also defines a Telegram-only MOCK cart RPC and owner-session-gated `GET /api/admin/ledger` (100 newest entries, no metadata or idempotency key). These routes are not yet deployed; migrations `20261212000500` and `20261212000600` remain unapplied to staging. The website must continue using the published `/api/products`, order, and payment contracts above, and must not treat the Admin cookie or Telegram cart as a customer session/cart API. Checkout remains disabled.

## V12.4 shared API handoff

Reuse the current Cloudflare Worker and Supabase project. Read public catalog/config from the existing Worker. Keep the owner routes and provider webhooks server-side. Preserve the accepted order, verified payment, fulfillment and append-only ledger transitions.

The V12.2 hybrid supplier and fulfillment schema is recorded on staging as 20261212153834 and in source as 20261212133820_v12_hybrid_supplier_fulfillment_engine.sql. Reconcile both names when evaluating dependencies. Do not replay historical migration files based solely on filename mismatch. Website V5.0 acceptance will need its own origin, authentication, payments, contract tests and owner approval. See [V12.4 acceptance](../reports/V12_FINAL_ACCEPTANCE.md).
