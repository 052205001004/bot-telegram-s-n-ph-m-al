import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from shop import Shop
from stars_sandbox import StarsSandbox


class SandboxTests(unittest.TestCase):
    def test_checkout_payment_and_delivery_through_updates(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "sandbox.sqlite")
            shop.seed()
            sandbox = StarsSandbox(shop, b"K" * 32, 20)
            telegram = Mock()
            message = {"from": {"id": 12}, "chat": {"id": 12, "type": "private"}}
            self.assertTrue(sandbox.handle(
                {"message": dict(message, text="/buy 1 2")}, telegram
            ))
            self.assertEqual(telegram.call_args.args, ("sendInvoice",))
            invoice = telegram.call_args.kwargs
            self.assertEqual(invoice["prices"][0]["amount"], 40)
            payment = {"invoice_payload": invoice["payload"], "currency": "XTR", "total_amount": 40}
            self.assertTrue(sandbox.handle(
                {"pre_checkout_query": dict(payment, id="query", **{"from": {"id": 12}})},
                telegram,
            ))
            self.assertTrue(telegram.call_args.kwargs["ok"])
            event = {"message": dict(message, successful_payment=dict(
                payment, telegram_payment_charge_id="sandbox-charge"
            ))}
            self.assertTrue(sandbox.handle(event, telegram))
            self.assertTrue(sandbox.handle(event, telegram))
            restarted = StarsSandbox(shop, b"K" * 32, 20)
            self.assertTrue(restarted.work(telegram))
            self.assertEqual(telegram.call_args.args, ("sendMessage",))
            self.assertEqual(telegram.call_args.kwargs["chat_id"], 12)
            self.assertFalse(restarted.work(telegram))
