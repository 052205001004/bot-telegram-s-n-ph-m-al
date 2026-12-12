# V11 Task 09 — Owner manual service management

Date: 2026-12-12 (Asia/Bangkok)

## Scope and implementation

This slice reuses the canonical `web_store_products`, orders, manual-service jobs, fulfillment jobs, owner notifications, audit and existing Worker/Admin authentication. It adds no second product or order subsystem. Manual-service products can store a processing window, warranty terms, up to three allowlisted customer-field names (`email`, `display_name`, `order_note`), order quantity limit and an editable concurrency cap (default 5, bounded 1–50). New products continue to start as drafts. Manual services use non-consumable catalog stock; active work is counted from manual-service jobs.

The shared owner state RPC maps existing job states to existing order and fulfillment states: verified paid orders enter `waiting_owner`; owner acceptance/processing maps to `owner_processing`; further states include `awaiting_customer`, `manual_completed`, `manual_rejected`, and `review`. A customer refund request and the owner's decision are recorded on the manual-service job. Approval does not move money or create a refund ledger entry; declining resumes the previous work state.

An owner-only queue and Admin actions are available through the existing Worker. Verified manual-service orders enqueue a private owner notification with order code, service, amount, required-field names and action buttons. Customer status notices use a private, RLS-protected at-most-once queue. The implementation blocks credential-like owner notes and never asks for passwords, OTPs, cookies or session tokens. No customer-provided values appear in the Admin queue or status notice. No manual-service path calls HitMeow or deducts supplier balance.

## Verification

| Check | Result |
|---|---|
| Worker unit suite | PASS — 50/50 |
| Worker and Admin JavaScript syntax; `git diff --check` | PASS |
| PostgreSQL 16 isolated Worker integration | PASS — 1/1; 124.2 s |
| E2E manual-service coverage | PASS — verified mock payment creates the owner job and notification, owner action buttons, customer status notices, capacity cap, idempotent replay/conflict, transitions, audit, refund approval without money movement, and anon/authenticated privilege denial |
| Staging project | `LHBAppPremiumAI-Staging`, project ref `oniqwumjmixxfqxfkylj` |
| Migration | Applied once as `20261212020123:owner_manual_service_management`; source file is `supabase/migrations/20261212004000_owner_manual_service_management.sql` |
| Staging postflight | PASS — concurrency column and both triggers exist; audit/notification tables have RLS and no direct SELECT to browser or service roles; state RPC execute is denied to anon/authenticated and granted to service_role; payment mode remains `MOCK`, `checkout_enabled=false` |
| Commit/push and CI | PASS — code checkpoint `6017107e285c7f4afa1787101430e072adb028b1` is pushed to `main` and remote-matched; exact-SHA Actions run [48917215229](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48917215229) passed Python and Worker/PostgreSQL jobs |
| Customer service intake | PARTIAL — Admin can configure safe required-field names and the queue shows those labels, but there is no customer form/input capture or encrypted value store yet. Owner notices and queue intentionally do not expose submitted customer values. Do not treat this as a complete customer-information intake flow. |
| Live Worker / Telegram | NOT VERIFIED — Wrangler authentication/deploy control is unavailable in this checkpoint. Local outbox/API fixtures do not prove a message was delivered by the active bot. |

The integration harness initially returned 404 for the new `admin_set_manual_service_state_v2` RPC because its local route matcher did not allow digits in RPC names. The matcher now accepts lowercase letters, digits and underscores. Worker unit and PostgreSQL E2E suites pass after the fix.

## Safety boundary

All end-to-end orders and notices were mock fixtures. No supplier request, real payment, refund transfer, or checkout enablement occurred. Staging stays in MOCK mode with checkout disabled. No credential was read, printed or changed. The `website-ban-al-va-premium` branch was not changed.

## Checkpoint

The source checkpoint is pushed on `main` and exact-SHA CI passed. Customer-value intake remains a separate source gap. Cloudflare Worker deployment, active traffic allocation, and real Telegram delivery remain separate gates; do not mark live Telegram acceptance verified from these local tests.
