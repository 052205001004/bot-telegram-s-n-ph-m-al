# V10.1 Hybrid product source slice

Date: 2026-12-11

## Result

The source/mock slice adds one shared Supabase catalog contract consumed by the
existing storefront Worker API and the Telegram `/products` command. The Telegram
admin command creates records through a narrow server-side RPC and requires a numeric
ID in `TELEGRAM_ADMIN_IDS`. This ID allowlist is currently unset in Cloudflare, so
cloud product administration remains disabled until the owner identity is verified.

## Implemented

- `SUPPLIER_API`, `MANUAL_SERVICE`, and `LOCAL_INVENTORY` product source types, bilingual
  text, pricing/capacity, display metadata, channel visibility, and safe customer-field
  allowlisting.
- `/admin_product_add <JSON>` creates a product with strict key/value bounds. A replayed
  Telegram update cannot create another product or confirmation message.
- Supplier mappings stay inactive until an authenticated catalog sync confirms data.
  This slice does not call the HitMeow purchase API or deduct supplier balance.
- After a verified mock payment, a single-line manual-service order moves to
  `waiting_owner`, decrements the service's available capacity, and creates one unique
  owner-notification record. Mixed-source orders go to review.
- Owner notification sending requires `TELEGRAM_OWNER_CHAT_ID`; when that is missing,
  the notification remains queued. Ambiguous Telegram sends are not retried.
- New local-inventory fixtures use generated `MOCK:` values only. The mock allocator
  runs only after payment verification, delivers once, and records mock cost. Real
  delivery material and encrypted bulk import are outside this slice.
- Product creation audit records the Telegram actor and selected source type.

## Verification

The focused Worker tests and disposable PostgreSQL 16 integration harness are run by
`cloudflare/worker/package.json`. The integration harness applies migrations 001–004
only to a temporary local database and tests shared website/Telegram catalog reads,
admin creation replay, inactive supplier mapping, payment-gated local allocation,
manual owner queue/notification deduplication, and manual-service capacity changes.

Recorded verification for this source checkpoint:

- `npm run check` — passed.
- `npm test` — 33/33 passed.
- `npm run test:postgres` — 1/1 end-to-end integration passed on a disposable local PostgreSQL 16 database.
- The database fixture used signed fake payment events and a mocked Telegram transport. The harness blocks requests to any non-local database origin; no supplier or real payment provider was contacted.

This is MOCK/SANDBOX fixture evidence only. It is not a SePay Test Mode transaction,
HitMeow contract test, or live purchase.

## Not deployed / remaining work

- Migration `supabase/migrations/20261211000400_hybrid_catalog_mock.sql` is not applied
  to Supabase staging, and the Worker changes are not deployed. Existing staging remains
  on the prior catalog schema until a separate reviewed migration/deploy checkpoint.
- The Admin Dashboard does not manage these central Supabase product fields yet.
- Product edit/copy/hide and service-state transitions, customer notifications, real
  encrypted inventory import, actual HitMeow synchronization, SePay Test Mode E2E,
  and the remaining Worker shop flows are not implemented here.
- No production source, checkout, payment credential, supplier credential, or live
  transaction was changed or used.
