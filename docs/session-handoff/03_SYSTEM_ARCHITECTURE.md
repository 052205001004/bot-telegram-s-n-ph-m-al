# System architecture

## Repository components

- Python application: existing Telegram/business flows, supplier adapters, fulfillment, append-only financial ledger, warranty/support, encrypted local inventory, and authenticated loopback Admin. Dependencies: root `requirements.txt`.
- Cloudflare Worker: `cloudflare/worker/src/index.mjs`, configured by `cloudflare/worker/wrangler.toml`; Worker package/tests are under `cloudflare/worker/`.
- Supabase PostgreSQL: canonical cloud product/order/payment/outbox/admin data and SECURITY DEFINER RPC boundaries. Worker calls RPCs with server-side credentials; browser roles are not granted direct table access for these flows.
- Admin: isolated `/admin` assets under `cloudflare/storefront/admin.*` use same-origin Worker APIs. The exact approved V2.4.2 Command Center visual integration and several required APIs remain partial.
- Telegram: webhook validates `TELEGRAM_WEBHOOK_SECRET`, deduplicates update IDs, routes supported commands/callbacks into RPCs, and dispatches durable outbox rows. Cron is the recovery/dispatch path. Current runtime is not verified.
- CI: `.github/workflows/tests.yml` runs Python and Worker/PostgreSQL mock jobs with minimal read-only repository permission; no deploy secret is configured in CI.

## Important boundaries

- Python/SQLite bot and Worker/Supabase are separate runtime implementations. Passing Python tests does not verify Worker behavior or live Telegram delivery.
- Local inventory is not the shared cloud inventory. Local SQLite finance export/expense changes are not the shared Worker ledger.
- Worker/Supabase schema is MOCK only. Checkout defaults off. Supplier purchase is not available in Worker.
- Worker Assets serve the storefront bundle, but do not expand this session into the customer website.

## Migration caveat

Source currently contains **22 SQL migration files**. Live read-only MCP inspection of `supabase_migrations.schema_migrations` returned only **9 recorded rows**, from `20261211211202` through `20261212042749`. Prior reports document other migrations and table/RPC postflights. Treat that discrepancy as a history/baseline reconciliation task; inspect actual schema/functions before any migration. Do not rerun source migrations blindly and do not apply a migration solely from this handoff.

API contracts: [Admin](../ADMIN_API_CONTRACT.md), [Hybrid](../HYBRID_API_CONTRACT.md), [reverse-engineered/public API contract](../reverse-engineering/API_CONTRACT.md), and [website integration handoff](../WEBSITE_INTEGRATION_HANDOFF.md).
