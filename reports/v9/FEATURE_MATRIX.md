# V9 feature matrix

Statuses refer to BWD source and offline/mock verification, not live verification.

| Feature | Status | BWD evidence / runtime | Tests and remaining scope |
|---|---|---|---|
| Telegram navigation, VI/EN | COMPLETE | shop.main routes TelegramUI, commands, callbacks and locales | Mock routing tests; no new live bot session. |
| Catalog and CanBoSo snapshot | PARTIAL | supplier.py, catalog_snapshot.py; GET snapshot is runtime-wired | Mock HTTP/schema tests; authenticated supplier behavior UNVERIFIED. |
| Pricing rules | COMPLETE (source scope) | pricing.py SKU/category/kind/shop precedence; web and Telegram admin | pricing/admin tests; promotions/fixed-price engine not established as a requirement. |
| Cart | PARTIAL | cart.py, telegram_ui.py; persistent owner-scoped cart | Each SKU creates a separate order/invoice; no atomic multi-SKU order-items model. |
| Telegram Stars ledger | COMPLETE (source scope) | stars.py, refunds.py, stars_sandbox.py wired through polling/background | Mock/update tests; live Telegram payment was not performed. V9 adds stale-send recovery. |
| Supplier checkout/purchase | PARTIAL / LIVE_UNVERIFIED | supplier_checkout.py, purchase.py, fulfillment.py; CanBoSo account flow | Fake contract tests; supplier POST and idempotency need authorized live evidence. |
| Internal digital-key inventory | MOCK_ONLY (new) | internal_inventory.py, local admin route, payment-time reservation and Shop.fulfill_mock | Encrypted mock keys, no partial reserve, replay/concurrency/quarantine/admin-review tests. No LIVE_PURCHASE integration. |
| Refunds | COMPLETE (source scope) | refunds.py, operator review and payment ledger | Offline refund/reconciliation tests; network outcome UNVERIFIED. |
| Warranty/support | COMPLETE (source scope) | care.py tickets, eligibility and manual slot-email request | care/admin tests; automated email-slot provider is absent. |
| Restock | COMPLETE (source scope) | restock.py, supplier_restock.py, background opt-in inbox | Mock transports; actual Telegram message delivery was not executed. |
| Admin dashboard | COMPLETE (local source scope) | admin_web.py loopback, auth, CSRF, operations and support | HTTP fixture tests; no deployment/browser production proof. V9 adds mock-only inventory UI. |
| Reseller API | MOCK_ONLY | reseller.py loopback server, mock order/confirm | Auth, revocation, rate limit, idempotency and ownership tests; no production API. |
| Migrations/backup | COMPLETE (SQLite scope) | schema.py, db_copy.py and scripts | Migration/WAL backup/restore tests; SQLite only. |
| PostgreSQL/Redis | NOT_APPLICABLE | No production scale/SLO or DB contract was found | Avoid speculative migration; reassess with workload evidence. |
| SePay/VietQR | NOT_APPLICABLE | Telegram Stars is the in-Telegram payment path for digital goods | No gateway module; no live charge/webhook. |
| Performance/observability | UNVERIFIED | No baseline benchmark/metrics endpoint | No throughput/latency claim; optional follow-up if SLO exists. |
| Exact reference-bot backend parity | UNVERIFIED | Only normal user-visible screenshots/history are available | Private logic/unobserved actions remain UNKNOWN. |
