# LHB Admin API contract — V11 Task 09 source checkpoint

## V11 Task 15 acceptance snapshot — 2026-12-12

This contract describes source and fixture behavior, not a currently verified deployment. Local Admin/API checks passed, but Cloudflare auth expired before final acceptance, so active Worker version, traffic and authenticated staging UI are unknown. Exact approved V2.4.2 Command Center integration remains **PARTIAL**; several customer, warranty, supplier, inventory-write, notification and full finance APIs are absent or read-only. Do not treat any route marked local/staging in the historical detail below as proof that the current Worker receives traffic. See [V11 Final Acceptance](../reports/V11_FINAL_ACCEPTANCE.md), [Task 11](../reports/V11_TASK11_ADMIN_INTEGRATION.md), and [Morning Summary](../reports/V11_MORNING_SUMMARY.md).

This is the Admin-only API on the existing Cloudflare Worker and Supabase backend. It reuses the shared product catalog; it does not add a second backend. The V11 Task 09 migration `20261212004000_owner_manual_service_management.sql` is applied to staging as version `20261212020123`; local PostgreSQL integration and staging least-privilege postflight pass. Earlier V10.9 migration status remains documented in the historical checkpoint sections.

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
| `POST` | `/api/admin/products` | Product fields listed below; MANUAL_SERVICE also supports `manual_concurrency_limit` (1–50, default 5) and `customer_fields` allowlisted to `email`, `display_name`, `order_note`; requires UUID `Idempotency-Key`. | Owner CRUD, validation, audit and replay protected; service details remain metadata only. |
| `POST` | `/api/admin/products/{uuid}/state` | `{ "state": "draft|published|hidden|archived" }`; UUID `Idempotency-Key`. | Local PostgreSQL tested. Supplier source cannot be published before explicit source verification. |
| `GET` | `/api/admin/categories` | Category list. | Local PostgreSQL tested. |
| `PUT` | `/api/admin/categories` | `{category_key,title_vi,title_en,sort_order,active}`. | Upsert tested locally; input key/length/order bounded. |
| `GET` | `/api/admin/orders` | Recent order state, channel, totals, dates and item snapshots; no access token, customer email, Telegram ID or delivery payload. | Local PostgreSQL tested. |
| `GET` | `/api/admin/manual-services` | Up to 100 owner-service jobs; returns redacted order/item data, allowed required-field names, active count, configured cap and recorded resolution; no customer values or access tokens. | Owner-only through the signed Admin session. |
| `POST` | `/api/admin/manual-services/{uuid}/state` | `{ "state": "accepted|processing|awaiting_customer|completed|rejected|review|refund_requested|refund_approved|refund_declined", "note": "optional bounded owner note" }`; UUID `Idempotency-Key`. | Owner-only, same-origin, transactional, audited and replay-protected. Capacity is enforced for active jobs. Owner refund approval records a decision only; no transfer or ledger refund is executed. Local PostgreSQL E2E and staging grants are verified; live Worker rollout is not. |
| `GET` | `/api/admin/audit` | Latest 200 product audit entries with product ID/SKU/title, action, source and timestamp. Excludes actor IDs and customer fields. | Local PostgreSQL integration tested; staging postflight confirms RPC exists, anon/authenticated denied, service_role allowed. Worker `d6f462e3` deployed to 100% traffic; live unauthenticated request returns 401. Owner login still pending. |
| `GET` | `/api/admin/inventory` | Read-only catalog projection for `LOCAL_INVENTORY`: SKU/title, on-hand, reserved, available count and timestamp. No delivery payload or supplier mapping. | Local PostgreSQL test verifies the labelled fixture count and field redaction. Worker/runtime staging deploy pending. Stock adjustment/import remains disabled until an atomic inventory ledger RPC is implemented. |
| `GET` | `/api/admin/ledger` | Latest 100 append-only ledger entries: entry ID, order ID, type, amount, currency and timestamp. Omits metadata and idempotency keys. | Owner-session gated; Worker and PostgreSQL fixture tests pass locally. Migration `20261212000600` is not applied to staging; no live Admin acceptance claim. |

Product request supports `id`, `sku`, `title`, `title_en`, `description`, `description_en`, `price_vnd`, `cost_vnd`, `markup_percent`, `source_type`, `source_product_key`, `category_key`, `image_url`, `processing_window`, `duration_label`, `warranty_policy`, `quantity_limit`, `show_website`, `show_telegram`, `sort_order`, and `featured`. Unknown fields are rejected in the database function. Supplier products use the entered markup (default 13%) to calculate retail price, remain MOCK, and cannot be published while supplier contract/sync is unverified. Product creates default to draft. Inventory is not mutated by this endpoint.

## Authorization and data boundary

Browser roles receive no database grants. The Worker calls narrowly scoped SECURITY DEFINER RPCs with its existing server-only Supabase key; direct table access for service_role remains revoked for the new Admin category/idempotency tables. The cookie is not readable from browser JavaScript. No password, OTP, cookie, bot token, service-role key or payment credential enters Admin frontend code or localStorage.

Manual service actions update the manual-job, order and MOCK fulfillment states atomically. `completed` records completion only; `rejected` does not issue a refund. Both refund and compensation decisions remain separate owner-controlled flows.

## Telegram MOCK cart — V10.9 source slice

Private Telegram callbacks use `accept_telegram_cart_action()` and the RLS-protected `telegram_mock_cart_items` table. It supports view/add/remove/confirmed clear, at most 10 distinct products and 10 units per product, and seven-day expiry. Each callback is update-ID idempotent and serialized per chat. It never creates an order, reserves stock, collects payment, or invokes a supplier. This is covered by local Worker/PostgreSQL fixtures only; the migration is not applied to staging and the deployed bot has not been verified with these buttons.

## Not implemented in this source slice

Customer directory, warranty decisions, inventory import/stock adjustment, supplier balance/catalog sync, supplier purchase, refund/compensation approval, notifications management, CSV/XLS export and full audit search do not yet have Admin HTTP/RPC flows here. The new audit route is read-only and limited to product lifecycle events. Storefront UI displays remaining unsupported flows as unavailable and fail-closed. Existing Telegram/local Admin implementations are not proof they are connected to this Worker.
### Manual service states and safety

The shared order-state check is preserved. Payment verification continues through the existing `paid` order state and routes a manual service into `waiting_owner`; the job table distinguishes `accepted` from `processing`, while both map to the existing `owner_processing` order state. `awaiting_customer`, `manual_completed`, `manual_rejected`, and `review` are reused for the other transitions. Refund approval/decline decisions stay on the job record; the order maps to `review` while an approved refund is still awaiting any separate manual action. A declined request restores the service's previous job state.

The default active-job cap is 5 per service. PostgreSQL locks the canonical product row while checking/accepting work. Active states are accepted, processing and awaiting customer; waiting-owner orders remain queued for the owner. Only one service product per manual-service order is supported, following the existing fulfillment guard.

The owner receives a private Telegram notification with action buttons after the existing verified-payment path queues the service. Customer status messages use a durable, at-most-once outbox and do not include owner notes or customer-field values. Service requirements are limited to email, display name and a non-sensitive order note. Credentials, passwords, OTPs, cookies and session tokens are prohibited. All transitions are audit logged; these routes never call a supplier or issue a refund.
