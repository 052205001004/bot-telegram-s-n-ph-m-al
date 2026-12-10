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
                        _, updated = shop.checkout(9, 1, 1)
                        self.assertEqual(updated, 199000)
                        self.assertEqual(shop.orders(9)[1]["total"], 180000)
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()
