"""Generate the fixed V9.1 leaf register and transparent scope counts."""
import csv
from pathlib import Path

OUT = Path(__file__).with_name("V9.1_REQUIREMENTS.tsv")

# These leaves have complete, relevant offline/mock acceptance coverage in the
# current regression suite. This is not a live or proprietary-reference parity mark.
OFFLINE_VERIFIED = {
    "V91-02.01", "V91-02.02", "V91-03.01", "V91-03.02", "V91-04.02",
    "V91-06.01", "V91-07.01", "V91-07.02", "V91-08.01", "V91-10.01",
    "V91-11.01", "V91-11.02", "V91-14.01", "V91-14.02", "V91-16.01", "V91-17.01",
    "V91-13.01", "V91-13.02", "V91-15.01", "V91-15.02", "V91-17.02", "V91-18.01", "V91-18.02", "V91-19.01", "V91-20.01", "V91-20.02",
}

SOURCE_SYMBOLS = {
    "V91-01.01": "supplier.fetch_products/parse_products, CanBoSoPurchase.buy, lookup_order",
    "V91-01.02": "supplier.SupplierBalance/parse_balance/fetch_balance",
    "V91-02.01": "SupplierOffer, SupplierProvider, SupplierRegistry.register/offers/select/map_sku",
    "V91-02.02": "SupplierRegistry.plan/execute/review_failure/quarantine_expired_leases",
    "V91-03.01": "InternalInventory.add/import_csv/import_xlsx/expire_items/admin_items",
    "V91-03.02": "InternalInventory.reserve/allocate, Shop.confirm_mock/fulfill_mock",
    "V91-04.01": "SupplierProduct, SupplierCheckout.quote/precheckout, CanBoSoPurchase.buy",
    "V91-04.02": "CustomerCare.create_slot_email_change/create/transition_warranty",
    "V91-05.01": "FinancialLedger.record/record_in/totals, Shop.confirm_mock/group, Stars.paid, Refunds.request/reconcile_event, admin_web.payments_page",
    "V91-05.02": "NOT_APPLICABLE: wallet_reply has no external top-up operation",
    "V91-06.01": "Stars.invoice/precheckout/paid/handle_update",
    "V91-06.02": "Refunds.request/reconcile_event, Stars.review_delivery",
    "V91-07.01": "Resellers.apply/approve/create_profile_key",
    "V91-07.02": "Resellers._profile_key/rotate_profile_key/revoke_profile_key/authenticate/record_usage",
    "V91-08.01": "Resellers.products/checkout/lookup, handler_for",
    "V91-08.02": "Resellers.confirm_mock, Refunds.request/reconcile_event",
    "V91-09.01": "benchmark_sqlite_workload.py::run, DATABASE_COMPARISON.md",
    "V91-09.02": "schema.migrate, db_copy.backup/restore; no PostgreSQL/Redis adapter",
    "V91-10.01": "Refunds.request",
    "V91-10.02": "Refunds.reconcile_event, Stars.review_delivery, admin_web.payments_page",
    "V91-11.01": "CustomerCare.create/warranty_case/transition_warranty/assign_warranty/set_warranty_expiry/warranty_history",
    "V91-11.02": "CustomerCare.deliver_warranty_notification/review_warranty_notification; WarrantyAttachments.add/read_admin/delete_admin; warranty_telegram.ingest_warranty_message/download_telegram_file; admin_web multipart/download routes",
    "V91-12.01": "No supplier warranty/replacement operation published in CanBoSo Buyer API 2.3.0",
    "V91-12.02": "CustomerCare.warranty_history/transition_warranty, TelegramAdmin.reply",
    "V91-13.01": "Cart.items/set, Shop.checkout_group/confirm_mock_group; price/stock atomicity",
    "V91-13.02": "Shop.order_group/refresh_order_group; TelegramUI grouped Stars invoices, partial resume and owner history",
    "V91-14.01": "order_export.export_orders/export_xlsx_orders/export_admin_orders",
    "V91-14.02": "order_export._safe_cell/csv_rows/xlsx_workbook",
    "V91-15.01": "CustomerLanguages.get/set, bot_locale.tr/MENU_ROWS/ERRORS_EN",
    "V91-15.02": "admin_web.ADMIN_EN/translate_admin_html/admin_translation_missing_keys/cookie selector; telegram_admin.ADMIN_REPLY_EN/translate_admin_reply; TelegramAdmin.customer_line/order_line/reseller_line/subscriber_line(locale)",
    "V91-16.01": "admin_web.dashboard/handler_for, inventory_section/category_section/reseller_section",
    "V91-16.02": "admin_web.payments_page/operations/audit_sections",
    "V91-17.01": "test_shop/test_supplier/test_stars/test_internal_inventory integration suites",
    "V91-17.02": "test_admin_web/test_reseller/test_care/test_db_copy local HTTP/SQLite suites",
    "V91-18.01": "test_v91_e2e.customer_callback_mock_delivery_order_history_and_warranty",
    "V91-18.02": "test_v91_e2e.reseller_admin_payment_review_and_restart_recovery",
    "V91-19.01": "Resellers.authenticate, admin_web.handler_for/CSRF, telegram_ui callback validation",
    "V91-19.02": "internal_inventory encryption, Refunds.request, CanBoSoPurchase.buy",
    "V91-20.01": "all production modules; unittest full regression command",
    "V91-20.02": "schema.migrate, db_copy backup/restore, compile-all and remote SHA check",
}

