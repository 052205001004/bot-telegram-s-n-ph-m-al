# V11.0 Task 10 — Telegram Admin

## Checkpoint

The tested source slice is applied to Supabase staging. Telegram live acceptance and Cloudflare deployment are blocked because Wrangler reports expired authentication and no usable Cloudflare control-plane connection is exposed in this session. The existing staging Worker was not changed.

Source commit `959438bb05e343b6ce57d620775fc4313a4995d0` is pushed to `main` and matched `origin/main`. Exact-SHA GitHub Actions run [48920404531](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48920404531) passed Python and Worker/PostgreSQL jobs.

## Implemented slice

- `/admin` now requires a numeric Telegram ID in `TELEGRAM_ADMIN_IDS`; username is not used. The command goes through a dedicated Admin RPC and durable outbox.
- Private Admin callbacks are restricted to private chats where actor ID equals chat ID. The Worker checks the numeric allowlist before invoking the Admin RPC; forged non-owner actions are acknowledged without database mutation.
- The Admin keyboard links to currently supported backend reads: overview, products, categories, orders, manual-service queue, catalog inventory counts, financial ledger summary, and product audit. Unsupported actions are not shown as working buttons.
- Product list/detail views paginate and expose owner-only cost/markup. Product state transitions reuse `admin_set_product_state`, including its idempotency and audit record; unverified supplier products cannot be published.
- Existing manual-service callbacks continue using their owner-only, audited state RPC.
- New migration `20261212030000_telegram_admin_control_center.sql` adds one service-role-only Admin action RPC using existing canonical tables and RPCs. It does not expose table access to browser roles or return customer/delivery payloads.

## Verification

| Check | Status | Evidence |
|---|---|---|
| Worker unit tests | PASS | 51/51, including owner `/admin`, unlisted owner rejection, allowed callback dispatch, and forged callback with no RPC call. |
| Syntax and diff checks | PASS | `npm run check`; `git diff --check`. |
| PostgreSQL 16 full integration | PASS | 1/1; disposable DB applied this migration, exercised owner `/admin`, product callback, forged non-owner callback (no receipt), RPC grants, and existing Worker checkout/ledger/mock-delivery/backup coverage. |
| Supabase staging target | VERIFIED | Connected staging history ends at `20261212020123:owner_manual_service_management`; staging reports `MOCK`, checkout disabled. Existing Admin RPC prerequisites are present. |
| Staging migration | APPLIED / VERIFIED | Applied once as `20261212023617:telegram_admin_control_center`; RPC is `SECURITY DEFINER`, executable by `service_role`, denied to `anon` and `authenticated`; core products/receipts/outbox retain RLS. Staging remains `MOCK` with checkout disabled. |
| Cloudflare deployment / traffic | BLOCKED | `npx wrangler whoami` reports the saved authorization expired; no token was read or replaced. The available Chrome windows did not expose an operable Cloudflare dashboard; no deploy was attempted. |
| Live Telegram commands/buttons | NOT VERIFIED | No live command was sent. Local fixture tests are not a live Telegram acceptance. |

## Remaining Task 10 gaps

Conversational product/category create and edit forms are not implemented in this slice. The following are also not connected to Telegram Admin backend actions: customer lookup, transaction details, warranty handling, owner-approved refunds, compensation credit issuance, configurable notices, supplier status/balance, and inventory import/adjustment. No placeholder buttons were added for those workflows. The ledger screen reports ledger totals and explicitly does not claim net profit.

No customer data was accessed, and no payment, supplier purchase, refund, credit mutation, checkout, or live transaction was performed. `TELEGRAM_RUNTIME_VERIFIED` remains separate and blocked pending fresh bot-authored replies.
