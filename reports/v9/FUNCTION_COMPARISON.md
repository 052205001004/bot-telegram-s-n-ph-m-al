# V9 function comparison

Source inventory is static; runtime reachability is partial and live proof is separate.

| Area | BWD symbols | Runtime path | Offline proof | Live proof |
|---|---|---|---|---|
| Telegram lifecycle | shop.main, TelegramUI.handle_callback, mock_reply | Polling and callback dispatch in shop.main | test_shop, test_telegram_ui, test_bot_locale | UNVERIFIED |
| Catalog | fetch_products, CatalogSnapshot.refresh/read | Background refresh, command/UI reads local snapshot | parser/snapshot/UI tests | UNVERIFIED |
| Stars | Stars.invoice/precheckout/paid/deliver_one/review_delivery; LiveCommerce.payment_update/work | mode branch in shop.main; worker in background | Stars, sandbox, refund, checkout tests | UNVERIFIED |
| CanBoSo purchase | CanBoSoPurchase.buy/parse_purchase; Fulfillment.process_one/reconcile | LIVE_PURCHASE work loop | Fake HTTP/provider and recovery tests | UNVERIFIED |
| Mock inventory | InternalInventory.enable/add/allocate/delivery_for_order | admin web, Shop.fulfill_mock, mock worker | test_internal_inventory and admin HTTP tests | Not live-capable |
| Support/warranty | CustomerCare ticket/request/eligibility methods | main commands and admin routes | care/admin tests | UNVERIFIED |
| Reseller | Resellers.authenticate/checkout/confirm_mock; HTTP handler | MOCK-only loopback service | test_reseller | Deliberately disabled |
| Backup/migrations | schema.migrate, db_copy | Component constructors and backup scripts | test_schema, test_db_copy | Not applicable |

See [source inventory](SOURCE_INVENTORY.md) for module, table, route, command and test map. Mocks prove local paths, not external services.