# Each group has exactly two stable leaf rows. Status is deliberately stricter
# than implementation presence; only scoped runtime-tested criteria may be VERIFIED.
GROUPS = [
    ("CanBoSo API v2", "[CanBoSo Swagger 2.3.0](https://canboso.com/api/swagger/)", [
        ("Catalog/stock/price parsing and buyer purchase/order lookup schema", "supplier.py,purchase.py", "test_supplier.py,test_purchase.py", "PARTIAL", "Parser is VND/account-narrow; live provider not exercised."),
        ("Balance adapter and documented failures/timeout/idempotency behavior", "supplier.py,purchase.py", "test_supplier.py,test_purchase.py", "PARTIAL", "Balance fixtures pass; balance is not UI-wired; unknown API operations remain explicit."),
    ]),
    ("Multi-supplier", "V9.1 supplier research; no second verified provider contract", [
        ("Capability interface, provider registry, health, priority, SKU maps and offer ranking", "supplier_registry.py", "test_supplier_registry.py", "PARTIAL", "New registry is a tested source boundary, not wired into LiveCommerce."),
        ("Transaction tracking and no failover after uncertain provider result", "supplier_registry.py", "test_supplier_registry.py", "PARTIAL", "Two fakes prove UNKNOWN quarantine; no second live supplier exists."),
    ]),
    ("Internal inventory", "BWD source design; references in REFERENCE_COMMERCE.md", [
        ("TXT/CSV/XLSX import, dedupe, batch expiry and audit", "internal_inventory.py,admin_web.py", "test_internal_inventory.py,test_admin_web.py", "MOCK_ONLY", "Local encrypted import/revoke workflow only."),
        ("Atomic reservation, unique delivery, concurrency and recovery", "internal_inventory.py,shop.py", "test_internal_inventory.py,test_shop.py", "MOCK_ONLY", "No live product mapping or real fulfillment."),
    ]),
    ("Product types, slot/duration/email", "CanBoSo Swagger 2.3.0", [
        ("Distinct typed validation and safe required customer inputs", "supplier.py,supplier_checkout.py", "test_supplier.py,test_supplier_checkout.py", "PARTIAL", "Current automated path supports account only; slot email stays manual."),
        ("Manual slot/warranty request without asking for OTP/password", "care.py", "test_care.py", "IMPLEMENTED", "No supplier account mutation is claimed."),
    ]),
    ("Wallet and financial ledger", "BWD source contract and Telegram Stars rules", [
        ("Customer payment history, transaction ledger, expenses and reconciliation", "financial_ledger.py,wallet.py,shop.py,stars.py,refunds.py,admin_web.py", "test_financial_ledger.py,test_stars.py,test_refunds.py,test_admin_web.py", "PARTIAL", "Append-only VND/XTR sale/refund ledger and evidence-bound supplier expense entry; automated supplier cost and balance feed reconciliation remain partial."),
        ("External VND wallet top-up or SePay/VietQR substitute for bot digital-goods payment", "wallet.py,stars.py", "Telegram digital-goods payment policy scope", "NOT_APPLICABLE", "No independently approved compliant wallet-top-up use case; Telegram Stars remains payment path."),
    ]),
    ("Payment reconciliation", "Telegram Stars Bot API contract and BWD ledger", [
        ("Intent ownership, amount validation, duplicate event and restart state", "stars.py,shop.py", "test_stars.py,test_stars_sandbox.py", "MOCK_ONLY", "Local/sandbox fixtures, not live Telegram."),
        ("Timeout/unknown payment, refund reconciliation and operator review", "stars.py,refunds.py", "test_stars.py,test_refunds.py", "PARTIAL", "Some local review exists; no live confirmation or full dashboard."),
    ]),
    ("Self-service reseller keys", "BWD OpenAPI and key-lifecycle reference comparison", [
        ("Registration, approval, profile key creation and one-time protected display", "reseller.py,care.py,telegram_admin.py", "test_reseller.py,test_care.py,test_telegram_admin.py", "MOCK_ONLY", "Application lifecycle is local and mock scoped."),
        ("Rotation, revocation, expiry, scopes, rate limits and usage audit", "reseller.py", "test_reseller.py,test_admin_web.py", "MOCK_ONLY", "Existing null-expiry keys receive a documented 90-day migration grace; no public service deployment."),
    ]),
    ("Reseller checkout/fulfillment", "BWD reseller OpenAPI 1.1", [
        ("Catalog, pricing, owner scoped order, idempotency and order lookup", "reseller.py,docs/reseller-openapi.yaml", "test_reseller.py", "MOCK_ONLY", "Loopback API only."),
        ("Verified payment, queued fulfillment, refund/reconciliation contract", "reseller.py,refunds.py", "test_reseller.py,test_refunds.py", "LIVE_TEST_PENDING", "Reseller uses simulated confirmation; real provider not configured."),
    ]),
    ("PostgreSQL/Redis", "AiogramShopBot/interlumpen source comparison; DATABASE_COMPARISON.md", [
        ("Evidence-based choice for current single-node workload", "reports/v9/benchmark_sqlite_workload.py", "manual benchmark,250 temporary orders", "NOT_APPLICABLE", "SQLite benchmark supports only current local single-node scope; no scale SLO."),
        ("PostgreSQL backend/migration and Redis distributed state", "schema.py,db_copy.py", "no PG/Redis runtime installed", "NOT_APPLICABLE", "No current workload justifies integration; reassess with explicit deployment targets."),
    ]),
    ("Automatic refund reconciliation", "Telegram Stars refund contract and BWD refund tests", [
        ("Eligibility, request, state, duplicate prevention and audit", "refunds.py", "test_refunds.py", "MOCK_ONLY", "Offline state handling only."),
        ("Timeout, refund/delivery race, notification and restart recovery", "refunds.py,stars.py", "test_refunds.py,test_stars.py", "PARTIAL", "Live outcome remains pending; unsafe supplier-unknown refund blocked."),
    ]),
    ("Full warranty lifecycle", "Reference screenshots + BWD business rules", [
        ("Eligibility, explicit expiry, assignment, status, replies, resolution/reopen/history", "care.py,telegram_admin.py,admin_web.py", "test_care.py,test_telegram_admin.py,test_admin_web.py", "IMPLEMENTED", "Local manual workflow; expiry is UNKNOWN until policy recorded."),
        ("Attachments, customer notice, and complete duplicate/retry-safe delivery", "care.py,admin_web.py,warranty_attachments.py,warranty_telegram.py", "test_care.py,test_admin_web.py,test_warranty_attachments.py,test_warranty_telegram.py", "MOCK_ONLY", "Encrypted owner-scoped attachments support explicit Telegram caption ingress and Admin upload/download; bounded downloads and duplicate storage are tested offline. No live Telegram request was made."),
    ]),
    ("Supplier warranty", "CanBoSo Buyer API 2.3.0 published operations", [
        ("Published warranty/replacement operation adapter", "supplier.py", "test_supplier.py; Swagger operation inventory", "EXTERNAL_BLOCKER", "No warranty/replacement operation in published Buyer API."),
        ("Manual supplier reference, customer status and replacement audit", "care.py,telegram_admin.py", "test_care.py,test_telegram_admin.py", "PARTIAL", "Manual tracking exists; external replacement delivery is unavailable."),
    ]),
    ("Multi-item checkout", "BWD cart and Stars invoice source; reference commerce designs", [
        ("Multiple item quantities and stock/price validation", "cart.py,shop.py,supplier_checkout.py", "test_cart.py,test_shop.py,test_supplier_checkout.py", "MOCK_ONLY", "Group checkout revalidates all child prices and stock atomically in MOCK; no live combined payment."),
        ("Order group, combined invoice, partial fulfillment/refund allocation", "shop.py,stars.py,telegram_ui.py,refunds.py", "test_shop.py,test_stars.py,test_telegram_ui.py,test_refunds.py", "MOCK_ONLY", "Durable group uses coordinated per-child Stars invoices, resumes unpaid children and scopes history; Telegram has no single multi-order invoice, refunds remain child-scoped."),
    ]),
    ("Excel order export", "V9.1 mandatory feature criteria", [
        ("Customer/admin CSV/XLSX filters, scope and revenue summary", "order_export.py,shop.py,admin_web.py", "test_order_export.py,test_admin_web.py", "IMPLEMENTED", "Runtime routes and output covered by offline tests."),
        ("XLSX types/readback, Unicode, formula defense and secret exclusion", "order_export.py", "test_order_export.py", "IMPLEMENTED", "Generated workbook reload and formula payloads tested."),
    ]),
    ("Vietnamese/English localization", "BWD language selection and user-facing command map", [
        ("Telegram customer menus, orders, wallet, API, warranty and errors", "bot_locale.py,care.py,telegram_ui.py", "test_bot_locale.py,test_care.py,test_telegram_ui.py,test_wallet.py,test_order_export.py", "IMPLEMENTED", "Offline tests cover localized language selection, catalog/cart, Stars and order history, wallet, restock, reseller API, warranty/support and safe generic English errors; private-reference parity is not inferred."),
        ("Admin notifications/dashboard and missing-key audit", "admin_web.py,telegram_admin.py", "test_admin_web.py,test_telegram_admin.py", "IMPLEMENTED", "English selection audits eight Web pages and all fixed Telegram Admin replies; dynamic labels have English renderers while user-provided values remain unchanged."),
    ]),
    ("Admin dashboard", "V9.1 dashboard coverage scope", [
        ("Auth, CSRF, overview, products, categories, inventory, pricing, reseller and export", "admin_web.py", "test_admin_web.py", "IMPLEMENTED", "Local HTTP routes; no deployed browser workflow."),
        ("Payments/refunds/warranty/search/filter/pagination/audit/failed jobs", "admin_web.py,care.py,refunds.py,financial_ledger.py", "test_admin_web.py,test_refunds.py", "PARTIAL", "Payment filters and financial event view/manual evidence-bound expenses are present; some failed-job and warranty workflows remain limited."),
    ]),
    ("Integration tests", "V9.1 local/mock test matrix", [
        ("Telegram update, repository, adapter, pricing/payment/fulfillment and inventory boundaries", "test_shop.py,test_supplier.py,test_stars.py,test_internal_inventory.py", "unittest local/mock fakes", "IMPLEMENTED", "Not sandbox/live transport proof."),
        ("Admin/reseller/warranty/notification/migration/backup HTTP and SQLite boundaries", "test_admin_web.py,test_reseller.py,test_care.py,test_db_copy.py", "unittest local HTTP + temporary SQLite", "IMPLEMENTED", "No browser production workflow."),
    ]),
    ("End-to-end tests", "V9.1 customer/reseller/admin/recovery journeys", [
        ("Customer catalog/cart/checkout/payment/delivery/history/warranty", "shop.py,telegram_ui.py,care.py,order_export.py", "test_v91_e2e.py", "MOCK_ONLY", "One local callback journey covers catalog selection, MOCK payment, worker restart/delivery, history and warranty; no live Telegram operation."),
        ("Reseller/admin/payment-review/restart recovery complete journeys", "reseller.py,admin_web.py,stars.py", "test_v91_e2e.py", "MOCK_ONLY", "One local journey covers reseller checkout, MOCK delivery, Admin review dashboard and Stars stale-send review after restart; no live states."),
    ]),
    ("Security and transaction integrity", "V9.1 security review criteria", [
        ("Auth, owner isolation, API scope, callback validation, CSRF and export permissions", "reseller.py,admin_web.py,telegram_ui.py,order_export.py", "test_reseller.py,test_admin_web.py,test_telegram_ui.py,test_order_export.py", "IMPLEMENTED", "Targeted offline boundary tests; no deployment threat model certification."),
        ("Secret handling, SQL boundaries, payment/refund races and inventory confidentiality", "purchase.py,refunds.py,internal_inventory.py", "test_purchase.py,test_refunds.py,test_internal_inventory.py", "PARTIAL", "No real credential/live gateway or dependency audit was performed."),
    ]),
    ("Regression suite", "Inherited 209-test baseline plus V9/V9.1 additions", [
        ("Preserve baseline assertions and run the complete project suite", "all production modules", "python -m unittest -q", "IMPLEMENTED", "Final suite result and commit are recorded after shipping."),
        ("Compilation, migrations, concurrency, failure injection and remote commit verification", "schema.py,db_copy.py,all modules", "compile-all; relevant unittest; git SHA compare", "IMPLEMENTED", "Final verification record is updated after commit/push."),
    ]),
]


