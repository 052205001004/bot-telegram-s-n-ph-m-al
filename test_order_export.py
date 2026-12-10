import csv
import io
import json
import tempfile
import unittest
from contextlib import closing, nullcontext
from email import policy
from email.parser import BytesParser
from functools import partial
from pathlib import Path
from unittest.mock import Mock, patch

from catalog_snapshot import CatalogSnapshot
from live_commerce import LiveCommerce
from order_export import (
    build_xlsx, export_admin_orders, export_filters, export_orders, export_xlsx_orders,
    query_export_rows, telegram_csv, telegram_xlsx,
)
from shop import Shop, main
from stars_sandbox import StarsSandbox
from supplier import SupplierProduct
from test_bot_locale import PollingFinished, message


def telegram_responses(db, mode, updates, *, sent_calls=None):
    env = {
        "SHOP_MODE": mode, "SHOP_DB": str(db), "STARS_TEST_DB": str(db), "LIVE_SHOP_DB": str(db),
        "BOT_TOKEN": "unit-fixture", "TELEGRAM_TEST_BOT_TOKEN": "unit-fixture",
        "STARS_TEST_DELIVERY_KEY": "00" * 32, "LIVE_DELIVERY_KEY": "00" * 32,
        "BWD_ENABLE_LIVE_PURCHASE": "1", "LIVE_VND_PER_STAR": "1000", "CANBOSO_API_KEY": "fixture",
    }
    outgoing = []
    batches = iter([updates])

    def telegram(request, **kwargs):
        method = request.full_url.rsplit("/", 1)[-1]
        if method == "getUpdates":
            result = next(batches, None)
            if result is None:
                raise PollingFinished
        else:
            if method == "sendDocument":
                uploaded = multipart_parts(request.data, request.get_header("Content-type"))
                outgoing.append((method, uploaded[2].get_payload(decode=True)))
            else:
                payload = json.loads(request.data)
                if sent_calls is not None:
                    sent_calls.append(payload)
                outgoing.append((method, payload["text"]))
            result = {}
        return io.BytesIO(json.dumps({"ok": True, "result": result}).encode())

    with (
        patch.dict("os.environ", env, clear=True),
        patch("urllib.request.urlopen", side_effect=telegram),
        patch("background.background", return_value=nullcontext()),
    ):
        try:
            main()
        except PollingFinished:
            pass
    return outgoing


def multipart_parts(data, content_type):
    upload = BytesParser(policy=policy.default).parsebytes(
        f"Content-Type: {content_type}\r\n\r\n".encode() + data
    )
    return list(upload.iter_parts())


def csv_rows(document):
    return list(csv.reader(io.StringIO(document.decode("utf-8-sig"))))


