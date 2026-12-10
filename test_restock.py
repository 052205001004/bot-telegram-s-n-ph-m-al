from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from restock import Restock, restock_reply
from shop import Shop


class RestockTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.restock = Restock(self.shop)
        self.shop.seed()

    def stock(self, amount):
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE products SET stock=? WHERE id=1", (amount,))

    def test_only_stock_increases_create_events_for_subscribers(self):
        self.restock.subscribe(1, 1)
        self.restock.subscribe(1, 1)
        self.restock.subscribe(3, 1)
        self.stock(0)
        self.stock(3)
        self.stock(3)
        self.stock(2)
        events = self.restock.unread(1)
        self.assertEqual([(e["added"], e["stock"]) for e in events], [(3, 3)])
        self.assertEqual(self.restock.unread(2), [])
        self.assertEqual(self.restock.unread(3)[0]["id"], events[0]["id"])
        self.assertIn("/buy 1 1", restock_reply(self.restock, 1, ["/notifications"]))

    def test_inbox_survives_restart_and_only_owner_can_ack(self):
        self.restock.subscribe(1, 1)
        self.stock(21)
        restarted = Restock(Shop(self.shop.path))
        event = restarted.unread(1)[0]["id"]
        self.assertFalse(restarted.acknowledge(2, event))
        self.assertTrue(restarted.acknowledge(1, event))
        self.assertTrue(restarted.acknowledge(1, event))
        restarted.unsubscribe(1, 1)
        self.stock(22)
        self.assertEqual(restarted.unread(1), [])

    def test_stock_rollback_rolls_back_notification(self):
        self.restock.subscribe(1, 1)
        with self.assertRaises(RuntimeError):
            with closing(self.shop.connect()) as db, db:
                db.execute("UPDATE products SET stock=21 WHERE id=1")
                raise RuntimeError("rollback")
        self.assertEqual(self.restock.unread(1), [])
        self.assertEqual(self.shop.catalog()[0]["stock"], 20)

    def test_push_skips_unsubscribed_and_does_not_duplicate_after_restart(self):
        from unittest.mock import Mock

        self.restock.subscribe(1, 1)
        self.restock.subscribe(2, 1)
        self.stock(21)
        self.restock.unsubscribe(2, 1)
        self.restock.subscribe(2, 1)
        send = Mock()
        self.assertTrue(self.restock.deliver_one(send))
        self.assertFalse(Restock(Shop(self.shop.path)).deliver_one(send))
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.kwargs["chat_id"], 1)

    def test_push_timeout_requires_review(self):
        from unittest.mock import Mock

        self.restock.subscribe(1, 1)
        self.stock(21)
        send = Mock(side_effect=TimeoutError)
        self.assertFalse(self.restock.deliver_one(send))
        self.assertFalse(Restock(Shop(self.shop.path)).deliver_one(send))
        send.assert_called_once()
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT send_state FROM restock_inbox").fetchone()[0],
                             "NEEDS_REVIEW")

    def test_supplier_snapshot_generates_separate_opt_in_events(self):
        from unittest.mock import Mock
        from catalog_snapshot import CatalogSnapshot
        from supplier import SupplierProduct
        from supplier_restock import SupplierRestock

        snapshot = CatalogSnapshot(self.shop)
        feed = SupplierRestock(self.shop)
        snapshot.store([SupplierProduct("sku", "Fixture", 159000, 0, "account")], 1)
        feed.subscribe(12, 1)
        snapshot.store([SupplierProduct("sku", "Fixture", 159000, 2, "account")], 2)
        snapshot.store([SupplierProduct("sku", "Fixture", 159000, 2, "account")], 3)
        self.assertEqual(len(feed.unread(12)), 1)
        self.assertEqual(self.restock.unread(12), [])
        send = Mock()
        self.assertTrue(feed.deliver_one(send))
        self.assertIn("/catalog", send.call_args.kwargs["text"])
        self.assertFalse(feed.deliver_one(send))