def build():
    rows = []
    for group_number, (group, reference, leaves) in enumerate(GROUPS, 1):
        for leaf_number, (requirement, source, tests, status, note) in enumerate(leaves, 1):
            rows.append({
                "id": f"V91-{group_number:02d}.{leaf_number:02d}", "group": group,
                "mandatory": "yes", "requirement": requirement,
                "acceptance": note, "status": status, "source": source,
                "source_symbol": SOURCE_SYMBOLS[f"V91-{group_number:02d}.{leaf_number:02d}"],
                "reference": reference, "acceptance_test": tests,
                "offline_evidence": ("VERIFIED_OFFLINE" if f"V91-{group_number:02d}.{leaf_number:02d}" in OFFLINE_VERIFIED
                                     else "NOT_APPLICABLE" if status == "NOT_APPLICABLE"
                                     else "PARTIAL_OR_NOT_VERIFIED"),
                "test_result": "Scoped offline/mock tests; see TEST_RESULTS.md" if f"V91-{group_number:02d}.{leaf_number:02d}" in OFFLINE_VERIFIED
                              else "see scoped status note",
                "commit": "33043516cf6c15a90f1018a70c1408ce0d8be016",
            })
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    applicable = [row for row in rows if row["status"] != "NOT_APPLICABLE"]
    verified = sum(row["offline_evidence"] == "VERIFIED_OFFLINE" for row in applicable)
    source_complete = sum(row["status"] in {"VERIFIED", "IMPLEMENTED", "MOCK_ONLY", "PARTIAL", "LIVE_TEST_PENDING"} for row in applicable)
    offline = verified
    live = sum(row["status"] == "LIVE_VERIFIED" for row in rows)
    return len(rows), len(applicable), verified, source_complete, offline, live


if __name__ == "__main__":
    total, applicable, verified, source, offline, live = build()
    print(f"wrote {OUT}; total={total}, applicable={applicable}, verified={verified}, source_present={source}/{applicable}, offline={offline}, live={live}")
