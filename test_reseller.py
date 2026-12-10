import json
import tempfile
import unittest
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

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
                with closing(self.shop.connect()) as db, db:
                    db.execute("UPDATE reseller_keys SET scopes='[\"catalog:read\"]' WHERE id=?", (self.id,))
                self.assertEqual(request("POST", "/api/v1/orders", '{"product_id":1,"quantity":1}')[0], 403)
                with closing(self.shop.connect()) as db, db:
                    db.execute(
                        "UPDATE reseller_keys SET scopes='[\"catalog:read\",\"orders:read\",\"orders:create\",\"orders:confirm_mock\"]' WHERE id=?",
                        (self.id,),
                    )
                status, order = request("POST", "/api/v1/orders", '{"product_id":1,"quantity":2}')
                self.assertEqual(status, 200)
                self.assertEqual(order["status"], "pending")
                self.assertEqual(request("GET", "/api/v1/orders/" + order["id"]), (200, order))
                self.assertEqual(request("GET", "/api/v1/orders"), (200, [order]))
                self.assertEqual(request("GET", "/api/v1/orders")[0], 429)
                with closing(self.shop.connect()) as db:
                    self.assertEqual(db.execute(
                        "SELECT COUNT(*) FROM reseller_key_usage WHERE key_id=?", (self.id,),
                    ).fetchone()[0], 4)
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

    def test_self_service_profile_approval_key_scopes_expiry_rotate_and_revoke(self):
        owner = 99001
        self.assertEqual(self.api.apply(owner, "Shop Partner"), "PENDING")
        with self.assertRaisesRegex(ValueError, "chưa được duyệt"):
            self.api.create_profile_key(owner)
        self.assertTrue(self.api.approve(owner, 77))
        token = self.api.create_profile_key(owner)
        key = self.api.profile(owner)["key"]
        self.assertEqual(self.api.authenticate("Bearer " + token, "catalog:read"), key["id"])
        with self.assertRaises(ApiError) as denied:
            self.api.authenticate("Bearer " + token, "payments:refund")
        self.assertEqual(denied.exception.status, 403)
        self.api.record_usage(key["id"], "catalog:read", "/api/v1/products")
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM reseller_key_usage WHERE key_id=?", (key["id"],),
            ).fetchone()[0], 1)
        replacement = self.api.rotate_profile_key(owner)
        with self.assertRaises(ApiError):
            self.api.authenticate("Bearer " + token)
        self.assertEqual(self.api.authenticate("Bearer " + replacement), key["id"])
        self.assertTrue(self.api.revoke_profile_key(owner))
        with self.assertRaises(ApiError):
            self.api.authenticate("Bearer " + replacement)

    def test_expired_or_suspended_self_service_key_is_rejected(self):
        owner = 99002
        self.api.apply(owner, "Expiry test")
        self.api.approve(owner, 77)
        token = self.api.create_profile_key(owner)
        key = self.api.profile(owner)["key"]
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE reseller_keys SET expires_at='2000-01-01 00:00:00' WHERE id=?", (key["id"],))
        with self.assertRaises(ApiError):
            self.api.authenticate("Bearer " + token)
        replacement = self.api.rotate_profile_key(owner)
        self.assertTrue(self.api.suspend(owner, 77))
        with self.assertRaises(ApiError):
            self.api.authenticate("Bearer " + replacement)
        with self.assertRaisesRegex(ValueError, "chưa được duyệt"):
            self.api.rotate_profile_key(owner)

    def test_legacy_keys_receive_grace_expiry_and_missing_expiry_fails_closed(self):
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE reseller_keys SET expires_at=NULL WHERE id=?", (self.id,))
            db.execute("UPDATE schema_versions SET version=3 WHERE component='reseller'")

        migrated = Resellers(self.shop, limit=4)
        with closing(self.shop.connect()) as db:
            expiry = db.execute("SELECT expires_at FROM reseller_keys WHERE id=?", (self.id,)).fetchone()[0]
        self.assertIsNotNone(expiry)
        self.assertGreater(expiry, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
        self.assertEqual(migrated.authenticate("Bearer " + self.token), self.id)

        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE reseller_keys SET expires_at=NULL WHERE id=?", (self.id,))
        with self.assertRaises(ApiError):
            migrated.authenticate("Bearer " + self.token)

    def test_products_returns_deterministic_sql_pages_without_loading_full_catalog(self):
        with closing(self.shop.connect()) as db, db:
            db.executemany(
                "INSERT INTO products(id,name,cost,stock) VALUES (?,?,?,?)",
                [(9, "Nine", 1000, 9), (3, "Three", 2000, 3), (6, "Six", 3000, 6)],
            )

        with patch.object(self.shop, "catalog", side_effect=AssertionError("full catalog loaded")):
            first = self.api.products(limit=2, offset=0)
            second = self.api.products(limit=2, offset=2)
            beyond = self.api.products(limit=2, offset=4)

        self.assertEqual([item["id"] for item in first], [1, 3])
        self.assertEqual([item["id"] for item in second], [6, 9])
        self.assertEqual(beyond, [])
        self.assertTrue(all(set(item) == {"id", "name", "stock", "price_vnd"}
                            for item in first + second))

    def test_mock_confirmation_owner_price_and_concurrent_replay(self):
        order = self.api.checkout(self.id, "confirmation", 1, 2)
        other, _ = self.api.issue("other")
        with self.assertRaises(ApiError) as missing:
            self.api.confirm_mock(other, order["id"], order["total_vnd"])
        self.assertEqual(missing.exception.status, 404)
        with self.assertRaises(ApiError) as invalid:
            self.api.confirm_mock(self.id, order["id"], 1)
        self.assertEqual(invalid.exception.status, 409)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(
                lambda _: self.api.confirm_mock(self.id, order["id"], order["total_vnd"]),
                range(2)
            ))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0]["status"], "delivered")
        self.assertIn("BWD-", results[0]["mock_delivery"])
        self.assertEqual(self.shop.catalog()[0]["stock"], 18)
        self.assertNotIn("mock_delivery", self.api.lookup(self.id, order["id"]))
