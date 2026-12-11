# LHB Admin API contract — V10.7 source checkpoint

This is the Admin-only API on the existing Cloudflare Worker and Supabase backend. It reuses the shared product catalog; it does not add a second backend. The first two migrations below are already applied to staging. Migration `20261212000300_admin_product_audit_read.sql` is applied to `LHBAppPremiumAI-Staging`; its RPC grant was postflight-checked. Each migration must be applied before the matching Worker version is used.

## Authentication

- `GET /admin` serves the isolated Admin Command Center asset. Customer storefront assets are not imported into this page.
- Owner signs in through the Telegram Login Widget for `LHBAppPremiumAI_Bot`; Worker verifies Telegram's signed payload, `auth_date` freshness (5 minutes), and current `TELEGRAM_ADMIN_IDS` allowlist.
- `POST /api/admin/session` accepts the widget payload only from same origin. It returns a 15-minute signed `__Host-lhb_admin` Secure, HttpOnly, SameSite=Strict cookie. Session checks revalidate the current owner allowlist. Bot token stays server-side and is used only to verify the widget signature / sign the session.
- `GET /api/admin/session` checks session; `DELETE /api/admin/session` expires it. Mutations require same-origin `Origin` and same-origin Fetch Metadata when present.
- The legacy Telegram Login Widget hostname was registered through BotFather `/setdomain` on 2026-12-12. Its external script requires `unsafe-eval`; that directive is limited to the isolated Admin document CSP and is absent from storefront/API responses. Live button rendering is confirmed, but the owner has not yet completed Telegram authorization, so authenticated access remains unverified. Telegram's newer Login/OIDC flow would require separately configured BotFather Client ID/Secret.

## Routes

| Method | Path | Request / response | State |
|---|---|---|---|
| `GET` | `/api/admin/overview` | Counts and ledger totals; no customer identifiers. | Local Worker + PostgreSQL 16 mock integration tested. |
| `GET` | `/api/admin/products` | Shared products with owner-only cost, markup, channels, source mapping and state. | Local Worker + PostgreSQL 16 mock integration tested. |
| `POST` | `/api/admin/products` | Product fields listed below; requires UUID `Idempotency-Key`. | Create/update, audit, duplicate replay and shared catalog tested locally. |
| `POST` | `/api/admin/products/{uuid}/state` | `{ "state": "draft|published|hidden|archived" }`; UUID `Idempotency-Key`. | Local PostgreSQL tested. Supplier source cannot be published before explicit source verification. |
| `GET` | `/api/admin/categories` | Category list. | Local PostgreSQL tested. |
| `PUT` | `/api/admin/categories` | `{category_key,title_vi,title_en,sort_order,active}`. | Upsert tested locally; input key/length/order bounded. |
| `GET` | `/api/admin/orders` | Recent order state, channel, totals, dates and item snapshots; no access token, customer email, Telegram ID or delivery payload. | Local PostgreSQL tested. |
| `GET` | `/api/admin/manual-services` | Up to 100 manual service jobs; returns order ID, state, channel, amount, timestamps and SKU/title/quantity only. | Applied to staging and Worker deployed; local PostgreSQL integration tested. Live owner login remains unverified. |
| `POST` | `/api/admin/manual-services/{uuid}/state` | `{ "state": "owner_processing|awaiting_customer|completed|rejected|review" }`; UUID `Idempotency-Key`. | Owner-only, same-origin, transactional state transition with replay protection; no supplier call or automatic refund. Local PostgreSQL integration tested. |
| `GET` | `/api/admin/audit` | Latest 200 product audit entries with product ID/SKU/title, action, source and timestamp. Excludes actor IDs and customer fields. | Local PostgreSQL integration tested; staging postflight confirms RPC exists, anon/authenticated denied, service_role allowed. Worker `d6f462e3` deployed to 100% traffic; live unauthenticated request returns 401. Owner login still pending. |
| `GET` | `/api/admin/inventory` | Read-only catalog projection for `LOCAL_INVENTORY`: SKU/title, on-hand, reserved, available count and timestamp. No delivery payload or supplier mapping. | Local PostgreSQL test verifies the labelled fixture count and field redaction. Worker/runtime staging deploy pending. Stock adjustment/import remains disabled until an atomic inventory ledger RPC is implemented. |

Product request supports `id`, `sku`, `title`, `title_en`, `description`, `description_en`, `price_vnd`, `cost_vnd`, `markup_percent`, `source_type`, `source_product_key`, `category_key`, `image_url`, `processing_window`, `duration_label`, `warranty_policy`, `quantity_limit`, `show_website`, `show_telegram`, `sort_order`, and `featured`. Unknown fields are rejected in the database function. Supplier products use the entered markup (default 13%) to calculate retail price, remain MOCK, and cannot be published while supplier contract/sync is unverified. Product creates default to draft. Inventory is not mutated by this endpoint.

## Authorization and data boundary

Browser roles receive no database grants. The Worker calls narrowly scoped SECURITY DEFINER RPCs with its existing server-only Supabase key; direct table access for service_role remains revoked for the new Admin category/idempotency tables. The cookie is not readable from browser JavaScript. No password, OTP, cookie, bot token, service-role key or payment credential enters Admin frontend code or localStorage.

Manual service actions update the manual-job, order and MOCK fulfillment states atomically. `completed` records completion only; `rejected` does not issue a refund. Both refund and compensation decisions remain separate owner-controlled flows.

## Not implemented in this source slice

Customer directory, warranty decisions, inventory import/stock adjustment, supplier balance/catalog sync, supplier purchase, refund/compensation approval, notifications management, CSV/XLS export and full audit search do not yet have Admin HTTP/RPC flows here. The new audit route is read-only and limited to product lifecycle events. Storefront UI displays remaining unsupported flows as unavailable and fail-closed. Existing Telegram/local Admin implementations are not proof they are connected to this Worker.
