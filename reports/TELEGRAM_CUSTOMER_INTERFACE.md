# Telegram customer interface — Task 03

Updated: 2026-12-12 (Asia/Bangkok)

## Screen and navigation map

| Screen | Entry | Current actions | State / empty and error behavior |
|---|---|---|---|
| Home | `/start`, `/menu`, `shop:home` | Products, featured, categories, search, cart, language, direct support | VI by default; an explicit stored VI/EN choice overrides it. States that catalog is MOCK and checkout is disabled. |
| Product list | Home, `/products`, Back from detail/cart | Six products per page, product detail, next/previous, categories, cart, search, home | Live MOCK price, available quantity, and duration per row; empty list says no products are available. |
| Featured list | Home | Six products per page, product detail, next/previous, categories, cart, search, home | Only active, Telegram-published, MOCK products marked featured. |
| Category list | Home, product list | Six categories per page, category list page, featured, home | Categories without an active Telegram-visible MOCK product are omitted. |
| Category products | Category list | Six products per page, product detail, next/previous, categories, cart, search, home | Category is revalidated on each tap; stale category returns an empty/unavailable state. |
| Search prompt/results | Home/list, `/search <term>`, free text after search prompt | Search by name/SKU, open product, products/home | Prompt expires after five minutes. Results currently show the first eight matches; query-result pagination is not yet available. |
| Product detail | List, search result, `/product <SKU>` | Add to cart, back to products, home | Shows price, available stock, duration, and warranty policy from the published product. Stale or unpublished products are rejected by the database. |
| Cart | Home, product detail, add-to-cart | Set quantity with `−`/`+`, remove at zero, continue browsing, home | Private, expiring MOCK cart; quantity is capped by availability and 10. Checkout/order creation is disabled. |
| Language | Home, `/language` | VI or EN selection | Stored choice is resolved inside screen/cart/search RPCs; VI is the fallback. |
| Support | Home | Opens `@Lehoaibao09` | Direct user-requested support destination. |
| Owner admin | `/admin`, protected Admin URL | Existing owner-only Admin entry/actions | Cloud authentication and active Telegram behavior are not re-verified by Task 03. Ordinary storefront does not expose owner actions. |

Pagination callback values are ASCII, bounded, and encode the view/page (or a short category key/page); page counts are generated from the current server-side result. Catalog and category transitions use a single server RPC per tap. Every accepted callback starts `answerCallbackQuery` immediately, then persists the screen in the existing outbox. Search text capture is cancelled when the user leaves search. Duplicate `update_id` values remain idempotent.

## Intentionally gated journeys and dependencies

| Requested journey | Status | Dependency before it can be a working customer button |
|---|---|---|
| Buy / checkout / payment | Disabled | Approved payment method and order-creation flow with verified successful payment; maintain Telegram digital-goods policy and sandbox acceptance. No purchase button is presented while checkout remains off. |
| Account, order history, tracking | Not implemented | A privacy-reviewed, authenticated Telegram-customer-to-order ownership relation and customer-safe read RPCs. Current order schema cannot scope orders to the calling Telegram principal. |
| Warranty requests/history | Not implemented | Same verified customer/order ownership relation plus warranty request state, owner review, and support response contract. |
| New-stock notifications | Not implemented | Explicit opt-in/subscription storage, product publication event, rate-limited delivery queue, unsubscribe flow, and privacy/retention policy. No passive broadcast is sent. |
| Search result pagination | Partial | Short-lived, private, expiring search state or an equivalent safe cursor; current results are capped at eight and do not offer a dead next-page button. |
| Supplier catalog/stock | Not live | Verified HitMeow contract and approved read-only adapter; customer screen filters to the existing MOCK catalog. |

No placeholder buttons are shown for these missing journeys. The next backend work must resolve the dependencies above, then add and retest each customer path before adding its button.

## Verification level

- Worker unit tests: 49/49 passed. `npm run check` passed. PostgreSQL 16 integration: 1/1 passed with local MOCK fixtures, including actual fake `sendMessage` payloads and inline keyboard data; no external Telegram request was sent.
- Staging migration `telegram_customer_store_navigation` is applied once (history version `20261211225634`). Postflight: new RPCs exist, only `service_role` can execute them, private preference/pending-action tables keep RLS enabled, and checkout remains disabled in `MOCK` mode.
- No Telegram Bot API credential was read and no live bot interaction was performed. The local integration proves source/SQL behavior, not active Cloudflare traffic or a real customer reply.
- Task 03 live button acceptance and staging deployment remain pending until Cloudflare deployment access and an observable Telegram session are available. Checkout, payments, supplier purchase and live transactions remain disabled.
