# Hybrid storefront API contract

## V11 Task 15 acceptance snapshot — 2026-12-12

This is a source contract for the separate website project; it is not deployment proof. The current source retains the shared Worker/Supabase model, but checkout is MOCK/disabled and Cloudflare active version/traffic are unknown because Wrangler auth expired. The detailed sections below contain historical checkpoints and some older route-status text; use current source plus [V11 Final Acceptance](../reports/V11_FINAL_ACCEPTANCE.md) before relying on any staging claim. No customer website implementation or website branch is included in this main-branch handoff.

Status: canonical source contract for coordination with WEB V2.3. This document separates endpoints verified in the current Worker from proposed operations. Source presence is not proof of cloud or production availability.

## Existing Worker routes

| Method and path | Current behavior | Access / limits |
|---|---|---|
| `GET /api/config` | Returns safe mode and checkout/payment flags; never returns credentials. | Public read. Staging currently reports `MOCK`, `checkout_enabled=false`, `payments_enabled=false`. |
| `GET /api/products` | Returns active products from the shared Supabase catalog, with bilingual title/description, price, stock count, type, category key, metadata, and channel flags. | Public read; cost and supplier secrets are excluded by projection/grants. |
| `POST /api/orders` | Validates order lines, terms version and idempotency, then calls `create_web_store_order`. | Currently fails closed while checkout is disabled; no public payment is enabled. |
| `GET /api/orders/{uuid}` | Reads an order through the access-token RPC. | Bearer order access token; no customer PII or credential is returned. |
| `GET /api/orders/{uuid}/payment` | Returns payment state; only builds a local QR for an eligible pending intent. | Same bearer order token; unavailable while checkout is disabled. |
| `POST /webhooks/telegram` | Verifies Telegram's webhook secret header, deduplicates update IDs, and supports `/start`, `/products`, `/catalog`, `/categories`, allowlisted `/admin_product_add <JSON>`, and `/admin_product_state <uuid> <state>` in source and staging deployment. | Server-to-server only. The product-state command requires numeric `TELEGRAM_ADMIN_IDS`; owner-command runtime was not exercised in this checkpoint. Unsupported private commands currently fall back to the generic welcome reply; they are not implemented business functions. |
| `POST /webhooks/sepay` | Verifies signed webhook input and records/reconciles events in the mock-capable backend. | Server-to-server only. No successful SePay Test Mode event is established by this contract. |

The V2.3 bundle's proposed admin CRUD, category, manual-service action, inventory, customer, and finance routes do not exist in the Worker route table. The current RPCs `create_hybrid_product`, `set_hybrid_product_state`, `accept_telegram_catalog`, and owner-notification claim/finish are `service_role` functions, not public APIs. The Telegram command guard checks numeric IDs from `TELEGRAM_ADMIN_IDS`; the RPC itself relies on the Worker authorization boundary. Migration `20261211000500_hybrid_product_lifecycle.sql` is applied to the staging project and locally PostgreSQL-tested. Staging verification confirmed the lifecycle RPC is executable by `service_role`, denied to `anon`/`authenticated`, with RLS enabled on product and product-audit tables.

## Canonical product mapping

| WEB V2.3 draft | Backend field | Mapping / current constraint |
|---|---|---|
| `type` | `source_type` | `SUPPLIER_API`, `MANUAL_SERVICE`, `LOCAL_INVENTORY`; supplier mappings are forced inactive pending verified supplier sync. |
| `name` / `nameEn` | `title` / `title_en` | Public projection is `title: {vi,en}`; empty English text falls back to Vietnamese. |
| `price` | `price_vnd` | Integer VND. Public catalog does not include `cost_vnd`. |
| `cost` | `cost_vnd` | Server-only; not part of public product response. |
| `stock` | `stock_on_hand - stock_reserved` | Current generic availability projection. Semantics for manual-service capacity need separation (see below). |
| `channels` | `show_website`, `show_telegram` | Public projection is `channels: {website, telegram}`. |
| `cat` | `category_key` | Stable-key-shaped text only; there is no category table or category CRUD yet. |
| `eta` | `processing_window` | Public display metadata. |
| `term` | `duration_label` | Public display metadata. |
| `warranty` | `warranty_policy` | Owner-provided text; provider warranty is not verified merely by storing it. |
| `limit` | No exact equivalent | Backend `quantity_limit` currently limits units per order. It is not the V2.3 mock's concurrent active-service capacity. |
| `state` | `publication_state` + derived `active` | Four database states: `draft`, `published`, `hidden`, `archived`; `active` is true only for `published`. New products default to draft. An allowlisted Telegram `/admin_product_state <uuid> <state>` command performs an audited, update-ID-idempotent change. Public catalog still returns published rows only. `SUPPLIER_API` rows remain unpublishable until an explicit verification mechanism is implemented. |
| `promo`, `old`, `directCost`, image gallery | No complete equivalent | Promotional pricing, expense detail and gallery management are not implemented in the backend contract. A single HTTPS `image_url` is metadata only. |

