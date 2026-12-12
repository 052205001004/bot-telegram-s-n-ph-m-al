import tempfile
import unittest
from io import BytesIO
import hashlib
import hmac
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from product_admin import ProductAdmin
from shop import Shop
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from internal_inventory import InternalInventory


class InternalInventoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.shop.seed()
        self.inventory = self.shop.configure_internal_inventory(bytes(range(32)))
        self.product = ProductAdmin(self.shop).save(0, "Mock account keys", 10000, 0)
        self.inventory.enable(self.product)

    def test_import_encrypts_and_delivery_is_one_time_across_retries(self):
        self.assertEqual(self.inventory.add(self.product, "alpha:secret\nbeta:secret", cost_vnd=159000), 2)
        order, _ = self.shop.checkout(31, self.product, 2)
        self.shop.confirm_mock(31, order)
        first = self.shop.fulfill_mock(order)
        second = self.shop.fulfill_mock(order)

        self.assertEqual(first, "Mã sản phẩm:\nalpha:secret\nbeta:secret")
        self.assertEqual(second, first)
        self.assertEqual(self.inventory.summary(self.product)["available"], 0)
        with closing(self.shop.connect()) as db:
            items = db.execute("SELECT ciphertext,state FROM internal_inventory_items").fetchall()
            delivery = db.execute(
                "SELECT ciphertext FROM internal_inventory_deliveries WHERE order_id=?", (order,)
            ).fetchone()[0]
            saved_delivery = db.execute("SELECT delivery FROM orders WHERE id=?", (order,)).fetchone()[0]
        self.assertTrue(all("alpha:secret".encode() not in bytes(row["ciphertext"])
                            and "beta:secret".encode() not in bytes(row["ciphertext"])
                            for row in items))
        self.assertNotIn("alpha:secret".encode(), bytes(delivery))
        self.assertEqual(saved_delivery, "INTERNAL_INVENTORY")
        self.assertEqual({row["state"] for row in items}, {"DELIVERED"})
        cost_event = self.shop.financial_ledger.events_for_order(order)
        self.assertEqual([(row["event_type"], row["amount"], row["source"]) for row in cost_event
                          if row["event_type"] == "SUPPLIER_EXPENSE"],
                         [("SUPPLIER_EXPENSE", -318000, "MOCK_INTERNAL_INVENTORY")])
        restarted_without_key = Shop(self.shop.path)
        self.assertIsNone(restarted_without_key.fulfill_mock(order))

    def test_concurrent_delivery_replays_return_same_order_result(self):
        self.inventory.add(self.product, "unique-license")
        order, _ = self.shop.checkout(32, self.product, 1)
        self.shop.confirm_mock(32, order)
        with ThreadPoolExecutor(4) as pool:
            deliveries = list(pool.map(lambda _: self.shop.fulfill_mock(order), range(4)))
        self.assertEqual(set(deliveries), {"Mã sản phẩm:\nunique-license"})
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE order_id=?", (order,)
            ).fetchone()[0], 1)

    def test_duplicate_import_and_unmapped_stock_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "trùng"):
            self.inventory.add(self.product, "same\nsame")
        self.inventory.add(self.product, "same")
        with self.assertRaisesRegex(ValueError, "đã có"):
            self.inventory.add(self.product, "same")
        with self.assertRaisesRegex(ValueError, "tồn kho bằng 0"):
            self.inventory.enable(1)

    def test_csv_and_xlsx_import_are_static_text_only_and_deduplicated(self):
        from openpyxl import Workbook

        self.assertEqual(self.inventory.import_csv(
            self.product, b"Code\r\ncsv-license-1\r\ncsv-license-2\r\n"
        ), 2)
        workbook = Workbook()
        workbook.active.append(["Code"])
        workbook.active.append(["xlsx-license"])
        stream = BytesIO()
        workbook.save(stream)
        self.assertEqual(self.inventory.import_xlsx(self.product, stream.getvalue()), 1)
        bad = Workbook()
        bad.active["A1"] = "=1+1"
        bad.active["A1"].data_type = "f"
        stream = BytesIO()
        bad.save(stream)
        with self.assertRaisesRegex(ValueError, "công thức"):
            self.inventory.import_xlsx(self.product, stream.getvalue())
        with self.assertRaisesRegex(ValueError, "đã có"):
            self.inventory.import_csv(self.product, b"csv-license-1\n")
        self.assertEqual(self.inventory.summary(self.product)["available"], 3)

    def test_batches_expire_and_manual_adjustments_are_audited(self):
        self.inventory.add(self.product, "expired-license", source="TXT",
                           expires_at="2020-01-01T00:00:00+00:00")
        summary = self.inventory.summary(self.product)
        self.assertEqual((summary["available"], summary["expired"]), (0, 1))
        self.assertEqual(self.inventory.add(self.product, "manual-license"), 1)
        row = self.inventory.admin_items()[0]
        self.assertEqual(row["state"], "AVAILABLE")
        self.assertEqual(self.inventory.expire_items(self.product, [row["id"]], "Operator correction"), 1)
        summary = self.inventory.summary(self.product)
        self.assertEqual((summary["available"], summary["expired"]), (0, 2))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_batches WHERE product=?", (self.product,),
            ).fetchone()[0], 2)
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_audit WHERE product=?", (self.product,),
            ).fetchone()[0], 4)
            self.assertEqual(db.execute(
                "SELECT action FROM internal_inventory_audit WHERE product=? ORDER BY id DESC LIMIT 1",
                (self.product,),
            ).fetchone()[0], "EXPIRE")

    def test_v1_inventory_migration_preserves_encrypted_items(self):
        path = Path(self.shop.path).with_name("legacy-inventory.sqlite")
        legacy_shop = Shop(path)
        product = ProductAdmin(legacy_shop).save(0, "Legacy encrypted keys", 10000, 0)
        key = bytes(range(32))
        value = "legacy-private-code"
        fingerprint_key = hmac.digest(key, b"bwd-internal-inventory/fingerprint/v1", "sha256")
        fingerprint = hmac.digest(fingerprint_key, value.encode(), "sha256").hex()
        nonce = b"legacy-nonce"
        ident = 101
        ciphertext = nonce + AESGCM(key).encrypt(nonce, value.encode(), f"inventory:{product}:{ident}".encode())
        with closing(legacy_shop.connect()) as db, db:
            db.executescript(f"""
                INSERT INTO schema_versions(component,version) VALUES ('internal_inventory',1);
                CREATE TABLE internal_inventory_products(product INTEGER PRIMARY KEY REFERENCES products(id) ON DELETE RESTRICT);
                INSERT INTO internal_inventory_products VALUES ({product});
                CREATE TABLE internal_inventory_items (
                    id INTEGER PRIMARY KEY, product INTEGER NOT NULL REFERENCES internal_inventory_products(product),
                    fingerprint TEXT NOT NULL UNIQUE, ciphertext BLOB NOT NULL,
                    state TEXT NOT NULL CHECK(state IN ('AVAILABLE','RESERVED','DELIVERED')),
                    order_id TEXT REFERENCES orders(id), UNIQUE(order_id,id),
                    CHECK((state='AVAILABLE' AND order_id IS NULL) OR
                          (state IN ('RESERVED','DELIVERED') AND order_id IS NOT NULL))
                );
                CREATE INDEX internal_inventory_available ON internal_inventory_items(product,state,id);
                CREATE TABLE internal_inventory_deliveries(order_id TEXT PRIMARY KEY REFERENCES orders(id),ciphertext BLOB NOT NULL);
            """)
            db.execute("INSERT INTO internal_inventory_items(id,product,fingerprint,ciphertext,state) VALUES (?,?,?,?,?)",
                       (ident, product, fingerprint, ciphertext, "AVAILABLE"))
        inventory = InternalInventory(legacy_shop, key)
        with closing(legacy_shop.connect()) as db:
            item = db.execute("SELECT * FROM internal_inventory_items WHERE id=?", (ident,)).fetchone()
            version = db.execute("SELECT version FROM schema_versions WHERE component='internal_inventory'").fetchone()[0]
            violations = db.execute("PRAGMA foreign_key_check").fetchall()
        self.assertEqual(inventory._open_item(item["id"], item["product"], item["ciphertext"]), value)
        self.assertIsNone(item["batch_id"])
        self.assertIsNone(item["expires_at"])
        self.assertEqual(version, 3)
        self.assertEqual(violations, [])

    def test_insufficient_inventory_does_not_partially_allocate(self):
        self.inventory.add(self.product, "only-one")
        order, _ = self.shop.checkout(34, self.product, 1)
        self.shop.confirm_mock(34, order)
        # Exercise a legacy/corrupt order mismatch without allowing a partial claim.
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE orders SET qty=2 WHERE id=?", (order,))
        self.assertIsNone(self.shop.fulfill_mock(order))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE state='RESERVED' AND order_id=?",
                (order,),
            ).fetchone()[0], 1)
            self.assertTrue(db.execute(
                "SELECT 1 FROM mock_delivery_reviews WHERE order_id=?", (order,),
            ).fetchone())

    def test_missing_or_wrong_key_never_falls_back_to_synthetic_delivery(self):
        self.inventory.add(self.product, "private-license")
        pending_order, _ = self.shop.checkout(35, self.product, 1)
        without_key = Shop(self.shop.path)
        with self.assertRaisesRegex(ValueError, "INTERNAL_INVENTORY_KEY"):
            without_key.confirm_mock(35, pending_order)
        with closing(self.shop.connect()) as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM mock_payments WHERE order_id=?", (pending_order,),
            ).fetchone())
            self.assertEqual(db.execute(
                "SELECT stock FROM products WHERE id=?", (self.product,),
            ).fetchone()[0], 1)
        order, _ = self.shop.checkout(36, self.product, 1)
        self.shop.confirm_mock(36, order)
        wrong_key_before_delivery = Shop(self.shop.path)
        wrong_key_before_delivery.configure_internal_inventory(b"x" * 32)
        self.assertIsNone(wrong_key_before_delivery.fulfill_mock(order))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT state FROM internal_inventory_items WHERE product=?", (self.product,),
            ).fetchone()[0], "RESERVED")
        self.assertTrue(self.shop.retry_mock_delivery(order, "Correct key restored"))
        self.assertEqual(self.shop.fulfill_mock(order), "Mã sản phẩm:\nprivate-license")
        restarted_without_key = Shop(self.shop.path)
        self.assertIsNone(restarted_without_key.fulfill_mock(order))

        wrong_key = Shop(self.shop.path)
        wrong_key.configure_internal_inventory(b"x" * 32)
        self.assertIsNone(wrong_key.fulfill_mock(order))

    def test_wrong_key_quarantines_order_and_worker_continues_with_next_order(self):
        self.inventory.add(self.product, "protected-license")
        bad_order, _ = self.shop.checkout(37, self.product, 1)
        self.shop.confirm_mock(37, bad_order)
        good_order, _ = self.shop.checkout(38, 1, 1)
        self.shop.confirm_mock(38, good_order)
        bad_worker = Shop(self.shop.path)
        bad_worker.configure_internal_inventory(b"z" * 32)

        self.assertIsNone(bad_worker.fulfill_mock())
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM mock_delivery_reviews WHERE order_id=?", (bad_order,),
            ).fetchone()[0], 1)
        next_delivery = bad_worker.fulfill_mock()
        self.assertTrue(next_delivery.startswith("Mã mô phỏng LHB-"))
        self.assertEqual(self.shop.orders(38)[0]["id"], good_order)
        from shop import mock_reply
        self.assertIn("đối soát", mock_reply(bad_worker, 37, ["/pay", bad_order], "MOCK"))

    def test_oversized_rendered_delivery_is_rejected_before_mock_payment(self):
        codes = "\n".join(f"{'x' * 490}-{index}" for index in range(8))
        self.inventory.add(self.product, codes)
        order, _ = self.shop.checkout(39, self.product, 8)
        with self.assertRaisesRegex(ValueError, "giới hạn"):
            self.shop.confirm_mock(39, order)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE state='AVAILABLE'"
            ).fetchone()[0], 8)
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE order_id=?", (order,),
            ).fetchone()[0], 0)
            self.assertIsNone(db.execute(
                "SELECT 1 FROM mock_payments WHERE order_id=?", (order,),
            ).fetchone())

    def test_utf16_delivery_limit_handles_non_bmp_characters(self):
        codes = "\n".join(f"{'😀' * 250}-{index}" for index in range(8))
        self.inventory.add(self.product, codes)
        order, _ = self.shop.checkout(43, self.product, 8)
        with self.assertRaisesRegex(ValueError, "giới hạn"):
            self.shop.confirm_mock(43, order)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM internal_inventory_items WHERE state='AVAILABLE'"
            ).fetchone()[0], 8)

    def test_review_retry_requires_complete_available_stock_and_requeues_atomically(self):
        self.inventory.add(self.product, "reviewed-license")
        order, _ = self.shop.checkout(40, self.product, 1)
        self.shop.confirm_mock(40, order)
        wrong = Shop(self.shop.path)
        wrong.configure_internal_inventory(b"w" * 32)
        self.assertIsNone(wrong.fulfill_mock(order))
        self.assertTrue(self.shop.retry_mock_delivery(order, "Corrected key loaded"))
        self.assertEqual(self.shop.fulfill_mock(order), "Mã sản phẩm:\nreviewed-license")


    def test_preview_masks_codes_batch_cost_quarantine_and_aggregate_export(self):
        preview = self.inventory.preview_import(self.product, "CSV", b"Code\nprivate-mock-code\nother-mock-code\n")
        self.assertEqual((preview["count"], preview["duplicate_count"], preview["ready"]), (2, 0, True))
        self.assertNotIn("private-mock-code", str(preview))
        short_preview = self.inventory.preview_import(self.product, "TEXT", "xy")
        self.assertEqual(short_preview["sample"], ["••"])
        self.assertEqual(self.inventory.import_csv(
            self.product, b"Code\nprivate-mock-code\nother-mock-code\n", cost_vnd=4200,
        ), 2)
        duplicate = self.inventory.preview_import(self.product, "CSV", b"private-mock-code\n")
        self.assertEqual((duplicate["duplicate_count"], duplicate["ready"]), (1, False))
        item = self.inventory.admin_items()[0]
        self.assertEqual(item["cost_vnd"], 4200)
        self.assertEqual(self.inventory.quarantine_items(self.product, [item["id"]], "Mock recall"), 1)
        summary = self.inventory.summary(self.product)
        self.assertEqual((summary["available"], summary["quarantined"], summary["low_stock"]), (1, 1, True))
        batch = self.inventory.batch_report()[0]
        self.assertEqual((batch["cost_vnd"], batch["quarantined"], batch["available"]), (4200, 1, 1))
        self.assertNotIn("ciphertext", batch.keys())

    def test_reservation_prefers_nearest_expiry(self):
        self.inventory.add(self.product, "expires-later", expires_at="2099-01-01T00:00:00+00:00")
        self.inventory.add(self.product, "expires-sooner", expires_at="2098-01-01T00:00:00+00:00")
        order, _ = self.shop.checkout(51, self.product, 1)
        self.shop.confirm_mock(51, order)
        self.assertEqual(self.shop.fulfill_mock(order), "Mã sản phẩm:\nexpires-sooner")

    def test_expired_inventory_is_committed_before_payment_reservation_attempt(self):
        self.inventory.add(self.product, "already-expired", expires_at="2020-01-01T00:00:00+00:00")
        order, _ = self.shop.checkout(52, self.product, 1)
        with self.assertRaisesRegex(ValueError, "Kho mã không đủ"):
            self.shop.confirm_mock(52, order)
        with closing(self.shop.connect()) as db:
            item = db.execute("SELECT state FROM internal_inventory_items").fetchone()[0]
            stock = db.execute("SELECT stock FROM products WHERE id=?", (self.product,)).fetchone()[0]
            paid = db.execute("SELECT COUNT(*) FROM mock_payments WHERE order_id=?", (order,)).fetchone()[0]
            reserved = db.execute("SELECT COUNT(*) FROM internal_inventory_items WHERE state='RESERVED'").fetchone()[0]
        self.assertEqual((item, stock, paid, reserved), ("EXPIRED", 0, 0, 0))


if __name__ == "__main__":
    unittest.main()
