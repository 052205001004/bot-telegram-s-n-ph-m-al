# V9.1 function-level source comparison

Generated from 80 root Python files (38 test modules) at the current worktree. The AST scan records definitions, syntactic call-name sites, SQL-like strings and environment reads; it is not a whole-program proof. Dynamic imports, callbacks, Telegram dispatch, SQL assembled across helpers and external effects require the prose path review below.

## Symbol inventory

| File | Symbol | Line | Static callers (modules) | Database | Environment |
|---|---|---:|---|---|---|
| `admin_directory.py` | `_bounded_integer` | 11 | none observed | not detected | not detected |
| `admin_directory.py` | `_owner_search` | 23 | none observed | not detected | not detected |
| `admin_directory.py` | `_owner_id` | 36 | none observed | not detected | not detected |
| `admin_directory.py` | `class AdminDirectory` | 48 | none observed | not detected | not detected |
| `admin_directory.py` | `AdminDirectory.__init__` | 51 | reseller, supplier_restock | not detected | not detected |
| `admin_directory.py` | `AdminDirectory._tables` | 55 | none observed | yes | not detected |
| `admin_directory.py` | `AdminDirectory.list_customers` | 60 | admin_web, test_admin_directory | yes | not detected |
| `admin_directory.py` | `AdminDirectory.customer_detail` | 101 | admin_web, test_admin_directory | yes | not detected |
| `admin_settings.py` | `_is_enabled` | 10 | none observed | not detected | yes |
| `admin_settings.py` | `runtime_settings_snapshot` | 15 | admin_web, test_admin_settings | not detected | yes |
| `admin_web.py` | `ticket_rows` | 31 | none observed | yes | not detected |
| `admin_web.py` | `close_ticket` | 41 | test_admin_web | yes | not detected |
| `admin_web.py` | `parse_inventory_upload` | 48 | none observed | not detected | not detected |
| `admin_web.py` | `order_overview` | 72 | none observed | yes | not detected |
| `admin_web.py` | `order_detail_page` | 118 | test_admin_web | yes | not detected |
| `admin_web.py` | `orders_page` | 162 | test_v91_e2e | yes | not detected |
| `admin_web.py` | `payments_page` | 214 | test_admin_web | yes | not detected |
| `admin_web.py` | `payment_section` | 380 | none observed | yes | not detected |
| `admin_web.py` | `bar_chart` | 401 | none observed | not detected | not detected |
| `admin_web.py` | `daily_payment_values` | 418 | none observed | yes | not detected |
| `admin_web.py` | `order_status_values` | 441 | none observed | yes | not detected |
| `admin_web.py` | `stock_values` | 479 | none observed | yes | not detected |
| `admin_web.py` | `dashboard_charts` | 493 | none observed | not detected | not detected |
| `admin_web.py` | `notification_section` | 513 | none observed | yes | not detected |
| `admin_web.py` | `supplier_health_section` | 563 | none observed | not detected | not detected |
| `admin_web.py` | `supplier_health_section.timestamp` | 574 | none observed | not detected | not detected |
| `admin_web.py` | `inventory_section` | 592 | none observed | yes | not detected |
| `admin_web.py` | `category_section` | 667 | none observed | yes | not detected |
| `admin_web.py` | `settings_section` | 755 | none observed | not detected | not detected |
| `admin_web.py` | `customers_page` | 765 | none observed | not detected | not detected |
| `admin_web.py` | `customer_detail_page` | 797 | none observed | not detected | not detected |
| `admin_web.py` | `product_details_section` | 826 | none observed | yes | not detected |
| `admin_web.py` | `reseller_section` | 859 | none observed | yes | not detected |
| `admin_web.py` | `record_reseller_action` | 912 | none observed | yes | not detected |
| `admin_web.py` | `record_admin_change` | 919 | none observed | yes | not detected |
| `admin_web.py` | `report_table` | 925 | none observed | not detected | not detected |
| `admin_web.py` | `translate_admin_html` | 1142 | test_admin_web | not detected | not detected |
| `admin_web.py` | `translate_admin_html.translate_node` | 1146 | none observed | not detected | not detected |
| `admin_web.py` | `admin_translation_missing_keys` | 1155 | test_admin_web | not detected | not detected |
| `admin_web.py` | `audit_sections` | 1164 | none observed | yes | not detected |
| `admin_web.py` | `gross_contribution_section` | 1225 | none observed | yes | not detected |
| `admin_web.py` | `delivery_review_section` | 1259 | none observed | yes | not detected |
| `admin_web.py` | `restock_review_section` | 1297 | none observed | yes | not detected |
| `admin_web.py` | `operations` | 1359 | test_admin_web, test_v91_e2e | yes | not detected |
| `admin_web.py` | `mock_delivery_review_section` | 1423 | none observed | yes | not detected |
| `admin_web.py` | `admin_page` | 1454 | none observed | not detected | not detected |
| `admin_web.py` | `internal_inventory_page` | 1492 | none observed | yes | not detected |
| `admin_web.py` | `internal_inventory_contents` | 1515 | none observed | yes | not detected |
| `admin_web.py` | `dashboard` | 1556 | test_admin_web | yes | not detected |
| `admin_web.py` | `handler_for` | 1690 | reseller, test_admin_web, test_reseller | yes | yes |
| `admin_web.py` | `class handler_for.Handler` | 1712 | none observed | not detected | not detected |
| `admin_web.py` | `handler_for.Handler.respond` | 1713 | none observed | not detected | not detected |
| `admin_web.py` | `handler_for.Handler.authorized` | 1736 | none observed | not detected | not detected |
| `admin_web.py` | `handler_for.Handler.do_GET` | 1742 | none observed | not detected | not detected |
| `admin_web.py` | `handler_for.Handler.do_POST` | 1870 | none observed | yes | not detected |
| `admin_web.py` | `main` | 2353 | db_copy, reseller, review_delivery, review_purchase, shop, test_admin_directory, test_admin_settings, test_admin_web, test_bot_locale, test_financial_ledger, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_shop, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_ui, test_warranty_attachments, test_warranty_telegram, worker | not detected | yes |
| `background.py` | `loop` | 9 | none observed | not detected | not detected |
| `background.py` | `background` | 25 | shop, test_background | not detected | not detected |
| `bot_locale.py` | `tr` | 26 | care, cart, catalog_snapshot, catalog_ui, live_commerce, order_export, restock, shop, stars, stars_sandbox, supplier, telegram_ui, wallet | not detected | not detected |
| `bot_locale.py` | `class CustomerLanguages` | 30 | none observed | not detected | not detected |
| `bot_locale.py` | `CustomerLanguages.__init__` | 31 | reseller, supplier_restock | yes | not detected |
| `bot_locale.py` | `CustomerLanguages.get` | 40 | admin_settings, admin_web, care, internal_inventory, live_commerce, order_export, product_details, purchase, refunds, reseller, restock, review_delivery, shop, stars, stars_sandbox, supplier, supplier_checkout, supplier_providers, supplier_registry, telegram_admin, telegram_ui, test_admin_web, test_bot_locale, test_product_details, test_telegram_ui, warranty_telegram | yes | not detected |
| `bot_locale.py` | `CustomerLanguages.set` | 47 | admin_web, background, care, cart, internal_inventory, reseller, shop, supplier, supplier_registry, telegram_ui, test_background, test_bot_locale, test_care, test_cart, test_docker_config, test_internal_inventory, test_order_export, test_product_details, test_reseller, test_restock, test_shop, test_stars, test_supplier_checkout, test_supplier_registry, test_telegram_ui | yes | not detected |
| `bot_locale.py` | `command_args` | 55 | shop, stars_sandbox | not detected | not detected |
| `bot_locale.py` | `keyboard` | 62 | none observed | not detected | not detected |
| `bot_locale.py` | `main_keyboard` | 69 | shop | not detected | not detected |
| `bot_locale.py` | `language_reply` | 74 | shop | not detected | not detected |
| `bot_locale.py` | `customer_error` | 161 | restock, shop, stars_sandbox, telegram_ui | not detected | not detected |
| `bot_locale.py` | `customer_invoice` | 170 | restock, shop, stars, stars_sandbox, telegram_ui | not detected | not detected |
| `care.py` | `class CustomerCare` | 8 | none observed | not detected | not detected |
| `care.py` | `CustomerCare.__init__` | 20 | reseller, supplier_restock | yes | not detected |
| `care.py` | `CustomerCare.register` | 105 | shop, supplier_registry, test_admin_directory, test_admin_web, test_care, test_telegram_admin | yes | not detected |
| `care.py` | `CustomerCare._has_delivered_order` | 111 | none observed | yes | not detected |
| `care.py` | `CustomerCare._slot_email_request_hash` | 128 | none observed | not detected | not detected |
| `care.py` | `CustomerCare._slot_email_request_already_visible` | 133 | none observed | yes | not detected |
| `care.py` | `CustomerCare.create` | 152 | admin_web, test_admin_directory, test_admin_web, test_bot_locale, test_care, test_catalog_snapshot, test_product_categories, test_restock, test_shop, test_supplier_checkout, test_telegram_admin, test_warranty_attachments, test_warranty_telegram | yes | not detected |
| `care.py` | `CustomerCare._create_warranty_case` | 185 | none observed | yes | not detected |
| `care.py` | `CustomerCare.create_slot_email_change` | 196 | test_care | yes | not detected |
| `care.py` | `CustomerCare.warranty_case` | 255 | test_care | yes | not detected |
| `care.py` | `CustomerCare.transition_warranty` | 263 | admin_web, telegram_admin, test_admin_web, test_care | yes | not detected |
| `care.py` | `CustomerCare.assign_warranty` | 328 | admin_web, telegram_admin, test_care | yes | not detected |
| `care.py` | `CustomerCare.set_warranty_expiry` | 346 | admin_web, telegram_admin, test_care | yes | not detected |
| `care.py` | `CustomerCare.warranty_history` | 380 | telegram_admin, test_care | yes | not detected |
| `care.py` | `CustomerCare.deliver_warranty_notification` | 390 | shop, test_care | yes | not detected |
| `care.py` | `CustomerCare.deliver_warranty_notification.heartbeat` | 419 | none observed | yes | not detected |
| `care.py` | `CustomerCare.review_warranty_notification` | 457 | admin_web, test_care | yes | not detected |
| `care.py` | `CustomerCare.warranty_notification_queue` | 481 | test_care | yes | not detected |
| `care.py` | `CustomerCare.list` | 489 | internal_inventory, test_admin_web, test_care, test_internal_inventory, test_order_export, test_reseller, test_supplier_providers, test_telegram_admin | yes | not detected |
| `care.py` | `CustomerCare.warranties` | 496 | none observed | yes | not detected |
| `care.py` | `CustomerCare.ticket` | 504 | test_care, test_telegram_admin | yes | not detected |
| `care.py` | `CustomerCare.messages` | 511 | telegram_admin, test_care, test_telegram_admin | yes | not detected |
| `care.py` | `CustomerCare.messages_for_tickets` | 520 | admin_web, test_care | yes | not detected |
| `care.py` | `CustomerCare.validate_message` | 549 | admin_web | not detected | not detected |
| `care.py` | `CustomerCare.append_customer_message` | 555 | none observed | yes | not detected |
| `care.py` | `CustomerCare.append_admin_message` | 572 | admin_web, telegram_admin | yes | not detected |
| `care.py` | `customer_reply` | 592 | shop, test_care, test_telegram_admin, test_v91_e2e | yes | not detected |
| `care.py` | `ticket_status` | 801 | none observed | not detected | not detected |
| `care.py` | `warranty_state_label` | 805 | none observed | not detected | not detected |
| `care.py` | `warranty_eligibility_label` | 818 | none observed | not detected | not detected |
| `cart.py` | `class ProductView` | 10 | none observed | not detected | not detected |
| `cart.py` | `class Cart` | 20 | none observed | not detected | not detected |
| `cart.py` | `Cart.__init__` | 21 | reseller, supplier_restock | yes | not detected |
| `cart.py` | `Cart.set` | 35 | admin_web, background, bot_locale, care, internal_inventory, reseller, shop, supplier, supplier_registry, telegram_ui, test_background, test_bot_locale, test_care, test_cart, test_docker_config, test_internal_inventory, test_order_export, test_product_details, test_reseller, test_restock, test_shop, test_stars, test_supplier_checkout, test_supplier_registry, test_telegram_ui | yes | not detected |
| `cart.py` | `Cart.quantity` | 65 | shop, telegram_ui, test_cart, test_telegram_ui | yes | not detected |
| `cart.py` | `Cart.items` | 77 | admin_web, catalog_ui, internal_inventory, order_export, supplier_providers, supplier_registry, telegram_ui, test_admin_web, test_cart, test_telegram_ui | yes | not detected |
| `cart.py` | `Cart.reply` | 86 | shop, telegram_ui, test_admin_web, test_care, test_cart, test_telegram_admin | yes | not detected |
| `catalog_snapshot.py` | `class CatalogSnapshot` | 14 | none observed | not detected | not detected |
| `catalog_snapshot.py` | `CatalogSnapshot.__init__` | 15 | reseller, supplier_restock | yes | not detected |
| `catalog_snapshot.py` | `CatalogSnapshot.store` | 38 | test_admin_web, test_bot_locale, test_care, test_catalog_snapshot, test_catalog_ui, test_order_costs, test_order_export, test_product_categories, test_restock, test_supplier_checkout, test_supplier_providers, test_telegram_admin, test_telegram_ui | yes | not detected |
| `catalog_snapshot.py` | `CatalogSnapshot.refresh` | 56 | live_commerce, shop, test_admin_web, test_catalog_snapshot, test_shop | not detected | not detected |
| `catalog_snapshot.py` | `CatalogSnapshot.read` | 67 | admin_web, live_commerce, purchase, reseller, shop, supplier, supplier_checkout, supplier_providers, test_admin_web, test_catalog_snapshot, test_reseller, test_shop, warranty_telegram | yes | not detected |
| `catalog_snapshot.py` | `CatalogSnapshot.fetched_at` | 90 | none observed | yes | not detected |
| `catalog_snapshot.py` | `CatalogSnapshot.category_products_page` | 95 | shop, test_catalog_snapshot, test_shop | not detected | not detected |
| `catalog_snapshot.py` | `CatalogSnapshot.show` | 129 | shop, test_bot_locale, test_catalog_snapshot, test_catalog_ui, test_supplier_checkout | not detected | not detected |
| `catalog_ui.py` | `_bwd_category_id` | 6 | none observed | not detected | not detected |
| `catalog_ui.py` | `catalog_request` | 23 | shop, test_catalog_ui | not detected | not detected |
| `catalog_ui.py` | `category_help` | 50 | shop, test_catalog_ui | not detected | not detected |
| `catalog_ui.py` | `render_category_page` | 63 | catalog_snapshot, shop, test_catalog_ui | not detected | not detected |
| `catalog_ui.py` | `category_keyboard` | 98 | shop, test_catalog_ui | not detected | not detected |
| `db_copy.py` | `copy_database` | 10 | test_db_copy | not detected | not detected |
| `db_copy.py` | `main` | 29 | admin_web, reseller, review_delivery, review_purchase, shop, test_admin_directory, test_admin_settings, test_admin_web, test_bot_locale, test_financial_ledger, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_shop, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_ui, test_warranty_attachments, test_warranty_telegram, worker | not detected | not detected |
| `financial_ledger.py` | `class FinancialLedger` | 7 | none observed | not detected | not detected |
| `financial_ledger.py` | `FinancialLedger.__init__` | 11 | reseller, supplier_restock | yes | not detected |
| `financial_ledger.py` | `FinancialLedger._validate` | 38 | none observed | not detected | not detected |
| `financial_ledger.py` | `FinancialLedger.record` | 62 | test_financial_ledger | not detected | not detected |
| `financial_ledger.py` | `FinancialLedger.record_in` | 75 | admin_web, refunds, shop, stars | yes | not detected |
| `financial_ledger.py` | `FinancialLedger.event_values` | 92 | admin_web, refunds, shop, stars | not detected | not detected |
| `financial_ledger.py` | `FinancialLedger.events_for_order` | 100 | none observed | yes | not detected |
| `financial_ledger.py` | `FinancialLedger.totals` | 108 | test_financial_ledger, test_refunds, test_stars | yes | not detected |
| `fulfillment.py` | `class Fulfillment` | 10 | none observed | not detected | not detected |
| `fulfillment.py` | `Fulfillment.__init__` | 11 | reseller, supplier_restock | yes | not detected |
| `fulfillment.py` | `Fulfillment.bind` | 33 | stars_sandbox, supplier_checkout, telegram_ui, test_admin_web, test_fulfillment, test_refunds | yes | not detected |
| `fulfillment.py` | `Fulfillment.process_one` | 53 | live_commerce, stars_sandbox, test_admin_web, test_fulfillment, test_refunds, test_supplier_checkout | yes | not detected |
| `fulfillment.py` | `Fulfillment.reconcile` | 111 | review_purchase, supplier_registry, test_fulfillment, test_supplier_providers | yes | not detected |
| `internal_inventory.py` | `class InternalInventory` | 17 | none observed | not detected | not detected |
| `internal_inventory.py` | `InternalInventory.__init__` | 18 | reseller, supplier_restock | yes | not detected |
| `internal_inventory.py` | `InternalInventory._fingerprint` | 85 | none observed | not detected | not detected |
| `internal_inventory.py` | `InternalInventory._seal_item` | 88 | none observed | not detected | not detected |
| `internal_inventory.py` | `InternalInventory._open_item` | 93 | test_internal_inventory | not detected | not detected |
| `internal_inventory.py` | `InternalInventory._seal_delivery` | 97 | none observed | not detected | not detected |
| `internal_inventory.py` | `InternalInventory._open_delivery` | 101 | none observed | not detected | not detected |
| `internal_inventory.py` | `InternalInventory.enable` | 104 | admin_web, test_admin_web, test_internal_inventory, test_supplier_providers | yes | not detected |
| `internal_inventory.py` | `InternalInventory._expiry_timestamp` | 121 | none observed | not detected | not detected |
| `internal_inventory.py` | `InternalInventory._expire_due` | 134 | none observed | yes | not detected |
| `internal_inventory.py` | `InternalInventory.add` | 162 | admin_web, care, shop, supplier, supplier_registry, test_admin_web, test_docker_config, test_internal_inventory, test_supplier_providers, test_warranty_attachments, warranty_telegram | yes | not detected |
| `internal_inventory.py` | `InternalInventory.import_csv` | 215 | admin_web, test_internal_inventory | not detected | not detected |
| `internal_inventory.py` | `InternalInventory.import_xlsx` | 237 | admin_web, test_internal_inventory | not detected | not detected |
| `internal_inventory.py` | `InternalInventory.summary` | 272 | reseller, supplier_providers, test_internal_inventory, test_supplier_providers | yes | not detected |
| `internal_inventory.py` | `InternalInventory.admin_items` | 287 | admin_web, test_internal_inventory | yes | not detected |
| `internal_inventory.py` | `InternalInventory.expire_items` | 299 | admin_web, test_internal_inventory | yes | not detected |
| `internal_inventory.py` | `InternalInventory.reserve` | 325 | shop, supplier_providers | yes | not detected |
| `internal_inventory.py` | `InternalInventory.allocate` | 367 | shop, supplier_providers | yes | not detected |
| `internal_inventory.py` | `InternalInventory.delivery_for_order` | 408 | shop | yes | not detected |
| `live_commerce.py` | `class LiveCommerce` | 12 | none observed | not detected | not detected |
| `live_commerce.py` | `LiveCommerce.__init__` | 13 | reseller, supplier_restock | not detected | not detected |
| `live_commerce.py` | `LiveCommerce.create_invoice` | 27 | restock, shop, stars_sandbox, telegram_ui, test_admin_web, test_care, test_order_export, test_supplier_checkout, test_telegram_admin | not detected | not detected |
| `live_commerce.py` | `LiveCommerce.refresh` | 37 | catalog_snapshot, shop, test_admin_web, test_catalog_snapshot, test_shop | not detected | not detected |
| `live_commerce.py` | `LiveCommerce.payment_update` | 40 | stars_sandbox, test_supplier_checkout, test_telegram_ui | not detected | not detected |
| `live_commerce.py` | `LiveCommerce.work` | 59 | background, test_stars_sandbox, test_supplier_checkout | not detected | not detected |
| `order_costs.py` | `class OrderCostSnapshots` | 6 | none observed | not detected | not detected |
| `order_costs.py` | `OrderCostSnapshots.__init__` | 7 | reseller, supplier_restock | yes | not detected |
| `order_export.py` | `history_footer` | 43 | shop, stars_sandbox | yes | not detected |
| `order_export.py` | `order_detail` | 60 | shop, test_v91_e2e | yes | not detected |
| `order_export.py` | `class ExportFilters` | 85 | none observed | not detected | not detected |
| `order_export.py` | `export_filters` | 92 | admin_web, shop, test_order_export | not detected | not detected |
| `order_export.py` | `export_filters.parse_day` | 93 | none observed | not detected | not detected |
| `order_export.py` | `query_export_rows` | 114 | admin_web, test_order_export | yes | not detected |
| `order_export.py` | `_require_export_range` | 209 | none observed | not detected | not detected |
| `order_export.py` | `export_orders` | 216 | shop, test_order_export | not detected | not detected |
| `order_export.py` | `spreadsheet_text` | 233 | none observed | not detected | not detected |
| `order_export.py` | `build_xlsx` | 241 | test_order_export | not detected | not detected |
| `order_export.py` | `export_xlsx_orders` | 304 | shop | not detected | not detected |
| `order_export.py` | `export_admin_orders` | 310 | admin_web, test_order_export | not detected | not detected |
| `order_export.py` | `telegram_csv` | 329 | test_order_export | not detected | not detected |
| `order_export.py` | `telegram_xlsx` | 333 | test_order_export | not detected | not detected |
| `order_export.py` | `telegram_document` | 340 | shop | not detected | not detected |
| `pricing.py` | `retail` | 7 | test_shop | not detected | not detected |
| `pricing.py` | `class Pricing` | 12 | none observed | not detected | not detected |
| `pricing.py` | `Pricing.__init__` | 13 | reseller, supplier_restock | yes | not detected |
| `pricing.py` | `Pricing.set_rule` | 42 | admin_web, telegram_admin, test_admin_web, test_bot_locale, test_catalog_snapshot, test_pricing, test_product_categories, test_restock, test_shop, test_supplier_checkout | yes | not detected |
| `pricing.py` | `Pricing.resolve` | 65 | admin_web, catalog_snapshot, db_copy, shop, supplier_checkout, supplier_restock, test_admin_web, test_docker_config, test_pricing, test_product_categories | yes | not detected |
| `product_admin.py` | `class ProductAdmin` | 7 | none observed | not detected | not detected |
| `product_admin.py` | `ProductAdmin.__init__` | 8 | reseller, supplier_restock | yes | not detected |
| `product_admin.py` | `ProductAdmin.save` | 21 | admin_web, order_export, test_admin_web, test_internal_inventory | yes | not detected |
| `product_categories.py` | `class ProductCategories` | 19 | none observed | not detected | not detected |
| `product_categories.py` | `ProductCategories.__init__` | 20 | reseller, supplier_restock | yes | not detected |
| `product_categories.py` | `ProductCategories._name` | 47 | none observed | not detected | not detected |
| `product_categories.py` | `ProductCategories._catalog` | 56 | product_details | not detected | not detected |
| `product_categories.py` | `ProductCategories._product_key` | 62 | product_details | not detected | not detected |
| `product_categories.py` | `ProductCategories._category_id` | 78 | none observed | not detected | not detected |
| `product_categories.py` | `ProductCategories.create` | 83 | admin_web, care, test_admin_directory, test_admin_web, test_bot_locale, test_care, test_catalog_snapshot, test_product_categories, test_restock, test_shop, test_supplier_checkout, test_telegram_admin, test_warranty_attachments, test_warranty_telegram | yes | not detected |
| `product_categories.py` | `ProductCategories.rename` | 105 | admin_web, test_product_categories | yes | not detected |
| `product_categories.py` | `ProductCategories.delete` | 118 | admin_web, test_product_categories | yes | not detected |
| `product_categories.py` | `ProductCategories.exists` | 138 | admin_web, catalog_snapshot, db_copy, shop, telegram_admin, test_db_copy, test_product_categories | yes | not detected |
| `product_categories.py` | `ProductCategories.assign` | 145 | admin_web, test_admin_web, test_bot_locale, test_catalog_snapshot, test_product_categories, test_restock, test_shop, test_supplier_checkout | yes | not detected |
| `product_categories.py` | `ProductCategories.unassign` | 161 | admin_web, test_catalog_snapshot, test_product_categories, test_shop, test_supplier_checkout | yes | not detected |
| `product_categories.py` | `ProductCategories.for_product` | 170 | test_admin_web, test_product_categories | yes | not detected |
| `product_categories.py` | `ProductCategories.categories` | 181 | admin_web, catalog_snapshot, shop, test_product_categories | yes | not detected |
| `product_categories.py` | `ProductCategories.products_page` | 224 | catalog_snapshot, shop, test_catalog_snapshot, test_product_categories | yes | not detected |
| `product_categories.py` | `ProductCategories.products` | 286 | reseller, test_product_categories, test_reseller | yes | not detected |
| `product_details.py` | `class ProductDetails` | 16 | none observed | not detected | not detected |
| `product_details.py` | `ProductDetails.__init__` | 17 | reseller, supplier_restock | yes | not detected |
| `product_details.py` | `ProductDetails._catalog` | 42 | product_categories | not detected | not detected |
| `product_details.py` | `ProductDetails._product_key` | 48 | product_categories | not detected | not detected |
| `product_details.py` | `ProductDetails._value` | 57 | none observed | not detected | not detected |
| `product_details.py` | `ProductDetails.get` | 65 | admin_settings, admin_web, bot_locale, care, internal_inventory, live_commerce, order_export, purchase, refunds, reseller, restock, review_delivery, shop, stars, stars_sandbox, supplier, supplier_checkout, supplier_providers, supplier_registry, telegram_admin, telegram_ui, test_admin_web, test_bot_locale, test_product_details, test_telegram_ui, warranty_telegram | yes | not detected |
| `product_details.py` | `ProductDetails.set` | 78 | admin_web, background, bot_locale, care, cart, internal_inventory, reseller, shop, supplier, supplier_registry, telegram_ui, test_background, test_bot_locale, test_care, test_cart, test_docker_config, test_internal_inventory, test_order_export, test_product_details, test_reseller, test_restock, test_shop, test_stars, test_supplier_checkout, test_supplier_registry, test_telegram_ui | yes | not detected |
| `purchase.py` | `class PurchaseNeedsReview` | 11 | none observed | not detected | not detected |
| `purchase.py` | `class PurchaseResult` | 16 | none observed | not detected | not detected |
| `purchase.py` | `parse_purchase` | 22 | none observed | not detected | not detected |
| `purchase.py` | `class CanBoSoPurchase` | 53 | none observed | not detected | not detected |
| `purchase.py` | `CanBoSoPurchase.__init__` | 54 | reseller, supplier_restock | not detected | not detected |
| `purchase.py` | `CanBoSoPurchase.buy` | 59 | fulfillment, supplier_providers, test_purchase | not detected | not detected |
| `purchase.py` | `class OrderObservation` | 89 | none observed | not detected | not detected |
| `purchase.py` | `lookup_order` | 95 | review_purchase, test_purchase | not detected | not detected |
| `refunds.py` | `class Refunds` | 7 | none observed | not detected | not detected |
| `refunds.py` | `Refunds.__init__` | 8 | reseller, supplier_restock | not detected | not detected |
| `refunds.py` | `Refunds.request` | 12 | stars_sandbox, test_admin_web, test_care, test_refunds, test_reseller, test_wallet | yes | not detected |
| `refunds.py` | `Refunds.reconcile_event` | 62 | stars_sandbox, test_care, test_refunds | yes | not detected |
| `reseller.py` | `class ApiError` | 18 | none observed | not detected | not detected |
| `reseller.py` | `ApiError.__init__` | 19 | supplier_restock | not detected | not detected |
| `reseller.py` | `digest` | 24 | internal_inventory, test_admin_web, test_internal_inventory | not detected | not detected |
| `reseller.py` | `class Resellers` | 28 | none observed | not detected | not detected |
| `reseller.py` | `Resellers.__init__` | 29 | supplier_restock | yes | not detected |
| `reseller.py` | `Resellers.validate_label` | 84 | none observed | not detected | not detected |
| `reseller.py` | `Resellers.apply` | 90 | care, test_admin_web, test_order_export, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.profile` | 106 | test_order_export, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.approve` | 115 | admin_web, telegram_admin, test_order_export, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.suspend` | 127 | admin_web, telegram_admin, test_reseller | yes | not detected |
| `reseller.py` | `Resellers._profile_key` | 140 | none observed | yes | not detected |
| `reseller.py` | `Resellers.create_profile_key` | 173 | care, test_reseller | not detected | not detected |
| `reseller.py` | `Resellers.rotate_profile_key` | 176 | care, test_reseller | not detected | not detected |
| `reseller.py` | `Resellers.revoke_profile_key` | 179 | care, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.pending_profiles` | 194 | telegram_admin | yes | not detected |
| `reseller.py` | `Resellers.record_usage` | 201 | test_reseller | yes | not detected |
| `reseller.py` | `Resellers.issue` | 208 | admin_web, test_admin_web, test_reseller, test_telegram_admin, test_v91_e2e | yes | not detected |
| `reseller.py` | `Resellers.revoke` | 218 | admin_web, test_admin_web, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.rotate` | 222 | admin_web, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.authenticate` | 232 | test_care, test_order_export, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.products` | 268 | test_product_categories, test_reseller | yes | not detected |
| `reseller.py` | `Resellers.product` | 279 | cart, telegram_ui | yes | not detected |
| `reseller.py` | `Resellers.checkout` | 287 | shop, stars_sandbox, test_admin_directory, test_admin_web, test_care, test_db_copy, test_financial_ledger, test_fulfillment, test_internal_inventory, test_order_costs, test_order_export, test_refunds, test_reseller, test_restock, test_shop, test_stars, test_supplier_providers, test_telegram_admin, test_v91_e2e, test_wallet, test_warranty_attachments, test_warranty_telegram | yes | not detected |
| `reseller.py` | `Resellers.lookup` | 316 | fulfillment, refunds, stars, test_reseller, test_v91_e2e | yes | not detected |
| `reseller.py` | `Resellers.confirm_mock` | 332 | shop, test_admin_web, test_internal_inventory, test_order_export, test_reseller, test_shop, test_supplier_providers, test_v91_e2e | not detected | not detected |
| `reseller.py` | `Resellers.summary` | 348 | supplier_providers, test_internal_inventory, test_supplier_providers | not detected | not detected |
| `reseller.py` | `handler_for` | 353 | admin_web, test_admin_web, test_reseller | not detected | not detected |
| `reseller.py` | `class handler_for.Handler` | 354 | none observed | not detected | not detected |
| `reseller.py` | `handler_for.Handler.do_GET` | 355 | none observed | not detected | not detected |
| `reseller.py` | `handler_for.Handler.do_POST` | 358 | none observed | not detected | not detected |
| `reseller.py` | `handler_for.Handler.dispatch` | 361 | none observed | not detected | not detected |
| `reseller.py` | `handler_for.Handler.log_message` | 427 | none observed | not detected | not detected |
| `reseller.py` | `main` | 433 | admin_web, db_copy, review_delivery, review_purchase, shop, test_admin_directory, test_admin_settings, test_admin_web, test_bot_locale, test_financial_ledger, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_shop, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_ui, test_warranty_attachments, test_warranty_telegram, worker | not detected | yes |
| `restock.py` | `class Restock` | 61 | none observed | not detected | not detected |
| `restock.py` | `Restock.sql` | 62 | none observed | not detected | not detected |
| `restock.py` | `Restock.__init__` | 65 | reseller, supplier_restock | yes | not detected |
| `restock.py` | `Restock.subscribe` | 100 | test_admin_web, test_bot_locale, test_restock, test_supplier_checkout, test_telegram_admin | yes | not detected |
| `restock.py` | `Restock.unsubscribe` | 108 | telegram_admin, test_admin_web, test_restock | yes | not detected |
| `restock.py` | `Restock.deliver_one` | 118 | live_commerce, stars_sandbox, test_admin_web, test_bot_locale, test_care, test_fulfillment, test_refunds, test_restock, test_stars, test_supplier_checkout, test_v91_e2e | yes | not detected |
| `restock.py` | `Restock.review_delivery` | 156 | admin_web, review_delivery, test_admin_web, test_restock, test_stars, test_v91_e2e | yes | not detected |
| `restock.py` | `Restock.claim_callback` | 187 | test_restock | yes | not detected |
| `restock.py` | `Restock.finish_callback` | 214 | none observed | yes | not detected |
| `restock.py` | `Restock.format_event` | 223 | test_restock | not detected | not detected |
| `restock.py` | `Restock.unread` | 227 | test_admin_web, test_restock, test_schema | yes | not detected |
| `restock.py` | `Restock.acknowledge` | 233 | test_admin_web, test_restock | yes | not detected |
| `restock.py` | `render_event` | 240 | supplier_restock | not detected | not detected |
| `restock.py` | `restock_reply` | 246 | shop, test_restock | not detected | not detected |
| `restock.py` | `handle_restock_callback` | 275 | shop, test_restock, test_supplier_checkout | not detected | not detected |
| `review_delivery.py` | `main` | 9 | admin_web, db_copy, reseller, review_purchase, shop, test_admin_directory, test_admin_settings, test_admin_web, test_bot_locale, test_financial_ledger, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_shop, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_ui, test_warranty_attachments, test_warranty_telegram, worker | not detected | yes |
| `review_purchase.py` | `main` | 11 | admin_web, db_copy, reseller, review_delivery, shop, test_admin_directory, test_admin_settings, test_admin_web, test_bot_locale, test_financial_ledger, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_shop, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_ui, test_warranty_attachments, test_warranty_telegram, worker | not detected | yes |
| `schema.py` | `migrate` | 6 | bot_locale, care, cart, catalog_snapshot, financial_ledger, fulfillment, internal_inventory, order_costs, pricing, product_admin, product_categories, product_details, reseller, restock, shop, stars, supplier_checkout, supplier_health, supplier_providers, supplier_registry, telegram_admin, telegram_ui, test_schema, warranty_attachments | yes | not detected |
| `schema.py` | `statements` | 30 | care, reseller, restock, shop | not detected | not detected |
| `shop.py` | `price` | 18 | supplier, test_shop | not detected | not detected |
| `shop.py` | `class Shop` | 22 | none observed | not detected | not detected |
| `shop.py` | `Shop.__init__` | 23 | reseller, supplier_restock | yes | not detected |
| `shop.py` | `Shop.configure_warranty_attachments` | 94 | admin_web, test_admin_web | not detected | not detected |
| `shop.py` | `Shop.configure_internal_inventory` | 100 | admin_web, test_admin_web, test_internal_inventory, test_supplier_providers, worker | not detected | yes |
| `shop.py` | `Shop.mock_price` | 108 | reseller, restock, supplier_providers, telegram_admin, test_shop, test_telegram_ui, test_v91_e2e | yes | not detected |
| `shop.py` | `Shop.connect` | 125 | admin_directory, admin_web, bot_locale, care, cart, catalog_snapshot, db_copy, financial_ledger, fulfillment, internal_inventory, order_export, pricing, product_admin, product_categories, product_details, refunds, reseller, restock, schema, stars, supplier_checkout, supplier_health, supplier_providers, supplier_registry, supplier_restock, telegram_admin, telegram_ui, test_admin_web, test_bot_locale, test_care, test_db_copy, test_financial_ledger, test_fulfillment, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_refunds, test_reseller, test_restock, test_schema, test_shop, test_stars, test_supplier_checkout, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_admin, test_telegram_ui, test_v91_e2e, test_warranty_attachments, wallet, warranty_attachments | not detected | not detected |
| `shop.py` | `Shop.seed` | 131 | reseller, test_admin_directory, test_admin_web, test_bot_locale, test_care, test_db_copy, test_financial_ledger, test_fulfillment, test_internal_inventory, test_order_costs, test_order_export, test_product_categories, test_refunds, test_reseller, test_restock, test_schema, test_shop, test_stars, test_stars_sandbox, test_supplier_providers, test_supplier_registry, test_telegram_admin, test_telegram_ui, test_v91_e2e, test_wallet, test_warranty_attachments, test_warranty_telegram | yes | not detected |
| `shop.py` | `Shop.catalog` | 137 | admin_web, telegram_admin, test_admin_web, test_order_costs, test_reseller, test_restock, test_shop, test_telegram_admin, test_telegram_ui, test_v91_e2e | yes | not detected |
| `shop.py` | `Shop.category_products_page` | 157 | test_catalog_snapshot, test_shop | not detected | not detected |
| `shop.py` | `Shop.checkout` | 181 | reseller, stars_sandbox, test_admin_directory, test_admin_web, test_care, test_db_copy, test_financial_ledger, test_fulfillment, test_internal_inventory, test_order_costs, test_order_export, test_refunds, test_reseller, test_restock, test_shop, test_stars, test_supplier_providers, test_telegram_admin, test_v91_e2e, test_wallet, test_warranty_attachments, test_warranty_telegram | yes | not detected |
| `shop.py` | `Shop.checkout_group` | 217 | telegram_ui, test_shop | yes | not detected |
| `shop.py` | `Shop.order_group` | 283 | test_shop, test_telegram_ui | yes | not detected |
| `shop.py` | `Shop.confirm_mock_group` | 299 | test_shop, test_telegram_ui | yes | not detected |
| `shop.py` | `Shop.refresh_order_group` | 364 | stars | yes | not detected |
| `shop.py` | `Shop.group_order_ids` | 401 | telegram_ui, test_shop, test_telegram_ui | yes | not detected |
| `shop.py` | `Shop.pay_mock_group` | 408 | test_shop | not detected | not detected |
| `shop.py` | `Shop.confirm_mock` | 415 | reseller, test_admin_web, test_internal_inventory, test_order_export, test_reseller, test_shop, test_supplier_providers, test_v91_e2e | yes | not detected |
| `shop.py` | `Shop.fulfill_mock` | 455 | reseller, test_admin_web, test_internal_inventory, test_shop, test_v91_e2e, worker | yes | not detected |
| `shop.py` | `Shop.retry_mock_delivery` | 524 | admin_web, test_internal_inventory | yes | not detected |
| `shop.py` | `Shop.pay_mock` | 568 | test_admin_directory, test_admin_web, test_care, test_financial_ledger, test_order_export, test_shop, test_telegram_admin, test_wallet, test_warranty_attachments, test_warranty_telegram | not detected | not detected |
| `shop.py` | `Shop.orders` | 572 | test_admin_web, test_care, test_db_copy, test_internal_inventory, test_restock, test_shop, test_telegram_ui, test_v91_e2e | yes | not detected |
| `shop.py` | `main` | 582 | admin_web, db_copy, reseller, review_delivery, review_purchase, test_admin_directory, test_admin_settings, test_admin_web, test_bot_locale, test_financial_ledger, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_shop, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_ui, test_warranty_attachments, test_warranty_telegram, worker | yes | yes |
| `shop.py` | `main.call` | 683 | care, live_commerce, refunds, restock, stars, stars_sandbox, telegram_ui | not detected | not detected |
| `shop.py` | `main.product_view` | 707 | none observed | not detected | not detected |
| `shop.py` | `main.notify` | 741 | background | not detected | not detected |
| `shop.py` | `main.refresh_catalog` | 745 | none observed | not detected | not detected |
| `shop.py` | `mock_reply` | 923 | restock, telegram_ui, test_internal_inventory | not detected | not detected |
| `stars.py` | `class Stars` | 13 | none observed | not detected | not detected |
| `stars.py` | `Stars.__init__` | 14 | reseller, supplier_restock | yes | not detected |
| `stars.py` | `Stars.seal` | 62 | fulfillment | not detected | not detected |
| `stars.py` | `Stars.open` | 66 | purchase, supplier | not detected | not detected |
| `stars.py` | `Stars.invoice` | 69 | stars_sandbox, supplier_checkout, telegram_ui, test_admin_web, test_care, test_fulfillment, test_refunds, test_stars, test_v91_e2e, test_wallet | yes | not detected |
| `stars.py` | `Stars.invoice_existing` | 96 | stars_sandbox | yes | not detected |
| `stars.py` | `Stars.group_orders` | 104 | telegram_ui, test_telegram_ui | yes | not detected |
| `stars.py` | `Stars.next_group_invoice` | 115 | telegram_ui, test_telegram_ui | not detected | not detected |
| `stars.py` | `Stars.lookup` | 126 | fulfillment, refunds, reseller, test_reseller, test_v91_e2e | yes | not detected |
| `stars.py` | `Stars.precheckout` | 138 | live_commerce, supplier_checkout, test_admin_web, test_care, test_fulfillment, test_order_export, test_refunds, test_stars, test_supplier_checkout, test_telegram_admin, test_telegram_ui, test_v91_e2e, test_wallet | yes | not detected |
| `stars.py` | `Stars.paid` | 155 | test_admin_web, test_care, test_fulfillment, test_order_export, test_refunds, test_stars, test_supplier_checkout, test_telegram_admin, test_v91_e2e, test_wallet | yes | not detected |
| `stars.py` | `Stars.prepare_delivery` | 182 | test_admin_web, test_care, test_order_export, test_refunds, test_stars, test_v91_e2e | yes | not detected |
| `stars.py` | `Stars.deliver_one` | 191 | live_commerce, stars_sandbox, test_admin_web, test_bot_locale, test_care, test_fulfillment, test_refunds, test_restock, test_stars, test_supplier_checkout, test_v91_e2e | yes | not detected |
| `stars.py` | `Stars.history` | 232 | stars_sandbox, test_care, test_refunds, test_stars, test_supplier_checkout, test_telegram_ui, test_v91_e2e | yes | not detected |
| `stars.py` | `Stars.review_delivery` | 244 | admin_web, review_delivery, test_admin_web, test_restock, test_stars, test_v91_e2e | yes | not detected |
| `stars.py` | `Stars.handle_update` | 272 | stars_sandbox, test_stars | yes | not detected |
| `stars_sandbox.py` | `class StarsSandbox` | 10 | none observed | not detected | not detected |
| `stars_sandbox.py` | `StarsSandbox.__init__` | 11 | reseller, supplier_restock | not detected | not detected |
| `stars_sandbox.py` | `StarsSandbox.handle` | 21 | shop, test_bot_locale, test_stars_sandbox, test_supplier_checkout | not detected | not detected |
| `stars_sandbox.py` | `StarsSandbox.payment_update` | 83 | live_commerce, test_supplier_checkout, test_telegram_ui | not detected | not detected |
| `stars_sandbox.py` | `StarsSandbox.create_invoice` | 86 | restock, shop, telegram_ui, test_admin_web, test_care, test_order_export, test_supplier_checkout, test_telegram_admin | not detected | not detected |
| `stars_sandbox.py` | `StarsSandbox.work` | 98 | background, test_stars_sandbox, test_supplier_checkout | not detected | not detected |
| `stars_sandbox.py` | `StarsSandbox.mock_purchase` | 103 | none observed | not detected | not detected |
| `supplier.py` | `class CatalogError` | 14 | none observed | not detected | not detected |
| `supplier.py` | `class NoRedirect` | 18 | none observed | not detected | not detected |
| `supplier.py` | `NoRedirect.redirect_request` | 19 | warranty_telegram | not detected | not detected |
| `supplier.py` | `class SupplierProduct` | 24 | none observed | not detected | not detected |
| `supplier.py` | `class SupplierBalance` | 33 | none observed | not detected | not detected |
| `supplier.py` | `parse_balance` | 39 | test_supplier | not detected | not detected |
| `supplier.py` | `fetch_balance` | 67 | test_supplier | not detected | not detected |
| `supplier.py` | `parse_products` | 86 | none observed | not detected | not detected |
| `supplier.py` | `parse_catalog` | 114 | test_supplier | not detected | not detected |
| `supplier.py` | `fetch_products` | 118 | shop | not detected | not detected |
| `supplier.py` | `fetch_catalog` | 129 | none observed | not detected | not detected |
| `supplier.py` | `render_catalog` | 133 | catalog_snapshot, shop, test_supplier | not detected | not detected |
| `supplier_checkout.py` | `class SupplierCheckout` | 10 | none observed | not detected | not detected |
| `supplier_checkout.py` | `SupplierCheckout.__init__` | 11 | reseller, supplier_restock | yes | not detected |
| `supplier_checkout.py` | `SupplierCheckout._intent` | 34 | none observed | yes | not detected |
| `supplier_checkout.py` | `SupplierCheckout.resume_intent` | 53 | live_commerce | not detected | not detected |
| `supplier_checkout.py` | `SupplierCheckout.quote` | 85 | admin_web, live_commerce, test_care, test_order_costs, test_supplier_checkout, warranty_telegram | yes | not detected |
| `supplier_checkout.py` | `SupplierCheckout.precheckout` | 153 | live_commerce, stars, test_admin_web, test_care, test_fulfillment, test_order_export, test_refunds, test_stars, test_supplier_checkout, test_telegram_admin, test_telegram_ui, test_v91_e2e, test_wallet | yes | not detected |
| `supplier_health.py` | `class SupplierHealth` | 39 | none observed | not detected | not detected |
| `supplier_health.py` | `SupplierHealth.__init__` | 47 | reseller, supplier_restock | not detected | not detected |
| `supplier_health.py` | `SupplierHealth._timestamp` | 52 | none observed | not detected | not detected |
| `supplier_health.py` | `SupplierHealth._error_type` | 61 | none observed | not detected | not detected |
| `supplier_health.py` | `SupplierHealth.record_success` | 70 | catalog_snapshot, test_supplier_health, test_supplier_providers | yes | not detected |
| `supplier_health.py` | `SupplierHealth.record_failure` | 91 | catalog_snapshot, test_supplier_health | yes | not detected |
| `supplier_health.py` | `SupplierHealth.snapshot` | 110 | admin_web, supplier_providers, test_admin_web, test_catalog_snapshot, test_shop, test_supplier_health | yes | not detected |
| `supplier_providers.py` | `class CanBoSoSupplierProvider` | 17 | none observed | not detected | not detected |
| `supplier_providers.py` | `CanBoSoSupplierProvider.__init__` | 28 | reseller, supplier_restock | not detected | not detected |
| `supplier_providers.py` | `CanBoSoSupplierProvider.health` | 39 | supplier_registry, test_supplier_providers | not detected | not detected |
| `supplier_providers.py` | `CanBoSoSupplierProvider.offers` | 43 | supplier_registry, test_supplier_providers, test_supplier_registry | not detected | not detected |
| `supplier_providers.py` | `CanBoSoSupplierProvider.purchase` | 59 | supplier_registry, test_supplier_providers | not detected | not detected |
| `supplier_providers.py` | `CanBoSoSupplierProvider.reconcile` | 83 | review_purchase, supplier_registry, test_fulfillment, test_supplier_providers | not detected | not detected |
| `supplier_providers.py` | `class MockSupplierProvider` | 91 | none observed | not detected | not detected |
| `supplier_providers.py` | `MockSupplierProvider.__init__` | 97 | reseller, supplier_restock | yes | not detected |
| `supplier_providers.py` | `MockSupplierProvider.health` | 129 | supplier_registry, test_supplier_providers | not detected | not detected |
| `supplier_providers.py` | `MockSupplierProvider.offers` | 132 | supplier_registry, test_supplier_providers, test_supplier_registry | yes | not detected |
| `supplier_providers.py` | `MockSupplierProvider._reference` | 144 | none observed | not detected | not detected |
| `supplier_providers.py` | `MockSupplierProvider.purchase` | 147 | supplier_registry, test_supplier_providers | yes | not detected |
| `supplier_providers.py` | `MockSupplierProvider.reconcile` | 180 | review_purchase, supplier_registry, test_fulfillment, test_supplier_providers | yes | not detected |
| `supplier_providers.py` | `class InternalInventorySupplierProvider` | 192 | none observed | not detected | not detected |
| `supplier_providers.py` | `InternalInventorySupplierProvider.__init__` | 202 | reseller, supplier_restock | not detected | not detected |
| `supplier_providers.py` | `InternalInventorySupplierProvider.health` | 213 | supplier_registry, test_supplier_providers | yes | not detected |
| `supplier_providers.py` | `InternalInventorySupplierProvider.offers` | 224 | supplier_registry, test_supplier_providers, test_supplier_registry | yes | not detected |
| `supplier_providers.py` | `InternalInventorySupplierProvider.purchase` | 243 | supplier_registry, test_supplier_providers | yes | not detected |
| `supplier_providers.py` | `InternalInventorySupplierProvider.reconcile` | 271 | review_purchase, supplier_registry, test_fulfillment, test_supplier_providers | yes | not detected |
| `supplier_registry.py` | `class SupplierOffer` | 16 | none observed | not detected | not detected |
| `supplier_registry.py` | `class SupplierOutcome` | 27 | none observed | not detected | not detected |
| `supplier_registry.py` | `class SupplierProvider` | 37 | none observed | not detected | not detected |
| `supplier_registry.py` | `SupplierProvider.offers` | 47 | supplier_providers, test_supplier_providers, test_supplier_registry | not detected | not detected |
| `supplier_registry.py` | `SupplierProvider.health` | 48 | supplier_providers, test_supplier_providers | not detected | not detected |
| `supplier_registry.py` | `SupplierProvider.purchase` | 49 | test_supplier_providers | not detected | not detected |
| `supplier_registry.py` | `SupplierProvider.reconcile` | 50 | review_purchase, test_fulfillment, test_supplier_providers | not detected | not detected |
| `supplier_registry.py` | `class SupplierRegistry` | 53 | none observed | not detected | not detected |
| `supplier_registry.py` | `SupplierRegistry.__init__` | 56 | reseller, supplier_restock | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.register` | 85 | care, shop, test_admin_directory, test_admin_web, test_care, test_telegram_admin | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.map_sku` | 96 | test_supplier_registry | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.offers` | 106 | supplier_providers, test_supplier_providers, test_supplier_registry | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.select` | 138 | test_supplier_registry | not detected | not detected |
| `supplier_registry.py` | `SupplierRegistry.plan` | 144 | test_supplier_registry | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.mark_submitted` | 158 | test_supplier_registry | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry._record_outcome` | 175 | none observed | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry._record_provider_failure` | 185 | none observed | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry._provider_call` | 201 | none observed | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry._provider_call.call_provider` | 205 | none observed | not detected | not detected |
| `supplier_registry.py` | `SupplierRegistry._provider_call.extend_lease` | 228 | none observed | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.quarantine_expired_leases` | 257 | test_supplier_registry | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.review_failure` | 277 | test_supplier_registry | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.review_failure.reconcile` | 302 | review_purchase, test_fulfillment, test_supplier_providers | not detected | not detected |
| `supplier_registry.py` | `SupplierRegistry.failover_allowed` | 339 | test_supplier_registry | yes | not detected |
| `supplier_registry.py` | `SupplierRegistry.execute` | 345 | admin_directory, admin_web, bot_locale, care, cart, catalog_snapshot, db_copy, financial_ledger, fulfillment, internal_inventory, order_export, pricing, product_admin, product_categories, product_details, refunds, reseller, restock, schema, shop, stars, supplier_checkout, supplier_health, supplier_providers, supplier_restock, telegram_admin, telegram_ui, test_admin_web, test_bot_locale, test_care, test_db_copy, test_financial_ledger, test_fulfillment, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_refunds, test_reseller, test_restock, test_schema, test_shop, test_stars, test_supplier_checkout, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_admin, test_telegram_ui, test_v91_e2e, test_warranty_attachments, wallet, warranty_attachments | yes | not detected |
| `supplier_restock.py` | `class SupplierRestock` | 8 | none observed | not detected | not detected |
| `supplier_restock.py` | `SupplierRestock.__init__` | 9 | reseller | not detected | not detected |
| `supplier_restock.py` | `SupplierRestock.sql` | 13 | restock | not detected | not detected |
| `supplier_restock.py` | `SupplierRestock.format_event` | 21 | restock, test_restock | yes | not detected |
| `telegram_admin.py` | `translate_admin_reply` | 70 | none observed | not detected | not detected |
| `telegram_admin.py` | `class TelegramAdmin` | 75 | none observed | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin.__init__` | 83 | reseller, supplier_restock | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.reply` | 99 | shop, telegram_ui, test_admin_web, test_care, test_cart, test_telegram_admin | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin._reply` | 118 | none observed | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.valid_identifier` | 354 | none observed | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin.parse_page` | 359 | none observed | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin.customer_rows` | 366 | none observed | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.customer_line` | 381 | none observed | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin.reseller_rows` | 390 | none observed | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.reseller_line` | 403 | none observed | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin.subscriber_rows` | 412 | none observed | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.unsubscribe` | 434 | restock, test_admin_web, test_restock | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.subscriber_line` | 463 | none observed | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin.order_rows` | 468 | none observed | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.order_line` | 504 | none observed | not detected | not detected |
| `telegram_admin.py` | `TelegramAdmin.change` | 542 | none observed | yes | not detected |
| `telegram_admin.py` | `TelegramAdmin.audit` | 561 | none observed | yes | not detected |
| `telegram_ui.py` | `cart_fingerprint` | 13 | test_telegram_ui | not detected | not detected |
| `telegram_ui.py` | `catalog_keyboard` | 21 | shop, test_telegram_ui | not detected | not detected |
| `telegram_ui.py` | `product_screen` | 38 | shop, test_telegram_ui | not detected | not detected |
| `telegram_ui.py` | `cart_screen` | 102 | shop, test_telegram_ui | yes | not detected |
| `telegram_ui.py` | `class TelegramUI` | 183 | none observed | not detected | not detected |
| `telegram_ui.py` | `TelegramUI.__init__` | 184 | reseller, supplier_restock | yes | not detected |
| `telegram_ui.py` | `TelegramUI.claim_checkout` | 218 | test_telegram_ui | yes | not detected |
| `telegram_ui.py` | `TelegramUI.finish_checkout` | 257 | none observed | yes | not detected |
| `telegram_ui.py` | `TelegramUI.handle_callback` | 267 | shop, test_telegram_ui, test_v91_e2e | not detected | not detected |
| `telegram_ui.py` | `TelegramUI.checkout_callback` | 410 | none observed | not detected | not detected |
| `telegram_ui.py` | `TelegramUI.checkout_group_callback` | 470 | none observed | not detected | not detected |
| `telegram_ui.py` | `TelegramUI.callback_quantity` | 529 | none observed | not detected | not detected |
| `telegram_ui.py` | `TelegramUI.callback_error` | 536 | none observed | not detected | not detected |
| `telegram_ui.py` | `TelegramUI.parse_quantity` | 542 | none observed | not detected | not detected |
| `test_admin_directory.py` | `class AdminDirectoryTests` | 10 | none observed | not detected | not detected |
| `test_admin_directory.py` | `AdminDirectoryTests.setUp` | 11 | none observed | not detected | not detected |
| `test_admin_directory.py` | `AdminDirectoryTests.test_customer_list_is_paginated_and_reports_order_and_ticket_counts` | 19 | none observed | not detected | not detected |
| `test_admin_directory.py` | `AdminDirectoryTests.test_numeric_owner_prefix_search_and_exact_detail_are_scoped` | 39 | none observed | not detected | not detected |
| `test_admin_directory.py` | `AdminDirectoryTests.test_customer_detail_contains_only_owned_recent_orders_and_tickets` | 52 | none observed | not detected | not detected |
| `test_admin_directory.py` | `AdminDirectoryTests.test_paging_is_clamped_and_search_filters_are_validated` | 72 | none observed | not detected | not detected |
| `test_admin_directory.py` | `AdminDirectoryTests.test_empty_directory_does_not_create_tables_or_fail` | 89 | none observed | not detected | not detected |
| `test_admin_settings.py` | `class AdminSettingsTests` | 6 | none observed | not detected | not detected |
| `test_admin_settings.py` | `AdminSettingsTests.test_snapshot_defaults_to_safe_off_flags_and_uses_supplied_mode` | 7 | none observed | not detected | not detected |
| `test_admin_settings.py` | `AdminSettingsTests.test_snapshot_converts_only_allowlisted_flags_to_booleans` | 14 | none observed | not detected | not detected |
| `test_admin_settings.py` | `AdminSettingsTests.test_snapshot_never_returns_secrets_paths_or_raw_environment_values` | 26 | none observed | not detected | not detected |
| `test_admin_settings.py` | `AdminSettingsTests.test_unknown_mode_is_not_reflected_to_dashboard` | 49 | none observed | not detected | not detected |
| `test_admin_web.py` | `running_admin` | 21 | none observed | not detected | not detected |
| `test_admin_web.py` | `class AdminTests` | 56 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_english_page_catalog_audit_and_dynamic_text_preservation` | 57 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_admin_language_switch_sets_http_only_cookie_and_translates_payments_ui` | 76 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_warranty_attachment_upload_download_and_audit_are_admin_scoped` | 94 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_admin_order_filters_and_xlsx_export_are_authenticated_and_readable` | 140 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_internal_inventory_admin_imports_encrypted_codes_only_in_mock_mode` | 175 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_internal_inventory_admin_accepts_xlsx_file_upload` | 202 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_internal_inventory_admin_route_is_blocked_outside_mock` | 238 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_mock_delivery_review_route_requires_auth_csrf_and_restored_stock` | 247 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_dashboard_category_markup_applies_to_inventory_and_deletion_clears_rule` | 276 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_payment_page_labels_a_requesting_refund_as_in_progress` | 330 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_dashboard_category_actions_accept_valid_19_digit_ids` | 372 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_operations_reports_only_paid_orders_with_immutable_cost_basis` | 414 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_operations_shows_safe_audit_records_without_freeform_private_values` | 434 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_operations_lists_customers_and_reseller_metadata` | 480 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_operations_reports_snapshot_timestamp_and_active_product_count` | 507 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_operations_shows_review_queue_beyond_recent_orders_without_payloads` | 526 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_all_time_ledger_separates_mock_and_stars_and_pending_refunds` | 558 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_dashboard_charts_keep_currency_and_order_states_separate` | 593 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_dashboard_stock_chart_uses_active_supplier_snapshot_in_live_mode` | 626 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_notification_counts_respect_delivery_state_and_source` | 645 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_entrypoint_opens_the_selected_shop_database` | 675 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_supplier_expense_entry_requires_csrf_evidence_and_is_idempotent` | 690 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_dashboard_routes_categories_and_payment_pages_are_authenticated_and_bounded` | 740 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_live_inventory_and_health_read_only_pages_use_local_snapshot` | 881 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_ticket_management_requires_auth_and_csrf` | 923 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_dashboard_ticket_thread_reply_requires_auth_csrf_and_open_ticket` | 1024 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_reseller_key_management_shows_secrets_once_and_audits_lifecycle` | 1092 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_warranty_notification_review_is_authenticated_audited_and_one_shot` | 1180 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_delivery_review_requires_mode_key_and_needs_review_state` | 1217 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_restock_review_is_authenticated_csrf_protected_and_audited` | 1315 | none observed | yes | not detected |
| `test_admin_web.py` | `AdminTests.test_dashboard_marks_supplier_review_without_showing_payment_identifiers` | 1414 | none observed | not detected | not detected |
| `test_admin_web.py` | `AdminTests.test_inventory_update_triggers_restock_and_preserves_placed_order_price` | 1444 | none observed | not detected | not detected |
| `test_background.py` | `class BackgroundTests` | 8 | none observed | not detected | not detected |
| `test_background.py` | `BackgroundTests.test_blocked_fulfillment_does_not_block_catalog_or_caller` | 9 | none observed | not detected | not detected |
| `test_background.py` | `BackgroundTests.test_blocked_fulfillment_does_not_block_catalog_or_caller.work` | 12 | none observed | not detected | not detected |
| `test_bot_locale.py` | `class PollingFinished` | 19 | none observed | not detected | not detected |
| `test_bot_locale.py` | `message` | 23 | none observed | not detected | not detected |
| `test_bot_locale.py` | `poll` | 34 | none observed | not detected | not detected |
| `test_bot_locale.py` | `poll.telegram` | 38 | none observed | not detected | not detected |
| `test_bot_locale.py` | `labels` | 62 | none observed | not detected | not detected |
| `test_bot_locale.py` | `class CustomerLanguageTests` | 66 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_invalid_category_page_error_is_translated` | 67 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_mock_shop_wires_curated_product_details_into_customer_message` | 77 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_default_selection_and_language_buttons_after_restart` | 91 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_customer_screens_and_commands_use_selected_locale` | 126 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_stars_invoice_and_history_use_selected_locale` | 163 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_main_routes_stars_buy_and_history_to_owner_scoped_invoice_history` | 183 | none observed | yes | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_main_routes_live_purchase_buy_and_history_without_real_network` | 216 | none observed | yes | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_supplier_catalog_keeps_product_names_and_translates_screen` | 253 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_customer_mock_categories_are_bounded_searchable_and_use_category_price` | 263 | none observed | yes | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_customer_canboso_categories_use_local_snapshot_without_provider_fetch` | 293 | none observed | not detected | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_restock_inbox_and_push_use_current_language` | 328 | none observed | yes | not detected |
| `test_bot_locale.py` | `CustomerLanguageTests.test_supplier_restock_push_preserves_read_only_action` | 346 | none observed | not detected | not detected |
| `test_care.py` | `class CustomerCareTests` | 14 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.setUp` | 15 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_account_and_support` | 22 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_faq_and_support_guidance_are_localized_and_match_available_commands` | 32 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_reseller_self_service_application_and_one_time_key_lifecycle` | 39 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_customer_can_reply_to_owned_open_ticket_and_read_thread` | 65 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_dashboard_thread_batch_caps_messages_and_reports_older_count` | 88 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_ticket_migration_preserves_legacy_ticket_rows` | 101 | none observed | yes | not detected |
| `test_care.py` | `CustomerCareTests.test_profile_totals_keep_confirmed_vnd_and_xtr_separate` | 113 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_warranty_requires_delivered_owned_order` | 135 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_warranty_lifecycle_explicit_policy_history_reopen_guard_and_notice_review` | 146 | none observed | yes | not detected |
| `test_care.py` | `CustomerCareTests.test_warranty_lifecycle_explicit_policy_history_reopen_guard_and_notice_review.uncertain` | 169 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_active_warranty_send_cannot_be_reclassified_or_retried` | 182 | none observed | yes | not detected |
| `test_care.py` | `CustomerCareTests.test_active_warranty_send_cannot_be_reclassified_or_retried.blocked_send` | 194 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_expired_warranty_cannot_be_approved` | 219 | none observed | yes | not detected |
| `test_care.py` | `CustomerCareTests.test_new_warranty_report_is_added_to_existing_thread_and_duplicate_is_idempotent` | 233 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_slot_email_request_is_manual_review_only_and_owner_scoped` | 247 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_slot_email_request_is_idempotent_across_locales_and_tracks_new_addresses` | 266 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_concurrent_slot_email_retries_across_locales_are_idempotent` | 308 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_concurrent_slot_email_retries_across_locales_are_idempotent.submit` | 315 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_stars_warranty_requires_delivery_and_correct_owner` | 336 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_warranty_history_filters_before_paging` | 358 | none observed | not detected | not detected |
| `test_care.py` | `CustomerCareTests.test_slot_email_boundary_for_current_catalog` | 379 | none observed | yes | not detected |
| `test_cart.py` | `class CartTests` | 9 | none observed | not detected | not detected |
| `test_cart.py` | `CartTests.test_optional_product_information_is_shown_without_guessing` | 10 | none observed | not detected | not detected |
| `test_cart.py` | `CartTests.test_cart_persists_and_does_not_leak_across_users_or_catalogs` | 25 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `class SnapshotTests` | 13 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.setUp` | 14 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.test_stable_id_and_older_sync_cannot_overwrite` | 21 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.test_read_rejects_category_ids_outside_signed_sqlite_range` | 34 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.test_outage_uses_marked_snapshot_and_short_cache` | 39 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.test_live_commerce_refresh_records_success_through_catalog_snapshot` | 55 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.test_category_catalog_uses_cached_assignments_and_category_markup` | 70 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.test_category_page_handles_only_inactive_supplier_assignments` | 103 | none observed | not detected | not detected |
| `test_catalog_snapshot.py` | `SnapshotTests.test_canboso_category_page_searches_sku_and_name_in_cached_snapshot` | 117 | none observed | not detected | not detected |
| `test_catalog_ui.py` | `class CatalogNavigationTests` | 11 | none observed | not detected | not detected |
| `test_catalog_ui.py` | `CatalogNavigationTests.test_parse_search_category_and_validate` | 12 | none observed | not detected | not detected |
| `test_catalog_ui.py` | `CatalogNavigationTests.test_bwd_category_ids_are_strict_and_commands_are_listed` | 23 | none observed | not detected | not detected |
| `test_catalog_ui.py` | `CatalogNavigationTests.test_render_category_page_uses_bounded_rows_and_read_only_copy` | 37 | none observed | not detected | not detected |
| `test_catalog_ui.py` | `CatalogNavigationTests.test_catalog_filters_by_supplier_type_before_paging` | 60 | none observed | not detected | not detected |
| `test_db_copy.py` | `class DatabaseCopyTests` | 11 | none observed | not detected | not detected |
| `test_db_copy.py` | `DatabaseCopyTests.test_backup_wal_and_restore_to_new_file` | 12 | none observed | not detected | not detected |
| `test_db_copy.py` | `DatabaseCopyTests.test_invalid_input_does_not_publish` | 28 | none observed | not detected | not detected |
| `test_docker_config.py` | `runtime_modules` | 9 | none observed | not detected | not detected |
| `test_docker_config.py` | `class DockerConfigTests` | 29 | none observed | not detected | not detected |
| `test_docker_config.py` | `DockerConfigTests.test_docker_image_copies_all_modules_imported_by_bot_entrypoint` | 30 | none observed | not detected | not detected |
| `test_docker_config.py` | `DockerConfigTests.test_compose_defines_a_bot_image_from_the_project_dockerfile` | 42 | none observed | not detected | not detected |
| `test_financial_ledger.py` | `class FinancialLedgerTests` | 11 | none observed | not detected | not detected |
| `test_financial_ledger.py` | `FinancialLedgerTests.setUp` | 12 | none observed | not detected | not detected |
| `test_financial_ledger.py` | `FinancialLedgerTests.tearDown` | 19 | none observed | not detected | not detected |
| `test_financial_ledger.py` | `FinancialLedgerTests.test_event_recording_is_idempotent_and_currency_isolated` | 22 | none observed | not detected | not detected |
| `test_financial_ledger.py` | `FinancialLedgerTests.test_mock_payment_is_written_atomically_to_ledger_once` | 37 | none observed | yes | not detected |
| `test_financial_ledger.py` | `FinancialLedgerTests.test_replay_with_different_financial_facts_is_rejected` | 44 | none observed | not detected | not detected |
| `test_financial_ledger.py` | `FinancialLedgerTests.test_balance_adjustment_requires_actor_and_evidence` | 51 | none observed | not detected | not detected |
| `test_financial_ledger.py` | `FinancialLedgerTests.test_database_triggers_reject_update_and_delete` | 62 | none observed | yes | not detected |
| `test_fulfillment.py` | `class FulfillmentTests` | 12 | none observed | not detected | not detected |
| `test_fulfillment.py` | `FulfillmentTests.setUp` | 13 | none observed | not detected | not detected |
| `test_fulfillment.py` | `FulfillmentTests.test_verified_payment_connects_purchase_to_delivery` | 27 | none observed | not detected | not detected |
| `test_fulfillment.py` | `FulfillmentTests.test_unknown_or_interrupted_purchase_is_not_replayed` | 46 | none observed | not detected | not detected |
| `test_fulfillment.py` | `FulfillmentTests.test_unknown_or_interrupted_purchase_is_not_replayed.unknown` | 51 | none observed | not detected | not detected |
| `test_fulfillment.py` | `FulfillmentTests.test_abandoned_purchasing_job_moves_to_review_without_purchase_retry` | 63 | none observed | yes | not detected |
| `test_fulfillment.py` | `FulfillmentTests.test_recent_purchasing_job_is_not_treated_as_abandoned` | 86 | none observed | yes | not detected |
| `test_fulfillment.py` | `FulfillmentTests.test_migration_marks_legacy_purchasing_jobs_for_safe_review` | 108 | none observed | yes | not detected |
| `test_fulfillment.py` | `FulfillmentTests.test_known_purchase_reconciliation_does_not_enqueue_delivery` | 152 | none observed | not detected | not detected |
| `test_internal_inventory.py` | `class InternalInventoryTests` | 16 | none observed | not detected | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.setUp` | 17 | none observed | not detected | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_import_encrypts_and_delivery_is_one_time_across_retries` | 26 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_concurrent_delivery_replays_return_same_order_result` | 51 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_duplicate_import_and_unmapped_stock_are_rejected` | 63 | none observed | not detected | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_csv_and_xlsx_import_are_static_text_only_and_deduplicated` | 72 | none observed | not detected | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_batches_expire_and_manual_adjustments_are_audited` | 95 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_v1_inventory_migration_preserves_encrypted_items` | 118 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_insufficient_inventory_does_not_partially_allocate` | 158 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_missing_or_wrong_key_never_falls_back_to_synthetic_delivery` | 175 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_wrong_key_quarantines_order_and_worker_continues_with_next_order` | 206 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_oversized_rendered_delivery_is_rejected_before_mock_payment` | 226 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_utf16_delivery_limit_handles_non_bmp_characters` | 243 | none observed | yes | not detected |
| `test_internal_inventory.py` | `InternalInventoryTests.test_review_retry_requires_complete_available_stock_and_requeues_atomically` | 254 | none observed | not detected | not detected |
| `test_order_costs.py` | `class OrderCostSnapshotTests` | 10 | none observed | not detected | not detected |
| `test_order_costs.py` | `OrderCostSnapshotTests.test_snapshots_new_order_cost_and_does_not_guess_legacy_cost` | 11 | none observed | yes | not detected |
| `test_order_costs.py` | `OrderCostSnapshotTests.test_trigger_captures_supplier_quote_product_cost` | 41 | none observed | yes | not detected |
| `test_order_export.py` | `telegram_responses` | 25 | none observed | not detected | not detected |
| `test_order_export.py` | `telegram_responses.telegram` | 35 | none observed | not detected | not detected |
| `test_order_export.py` | `multipart_parts` | 65 | none observed | not detected | not detected |
| `test_order_export.py` | `csv_rows` | 72 | none observed | not detected | not detected |
| `test_order_export.py` | `class OrderExportTests` | 76 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_self_service_reseller_key_reply_is_protected_content` | 77 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_order_creation_timestamp_migration_preserves_legacy_rows` | 92 | none observed | yes | not detected |
| `test_order_export.py` | `OrderExportTests.test_customer_export_filters_are_owner_scoped_and_date_status_product_checked` | 129 | none observed | yes | not detected |
| `test_order_export.py` | `OrderExportTests.test_admin_xlsx_includes_owner_and_only_exports_filtered_rows` | 150 | none observed | yes | not detected |
| `test_order_export.py` | `OrderExportTests.test_admin_csv_escapes_formula_like_product_names` | 171 | none observed | yes | not detected |
| `test_order_export.py` | `OrderExportTests.test_customer_xlsx_command_exports_owned_workbook_and_multipart_type` | 181 | none observed | yes | not detected |
| `test_order_export.py` | `OrderExportTests.test_xlsx_multipart_has_real_xlsx_content_type_and_filename` | 204 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_xlsx_is_readable_typed_summarized_and_formula_safe` | 212 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_export_is_owned_and_multipart_document_preserves_utf8` | 241 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_telegram_export_threshold_and_headers_in_checkout_modes` | 265 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_detail_uses_owner_and_chat_boundary_and_omits_mock_delivery` | 309 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_stars_detail_does_not_show_charge_or_delivery_body` | 333 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_read_only_disables_export_even_with_enough_orders` | 353 | none observed | not detected | not detected |
| `test_order_export.py` | `OrderExportTests.test_live_detail_uses_customer_facing_catalog_id` | 366 | none observed | yes | not detected |
| `test_order_export.py` | `OrderExportTests.test_export_preserves_the_10000_order_limit` | 385 | none observed | yes | not detected |
| `test_pricing.py` | `class PricingTests` | 11 | none observed | not detected | not detected |
| `test_pricing.py` | `PricingTests.setUp` | 12 | none observed | not detected | not detected |
| `test_pricing.py` | `PricingTests.test_category_rule_is_between_sku_and_kind_precedence` | 19 | none observed | not detected | not detected |
| `test_pricing.py` | `PricingTests.test_category_rule_is_available_through_an_existing_transaction` | 39 | none observed | not detected | not detected |
| `test_pricing.py` | `PricingTests.test_invalid_category_scope_and_lookup_id_are_rejected` | 49 | none observed | not detected | not detected |
| `test_pricing.py` | `PricingTests.test_v1_rules_and_history_survive_schema_upgrade` | 58 | none observed | yes | not detected |
| `test_pricing.py` | `PricingTests.test_failed_v1_upgrade_rolls_back_without_losing_existing_rules` | 81 | none observed | yes | not detected |
| `test_pricing.py` | `PricingTests._replace_pricing_schema_with_v1` | 101 | none observed | yes | not detected |
| `test_product_categories.py` | `class ProductCategoriesTests` | 11 | none observed | not detected | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.setUp` | 12 | none observed | not detected | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_create_rename_delete_and_category_counts` | 19 | none observed | not detected | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_delete_clears_active_category_price_and_future_ids_are_not_reused` | 32 | none observed | yes | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_category_filter_counts_only_requested_catalog_and_exists_is_safe` | 58 | none observed | not detected | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_customer_category_pages_are_bounded_searchable_and_hide_inactive_supplier_skus` | 81 | none observed | yes | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_names_are_casefold_unique_and_assignments_can_move_or_clear` | 134 | none observed | not detected | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_supplier_mapping_is_bwd_owned_and_retained_when_snapshot_product_is_absent` | 150 | none observed | yes | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_missing_category_is_rejected_and_invalid_values_are_rejected` | 164 | none observed | not detected | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_schema_is_versioned_and_survives_reopening` | 180 | none observed | yes | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_v1_migration_preserves_category_ids_and_assignments` | 191 | none observed | yes | not detected |
| `test_product_categories.py` | `ProductCategoriesTests.test_category_id_rejects_values_outside_sqlite_integer_range` | 228 | none observed | not detected | not detected |
| `test_product_details.py` | `class ProductDetailsTests` | 10 | none observed | not detected | not detected |
| `test_product_details.py` | `ProductDetailsTests.test_metadata_persists_and_isolated_by_catalog_and_product` | 11 | none observed | yes | not detected |
| `test_product_details.py` | `ProductDetailsTests.test_supplier_metadata_can_be_overlaid_by_stable_sku_and_cleared` | 33 | none observed | not detected | not detected |
| `test_product_details.py` | `ProductDetailsTests.test_rejects_unknown_namespace_invalid_key_and_oversized_text` | 44 | none observed | not detected | not detected |
| `test_purchase.py` | `class PurchaseTests` | 9 | none observed | not detected | not detected |
| `test_purchase.py` | `PurchaseTests.setUp` | 10 | none observed | not detected | not detected |
| `test_purchase.py` | `PurchaseTests.test_disabled_default_never_reaches_network` | 21 | none observed | not detected | not detected |
| `test_purchase.py` | `PurchaseTests.test_documented_request_and_response` | 26 | none observed | not detected | not detected |
| `test_purchase.py` | `PurchaseTests.test_timeout_and_mismatched_response_fail_closed` | 38 | none observed | not detected | not detected |
| `test_purchase.py` | `PurchaseTests.test_exact_lookup_uses_read_only_header` | 50 | none observed | not detected | not detected |
| `test_refunds.py` | `class RefundTests` | 12 | none observed | not detected | not detected |
| `test_refunds.py` | `RefundTests.setUp` | 13 | none observed | not detected | not detected |
| `test_refunds.py` | `RefundTests.test_refund_blocks_purchase_and_does_not_repeat` | 29 | none observed | not detected | not detected |
| `test_refunds.py` | `RefundTests.test_unknown_refund_holds_order` | 42 | none observed | not detected | not detected |
| `test_refunds.py` | `RefundTests.test_prepared_delivery_blocks_refund` | 49 | none observed | not detected | not detected |
| `test_refunds.py` | `RefundTests.test_confirmed_event_resolves_timeout` | 56 | none observed | yes | not detected |
| `test_refunds.py` | `RefundTests.test_external_refund_blocks_ready_delivery` | 74 | none observed | yes | not detected |
| `test_reseller.py` | `class ResellerTests` | 17 | none observed | not detected | not detected |
| `test_reseller.py` | `ResellerTests.setUp` | 18 | none observed | not detected | not detected |
| `test_reseller.py` | `ResellerTests.test_idempotency_and_ownership` | 26 | none observed | not detected | not detected |
| `test_reseller.py` | `ResellerTests.test_http_auth_rate_limit_and_revoke` | 40 | none observed | yes | not detected |
| `test_reseller.py` | `ResellerTests.test_rotation_preserves_orders_and_limit` | 86 | none observed | not detected | not detected |
| `test_reseller.py` | `ResellerTests.test_self_service_profile_approval_key_scopes_expiry_rotate_and_revoke` | 99 | none observed | yes | not detected |
| `test_reseller.py` | `ResellerTests.test_expired_or_suspended_self_service_key_is_rejected` | 124 | none observed | yes | not detected |
| `test_reseller.py` | `ResellerTests.test_legacy_keys_receive_grace_expiry_and_missing_expiry_fails_closed` | 141 | none observed | yes | not detected |
| `test_reseller.py` | `ResellerTests.test_products_returns_deterministic_sql_pages_without_loading_full_catalog` | 158 | none observed | yes | not detected |
| `test_reseller.py` | `ResellerTests.test_mock_confirmation_owner_price_and_concurrent_replay` | 176 | none observed | not detected | not detected |
| `test_restock.py` | `class RestockTests` | 10 | none observed | not detected | not detected |
| `test_restock.py` | `RestockTests.setUp` | 11 | none observed | not detected | not detected |
| `test_restock.py` | `RestockTests.stock` | 18 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_only_stock_increases_create_events_for_subscribers` | 22 | none observed | not detected | not detected |
| `test_restock.py` | `RestockTests.test_mock_restock_notice_uses_assigned_category_markup` | 36 | none observed | not detected | not detected |
| `test_restock.py` | `RestockTests.test_inbox_survives_restart_and_only_owner_can_ack` | 47 | none observed | not detected | not detected |
| `test_restock.py` | `RestockTests.test_stock_rollback_rolls_back_notification` | 59 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_push_skips_unsubscribed_and_does_not_duplicate_after_restart` | 68 | none observed | not detected | not detected |
| `test_restock.py` | `RestockTests.test_private_restock_button_creates_one_mock_order` | 84 | none observed | not detected | not detected |
| `test_restock.py` | `RestockTests.test_push_timeout_requires_review` | 117 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_abandoned_push_moves_to_review_and_can_be_safely_resolved` | 130 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_delivery_retry_requires_an_active_subscription` | 158 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_old_sending_rows_are_migrated_to_review_without_resend` | 176 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_legacy_processing_callback_with_order_is_not_replayed_after_migration` | 196 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_interrupted_mock_button_resumes_same_order_after_restart` | 230 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_interrupted_stars_button_resumes_same_invoice_after_restart` | 260 | none observed | yes | not detected |
| `test_restock.py` | `RestockTests.test_supplier_snapshot_generates_separate_opt_in_events` | 296 | none observed | not detected | not detected |
| `test_schema.py` | `class MigrationTests` | 10 | none observed | not detected | not detected |
| `test_schema.py` | `MigrationTests.test_upgrade_and_rollback` | 11 | none observed | yes | not detected |
| `test_schema.py` | `MigrationTests.test_existing_restock_tables_are_adopted_without_dropping_data` | 29 | none observed | yes | not detected |
| `test_shop.py` | `class ShopTests` | 13 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.setUp` | 14 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.add_products` | 20 | none observed | yes | not detected |
| `test_shop.py` | `ShopTests.test_pricing` | 27 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_mock_category_markup_applies_to_display_and_checkout_then_unassigns_cleanly` | 31 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_empty_mock_category_page_is_rendered` | 46 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_payment_and_ownership` | 55 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_checkout_idempotency_reuses_owner_scoped_order_and_rejects_mismatch` | 66 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_group_checkout_is_idempotent_owner_scoped_and_delivers_each_child_once` | 78 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_group_mixed_stock_failure_does_not_create_or_partially_charge` | 101 | none observed | yes | not detected |
| `test_shop.py` | `ShopTests.test_group_idempotency_key_cannot_be_reused_for_a_different_snapshot` | 119 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_group_checkout_rejects_price_change_from_displayed_snapshot` | 125 | none observed | yes | not detected |
| `test_shop.py` | `ShopTests.test_group_child_cannot_be_paid_individually_before_atomic_group_confirmation` | 135 | none observed | yes | not detected |
| `test_shop.py` | `ShopTests.test_group_checkout_replays_and_mock_payment_is_atomic` | 150 | none observed | yes | not detected |
| `test_shop.py` | `ShopTests.test_group_checkout_stock_failure_creates_no_partial_children` | 175 | none observed | yes | not detected |
| `test_shop.py` | `ShopTests.test_competing_orders` | 186 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_mock_payment_survives_worker_restart` | 195 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_order_history_paginates_by_owner` | 210 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_live_read_only_background_refresh_records_catalog_health` | 218 | none observed | not detected | not detected |
| `test_shop.py` | `class ShopTests.test_live_read_only_background_refresh_records_catalog_health.StopBackground` | 227 | none observed | not detected | not detected |
| `test_shop.py` | `ShopTests.test_live_read_only_background_refresh_records_catalog_health.stop_after_catalog_refresh` | 231 | none observed | not detected | not detected |
| `test_stars.py` | `class StarsTests` | 9 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.setUp` | 10 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.test_validate_and_enqueue_once` | 23 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.test_transport_timeout_is_not_retried` | 41 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.test_transport_timeout_is_not_retried.timeout` | 46 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.test_stale_sending_job_after_worker_crash_is_exposed_for_manual_review` | 52 | none observed | yes | not detected |
| `test_stars.py` | `StarsTests.test_telegram_update_routes` | 73 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.test_precheckout_rejection_uses_customer_language` | 85 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.test_delivery_is_encrypted_and_wrong_key_cannot_send` | 95 | none observed | yes | not detected |
| `test_stars.py` | `StarsTests.test_history_is_owner_scoped_and_review_allows_explicit_retry` | 112 | none observed | not detected | not detected |
| `test_stars.py` | `StarsTests.test_history_is_owner_scoped_and_review_allows_explicit_retry.failure` | 119 | none observed | not detected | not detected |
| `test_stars_sandbox.py` | `class SandboxTests` | 10 | none observed | not detected | not detected |
| `test_stars_sandbox.py` | `SandboxTests.test_checkout_payment_and_delivery_through_updates` | 11 | none observed | not detected | not detected |
| `test_supplier.py` | `class CatalogTests` | 10 | none observed | not detected | not detected |
| `test_supplier.py` | `CatalogTests.setUp` | 11 | none observed | not detected | not detected |
| `test_supplier.py` | `CatalogTests.test_vnd_and_unknown_stock` | 19 | none observed | not detected | not detected |
| `test_supplier.py` | `CatalogTests.test_duplicate_and_wrong_currency` | 25 | none observed | not detected | not detected |
| `test_supplier.py` | `CatalogTests.test_paging` | 34 | none observed | not detected | not detected |
| `test_supplier.py` | `CatalogTests.test_documented_balance_schema_and_transport` | 39 | none observed | not detected | not detected |
| `test_supplier.py` | `CatalogTests.test_balance_parser_rejects_untrusted_or_incomplete_shapes` | 60 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `class SupplierCheckoutTests` | 16 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.setUp` | 17 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.event` | 29 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.test_snapshot_to_stars_and_supplier_worker` | 35 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.test_price_change_and_stock_drop_reject_existing_quote` | 45 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.test_live_telegram_route_with_mock_transports` | 52 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.test_live_refund_route_uses_allowlisted_admin` | 85 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.test_supplier_restock_button_creates_live_invoice_only_in_checkout_mode` | 116 | none observed | yes | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.test_price_rules_match_catalog_checkout_and_existing_quote` | 156 | none observed | not detected | not detected |
| `test_supplier_checkout.py` | `SupplierCheckoutTests.test_category_price_is_quoted_and_revalidated_before_payment` | 168 | none observed | not detected | not detected |
| `test_supplier_health.py` | `class SupplierHealthTests` | 11 | none observed | not detected | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.setUp` | 12 | none observed | not detected | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_no_history_is_unknown` | 19 | none observed | not detected | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_recent_success_is_fresh` | 27 | none observed | not detected | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_success_older_than_max_age_is_stale` | 36 | none observed | not detected | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_failed_attempt_preserves_success_and_does_not_store_message` | 40 | none observed | yes | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_state_persists_when_database_is_reopened` | 59 | none observed | not detected | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_versioned_schema_is_registered` | 71 | none observed | yes | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_migration_preserves_v1_attempts_and_last_success` | 78 | none observed | yes | not detected |
| `test_supplier_health.py` | `SupplierHealthTests.test_older_completion_cannot_replace_newer_attempt_and_state_stays_bounded` | 103 | none observed | yes | not detected |
| `test_supplier_providers.py` | `class FakePurchaseAdapter` | 21 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `FakePurchaseAdapter.__init__` | 22 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `FakePurchaseAdapter.buy` | 27 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `class SupplierProviderTests` | 34 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.setUp` | 35 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.tearDown` | 40 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_canboso_adapter_only_exposes_fresh_account_offers` | 43 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_canboso_purchase_persists_credentials_through_sink_without_exposing_them` | 65 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_canboso_missing_sink_and_unavailable_reconciliation_never_claim_terminal_failure` | 85 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_canboso_pending_result_stays_unknown` | 95 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_mock_provider_idempotency_is_durable_and_stock_is_not_double_decremented` | 108 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_mock_provider_idempotency_is_durable_and_stock_is_not_double_decremented.buy` | 118 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_mock_provider_records_terminal_local_stock_rejection` | 129 | none observed | not detected | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests._configured_internal_inventory` | 141 | none observed | yes | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_internal_inventory_provider_requires_payment_and_allocates_once` | 149 | none observed | yes | not detected |
| `test_supplier_providers.py` | `SupplierProviderTests.test_internal_inventory_unknown_outcome_does_not_enable_failover` | 174 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `class FakeSupplier` | 13 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `FakeSupplier.__init__` | 16 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `FakeSupplier.offers` | 29 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `FakeSupplier.health` | 33 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `FakeSupplier.purchase` | 36 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `FakeSupplier.reconcile` | 51 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `class SupplierRegistryTests` | 57 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.setUp` | 58 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.tearDown` | 68 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_multiple_sources_compare_health_stock_capability_and_priority` | 71 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_no_failover_after_unknown_outcome_but_definitive_failure_can_be_reviewed` | 81 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_ambiguous_provider_exception_quarantines_and_never_submits_to_another` | 99 | none observed | yes | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_typed_provider_failure_is_persisted_before_failover` | 123 | none observed | yes | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_malformed_non_boolean_terminal_claim_cannot_authorize_failover` | 139 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_manual_review_cannot_authorize_failover_while_provider_call_is_active` | 148 | none observed | yes | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_manual_review_cannot_authorize_failover_while_provider_call_is_active.execute` | 155 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_expired_process_lease_quarantines_before_operator_failure_review` | 189 | none observed | yes | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_stale_lease_during_active_call_still_requires_supplier_reconciliation` | 209 | none observed | yes | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests._execute_quietly` | 234 | none observed | not detected | not detected |
| `test_supplier_registry.py` | `SupplierRegistryTests.test_cross_registry_reconciliation_requires_terminal_fence` | 240 | none observed | yes | not detected |
| `test_telegram_admin.py` | `class AdminTelegramTests` | 12 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_english_admin_covers_warranty_and_reply_success_messages` | 13 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_reply_uses_selected_language_and_preserves_untranslated_user_values` | 33 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_markup_supports_only_existing_bwd_categories` | 52 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_markup_cleans_rule_if_category_is_deleted_during_write` | 90 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_customer_reports_are_allowlisted_paged_and_scoped` | 129 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_reseller_report_shows_metadata_without_key_material` | 154 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_restock_subscribers_report_separate_sources_without_secrets` | 174 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_operational_lists_paginate_and_handle_missing_optional_tables` | 195 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_can_unsubscribe_customer_and_cancel_pending_restock_notices` | 212 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_order_report_is_allowlisted_and_handles_mock_only_schema` | 237 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_order_report_summarizes_stars_without_sensitive_fields` | 263 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_warranty_followup_visible_to_customer` | 297 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_can_reply_to_open_ticket_and_closed_ticket_rejects_messages` | 328 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_admin_reply_and_audit_are_atomic_when_audit_insert_fails` | 355 | none observed | yes | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_ticket_conversation_view_is_capped_to_latest_five_messages` | 380 | none observed | not detected | not detected |
| `test_telegram_admin.py` | `AdminTelegramTests.test_allowlist_ticket_and_stock_with_audit` | 399 | none observed | yes | not detected |
| `test_telegram_ui.py` | `class TelegramInlineUITests` | 12 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.setUp` | 13 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.query` | 26 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_catalog_keyboard_uses_same_page_size_and_only_ids` | 32 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_product_screen_shows_only_curated_optional_information` | 43 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_cart_screen_renders_per_item_controls_and_read_only_view_is_static` | 58 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_multi_item_cart_has_snapshot_bound_group_checkout_button` | 85 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_group_callback_replay_creates_one_group_and_binds_cart_snapshot` | 100 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_stars_group_sends_sequential_child_invoices_and_resumes_unpaid_child` | 131 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_mock_product_quantity_and_checkout_replay_create_one_order` | 192 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_product_buy_uses_quantity_shown_on_its_own_screen` | 220 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_same_screen_allows_a_new_quantity_but_replays_each_quantity_once` | 235 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_interrupted_mock_checkout_resumes_same_order_after_restart` | 250 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_recent_inline_checkout_remains_claimed_until_stale_threshold` | 281 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_interrupted_stars_checkout_resends_same_invoice_after_restart` | 290 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_interrupted_live_checkout_does_not_resume_expired_catalog_quote` | 319 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_interrupted_live_checkout_does_not_resume_changed_supplier_price` | 360 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_legacy_processing_checkout_is_not_replayed_after_migration` | 396 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_stars_test_product_button_creates_invoice_and_dedupes_screen` | 414 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_invoice_send_timeout_can_retry_same_intent_without_another_order` | 432 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_invoice_send_timeout_can_retry_same_intent_without_another_order.first_send` | 439 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_live_purchase_uses_existing_supplier_quote_and_never_calls_supplier_inline` | 454 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_group_callback_is_rejected_and_read_only_does_not_checkout` | 479 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_stale_supplier_snapshot_rejects_inline_invoice` | 502 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_unsupported_supplier_kind_and_empty_mock_stock_have_no_checkout` | 520 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_stars_test_screen_clamps_saved_quantity_to_checkout_limit` | 549 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_cart_callbacks_adjust_remove_and_reject_read_only_or_other_owner` | 556 | none observed | not detected | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_cart_mock_buy_and_callback_replay_create_one_order` | 586 | none observed | yes | not detected |
| `test_telegram_ui.py` | `TelegramInlineUITests.test_cart_stars_invoice_replay_is_idempotent_and_stock_is_checked` | 603 | none observed | yes | not detected |
| `test_v91_e2e.py` | `class V91EndToEndTests` | 17 | none observed | not detected | not detected |
| `test_v91_e2e.py` | `V91EndToEndTests.setUp` | 18 | none observed | not detected | not detected |
| `test_v91_e2e.py` | `V91EndToEndTests.test_customer_callback_mock_delivery_order_history_and_warranty` | 25 | none observed | not detected | not detected |
| `test_v91_e2e.py` | `V91EndToEndTests.test_reseller_admin_payment_review_and_restart_recovery` | 64 | none observed | yes | not detected |
| `test_wallet.py` | `class WalletTests` | 12 | none observed | not detected | not detected |
| `test_wallet.py` | `WalletTests.test_history_is_mode_and_owner_scoped` | 13 | none observed | not detected | not detected |
| `test_warranty_attachments.py` | `class WarrantyAttachmentTests` | 12 | none observed | not detected | not detected |
| `test_warranty_attachments.py` | `WarrantyAttachmentTests.setUp` | 13 | none observed | not detected | not detected |
| `test_warranty_attachments.py` | `WarrantyAttachmentTests.tearDown` | 24 | none observed | not detected | not detected |
| `test_warranty_attachments.py` | `WarrantyAttachmentTests.test_encrypted_owner_scoped_deduplicated_and_audited_lifecycle` | 27 | none observed | yes | not detected |
| `test_warranty_attachments.py` | `WarrantyAttachmentTests.test_file_policy_rejects_path_mime_signature_size_and_bad_key` | 67 | none observed | not detected | not detected |
| `test_warranty_attachments.py` | `WarrantyAttachmentTests.test_attachment_limit_and_tampered_ciphertext_fail_closed` | 80 | none observed | yes | not detected |
| `test_warranty_telegram.py` | `class _Response` | 12 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `_Response.__init__` | 13 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `_Response.__enter__` | 16 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `_Response.__exit__` | 19 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `_Response.read` | 22 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `class TelegramWarrantyIngressTests` | 26 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.setUp` | 27 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.tearDown` | 38 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.test_explicit_caption_downloads_once_and_is_idempotent` | 41 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.test_explicit_caption_downloads_once_and_is_idempotent.lookup` | 45 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.test_explicit_caption_downloads_once_and_is_idempotent.download` | 49 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.test_unrequested_or_foreign_ticket_media_is_not_stored` | 65 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.test_rejects_oversize_before_download_and_rejects_bad_file_signature` | 78 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.test_file_download_bounds_response_and_rejects_unsafe_path` | 104 | none observed | not detected | not detected |
| `test_warranty_telegram.py` | `TelegramWarrantyIngressTests.test_file_download_bounds_response_and_rejects_unsafe_path.opener` | 107 | none observed | not detected | not detected |
| `wallet.py` | `wallet_reply` | 7 | shop, test_wallet | yes | not detected |
| `warranty_attachments.py` | `class WarrantyAttachments` | 13 | none observed | not detected | not detected |
| `warranty_attachments.py` | `WarrantyAttachments.__init__` | 23 | reseller, supplier_restock | yes | not detected |
| `warranty_attachments.py` | `WarrantyAttachments.validate_file` | 59 | none observed | not detected | not detected |
| `warranty_attachments.py` | `WarrantyAttachments._aad` | 80 | none observed | not detected | not detected |
| `warranty_attachments.py` | `WarrantyAttachments.add` | 83 | admin_web, care, internal_inventory, shop, supplier, supplier_registry, test_admin_web, test_docker_config, test_internal_inventory, test_supplier_providers, test_warranty_attachments, warranty_telegram | yes | not detected |
| `warranty_attachments.py` | `WarrantyAttachments.list_for_owner` | 126 | admin_web, test_admin_web, test_warranty_attachments, test_warranty_telegram | yes | not detected |
| `warranty_attachments.py` | `WarrantyAttachments.read_admin` | 135 | admin_web, test_warranty_attachments | yes | not detected |
| `warranty_attachments.py` | `WarrantyAttachments.delete_admin` | 157 | test_warranty_attachments | yes | not detected |
| `warranty_telegram.py` | `class _TelegramOnlyRedirects` | 11 | none observed | not detected | not detected |
| `warranty_telegram.py` | `_TelegramOnlyRedirects.redirect_request` | 14 | none observed | not detected | not detected |
| `warranty_telegram.py` | `download_telegram_file` | 21 | shop, test_warranty_telegram | not detected | not detected |
| `warranty_telegram.py` | `_media` | 40 | none observed | not detected | not detected |
| `warranty_telegram.py` | `ingest_warranty_message` | 69 | shop, test_warranty_telegram | not detected | not detected |
| `worker.py` | `main` | 8 | admin_web, db_copy, reseller, review_delivery, review_purchase, shop, test_admin_directory, test_admin_settings, test_admin_web, test_bot_locale, test_financial_ledger, test_internal_inventory, test_order_costs, test_order_export, test_pricing, test_product_categories, test_product_details, test_shop, test_supplier_health, test_supplier_providers, test_supplier_registry, test_telegram_ui, test_warranty_attachments, test_warranty_telegram | not detected | yes |

