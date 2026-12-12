# Cloud infrastructure and connection state

Verified 2026-12-12 unless marked historical/unknown.

## Supabase

- Project: `LHBAppPremiumAI-Staging`; ref `oniqwumjmixxfqxfkylj`.
- URL confirmed through connected Supabase staging MCP: `https://oniqwumjmixxfqxfkylj.supabase.co`.
- Read-only MCP checks in this handoff confirmed `mode=MOCK`, `checkout_enabled=false`.
- Supabase MCP is connected and scoped to the staging project in this Codex session. Toolset includes reads, SQL, migration and function actions; do not infer “read-only MCP.” This handoff used only project URL, migration-history and SELECT checks.
- Migration ledger currently returns 9 recorded rows, latest `20261212042749:telegram_promotional_price_consistency`; source has 22 migration files. Resolve this discrepancy safely before any further DDL.

## Cloudflare

- Worker: `lhbapp-premium-shop-staging`.
- Canonical URL: `https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/`.
- Admin route: `https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/admin`.
- `wrangler.toml` names the Worker and records `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`, Telegram bot username, webhook URL, and Supabase URL.
- Current Cloudflare active deployment ID, traffic allocation, runtime logs and current route availability are unknown. Fresh `npx --no-install wrangler whoami` confirms the saved auth token is expired and cannot refresh in this non-interactive session. No deploy was attempted.
- Historical static Pages preview: `https://lhbapp-premium-preview.pages.dev/` (prior reports verified a MOCK preview). Current availability was not checked; it is not this phase's full customer website.
- Cloudflare control plane was previously GitHub-integrated per reports; current deployment linkage/automatic behavior was not reverified. Wrangler is the available CLI path but requires owner login again.

## Telegram

- Bot username: `@LHBAppPremiumAI_Bot`.
- Source-configured webhook target: the Worker canonical URL plus `/webhooks/telegram`.
- No current `getWebhookInfo`, pending-update, or Worker traffic read was performed for this handoff. The no-response report remains unresolved by fresh evidence.
- Historical encrypted Worker secret/config changes are documented in `TASKS.md` and V10 activation reports, but current secret values/validity and Worker version are not checked.

## GitHub and CI

- `gh` is logged in to `github.com` as `052205001004` via OS keyring; no token value is recorded.
- No open PRs. Latest Actions run succeeded as shown in [source status](04_CURRENT_SOURCE_STATUS.md).
- CI has no deployment secrets/job. `contents: read` is the workflow permission noted in HANDOFF.

## SePay MCP

- SePay MCP connection check succeeded for a SuperAdmin account. Read permissions are granted for transactions, bank accounts, virtual accounts, package quota, webhook history/configuration, payment-gateway orders and e-invoices.
- “Gửi lại webhook (có xác nhận)” is **not granted**. No transaction, account, invoice, or webhook data was read in this handoff. The connection is not the same as a server-side Test Mode API credential.
