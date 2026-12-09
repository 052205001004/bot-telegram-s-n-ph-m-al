import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from reseller import ApiError, Resellers, handler_for
from shop import Shop


class ResellerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.shop = Shop(Path(temp.name) / "test.sqlite")
        self.shop.seed()
        self.api = Resellers(self.shop, limit=4)
        self.id, self.token = self.api.issue("a")

    def test_idempotency_and_ownership(self):
        with ThreadPoolExecutor(2) as pool:
            orders = list(pool.map(lambda _: self.api.checkout(self.id, "retry-123", 1, 2), range(2)))
        self.assertEqual(orders[0], orders[1])
        with self.assertRaises(ApiError) as conflict:
            self.api.checkout(self.id, "retry-123", 1, 3)
        self.assertEqual(conflict.exception.status, 409)
        other, _ = self.api.issue("b")
        with self.assertRaises(ApiError) as missing:
            self.api.lookup(other, orders[0]["id"])
        self.assertEqual(missing.exception.status, 404)
        self.assertEqual(self.api.lookup(other), [])
        self.assertEqual(self.shop.catalog()[0]["stock"], 20)

    def test_http_auth_rate_limit_and_revoke(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(self.api)) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def request(method, path, body=None, authorized=True):
                conn = HTTPConnection(*server.server_address, timeout=3)
                try:
                    headers = {"Idempotency-Key": "http-test-123"}
                    if authorized:
                        headers["Authorization"] = "Bearer " + self.token
                    conn.request(method, path, body, headers)
                    response = conn.getresponse()
                    return response.status, json.loads(response.read())
                finally:
                    conn.close()

            try:
                self.assertEqual(request("GET", "/api/v1/products", authorized=False)[0], 401)
                status, product = request("GET", "/api/v1/products/1")
                self.assertEqual(status, 200)
                self.assertNotIn("cost", product)
                status, order = request("POST", "/api/v1/orders", '{"product_id":1,"quantity":2}')
                self.assertEqual(status, 200)
                self.assertEqual(order["status"], "pending")
                self.assertEqual(request("GET", "/api/v1/orders/" + order["id"]), (200, order))
                self.assertEqual(request("GET", "/api/v1/orders"), (200, [order]))
                self.assertEqual(request("GET", "/api/v1/orders")[0], 429)
                self.assertTrue(self.api.revoke(self.id))
                self.assertEqual(request("GET", "/api/v1/orders")[0], 401)
            finally:
                server.shutdown()
                thread.join()

    def test_rotation_preserves_orders_and_limit(self):
        self.api.authenticate("Bearer " + self.token)
        first = self.api.checkout(self.id, "old-order", 1, 1)
        second = self.api.checkout(self.id, "new-order", 1, 1)
        replacement = self.api.rotate(self.id)
        with self.assertRaises(ApiError):
            self.api.authenticate("Bearer " + self.token)
        self.assertEqual(self.api.authenticate("Bearer " + replacement), self.id)
        self.assertEqual(self.api.lookup(self.id, limit=1), [second])
        self.assertEqual(self.api.lookup(self.id, limit=1, offset=1), [first])
        self.api.revoke(self.id)
        self.assertIsNone(self.api.rotate(self.id))