class OrderExportTests(unittest.TestCase):
    def test_self_service_reseller_key_reply_is_protected_content(self):
        from reseller import Resellers

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "reseller-key-protect.sqlite")
            shop.seed()
            reseller = Resellers(shop)
            reseller.apply(12, "Protected key")
            reseller.approve(12, 77)
            calls = []
            telegram_responses(shop.path, "MOCK", [message(1, 12, "/api_key")], sent_calls=calls)
            self.assertTrue(calls[0]["protect_content"])
            token = calls[0]["text"].splitlines()[-1]
            self.assertEqual(reseller.authenticate("Bearer " + token, "orders:create"),
                             reseller.profile(12)["key"]["id"])
    def test_order_creation_timestamp_migration_preserves_legacy_rows(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript("""
                    CREATE TABLE schema_versions(component TEXT PRIMARY KEY, version INTEGER NOT NULL);
                    INSERT INTO schema_versions VALUES ('shop',3);
                    CREATE TABLE products(id INTEGER PRIMARY KEY,name TEXT NOT NULL,cost INTEGER NOT NULL,stock INTEGER NOT NULL);
                    INSERT INTO products VALUES (1,'Legacy',1000,10);
                    CREATE TABLE orders(id TEXT PRIMARY KEY,owner INTEGER NOT NULL,product INTEGER NOT NULL,
                        qty INTEGER NOT NULL,total INTEGER NOT NULL,delivery TEXT);
                    INSERT INTO orders VALUES ('legacy-order',7,1,1,1000,NULL);
                    CREATE TABLE mock_payments(order_id TEXT PRIMARY KEY,amount INTEGER NOT NULL,
                        confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                    CREATE TABLE checkout_intents(owner INTEGER NOT NULL,intent_key TEXT NOT NULL,
                        product INTEGER NOT NULL,qty INTEGER NOT NULL,order_id TEXT NOT NULL UNIQUE,
                        PRIMARY KEY(owner,intent_key));
                    CREATE TABLE mock_delivery_reviews(order_id TEXT PRIMARY KEY,reason TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                    CREATE TABLE mock_delivery_review_log(id INTEGER PRIMARY KEY,order_id TEXT NOT NULL,
                        decision TEXT NOT NULL,evidence TEXT NOT NULL,reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                """)
            shop = Shop(path)
            with closing(shop.connect()) as db:
                row = db.execute("SELECT id,created_at FROM orders WHERE id='legacy-order'").fetchone()
                version = db.execute("SELECT version FROM schema_versions WHERE component='shop'").fetchone()[0]
            self.assertEqual(row["id"], "legacy-order")
            self.assertIsNone(row["created_at"])
            self.assertEqual(version, 5)
            new_order, _ = shop.checkout(7, 1, 1)
            with closing(shop.connect()) as db:
                self.assertIsNotNone(db.execute(
                    "SELECT created_at FROM orders WHERE id=?", (new_order,)
                ).fetchone()[0])

    def test_customer_export_filters_are_owner_scoped_and_date_status_product_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            with closing(shop.connect()) as db, db:
                db.execute("INSERT INTO products VALUES (2,'Other',1000,20)")
            paid, _ = shop.checkout(12, 1, 1)
            shop.confirm_mock(12, paid)
            other_product, _ = shop.checkout(12, 2, 1)
            other_owner, _ = shop.checkout(13, 1, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE orders SET created_at=? WHERE id=?", ("2026-12-01 09:00:00", paid))
                db.execute("UPDATE orders SET created_at=? WHERE id=?", ("2026-12-02 09:00:00", other_product))
                db.execute("UPDATE orders SET created_at=? WHERE id=?", ("2026-12-01 10:00:00", other_owner))
            filters = export_filters(date_from="2026-12-01", date_to="2026-12-01", status="paid", product_id="1")
            rows = query_export_rows(shop, owner=12, mode="MOCK", filters=filters)
            self.assertEqual([row[0] for row in rows], [paid])
            self.assertEqual(rows[0][7:9], ("PAID", "2026-12-01 09:00:00"))
            with self.assertRaisesRegex(ValueError, "trước hoặc bằng"):
                export_filters(date_from="2026-12-02", date_to="2026-12-01")

    def test_admin_xlsx_includes_owner_and_only_exports_filtered_rows(self):
        from openpyxl import load_workbook

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            with closing(shop.connect()) as db, db:
                db.execute("INSERT INTO products VALUES (2,'Other',1000,20)")
            mine, _ = shop.checkout(12, 1, 1)
            shop.checkout(13, 2, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE orders SET created_at=? WHERE id=?", ("2026-12-01 09:00:00", mine))
            filters = export_filters(date_from="2026-12-01", date_to="2026-12-01", status="pending", product_id="1")
            data = export_admin_orders(shop, filters=filters, format_name="xlsx", locale="en")
            workbook = load_workbook(io.BytesIO(data), data_only=False)
            orders = workbook["Orders"]
            self.assertEqual(orders.max_row, 2)
            self.assertEqual([cell.value for cell in orders[1]][:3], ["Order ID", "Customer ID", "Product ID"])
            self.assertEqual(orders["B2"].value, 12)
            self.assertEqual(orders["A2"].value, mine)

    def test_admin_csv_escapes_formula_like_product_names(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE products SET name=? WHERE id=1", ("=HYPERLINK(\"https://example.invalid\")",))
            shop.checkout(12, 1, 1)
            rows = csv_rows(export_admin_orders(shop, format_name="csv"))
            self.assertEqual(rows[1][3], "'=HYPERLINK(\"https://example.invalid\")")

    def test_customer_xlsx_command_exports_owned_workbook_and_multipart_type(self):
        from openpyxl import load_workbook

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            for _ in range(11):
                shop.checkout(12, 1, 1)
            shop.checkout(13, 1, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE orders SET created_at='2026-12-10 10:00:00' WHERE owner=12")
                db.execute("UPDATE orders SET created_at='2026-12-10 11:00:00' WHERE owner=13")
            command = "/orders_export xlsx from=2026-12-10 to=2026-12-10 status=pending product=1"
            replies = telegram_responses(shop.path, "MOCK", [message(1, 12, command)])
            self.assertEqual(len(replies), 1)
            self.assertEqual(replies[0][0], "sendDocument")
            workbook = load_workbook(io.BytesIO(replies[0][1]), data_only=False)
            orders = workbook["Đơn hàng"]
            self.assertEqual(orders.max_row, 12)
            self.assertNotIn("Khách hàng", [cell.value for cell in orders[1]])
            self.assertEqual(orders["G2"].value, "PENDING")
            self.assertEqual(workbook["Tổng quan"]["C4"].value, 0)

    def test_xlsx_multipart_has_real_xlsx_content_type_and_filename(self):
        data, content_type = telegram_xlsx(12, b"xlsx fixture")
        parts = multipart_parts(data, content_type)
        self.assertEqual(parts[2].get_filename(), "lhbapppremiumai-orders.xlsx")
        self.assertEqual(parts[2].get_content_type(),
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.assertEqual(parts[2].get_payload(decode=True), b"xlsx fixture")

    def test_xlsx_is_readable_typed_summarized_and_formula_safe(self):
        from datetime import datetime
        from openpyxl import load_workbook

        rows = [
            ("=1+1", 12, "SKU-01", "Ứng dụng AI và streaming", 2, 300000, "VND", "DELIVERED",
             "2026-12-10 10:30:00", True),
            ("order-2", 13, "SKU-02", "Streaming", 1, 12, "XTR", "DELIVERED", None, True),
        ]
        data = build_xlsx(rows, locale="vi", include_owner=False)
        workbook = load_workbook(io.BytesIO(data), data_only=False)
        self.assertEqual(workbook.sheetnames, ["Tổng quan", "Đơn hàng"])
        summary, orders = workbook.worksheets
        self.assertEqual(summary["A1"].value, "LHBAppPremiumAI Shop · Tổng quan doanh thu")
        self.assertEqual(summary["A4"].value, "VND")
        self.assertEqual(summary["C4"].value, 300000)
        self.assertEqual(summary["A5"].value, "XTR")
        self.assertEqual(summary["C5"].value, 12)
        self.assertEqual(orders.max_row, 3)
        self.assertNotIn("Khách hàng", [cell.value for cell in orders[1]])
        self.assertEqual(orders["A2"].value, "'=1+1")
        self.assertNotEqual(orders["A2"].data_type, "f")
        self.assertEqual(orders["D2"].value, 2)
        self.assertEqual(orders["E2"].value, 300000)
        self.assertEqual(orders["H2"].value, datetime(2026, 12, 10, 10, 30))
        self.assertEqual(orders["H2"].number_format, "yyyy-mm-dd hh:mm:ss")
        self.assertTrue(orders.auto_filter.ref)
        self.assertGreaterEqual(orders.column_dimensions["C"].width, 20)

    def test_export_is_owned_and_multipart_document_preserves_utf8(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            mine, _ = shop.checkout(12, 1, 1)
            other, _ = shop.checkout(13, 1, 1)
            credential = shop.pay_mock(12, mine)
            for _ in range(10):
                shop.checkout(12, 1, 1)
            file = export_orders(shop, 12, "MOCK")
            rows = csv_rows(file)
            self.assertEqual(len(rows), 12)
            self.assertEqual(rows[-1][0], mine)
            self.assertNotIn(other, file.decode())
            self.assertNotIn(credential, file.decode())
            data, content_type = telegram_csv(12, file)
            parts = multipart_parts(data, content_type)
            self.assertEqual(parts[0].get_payload(decode=True), b"12")
            self.assertEqual(parts[1].get_payload(decode=True), b"true")
            self.assertEqual(parts[2].get_filename(), "lhbapppremiumai-orders.csv")
            self.assertEqual(parts[2].get_payload(decode=True), file)
            with self.assertRaises(ValueError):
                export_orders(shop, 12, "LIVE_READ_ONLY")

    def test_telegram_export_threshold_and_headers_in_checkout_modes(self):
        for mode in ("MOCK", "STARS_TEST", "LIVE_PURCHASE"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                shop = Shop(Path(folder) / "test.sqlite")
                shop.seed()
                shop.languages.set(12, "en")
                if mode == "STARS_TEST":
                    service = StarsSandbox(shop, bytes(32), 10)
                    make_order = partial(service.create_invoice, product=1, quantity=1)
                elif mode == "LIVE_PURCHASE":
                    catalog = CatalogSnapshot(shop)
                    catalog.store([SupplierProduct("fixture", "Fixture", 159000, 4, "account")], 99)
                    service = LiveCommerce(shop, catalog, Mock(), Mock(), bytes(32), 1000, clock=lambda: 100)
                    service.checkout.balance.record_manual(1_000_000, "VND", 12, "test fixture")
                    make_order = partial(service.create_invoice, product=1, quantity=1)
                else:
                    make_order = partial(shop.checkout, product=1, qty=1)
                for _ in range(10):
                    make_order(12)
                make_order(13)
                if mode != "MOCK":
                    # An order without a Stars invoice cannot appear in Stars history.
                    shop.checkout(12, 1, 1)
                early = telegram_responses(shop.path, mode, [
                    message(1, 12, "/orders"), message(2, 12, "/orders_export"),
                ])
                self.assertEqual([method for method, _ in early], ["sendMessage", "sendMessage"])
                self.assertNotIn("/orders_export", early[0][1])
                self.assertIn("/order <order ID>", early[0][1])
                self.assertIn("at least 11 orders", early[1][1])
                make_order(12)
                eligible = telegram_responses(shop.path, mode, [
                    message(1, 12, "/orders"), message(2, 12, "/orders_export"),
                    message(3, 12, "/language vi"), message(4, 12, "/orders_export"),
                ])
                self.assertIn("/orders_export", eligible[0][1])
                self.assertEqual(eligible[1][0], "sendDocument")
                self.assertEqual(eligible[3][0], "sendDocument")
                for reply, heading in ((eligible[1], "Order ID"), (eligible[3], "Mã đơn")):
                    self.assertTrue(reply[1].startswith(b"\xef\xbb\xbf"))
                    rows = csv_rows(reply[1])
                    self.assertEqual(rows[0][0], heading)
                    self.assertEqual(len(rows), 12)
                    self.assertEqual({row[4] for row in rows[1:]}, {"VND" if mode == "MOCK" else "XTR"})

    def test_detail_uses_owner_and_chat_boundary_and_omits_mock_delivery(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            order, _ = shop.checkout(12, 1, 2)
            credential = shop.pay_mock(12, order)
            shop.languages.set(12, "en")
            replies = telegram_responses(shop.path, "MOCK", [
                message(1, 12, f"/order {order}", private=False),
                message(2, 12, f"/order {order}"),
                message(3, 13, f"/order {order}"),
                message(4, 13, "/order absent"),
                message(5, 12, "/order"),
            ])
            self.assertEqual(len(replies), 4)
            details = replies[0][1]
            self.assertIn(order, details)
            self.assertIn("Product ID: 1\nQuantity: 2\nAmount: 359,340 VND", details)
            self.assertIn("Test delivery complete", details)
            self.assertNotIn(credential, details)
            self.assertEqual(replies[1][1], "Không tìm thấy đơn hàng.")
            self.assertEqual(replies[1], replies[2])
            self.assertEqual(replies[3][1], "Use /order <order ID>.")

    def test_stars_detail_does_not_show_charge_or_delivery_body(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            service = StarsSandbox(shop, bytes(32), 10)
            invoice = service.create_invoice(12, 1, 2)
            event = dict(id="query", currency="XTR", total_amount=20, invoice_payload=invoice["payload"],
                         telegram_payment_charge_id="fixture-charge")
            self.assertTrue(service.stars.precheckout(12, event))
            order = service.stars.paid(12, event)
            self.assertTrue(service.stars.prepare_delivery(order, "fixture-delivery"))
            replies = telegram_responses(shop.path, "STARS_TEST", [
                message(1, 12, f"/order {order}"),
                message(2, 13, f"/order {order}"),
            ])
            self.assertIn("Số tiền: 20 XTR\nTrạng thái: Chờ gửi", replies[0][1])
            for secret in ("fixture-charge", "fixture-delivery", invoice["payload"]):
                self.assertNotIn(secret, replies[0][1])
            self.assertEqual(replies[1][1], "Không tìm thấy đơn hàng.")

    def test_read_only_disables_export_even_with_enough_orders(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            for _ in range(11):
                shop.checkout(12, 1, 1)
            replies = telegram_responses(shop.path, "LIVE_READ_ONLY", [
                message(1, 12, "/orders"), message(2, 12, "/orders_export"),
            ])
            self.assertEqual([method for method, _ in replies], ["sendMessage", "sendMessage"])
            self.assertNotIn("/orders_export", replies[0][1])
            self.assertEqual(replies[1][1], "Không có lịch sử thanh toán trong chế độ chỉ xem.")

    def test_live_detail_uses_customer_facing_catalog_id(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            catalog = CatalogSnapshot(shop)
            catalog.store([SupplierProduct("fixture", "Fixture", 159000, 4, "account")], 99)
            buy = Mock()
            service = LiveCommerce(shop, catalog, Mock(), buy, bytes(32), 1000, clock=lambda: 100)
            service.checkout.balance.record_manual(1_000_000, "VND", 12, "test fixture")
            invoice = service.create_invoice(12, 1, 2)
            with closing(shop.connect()) as db:
                order = db.execute("SELECT id, product FROM orders WHERE owner=12").fetchone()
            self.assertNotEqual(order["product"], 1)
            replies = telegram_responses(shop.path, "LIVE_PURCHASE", [
                message(1, 12, f"/order {order['id']}"),
            ])
            self.assertIn("Mã sản phẩm: 1\nSố lượng: 2\nSố tiền: 360 XTR", replies[0][1])
            self.assertNotIn(invoice["payload"], replies[0][1])
            buy.assert_not_called()

    def test_export_preserves_the_10000_order_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            with closing(shop.connect()) as db, db:
                db.executemany(
                    "INSERT INTO orders(id,owner,product,qty,total,delivery) VALUES (?, 12, 1, 1, 1000, NULL)",
                    ((f"order-{i}",) for i in range(10000)),
                )
            self.assertEqual(len(csv_rows(export_orders(shop, 12, "MOCK"))), 10001)
            shop.checkout(12, 1, 1)
            with self.assertRaisesRegex(ValueError, r"10\.000"):
                export_orders(shop, 12, "MOCK")
