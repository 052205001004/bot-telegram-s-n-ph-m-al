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

## Verification

| Check | State | Evidence |
|---|---|---|
| Worker unit tests | PASS | 49/49. |
| Worker syntax checks | PASS | `npm run check`. |
| PostgreSQL 16 full migration integration | PASS | 1/1 isolated Worker→PostgreSQL integration. Covers Admin draft creation, private direct cost/promo persistence, Telegram catalog visibility after publish, price/channel update, hidden removal, public cost projection and supplier publish denial. |
| Staging migration | PASS | Applied once to the connected staging project as migration `20261212003108:hybrid_product_management_v2`. Postflight confirms columns/constraint, products RLS enabled, Admin mutation RPC only executable by service_role, public promo read allowed but costs not selectable, and Worker has no table writes. |
| Cloudflare staging deployment | BLOCKED | `npx wrangler whoami` returned `Not logged in`: the saved authentication token expired and the environment is non-interactive. No credential was read/changed. |
| Live Telegram response | NOT VERIFIED | A local outbox/Telegram catalog RPC test is not a real Telegram reply and does not prove active Worker traffic. |
| Commit/push | PASS | Source commit `39fa5523dc418daa1d4f89d33be5344ee56886ce` is on `main`; `origin/main` matched. |
| GitHub Actions | PASS | Exact-SHA run [48906671577](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48906671577) passed Python and Worker/PostgreSQL jobs. |

## Limits

Promotional price is stored and exposed as an optional public catalog field, but the current Telegram detail/cart/order calculation path still uses `price_vnd`. Because public checkout remains disabled, this does not enable transactions; promotion-aware price calculation across cart and checkout must be completed before checkout can be enabled. Live Cloudflare deployment and Telegram channel visibility remain unverified.
