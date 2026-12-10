import tempfile
import unittest
from pathlib import Path

from fulfillment import Fulfillment
from refunds import Refunds
from shop import Shop
from stars import Stars
from wallet import wallet_reply


class WalletTests(unittest.TestCase):
    def test_history_is_mode_and_owner_scoped(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            mock_order, _ = shop.checkout(7, 1, 1)
            shop.pay_mock(7, mock_order)
            stars = Stars(shop, bytes(32))
            Fulfillment(stars)
            stars_order, _ = shop.checkout(7, 1, 1)
            invoice = stars.invoice(7, stars_order, 20)
            event = dict(id="query", currency="XTR", total_amount=20,
                         invoice_payload=invoice["payload"], telegram_payment_charge_id="charge")
            self.assertTrue(stars.precheckout(7, event))
            stars.paid(7, event)
            self.assertNotIn(stars_order, wallet_reply(shop, 7, ["Ví"], "MOCK"))
            self.assertIn(mock_order, wallet_reply(shop, 7, ["Ví"], "MOCK"))
            self.assertNotIn(mock_order, wallet_reply(shop, 7, ["Ví"], "STARS_TEST"))
            self.assertNotIn(stars_order, wallet_reply(shop, 8, ["Ví"], "STARS_TEST"))
            self.assertIn("20 XTR · Đã thanh toán", wallet_reply(shop, 7, ["Ví"], "STARS_TEST"))
            Refunds(stars).request(stars_order, "Sandbox fixture", lambda *a, **kw: True)
            result = wallet_reply(shop, 7, ["Ví"], "STARS_TEST")
            self.assertIn("20 XTR · Đã hoàn tiền", result)
            self.assertNotIn("charge", result)
