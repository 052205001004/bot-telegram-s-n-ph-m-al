import base64
import re
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
from unittest.mock import Mock, patch

from admin_web import handler_for
from care import CustomerCare
from shop import Shop


class AdminTests(unittest.TestCase):
    def test_all_time_ledger_separates_mock_and_stars_and_pending_refunds(self):
        from admin_web import dashboard
        from stars_sandbox import StarsSandbox

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "report.sqlite")
            shop.seed()
            CustomerCare(shop)
            sandbox = StarsSandbox(shop, bytes(32), 5)
            for idx, quantity in enumerate((1, 2, 3)):
                invoice = sandbox.create_invoice(3, 1, quantity)
                payment = dict(id=f"fixture-{idx}", currency="XTR", total_amount=5 * quantity,
                               invoice_payload=invoice["payload"], telegram_payment_charge_id=f"test-charge-{idx}")
                self.assertTrue(sandbox.stars.precheckout(3, payment))
                order = sandbox.stars.paid(3, payment)
                self.assertEqual(sandbox.stars.paid(3, payment), order)
                if idx == 1:
                    sandbox.refunds.request(order, "confirmed", Mock(return_value=True))
                if idx == 2:
                    sandbox.refunds.request(order, "unknown", Mock(side_effect=TimeoutError))
            sandbox.create_invoice(3, 1, 4)
            confirmed, total = shop.checkout(6, 1, 1)
            shop.confirm_mock(6, confirmed)
            for _ in range(51):
                shop.checkout(6, 1, 1)
            html = dashboard(shop, "test")
            self.assertNotIn(confirmed, html)
            for channel, state, count, amount in (("VND giả lập", "Đã xác nhận", 1, f"{total:,} đ"),
                    ("Telegram Stars", "Đã thu (trước hoàn)", 3, "30 XTR"),
                    ("Telegram Stars", "Đã hoàn", 1, "10 XTR"),
                    ("Telegram Stars", "Hoàn tiền chờ kết quả", 1, "15 XTR")):
                self.assertIn(f"<th>{channel}</th><td>{state}</td><td>{count}</td><td>{amount}</td>", html)
            self.assertNotIn("test-charge-", html)
            self.assertNotIn(invoice["payload"], html)

    def test_notification_counts_respect_delivery_state_and_source(self):
        from admin_web import dashboard
        from catalog_snapshot import CatalogSnapshot
        from restock import Restock
        from supplier import SupplierProduct
        from supplier_restock import SupplierRestock

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "notifications.sqlite")
            shop.seed()
            CustomerCare(shop)
            feed = Restock(shop)
            snapshot = CatalogSnapshot(shop)
            supplier_feed = SupplierRestock(shop)
            snapshot.store([SupplierProduct("sku", "Demo", 30000, 0, "account")], 1)
            supplier_feed.subscribe(4, 1)
            snapshot.store([SupplierProduct("sku", "Demo", 30000, 1, "account")], 2)
            for owner in range(1, 6):
                feed.subscribe(owner, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE products SET stock=21 WHERE id=1")
            event = feed.unread(1)[0]["id"]
            feed.acknowledge(1, event)
            feed.unsubscribe(2, 1)
            self.assertTrue(feed.deliver_one(Mock()))
            self.assertFalse(feed.deliver_one(Mock(side_effect=TimeoutError)))
            html = dashboard(shop, "test")
            self.assertIn("<th>Kho giả lập</th><td>1</td><td>0</td><td>1</td><td>1</td>", html)
            self.assertIn("<th>CanBoSo</th><td>1</td><td>0</td><td>0</td><td>0</td>", html)

    def test_entrypoint_opens_the_selected_shop_database(self):
        from admin_web import main

        for mode, option in (("MOCK", "SHOP_DB"), ("LIVE_READ_ONLY", "SHOP_DB"),
                             ("STARS_TEST", "STARS_TEST_DB"), ("LIVE_PURCHASE", "LIVE_SHOP_DB")):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                path = str(Path(folder) / "active.sqlite")
                with patch.dict("os.environ", {"ADMIN_PASSWORD": "fixture", "SHOP_MODE": mode,
                                               option: path}, clear=True), patch("admin_web.ThreadingHTTPServer"):
                    main()
                with closing(Shop(path).connect()) as db:
                    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                self.assertIn("tickets", tables)
                self.assertEqual("restock_inbox" in tables, mode == "MOCK")

    def test_ticket_management_requires_auth_and_csrf(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            care = CustomerCare(shop)
            shop.seed()
            order, _ = shop.checkout(9, 1, 1)
            shop.pay_mock(9, order)
            ident = care.create(9, "<script>unsafe</script>", order)
            with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(shop, "test-password")) as server:
                worker = Thread(target=server.serve_forever)
                worker.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    try:
                        conn.request("GET", "/")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 401)
                        self.assertNotIn("Thanh toán", response.read().decode())
                        auth = {"Authorization": "Basic " + base64.b64encode(
                            b"admin:test-password").decode()}
                        conn.request("GET", "/", headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        html = response.read().decode()
                        self.assertIn("<th>VND giả lập</th><td>Đã xác nhận</td><td>1</td><td>180,000 đ</td>", html)
                        self.assertIn("Hàng đợi thông báo nhập kho", html)
                        self.assertNotIn("Telegram Stars", html)
                        self.assertNotIn("<script>unsafe", html)
                        self.assertIn("&lt;script&gt;unsafe", html)
                        csrf = re.search(r'name="csrf" value="([^"]+)"', html)[1]
                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/tickets/close",
                                         urlencode({"id": ident, "csrf": token}), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        self.assertEqual(care.list(9)[0]["status"], "CLOSED")
                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/pricing",
                                         urlencode({"scope": "sku", "target": "mock:1",
                                                    "points": 2500, "csrf": token}), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/products",
                                         urlencode({"id": 0, "name": "Sản phẩm mẫu", "cost": 20000,
                                                    "stock": 5, "csrf": token}), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        self.assertEqual(len(shop.catalog()), 2)
                        self.assertEqual(shop.catalog()[1]["stock"], 5)
                        _, updated = shop.checkout(9, 1, 1)
                        self.assertEqual(updated, 199000)
                        self.assertEqual(shop.orders(9)[1]["total"], 180000)
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_dashboard_marks_supplier_review_without_showing_payment_identifiers(self):
        from admin_web import dashboard
        from fulfillment import Fulfillment
        from purchase import PurchaseNeedsReview
        from stars import Stars

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            CustomerCare(shop)
            stars = Stars(shop, bytes(32))
            fulfillment = Fulfillment(stars)
            order, _ = shop.checkout(1, 1, 2)
            invoice = stars.invoice(1, order, 25)
            fulfillment.bind(1, order, "fixture")
            event = dict(currency="XTR", total_amount=25, invoice_payload=invoice["payload"],
                         id="query", telegram_payment_charge_id="payment-fixture")
            self.assertTrue(stars.precheckout(1, event))
            stars.paid(1, event)

            def buy(*args):
                raise PurchaseNeedsReview

            fulfillment.process_one(buy)
            html = dashboard(shop, "csrf-fixture")
            self.assertIn(order, html)
            self.assertIn("25 XTR", html)
            self.assertIn("Nhà cung cấp: NEEDS_REVIEW", html)
            self.assertNotIn("payment-fixture", html)

    def test_inventory_update_triggers_restock_and_preserves_placed_order_price(self):
        from product_admin import ProductAdmin
        from restock import Restock

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            order, total = shop.checkout(5, 1, 1)
            admin = ProductAdmin(shop)
            feed = Restock(shop)
            feed.subscribe(5, 1)
            self.assertEqual(admin.save(1, "Mẫu mới", 299000, 25), 1)
            self.assertEqual(shop.orders(5)[0]["id"], order)
            self.assertEqual(shop.orders(5)[0]["total"], total)
            self.assertEqual(feed.unread(5)[0]["added"], 5)
            self.assertIsNone(admin.save(99, "Thiếu", 100, 0))
