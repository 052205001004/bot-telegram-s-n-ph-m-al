import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

from admin_web import operations, orders_page
from care import CustomerCare, customer_reply
from cart import Cart, ProductView
from order_export import order_detail
from reseller import Resellers
from shop import Shop
from stars import Stars
from telegram_ui import TelegramUI


class V91EndToEndTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "journey.sqlite"
        self.shop = Shop(self.path)
        self.shop.seed()

    def test_customer_callback_mock_delivery_order_history_and_warranty(self):
        owner = 8101
        cart = Cart(self.shop, "MOCK", lambda product: ProductView(
            "Fixture product", self.shop.mock_price(self.shop.catalog()[0]), 20,
        ) if product == 1 else None)
        ui = TelegramUI(self.shop, cart)
        query = {
            "id": "customer-journey-product", "from": {"id": owner}, "data": "shop:product:1",
            "message": {"message_id": 81, "chat": {"type": "private", "id": owner}},
        }
        replies = Mock()
        ui.handle_callback(query, None, "MOCK", replies)
        product_screen = next(call.kwargs for call in replies.call_args_list
                              if call.args == ("sendMessage",))
        buy = next(button["callback_data"] for row in product_screen["reply_markup"]["inline_keyboard"]
                   for button in row if button["callback_data"].startswith("shop:buy:"))
        ui.handle_callback({**query, "id": "customer-journey-buy", "data": buy}, None, "MOCK", replies)
        self.assertEqual(len(self.shop.orders(owner)), 1)
        order = self.shop.orders(owner)[0]["id"]
        total = self.shop.orders(owner)[0]["total"]

        self.shop.confirm_mock(owner, order, total)
        restarted_worker = Shop(self.path)
        delivery = restarted_worker.fulfill_mock(order)
        self.assertIsNotNone(delivery)
        self.assertEqual(Shop(self.path).fulfill_mock(order), delivery)
        self.assertIn("Test delivery complete", order_detail(
            restarted_worker, owner, order, "MOCK", "en",
        ))

        care = CustomerCare(restarted_worker)
        opened = customer_reply(care, owner, ["/warranty", order, "Login", "failed"], locale="en")
        self.assertIn("Warranty ticket #", opened)
        history = customer_reply(care, owner, ["/warranty_history"], locale="en")
        self.assertIn(order, history)
        self.assertIn("Warranty", customer_reply(
            care, owner, ["/ticket", "1"], locale="en",
        ))

    def test_reseller_admin_payment_review_and_restart_recovery(self):
        partner = Resellers(self.shop)
        key_id, _ = partner.issue("offline partner")
        reseller_order = partner.checkout(key_id, "journey-request", 1, 1)["id"]
        reseller_total = self.shop.orders(-key_id)[0]["total"]
        delivered = partner.confirm_mock(key_id, reseller_order, reseller_total)
        self.assertEqual(delivered["status"], "delivered")

        owner = 8201
        stars_order, _ = self.shop.checkout(owner, 1, 1)
        stars = Stars(self.shop, b"e" * 32)
        invoice = stars.invoice(owner, stars_order, 3)
        payment = {
            "id": "journey-precheckout", "invoice_payload": invoice["payload"],
            "currency": "XTR", "total_amount": 3,
        }
        self.assertTrue(stars.precheckout(owner, payment))
        self.assertEqual(stars.paid(owner, {
            **payment, "telegram_payment_charge_id": "offline-charge-8201",
        }), stars_order)
        self.assertTrue(stars.prepare_delivery(stars_order, "fixture delivery"))
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE stars_jobs SET state='SENDING', sending_at=datetime('now','-121 seconds') "
                "WHERE order_id=?", (stars_order,),
            )

        recovered_shop = Shop(self.path)
        CustomerCare(recovered_shop)
        recovered_stars = Stars(recovered_shop, b"e" * 32)
        self.assertFalse(recovered_stars.deliver_one(
            lambda *args, **kwargs: self.fail("stale delivery must not replay"),
        ))
        self.assertIn("Chờ đối soát", orders_page(recovered_shop))
        dashboard = operations(recovered_shop, "MOCK", delivery_review_enabled=True)
        self.assertIn("NEEDS_REVIEW", dashboard)
        self.assertIn("confirm-sent", dashboard)
        self.assertEqual(
            recovered_stars.review_delivery(stars_order, "confirm-sent", "offline evidence checked"),
            "SENT",
        )
        self.assertEqual(Stars(Shop(self.path), b"e" * 32).history(owner)[0]["state"], "SENT")

        final_partner = Resellers(Shop(self.path))
        self.assertEqual(final_partner.lookup(key_id, reseller_order)["status"], "delivered")
        self.assertIn(reseller_order, orders_page(Shop(self.path)))
