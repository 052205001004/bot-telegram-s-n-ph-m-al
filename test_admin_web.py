import base64
import re
import tempfile
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode

from admin_web import handler_for
from care import CustomerCare
from shop import Shop


class AdminTests(unittest.TestCase):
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
                        response.read()
                        auth = {"Authorization": "Basic " + base64.b64encode(
                            b"admin:test-password").decode()}
                        conn.request("GET", "/", headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        html = response.read().decode()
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
