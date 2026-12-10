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

    def test_mock_restock_notice_uses_assigned_category_markup(self):
        category = self.shop.categories.create("AI packages")
        self.shop.categories.assign("MOCK", 1, category)
        self.shop.pricing.set_rule(1, "category", category, 2500)
        self.restock.subscribe(1, 1)
        self.stock(21)

        message = self.restock.format_event(self.restock.unread(1)[0])

        self.assertIn("199,000 đ", message)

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
        self.assertEqual(send.call_args.kwargs["reply_markup"]["inline_keyboard"][0][0]["callback_data"],
                         "restock_buy:1")

    def test_private_restock_button_creates_one_mock_order(self):
        from unittest.mock import Mock
        from restock import handle_restock_callback

        owner = 17
        self.shop.languages.set(owner, "en")
        self.restock.subscribe(owner, 1)
        self.stock(21)
        notification = Mock()
        self.restock.deliver_one(notification)
        button = notification.call_args.kwargs["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["text"], "🛒 Buy now")

        send = Mock()
        query = {
            "id": "callback-1", "from": {"id": owner},
            "message": {"message_id": 12, "chat": {"type": "private", "id": owner}},
            "data": button["callback_data"],
        }
        self.assertTrue(handle_restock_callback(query, self.restock, self.shop, None, "MOCK", send))
        self.assertIn("Test order", next(call.kwargs["text"] for call in send.call_args_list
                                          if call.args == ("sendMessage",)))
        self.assertTrue(any(call.args == ("answerCallbackQuery",) for call in send.call_args_list))
        self.assertEqual(len(self.shop.orders(owner)), 1)
        handle_restock_callback(query, self.restock, self.shop, None, "MOCK", send)
        self.assertEqual(len(self.shop.orders(owner)), 1)

        forged = dict(query, id="callback-2", message={
            "chat": {"type": "group", "id": -100},
        })
        handle_restock_callback(forged, self.restock, self.shop, None, "MOCK", send)
        self.assertEqual(len(self.shop.orders(owner)), 1)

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

    def test_abandoned_push_moves_to_review_and_can_be_safely_resolved(self):
        from unittest.mock import Mock

        self.restock.subscribe(1, 1)
        self.stock(21)
        with closing(self.shop.connect()) as db, db:
            event = db.execute("SELECT id FROM restock_events").fetchone()[0]
            db.execute("UPDATE restock_inbox SET send_state='SENDING',sending_at='2000-01-01 00:00:00'")

        send = Mock()
        restarted = Restock(Shop(self.shop.path))

        self.assertFalse(restarted.deliver_one(send))
        send.assert_not_called()
        with closing(self.shop.connect()) as db:
            state = db.execute("SELECT send_state FROM restock_inbox").fetchone()[0]
        self.assertEqual(state, "NEEDS_REVIEW")
        self.assertEqual(
            restarted.review_delivery(1, event, "retry", "verified not delivered", actor=99),
            "PENDING",
        )
        self.assertTrue(restarted.deliver_one(send))
        with closing(self.shop.connect()) as db:
            review = db.execute(
                "SELECT decision,evidence,actor FROM restock_delivery_reviews"
            ).fetchone()
        self.assertEqual(tuple(review), ("retry", "verified not delivered", 99))

    def test_delivery_retry_requires_an_active_subscription(self):
        from unittest.mock import Mock

        self.restock.subscribe(1, 1)
        self.stock(21)
        self.assertFalse(self.restock.deliver_one(Mock(side_effect=TimeoutError)))
        with closing(self.shop.connect()) as db:
            event = db.execute("SELECT id FROM restock_events").fetchone()[0]
        self.restock.unsubscribe(1, 1)

        with self.assertRaisesRegex(ValueError, "không đăng ký"):
            self.restock.review_delivery(1, event, "retry", "verified not delivered", actor=99)

        with closing(self.shop.connect()) as db:
            state = db.execute("SELECT send_state FROM restock_inbox").fetchone()[0]
        self.assertEqual(state, "NEEDS_REVIEW")
        self.assertFalse(self.restock.deliver_one(Mock()))

    def test_old_sending_rows_are_migrated_to_review_without_resend(self):
        from unittest.mock import Mock

        self.restock.subscribe(1, 1)
        self.stock(21)
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE restock_inbox SET send_state='SENDING'")
            db.execute("ALTER TABLE restock_inbox DROP COLUMN sending_at")
            db.execute("DROP TABLE restock_delivery_reviews")
            db.execute("UPDATE schema_versions SET version=1 WHERE component='restock_delivery'")

        restarted = Restock(Shop(self.shop.path))
        send = Mock()

        self.assertFalse(restarted.deliver_one(send))
        send.assert_not_called()
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT send_state FROM restock_inbox").fetchone()[0],
                             "NEEDS_REVIEW")

    def test_legacy_processing_callback_with_order_is_not_replayed_after_migration(self):
        from contextlib import closing
        from unittest.mock import Mock
        from restock import handle_restock_callback

        owner, message_id, product = 9, 91, 1
        self.shop.languages.set(owner, "en")
        self.shop.checkout(owner, product, 1)  # Old callback code had no idempotency key.
        claimed, _ = self.restock.claim_callback(9, 91, 1)
        self.assertTrue(claimed)
        with closing(self.shop.connect()) as db, db:
            db.execute("ALTER TABLE restock_callback_actions DROP COLUMN processing_at")
            db.execute("UPDATE schema_versions SET version=1 WHERE component='restock_callback_actions'")

        restarted = Restock(Shop(self.shop.path))
        claimed, row = restarted.claim_callback(owner, message_id, product)

        self.assertFalse(claimed)
        self.assertEqual(row["state"], "FAILED")
        self.assertEqual(row["response"], "legacy:needs-review")
        query = {
            "id": "legacy-callback", "from": {"id": owner},
            "message": {"message_id": message_id, "chat": {"type": "private", "id": owner}},
            "data": f"restock_buy:{product}",
        }
        send = Mock()
        handle_restock_callback(query, restarted, self.shop, None, "MOCK", send)

        self.assertEqual(len(self.shop.orders(owner)), 1)
        messages = [call.kwargs["text"] for call in send.call_args_list
                    if call.args == ("sendMessage",)]
        self.assertEqual(len(messages), 1)
        self.assertIn("Check /orders first", messages[0])

    def test_interrupted_mock_button_resumes_same_order_after_restart(self):
        from unittest.mock import Mock, patch
        from restock import handle_restock_callback

        owner = 71
        query = {
            "id": "callback-crash", "from": {"id": owner},
            "message": {"message_id": 55, "chat": {"type": "private", "id": owner}},
            "data": "restock_buy:1",
        }
        send = Mock()
        with patch.object(self.restock, "finish_callback", side_effect=RuntimeError("crash")):
            with self.assertRaises(RuntimeError):
                handle_restock_callback(query, self.restock, self.shop, None, "MOCK", send)
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE restock_callback_actions SET processing_at='2000-01-01 00:00:00' "
                "WHERE owner=? AND message_id=55 AND product=1", (owner,),
            )

        restarted = Restock(Shop(self.shop.path))
        resumed = Mock()
        handle_restock_callback(query, restarted, self.shop, None, "MOCK", resumed)

        self.assertEqual(len(self.shop.orders(owner)), 1)
        messages = [call.kwargs["text"] for call in resumed.call_args_list
                    if call.args == ("sendMessage",)]
        self.assertEqual(len(messages), 1)
        self.assertIn(self.shop.orders(owner)[0]["id"], messages[0])

    def test_interrupted_stars_button_resumes_same_invoice_after_restart(self):
        from unittest.mock import Mock, patch
        from restock import handle_restock_callback
        from stars_sandbox import StarsSandbox

        owner = 72
        sandbox = StarsSandbox(self.shop, bytes(32), 7)
        query = {
            "id": "stars-callback-crash", "from": {"id": owner},
            "message": {"message_id": 56, "chat": {"type": "private", "id": owner}},
            "data": "restock_buy:1",
        }
        send = Mock()
        with patch.object(self.restock, "finish_callback", side_effect=RuntimeError("crash")):
            with self.assertRaises(RuntimeError):
                handle_restock_callback(query, self.restock, self.shop, sandbox, "STARS_TEST", send)
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE restock_callback_actions SET processing_at='2000-01-01 00:00:00' "
                "WHERE owner=? AND message_id=56 AND product=1", (owner,),
            )

        restarted_restocker = Restock(Shop(self.shop.path))
        restarted_sandbox = StarsSandbox(Shop(self.shop.path), bytes(32), 7)
        resumed = Mock()
        handle_restock_callback(query, restarted_restocker, self.shop, restarted_sandbox,
                                "STARS_TEST", resumed)

        self.assertEqual(len(self.shop.orders(owner)), 1)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM stars_invoices WHERE order_id IN "
                "(SELECT id FROM orders WHERE owner=?)", (owner,),
            ).fetchone()[0], 1)
        self.assertEqual(sum(call.args == ("sendInvoice",) for call in resumed.call_args_list), 1)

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
        self.assertNotIn("reply_markup", send.call_args.kwargs)
        denied = Mock()
        from restock import handle_restock_callback
        self.assertTrue(handle_restock_callback({
            "id": "read-only-callback", "from": {"id": 12},
            "message": {"chat": {"type": "private", "id": 12}},
            "data": "restock_buy:1",
        }, feed, self.shop, None, "LIVE_READ_ONLY", denied))
        self.assertTrue(any(call.args == ("answerCallbackQuery",) for call in denied.call_args_list))
        self.assertEqual(self.shop.orders(12), [])
        self.assertFalse(feed.deliver_one(send))
