from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from pathlib import Path
from threading import Event, Thread
from contextlib import closing
from threading import Barrier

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
        self.assertIn("#2", customer_reply(self.care, 1, ["/paysupport", "Invoice", "question"], locale="en"))
        self.assertEqual(len(self.care.list(1)), 2)
        self.assertEqual(self.care.list(2), [])
        with self.assertRaises(ValueError):
            self.care.create(1, " ")

    def test_faq_and_support_guidance_are_localized_and_match_available_commands(self):
        faq = customer_reply(self.care, 1, ["/faq"], locale="en")
        self.assertIn("/catalog", faq)
        self.assertIn("/ticket_reply", faq)
        self.assertIn("MOCK never charges real money", faq)
        self.assertIn("/paysupport", faq)
        self.assertIn("/faq", customer_reply(self.care, 1, ["/support"], locale="en"))

    def test_reseller_self_service_application_and_one_time_key_lifecycle(self):
        from reseller import ApiError, Resellers

        application = customer_reply(self.care, 4101, ["/api_register", "Demo", "shop"])
        self.assertIn("chờ", application)
        self.assertIn("awaiting admin approval", customer_reply(
            self.care, 4101, ["/api_register", "Demo", "shop"], locale="en"))
        self.assertIn("chưa được duyệt", customer_reply(self.care, 4101, ["/api_key"]))
        admin = TelegramAdmin(self.shop, [77])
        self.assertIn("/admin_reseller_approve 4101", admin.reply(77, ["/admin_reseller_pending"]))
        self.assertIn("duyệt", admin.reply(77, ["/admin_reseller_approve", "4101"]))
        key_reply = customer_reply(self.care, 4101, ["/api_key"])
        token = key_reply.splitlines()[-1]
        api = Resellers(self.shop)
        key_id = api.authenticate("Bearer " + token, "orders:create")
        self.assertIn("chỉ hiển thị", key_reply)
        self.assertIn("đã có khóa", customer_reply(self.care, 4101, ["/api_key"]))
        rotated = customer_reply(self.care, 4101, ["/api_key_rotate"]).splitlines()[-1]
        with self.assertRaises(ApiError):
            api.authenticate("Bearer " + token)
        self.assertEqual(api.authenticate("Bearer " + rotated), key_id)
        self.assertIn("thu hồi", customer_reply(self.care, 4101, ["/api_key_revoke"]))
        with self.assertRaises(ApiError):
            api.authenticate("Bearer " + rotated)
        self.assertIn("tạm dừng", admin.reply(77, ["/admin_reseller_suspend", "4101"]))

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
            db.execute("DROP TABLE warranty_slot_email_requests")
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

    def test_warranty_lifecycle_explicit_policy_history_reopen_guard_and_notice_review(self):
        order, _ = self.shop.checkout(19, 1, 1)
        self.shop.pay_mock(19, order)
        ticket = self.care.create(19, "License does not activate", order)
        self.assertEqual(self.care.warranty_case(19, ticket)["eligibility"], "UNKNOWN")
        self.assertTrue(self.care.set_warranty_supplier_reference(
            ticket, "SUP-CASE-19", 99, "supplier ticket confirmed by owner"))
        self.assertFalse(self.care.set_warranty_supplier_reference(
            ticket, "SUP-CASE-19", 99, "repeat submission"))
        supplier_refs = self.care.warranty_supplier_reference_history(ticket)
        self.assertEqual(len(supplier_refs), 1)
        self.assertEqual((supplier_refs[0]["supplier_reference"], supplier_refs[0]["evidence"],
                          supplier_refs[0]["actor"]),
                         ("SUP-CASE-19", "supplier ticket confirmed by owner", 99))
        self.assertNotIn("SUP-CASE-19", customer_reply(self.care, 19, ["/warranty_history"]))
        self.care.assign_warranty(ticket, 700, 99, "Assigned to admin")
        self.assertEqual(self.care.set_warranty_expiry(
            ticket, "2099-12-31T23:59:00+07:00", 99, "Verified product policy"), "ELIGIBLE")
        for state in ("IN_REVIEW", "WAITING_SUPPLIER", "APPROVED", "REPLACEMENT_PENDING", "RESOLVED"):
            self.care.transition_warranty(ticket, state, 99, "operator update")
        history = self.care.warranty_history(19, ticket)
        self.assertEqual(history[0]["new_state"], "RESOLVED")
        self.assertEqual(history[0]["reason"], "")
        self.assertEqual(self.care.warranty_history(19, ticket, include_reasons=True)[0]["reason"],
                         "operator update")
        second = self.care.create(19, "Another report", order)
        with self.assertRaisesRegex(ValueError, "đang mở"):
            self.care.transition_warranty(ticket, "OPEN", 99, "Reopen request")
        self.assertNotEqual(ticket, second)

        notice_id = self.care.warranty_notification_queue()[0]["id"]
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE warranty_notifications SET state='SENT' WHERE id<>?", (notice_id,))
        def uncertain(*args, **kwargs):
            raise TimeoutError("send result unknown")
        self.assertFalse(self.care.deliver_warranty_notification(uncertain))
        self.assertFalse(self.care.deliver_warranty_notification(lambda *a, **k: None))
        with self.assertRaises(ValueError):
            self.care.review_warranty_notification(notice_id, "retry", "", 99)
        self.assertEqual(self.care.review_warranty_notification(
            notice_id, "retry", "checked chat delivery history", 99), "PENDING")
        sent = []
        self.assertTrue(self.care.deliver_warranty_notification(
            lambda method, **kwargs: sent.append((method, kwargs))))
        self.assertEqual(sent[0][1]["protect_content"], True)

    def test_active_warranty_send_cannot_be_reclassified_or_retried(self):
        order, _ = self.shop.checkout(31, 1, 1)
        self.shop.pay_mock(31, order)
        ticket = self.care.create(31, "Active send", order)
        self.care.transition_warranty(ticket, "IN_REVIEW", 99, "Review started")
        notice_id = self.care.warranty_notification_queue()[0]["id"]
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE warranty_notifications SET state='SENT' WHERE id<>?", (notice_id,))

        entered = Event()
        release = Event()

        def blocked_send(*args, **kwargs):
            entered.set()
            if not release.wait(5):
                raise TimeoutError("test release timed out")

        result = []
        sender = Thread(target=lambda: result.append(self.care.deliver_warranty_notification(blocked_send)))
        sender.start()
        self.assertTrue(entered.wait(2))
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE warranty_notifications SET sending_at='2000-01-01 00:00:00' WHERE id=?", (notice_id,)
            )
        self.assertFalse(self.care.deliver_warranty_notification(lambda *a, **k: self.fail("duplicate send")))
        with self.assertRaisesRegex(ValueError, "vẫn đang chạy"):
            self.care.review_warranty_notification(notice_id, "retry", "observed", 99)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute(
                "SELECT state FROM warranty_notifications WHERE id=?", (notice_id,),
            ).fetchone()[0], "SENDING")
        release.set()
        sender.join(3)
        self.assertFalse(sender.is_alive())
        self.assertEqual(result, [True])

    def test_expired_warranty_cannot_be_approved(self):
        order, _ = self.shop.checkout(20, 1, 1)
        self.shop.pay_mock(20, order)
        ticket = self.care.create(20, "Expired license", order)
        self.care.set_warranty_expiry(ticket, "2099-01-01T00:00:00Z", 1, "Supplier policy confirmed")
        self.care.transition_warranty(ticket, "IN_REVIEW", 1, "Reviewing")
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE warranty_cases SET expires_at='2000-01-01T00:00:00+00:00' WHERE ticket_id=?",
                       (ticket,))
        with self.assertRaisesRegex(ValueError, "hết hạn"):
            self.care.transition_warranty(ticket, "APPROVED", 1, "Approve")
        self.assertEqual(self.care.warranty_case(20, ticket)["eligibility"], "EXPIRED")
        self.assertEqual(self.care.warranty_history(20, ticket)[0]["new_state"], "EXPIRED")

    def test_new_warranty_report_is_added_to_existing_thread_and_duplicate_is_idempotent(self):
        order, _ = self.shop.checkout(13, 1, 1)
        self.shop.pay_mock(13, order)
        ticket = self.care.create(13, "First report", order)

        self.assertEqual(self.care.create(13, "Second report", order), ticket)
        self.assertEqual(self.care.create(13, "Second report", order), ticket)
        messages = self.care.messages(ticket)
        self.assertEqual([(row["sender"], row["body"]) for row in messages],
                         [("CUSTOMER", "Second report")])
        screen = customer_reply(self.care, 13, ["/ticket", str(ticket)], locale="en")
        self.assertIn("First report", screen)
        self.assertIn("Second report", screen)

    def test_slot_email_request_is_manual_review_only_and_owner_scoped(self):
        owner = 14
        order, _ = self.shop.checkout(owner, 1, 1)
        self.shop.pay_mock(owner, order)

        response = customer_reply(
            self.care, owner, ["/warranty_email", order, "new.address@example.com"], locale="en"
        )

        self.assertIn("submitted for admin review", response)
        self.assertIn("provider email has not changed", response)
        ticket = self.care.list(owner)[0]["id"]
        self.assertIn("new.address@example.com", self.care.ticket(owner, ticket)["body"])
        with self.assertRaisesRegex(ValueError, "Email không hợp lệ"):
            customer_reply(self.care, owner,
                           ["/warranty_email", order, "not-an-email"], locale="en")
        with self.assertRaisesRegex(ValueError, "đơn đã giao"):
            self.care.create_slot_email_change(owner + 1, order, "new.address@example.com")

    def test_slot_email_request_is_idempotent_across_locales_and_tracks_new_addresses(self):
        owner = 15
        order, _ = self.shop.checkout(owner, 1, 1)
        self.shop.pay_mock(owner, order)

        ticket = self.care.create_slot_email_change(
            owner, order, "first.address@example.com", locale="en"
        )
        self.assertEqual(self.care.create_slot_email_change(
            owner, order, " FIRST.ADDRESS@example.com ", locale="vi"
        ), ticket)
        self.assertEqual(self.care.messages(ticket), [])

        self.assertEqual(self.care.create_slot_email_change(
            owner, order, "second.address@example.com", locale="vi"
        ), ticket)
        self.assertEqual(len(self.care.messages(ticket)), 1)
        self.assertIn("second.address@example.com", self.care.messages(ticket)[0]["body"])
        self.assertEqual(self.care.create_slot_email_change(
            owner, order, "SECOND.ADDRESS@example.com", locale="en"
        ), ticket)
        self.assertEqual(len(self.care.messages(ticket)), 1)

        restarted = CustomerCare(Shop(self.shop.path))
        self.assertEqual(restarted.create_slot_email_change(
            owner, order, "second.address@example.com", locale="en"
        ), ticket)
        self.assertEqual(len(restarted.messages(ticket)), 1)

        legacy_order, _ = self.shop.checkout(owner, 1, 1)
        self.shop.pay_mock(owner, legacy_order)
        legacy_ticket = self.care.create(
            owner,
            "Request to change the slot email to legacy@example.com. Pending manual review; "
            "BWD has not changed the provider account.",
            legacy_order,
        )
        self.assertEqual(self.care.create_slot_email_change(
            owner, legacy_order, "LEGACY@example.com", locale="vi"
        ), legacy_ticket)
        self.assertEqual(self.care.messages(legacy_ticket), [])

    def test_concurrent_slot_email_retries_across_locales_are_idempotent(self):
        owner = 16
        order, _ = self.shop.checkout(owner, 1, 1)
        self.shop.pay_mock(owner, order)
        workers = 8
        start = Barrier(workers)

        def submit(index):
            start.wait(timeout=10)
            email = "same.address@example.com" if index % 2 else "SAME.ADDRESS@example.com"
            locale = "en" if index % 2 else "vi"
            return self.care.create_slot_email_change(owner, order, email, locale=locale)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            tickets = list(pool.map(submit, range(workers)))

        ticket = tickets[0]
        self.assertEqual(set(tickets), {ticket})
        self.assertEqual(self.care.list(owner)[0]["id"], ticket)
        self.assertEqual(self.care.messages(ticket), [])

        self.assertEqual(self.care.create_slot_email_change(
            owner, order, "different.address@example.com", locale="en"
        ), ticket)
        messages = self.care.messages(ticket)
        self.assertEqual(len(messages), 1)
        self.assertIn("different.address@example.com", messages[0]["body"])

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
        self.assertIn("Request a slot email change for manual review",
                      customer_reply(self.care, 1, ["/warranty"], locale="en"))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0], 0)
