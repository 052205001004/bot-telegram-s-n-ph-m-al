import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from threading import Event
from unittest.mock import Mock

from background import background
from shop import Shop
from supplier_balance import SupplierBalanceBook
from supplier_balance_alert import SupplierBalanceAlert


class SupplierBalanceAlertTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.now = 100
        self.balance = SupplierBalanceBook(self.shop, clock=lambda: self.now)
        self.balance.set_threshold(1000, "VND", 99)
        self.alert = SupplierBalanceAlert(self.shop, self.balance, 99)

    def states(self):
        with closing(self.shop.connect()) as db:
            return [row[0] for row in db.execute(
                "SELECT state FROM supplier_balance_alert_episodes ORDER BY id"
            )]

    def test_sends_once_per_low_balance_episode_to_configured_owner(self):
        send = Mock()
        self.balance.record_manual(900, "VND", 99, "fixture observation")

        self.assertTrue(self.alert.deliver_one(send))
        self.assertFalse(self.alert.deliver_one(send))
        send.assert_called_once()
        self.assertEqual(send.call_args.kwargs["chat_id"], 99)
        self.assertIn("900 VND", send.call_args.kwargs["text"])
        self.assertIn("link between the configured key and the HitMeow wallet has not been verified",
                      send.call_args.kwargs["text"])
        self.assertEqual(self.states(), ["SENT"])

    def test_recovery_allows_a_new_alert_episode(self):
        send = Mock()
        self.balance.record_manual(900, "VND", 99, "low fixture")
        self.assertTrue(self.alert.deliver_one(send))
        self.balance.record_manual(1200, "VND", 99, "recovery fixture")
        self.assertFalse(self.alert.deliver_one(send))
        self.balance.record_manual(800, "VND", 99, "second low fixture")

        self.assertTrue(self.alert.deliver_one(send))
        self.assertEqual(send.call_count, 2)
        self.assertEqual(self.states(), ["RECOVERED", "SENT"])

    def test_changed_owner_gets_alert_while_balance_remains_low(self):
        send = Mock()
        self.balance.record_manual(900, "VND", 99, "low fixture")
        self.assertTrue(self.alert.deliver_one(send))
        new_owner_alert = SupplierBalanceAlert(self.shop, self.balance, 100)

        self.assertTrue(new_owner_alert.deliver_one(send))
        self.assertFalse(new_owner_alert.deliver_one(send))
        self.assertEqual(send.call_count, 2)
        self.assertEqual([call.kwargs["chat_id"] for call in send.call_args_list], [99, 100])
        with closing(self.shop.connect()) as db:
            rows = db.execute("SELECT owner_id,state FROM supplier_balance_alert_episodes ORDER BY id").fetchall()
        self.assertEqual([tuple(row) for row in rows], [(99, "SENT"), (100, "SENT")])

    def test_ambiguous_send_is_marked_uncertain_and_not_retried(self):
        self.balance.record_manual(900, "VND", 99, "low fixture")
        send = Mock(side_effect=OSError("ambiguous transport failure"))

        with self.assertRaisesRegex(OSError, "ambiguous transport"):
            self.alert.deliver_one(send)
        self.assertFalse(self.alert.deliver_one(send))
        self.assertEqual(send.call_count, 1)
        self.assertEqual(self.states(), ["UNCERTAIN"])

    def test_unknown_or_stale_balance_does_not_alert_or_close_episode(self):
        send = Mock()
        self.balance.record_manual(900, "VND", 99, "low fixture")
        self.assertTrue(self.alert.deliver_one(send))
        self.balance.freshness_seconds = 1
        self.now = 102

        self.assertFalse(self.alert.deliver_one(send))
        self.assertEqual(send.call_count, 1)
        self.assertEqual(self.states(), ["SENT"])

    def test_background_notification_loop_uses_fake_bot_callback(self):
        delivered = Event()
        self.balance.record_manual(900, "VND", 99, "low fixture")
        send = Mock(side_effect=lambda *args, **kwargs: delivered.set())

        with background(None, send, notify=self.alert.deliver_one):
            self.assertTrue(delivered.wait(2))

        send.assert_called_once()
        self.assertEqual(self.states(), ["SENT"])


if __name__ == "__main__":
    unittest.main()