### Capacity semantics required before implementation

The backend must keep these quantities distinct:

1. `quantity_limit`: maximum units in one customer order.
2. `service_capacity_limit`: maximum units in active manual-service work at once.
3. `total_supply`: optional finite lifetime capacity, if the owner defines a genuinely finite service quantity.

Proposed reservation rule: a pending order reserves capacity until payment expires or is rejected; a verified manual order occupies active-service capacity while `WAITING_FOR_OWNER`, `ACCEPTED`, `PROCESSING`, or `WAITING_FOR_CUSTOMER`; completion or rejection releases active capacity. A refund request alone does not release or execute a refund. If a finite `total_supply` is used, consumption timing must be explicitly selected by the owner. These are design rules, not current implementation claims.

The current SQL reserves generic stock at order creation and, after verified payment, the manual fulfillment branch decrements both `stock_on_hand` and `stock_reserved` when it queues `waiting_owner`. That consumes stock permanently and does not model concurrent active capacity or later release. Do not use the current manual-service quantity as a published capacity promise until this gap is resolved.

## V10.7 Admin-only source update

The V10.7 Admin source now adds owner-only `/api/admin/*` endpoints and an isolated `/admin` asset. See [ADMIN_API_CONTRACT.md](ADMIN_API_CONTRACT.md). Admin product create/edit/state and category upsert share `web_store_products`/category RPCs with Telegram/public catalog and use idempotency, server-side validation and product audit. Product and order reads are bounded; order projection omits access tokens, customer identifiers and delivery payload. The Admin UI does not use browser localStorage or direct Supabase access.

Migration `20261212000100_admin_dashboard_core.sql` and these Worker changes pass local mock/PostgreSQL integration, but are not yet applied to staging or deployed in this source checkpoint. Telegram live `/start` is reopened as unverified because the owner reported a current no-response incident; earlier success evidence is stale. Admin inventory, customer, warranty, support decisions, supplier balance/sync, refund/compensation and audit search remain absent from this Worker surface.

## Order and workflow state mapping

Current database order states include `pending_payment`, `paid`, `fulfilling`, `fulfilled`, `expired`, `review`, `waiting_owner`, `owner_processing`, `awaiting_customer`, `manual_completed`, and `manual_rejected`. Manual service currently transitions only into `waiting_owner` automatically after a verified mock payment; `web_store_manual_service_jobs` records `waiting_owner`. The owner notification has a deduplicated `(order_id, kind)` key and a one-attempt state machine.

The V2.3 UI states (`PENDING_PAYMENT`, `PAYMENT_VERIFIED`, `WAITING_FOR_OWNER`, `ACCEPTED`, `PROCESSING`, `WAITING_FOR_CUSTOMER`, `COMPLETED`, `REJECTED`, `REFUND_REQUESTED`, `REFUNDED`) are demo states, not the backend enum. No owner accept/progress/complete/reject action, state history, customer notification flow, or owner-approved refund action is currently exposed for the cloud Worker. Refund and credit must remain owner-approved and ledger-backed; no browser state can authorize them.

## Mixed carts, inventory, finance

- Mixed-source orders currently go to safe review; the V2.3 mock's parent/child split and discount allocation are not implemented. Payment-provider support for partial allocation/refund is unverified.
- Internal inventory is MOCK-only and stores `MOCK:` payloads. Current states are `available`, `reserved`, and `delivered`; generated fixture allocation is transactional and deduplicated. Encryption, import, quarantine/error/expiry lifecycle and cloud inventory audit are absent.
- Financial ledger events are append-only/idempotent for implemented payment and mock-cost flows. The local V2.3 `summary()` and `editExpenses()` are not cloud finance APIs. Do not edit ledger rows or report revenue as net profit.

## Proposed operations (not routes yet)

Any later contract for product update/copy, category CRUD/reorder, owner manual-service actions, inventory import, customer order history, expenses, or finance summaries needs server-side owner/customer authorization, audit and idempotency, with PostgreSQL integration coverage. Use the existing Worker/Supabase backend; do not create a second production backend or import V2.3 localStorage/demo-role authorization.
