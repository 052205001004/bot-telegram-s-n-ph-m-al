import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from care import CustomerCare, customer_reply
from shop import Shop
from telegram_admin import TelegramAdmin


class CustomerCareTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.shop = Shop(Path(directory.name) / "test.sqlite")
        self.shop.seed()
        self.care = CustomerCare(self.shop)

    def test_account_and_support(self):
        self.assertEqual(self.care.register(1), self.care.register(1))
        account = customer_reply(self.care, 1, ["/account"], locale="en")
        self.assertIn("Paid: 0 VND · 0 XTR", account)
        self.assertIn("#1", customer_reply(self.care, 1, ["/support", "Cần", "giúp"]))
        self.assertEqual(len(self.care.list(1)), 1)
        self.assertEqual(self.care.list(2), [])
        with self.assertRaises(ValueError):
            self.care.create(1, " ")

    def test_faq_and_support_guidance_are_localized_and_match_available_commands(self):
        faq = customer_reply(self.care, 1, ["/faq"], locale="en")
        self.assertIn("/catalog", faq)
        self.assertIn("/ticket_reply", faq)
        self.assertIn("MOCK never charges real money", faq)
        self.assertIn("/faq", customer_reply(self.care, 1, ["/support"], locale="en"))

    def test_customer_can_reply_to_owned_open_ticket_and_read_thread(self):
        ticket = self.care.create(31, "The first message")

        self.assertEqual(
            customer_reply(self.care, 31, ["/ticket_reply", str(ticket), "More", "details"]),
            f"Đã gửi phản hồi cho yêu cầu #{ticket}.",
        )
        thread = customer_reply(self.care, 31, ["/ticket", str(ticket)])
        self.assertIn("The first message", thread)
        self.assertIn("More details", thread)
        self.assertEqual(
            customer_reply(self.care, 32, ["/ticket_reply", str(ticket), "Private"]),
            "Không tìm thấy yêu cầu của bạn.",
        )
        self.assertEqual(
            customer_reply(self.care, 32, ["/ticket_reply", str(ticket), "x" * 501]),
            "Không tìm thấy yêu cầu của bạn.",
        )
        self.assertNotIn("Private", customer_reply(self.care, 31, ["/ticket", str(ticket)]))

        too_long = customer_reply(self.care, 31, ["/ticket_reply", str(ticket), "x" * 501])
        self.assertIn("500", too_long)

    def test_dashboard_thread_batch_caps_messages_and_reports_older_count(self):
        tickets = [self.care.create(80 + index, f"Question {index}") for index in range(3)]
        admin = TelegramAdmin(self.shop, [99])
        for ticket in tickets:
            for index in range(4):
                self.assertIn("Đã gửi phản hồi", admin.reply(99, ["/admin_reply", str(ticket), f"reply{index}"]))

        threads = self.care.messages_for_tickets(tickets, per_ticket_limit=2, total_limit=5)

        self.assertEqual(sum(len(thread["messages"]) for thread in threads.values()), 5)
        self.assertEqual(threads[tickets[-1]]["total"], 4)
        self.assertEqual([message["body"] for message in threads[tickets[-1]]["messages"]], ["reply2", "reply3"])

    def test_ticket_migration_preserves_legacy_ticket_rows(self):
        ticket = self.care.create(41, "Legacy ticket")
        with closing(self.shop.connect()) as db, db:
            db.execute("DROP TABLE ticket_messages")
            db.execute("UPDATE schema_versions SET version=2 WHERE component='customer_care'")

        upgraded = CustomerCare(self.shop)

        self.assertEqual(upgraded.ticket(41, ticket)["body"], "Legacy ticket")
        self.assertEqual(upgraded.messages(ticket), [])

    def test_profile_totals_keep_confirmed_vnd_and_xtr_separate(self):
        from refunds import Refunds
        from stars_sandbox import StarsSandbox

        owner = 33
        _, vnd_total = self.shop.checkout(owner, 1, 2)
        self.shop.pay_mock(owner, self.shop.orders(owner)[0]["id"])
        sandbox = StarsSandbox(self.shop, bytes(32), 7)
        invoice = sandbox.create_invoice(owner, 1, 1)
        payment = dict(
            currency="XTR", total_amount=7, invoice_payload=invoice["payload"],
            id="profile-query", telegram_payment_charge_id="profile-charge",
        )
        self.assertTrue(sandbox.stars.precheckout(owner, payment))
        sandbox.stars.paid(owner, payment)
        profile = customer_reply(self.care, owner, ["/account"], locale="en")
        self.assertIn(f"Paid: {vnd_total:,} VND · 7 XTR", profile)
        stars_order = sandbox.stars.history(owner)[0]["order_id"]
        Refunds(sandbox.stars).request(stars_order, "Customer request", lambda *args, **kwargs: True)
        profile = customer_reply(self.care, owner, ["/account"], locale="en")
        self.assertIn(f"Paid: {vnd_total:,} VND · 0 XTR", profile)

    def test_warranty_requires_delivered_owned_order(self):
        order, _ = self.shop.checkout(1, 1, 1)
        with self.assertRaises(ValueError):
            self.care.create(1, "Lỗi", order)
        self.shop.pay_mock(1, order)
        with self.assertRaises(ValueError):
            self.care.create(2, "Lỗi", order)
        first = self.care.create(1, "Lỗi", order)
        self.assertEqual(first, self.care.create(1, "Lỗi", order))
        self.assertEqual(len(self.care.list(1)), 1)

    def test_stars_warranty_requires_delivery_and_correct_owner(self):
        from stars import Stars

        order, _ = self.shop.checkout(1, 1, 1)
        stars = Stars(self.shop, bytes(32))
        invoice = stars.invoice(1, order, 20)
        payment = dict(id="test", invoice_payload=invoice["payload"], currency="XTR",
                       total_amount=20, telegram_payment_charge_id="test-charge")
        self.assertTrue(stars.precheckout(1, payment))
        stars.paid(1, payment)
        with self.assertRaises(ValueError):
            self.care.create(1, "Chưa giao", order)
        stars.prepare_delivery(order, "fixture")
        self.assertTrue(stars.deliver_one(lambda *args, **kwargs: None))
        with self.assertRaises(ValueError):
            self.care.create(2, "Không phải chủ đơn", order)
        self.assertIsNotNone(self.care.create(1, "Đã giao", order))
        from refunds import Refunds
        Refunds(stars).reconcile_event(1, payment)
        with self.assertRaises(ValueError):
            self.care.create(1, "Sau hoàn tiền", order)

    def test_warranty_history_filters_before_paging(self):
        ids = []
        for _ in range(11):
            order, _ = self.shop.checkout(1, 1, 1)
            self.shop.pay_mock(1, order)
            ids.append(self.care.create(1, "Report", order))
        self.care.create(1, "General support")
        other_order, _ = self.shop.checkout(2, 1, 1)
        self.shop.pay_mock(2, other_order)
        other_id = self.care.create(2, "Other customer", other_order)
        first = customer_reply(self.care, 1, ["/warranty_history"], locale="en")
        self.assertIn("/warranty_history 2", first)
        self.assertIn(f"#{ids[-1]} ·", first)
        self.assertNotIn(f"#{ids[0]} ·", first)
        self.assertNotIn(other_order, first)
        self.assertIn(f"#{ids[0]} ·", customer_reply(self.care, 1, ["/warranty_history", "2"]))
        self.assertIn("Use /warranty_history", customer_reply(self.care, 1, ["/warranty_history", "-1"], locale="en"))
        self.assertEqual(customer_reply(self.care, 1, ["/ticket", str(other_id)], locale="en"),
                         "Your ticket could not be found.")
        self.assertIn("no warranty", customer_reply(self.care, 3, ["/warranty_history"], locale="en"))

    def test_slot_email_boundary_for_current_catalog(self):
        from catalog_snapshot import CatalogSnapshot
        from supplier import SupplierProduct
        from supplier_checkout import SupplierCheckout
        from stars_sandbox import StarsSandbox
        catalog = CatalogSnapshot(self.shop)
        catalog.store([SupplierProduct("slot-demo", "Slot", 1000, 1, "slot")], 10)
        sandbox = StarsSandbox(self.shop, bytes(32), 2)
        checkout = SupplierCheckout(self.shop, catalog, sandbox.stars, sandbox.fulfillment, 1000, clock=lambda: 11)
        with self.assertRaises(ValueError):
            checkout.quote(1, 1, 1)
        self.assertIn("Slot email changes are currently unavailable", customer_reply(self.care, 1, ["/warranty"], locale="en"))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0], 0)