## Runtime path comparison by boundary

| Boundary | Entrypoint → runtime path | Persistence/config | Proof limits / reference comparison |
|---|---|---|---|
| Customer Telegram | `shop.main` → `Shop` + `TelegramUI`/`CustomerCare`/`Restock` → `sendMessage`/`sendDocument` via injected Telegram transport | SQLite; `SHOP_MODE`, DB path, bot credentials; command/callback dispatch | Unit/update fakes prove local routing only; no live bot or reference-bot action performed. See `FEATURE_MATRIX.md`. |
| Catalog/supplier | mode wiring → `supplier.fetch_products` → `parse_products` → `CatalogSnapshot` → `SupplierCheckout` → `CanBoSoPurchase.buy` → `Fulfillment` | SQLite snapshots/quotes/jobs; CanBoSo key; current account/VND subset | API 2.3.0 has four operations and three product types; BWD parser/purchase coverage is narrower. See `API_PARITY.md`. |
| Internal inventory | MOCK admin import → `InternalInventory.add` → payment `reserve` → `Shop.fulfill_mock` → `allocate` → Telegram delivery | encrypted SQLite payloads, separate 32-byte key, audit/admin routes | Runtime only in MOCK; TXT/manual text path; no live product mapping. See gap report. |
| Stars/refunds | `LiveCommerce`/`Stars` → invoice/update handlers → idempotent payment record → durable job → fulfillment/refund review | SQLite per-order invoice/job/refund tables | Sandbox/fake tests; no actual Stars charge/delivery. Existing one-order/one-invoice model. |
| Web dashboard | `admin_web.main` → loopback `ThreadingHTTPServer` → authenticated GET / CSRF POST routes | same SQLite components; `ADMIN_PASSWORD`, localhost | HTTP route tests; no deployed browser workflow. Export route is separately authenticated and uses the same filter/export core. |
| Reseller API | `reseller.main` → loopback MOCK server → bearer key auth → order/catalog/idempotency handlers | hashed operator-issued keys + SQLite mock orders | No self-service application/approval, live payment or public deployment. |
| Background jobs | `background.background` → bounded worker/refresh/notification loops; mock worker CLI only | SQLite jobs/inbox states; mode flags | A process restart is covered by local tests, not service supervision/distributed locking. |

## Reachability interpretation

The table's static callers are name-based and can overcount same-name symbols or miss dynamic/imported call paths. `main` functions and handlers routed by string/callback tables are reachable even when no direct AST call name is found. 'none observed' is a review candidate only, not a claim that code is dead. Production module responsibilities and focused tests are cross-referenced in `SOURCE_INVENTORY.md`, `FEATURE_MATRIX.md`, and `TEST_RESULTS.md`.
