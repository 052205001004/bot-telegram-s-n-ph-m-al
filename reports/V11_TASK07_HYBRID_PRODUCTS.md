# V11 Task 07 — Hybrid Product Management

Date: 2026-12-12 (Asia/Bangkok)

## Scope and implementation

Task 07 extends the existing `web_store_products` canonical schema and Admin V2.4.2 UI. It does not add a second catalog.

- New Admin form fields: direct costs and promotional price. Product list shows the promotional selling price when configured and the private combined cost only in the owner Admin.
- The public Worker catalog selects `promo_price_vnd` but does not select `cost_vnd` or `direct_cost_vnd`.
- Channel selection is explicit: WEBSITE, TELEGRAM, or BOTH, stored in the canonical website/Telegram visibility flags.
- Existing create/edit/copy, categories, localized title/description, image, markup, sort order, featured flag, duration, warranty, quantity limit, draft/publish/hide/archive paths are reused.
- New products are drafts. The existing publish RPC blocks SUPPLIER_API records until supplier verification. MANUAL_SERVICE and LOCAL_INVENTORY continue on their own fulfillment paths.
- Writes still require the existing verified owner session and same-origin API; the database RPC validates the product request, uses request-key replay protection, and records audit events.

## Promotion consistency follow-up

The original Task 07 checkpoint left Telegram cart/order pricing on the base price. The follow-up migration `20261212031000_telegram_promotional_price_consistency.sql` patches the existing Telegram catalog, detail/search, cart, coupon, and order-snapshot functions so all customer-facing and server-calculated totals use `coalesce(promo_price_vnd, price_vnd)`. It does not expose cost fields or change checkout configuration. PostgreSQL integration fixtures now verify list, detail, search, cart, percentage coupon, positive-total floor, and stored order item price.

## Verification

| Check | State | Evidence |
|---|---|---|
| Worker unit tests | PASS | 51/51 on current source. |
| Worker syntax checks | PASS | `npm run check`. |
| PostgreSQL 16 full migration integration | PASS | 1/1 isolated Worker→PostgreSQL E2E passed. It loads migration `20261212031000` and checks promo price consistency in product list, detail, search, cart, percentage coupon, order total and item snapshot. The remainder of checkout-mock, ledger, fulfillment and backup/restore also passed. |
| Migration contract | PASS | `python -m unittest test_supabase_migration` passed 19/19. |
| Staging migrations | PASS — MOCK ONLY | Existing history confirmed `20261212031000` had not run, then Supabase recorded it as `20261212042749:telegram_promotional_price_consistency`. Postflight confirms MOCK mode, `checkout_enabled=false`, products RLS enabled, promo constraint intact, and exposed Telegram RPCs remain service_role-only (browser roles denied). |
| Cloudflare staging deployment | BLOCKED | `npx wrangler whoami` returned `Not logged in`: the saved authentication token expired and the environment is non-interactive. No credential was read/changed. |
| Live Telegram response | NOT VERIFIED | A local outbox/Telegram catalog RPC test is not a real Telegram reply and does not prove active Worker traffic. |
| Commit/push | PASS | Promotion follow-up commit `f84719806b44ca4de761f55ca9a5f14e82397565` is on `main`; `origin/main` matched. |
| GitHub Actions | PASS | Exact-SHA run [48931015317](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931015317) passed Python and Worker/PostgreSQL jobs. |

## Limits

The source and staging schema now use consistent promo pricing. The matching Worker build has not been deployed because Cloudflare authorization is expired. Live Telegram verification is still open. Public checkout remains disabled; do not enable it until matching Worker traffic and payment acceptance are independently verified.
