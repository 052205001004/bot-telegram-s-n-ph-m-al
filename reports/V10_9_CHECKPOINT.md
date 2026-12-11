# V10.9 checkpoint — 2026-12-12

## Source and CI

- Branch: `main`
- Feature commit: `56ae9d41a6b4ea42c2138c93139acf014c611545`
- `origin/main` was checked and matched the feature commit.
- GitHub Actions run [48882657360](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48882657360) completed successfully for that exact SHA.
- Local checks: Worker tests **48/48**, PostgreSQL 16 integration **1/1**, JavaScript syntax checks, `git diff --check`.

## Implemented source

- Telegram MOCK cart callbacks add, view, remove, and confirmed clear for private chats. Quantities and distinct products are bounded; rows expire after seven days; update replay is deduplicated; mutations and outbox responses are transactional. It creates no order, stock reservation, payment, or supplier request.
- Admin Command Center finance view now reads the latest 100 ledger entries through an owner-session-gated Worker route and service-role-only RPC. The projection excludes ledger metadata, idempotency keys, customer PII, and delivery payloads. It is read-only.

## Staging and live status

- The connected `supabase-lhb-staging` endpoint was verified as `https://oniqwumjmixxfqxfkylj.supabase.co`. The approved Telegram menu migration is present. Staging settings remain `MOCK`, `checkout_enabled=false`, and `payments_enabled=false`; inspected `web_store_*` tables have RLS enabled.
- New migrations `20261212000500_telegram_mock_cart.sql` and `20261212000600_admin_financial_ledger_read.sql` were tested only against disposable local PostgreSQL and have **not** been applied to staging. Keep them unapplied until a compatible Worker can be deployed, because the new product detail button requires the new callback route.
- Staging HTTPS `/api/config` reports `MOCK`, checkout false, and payments false. `/admin.js` returns 200 but does not contain the new Ledger view, so the feature commit is not active there. Cloudflare active version and traffic allocation were not verified; Wrangler, a Cloudflare API token, and a usable dashboard connector were unavailable.
- No fresh Telegram message was sent or observed in this session. `TELEGRAM_MENU_VERIFIED`, cart live acceptance, and Admin live acceptance remain **PENDING**. Mock tests are not live evidence.
- SePay MCP is connected with read-only access. That connection does not verify the SePay Test Mode API key, HMAC webhook, or complete the 7/8 Test Mode setup checklist. No key was read or used.

## Preserved scope

Checkout, real payments, supplier purchases, and opening sales remain disabled. The separate `website-ban-al-va-premium` branch was not changed. Existing untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/` directories were preserved.
