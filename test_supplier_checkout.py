import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from catalog_snapshot import CatalogSnapshot
from fulfillment import Fulfillment
from purchase import PurchaseResult
from shop import Shop, parse_live_buy_command
from stars import Stars
from supplier import SupplierProduct
from supplier_checkout import SupplierCheckout


class SupplierCheckoutTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        shop = Shop(Path(directory.name) / "test.sqlite")
        self.stars = Stars(shop, bytes(32))
        self.fulfillment = Fulfillment(self.stars)
        self.catalog = CatalogSnapshot(shop)
        self.catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 4, "account")], 99)
        self.now = 100
        self.checkout = SupplierCheckout(
            shop, self.catalog, self.stars, self.fulfillment, 1000, clock=lambda: self.now
        )
        self.checkout.balance.record_manual(1_000_000, "VND", 99, "mock supplier balance")

    def event(self):
        invoice = self.checkout.quote(12, 1, 2)
        self.assertEqual(invoice["prices"][0]["amount"], 360)
        return dict(currency="XTR", total_amount=360, invoice_payload=invoice["payload"],
                    id="query", telegram_payment_charge_id="charge")

    def test_snapshot_to_stars_and_supplier_worker(self):
        event = self.event()
        self.assertFalse(self.checkout.precheckout(13, event))
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED",
                                               (("one", "fixture"), ("two", "fixture"))))
        self.assertEqual(self.fulfillment.process_one(buy), "READY")
        buy.assert_called_once_with("fixture-sku", 2, order)

    def test_fresh_insufficient_balance_blocks_checkout(self):
        self.checkout.balance.record_manual(100, "VND", 99, "mock supplier wallet")
        with self.assertRaisesRegex(ValueError, "Số dư nhà cung cấp"):
            self.checkout.quote(12, 1, 1)

    def test_quote_blocks_supplier_promotions_and_customer_requirements(self):
        self.catalog.store([SupplierProduct(
            "fixture-sku", "Fixture", 159000, 4, "account",
            '[{"type":"discount"}]', '{"customerEmail":true}',
        )], 100)
        with self.assertRaisesRegex(ValueError, "chưa hỗ trợ mua tự động"):
            self.checkout.quote(12, 1, 1)
        with closing(self.checkout.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)

    def test_slot_email_and_allowed_duration_are_encrypted_and_delivered_after_payment(self):
        email = "buyer@example.com"
        requirements = '{"allowedMonths":[1,3,6],"customerEmail":true,"slotMonths":true}'
        self.catalog.store([SupplierProduct(
            "slot_chatgpt_business", "Business Slot", 159000, 4, "slot", "[]", requirements,
        )], 100)
        slot_id = self.catalog.read()[1][0]["id"]
        inputs = {"customer_email": email, "slot_months": 3}
        invoice = self.checkout.quote(12, slot_id, 1, idempotency_key="slot-order-001",
                                      purchase_inputs=inputs)
        with closing(self.checkout.shop.connect()) as db:
            row = db.execute("SELECT purchase_inputs FROM supplier_jobs").fetchone()
        self.assertIsInstance(row["purchase_inputs"], bytes)
        self.assertNotIn(email.encode(), row["purchase_inputs"])
        resumed = self.checkout.quote(12, slot_id, 1, idempotency_key="slot-order-001",
                                      purchase_inputs=inputs)
        self.assertEqual(invoice["payload"], resumed["payload"])
        with self.assertRaisesRegex(ValueError, "thông tin mua hàng khác"):
            self.checkout.quote(12, slot_id, 1, idempotency_key="slot-order-001",
                                purchase_inputs={"customer_email": "other@example.com",
                                                 "slot_months": 3})
        event = dict(currency="XTR", total_amount=invoice["prices"][0]["amount"],
                     invoice_payload=invoice["payload"], id="slot-query",
                     telegram_payment_charge_id="slot-charge")
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        buy = Mock(return_value=PurchaseResult(
            "SLOT42", "COMPLETED", (), Decimal("159000"), "VND", Decimal("841000"), "invited",
        ))
        self.assertEqual(self.fulfillment.process_one(
            buy, balance_book=self.checkout.balance,
            purchase_guard=self.checkout.purchase_guard,
        ), "READY")
        buy.assert_called_once_with("slot_chatgpt_business", 1, order,
                                    purchase_inputs=inputs, product_type="slot")
        delivered = Mock()
        self.assertTrue(self.stars.deliver_one(delivered))
        self.assertEqual(delivered.call_args.kwargs["chat_id"], 12)
        self.assertIn(email, delivered.call_args.kwargs["text"])

    def test_upgrade_email_only_checkout_is_encrypted_idempotent_and_delivered_generically(self):
        email = "buyer@example.com"
        self.catalog.store([SupplierProduct(
            "upgrade-sku", "Upgrade", 159000, 4, "upgrade_account", "[]",
            '{"customerAccounts":true}',
        )], 100)
        product_id = self.catalog.read()[1][0]["id"]
        inputs = {"customer_email": email}
        invoice = self.checkout.quote(12, product_id, 1, idempotency_key="upgrade-order-001",
                                      purchase_inputs=inputs)
        with closing(self.checkout.shop.connect()) as db:
            saved = db.execute("SELECT purchase_inputs FROM supplier_jobs").fetchone()[0]
        self.assertIsInstance(saved, bytes)
        self.assertNotIn(email.encode(), saved)
        resumed = self.checkout.quote(12, product_id, 1, idempotency_key="upgrade-order-001",
                                      purchase_inputs=inputs)
        self.assertEqual(invoice["payload"], resumed["payload"])
        with self.assertRaises(ValueError):
            self.checkout.quote(12, product_id, 2, purchase_inputs=inputs)
        with self.assertRaises(ValueError):
            self.checkout.quote(12, product_id, 1,
                                purchase_inputs={"customer_email": email, "password": "secret"})
        self.assertEqual(self.parse_live_command(["/buy", str(product_id), "1", email]),
                         (product_id, 1, inputs))
        for command in (["/buy", str(product_id), "2", email],
                        ["/buy", str(product_id), "1", email, "password"]):
            with self.subTest(command=command), self.assertRaises(ValueError):
                parse_live_buy_command(command, self.catalog.read()[1])

        event = dict(currency="XTR", total_amount=invoice["prices"][0]["amount"],
                     invoice_payload=invoice["payload"], id="upgrade-query",
                     telegram_payment_charge_id="upgrade-charge")
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        buy = Mock(return_value=PurchaseResult(
            "UPGRADE42", "COMPLETED", (), Decimal("159000"), "VND", Decimal("841000"), "upgraded",
        ))
        self.assertEqual(self.fulfillment.process_one(
            buy, balance_book=self.checkout.balance, purchase_guard=self.checkout.purchase_guard,
        ), "READY")
        buy.assert_called_once_with("upgrade-sku", 1, order,
                                    purchase_inputs=inputs, product_type="upgrade_account")
        delivered = Mock()
        self.assertTrue(self.stars.deliver_one(delivered))
        self.assertEqual(delivered.call_args.kwargs["chat_id"], 12)
        self.assertNotIn(email, delivered.call_args.kwargs["text"])
        self.assertEqual(self.fulfillment.process_one(Mock(side_effect=AssertionError("duplicate purchase"))), None)

    def parse_live_command(self, args):
        return parse_live_buy_command(args, self.catalog.read()[1])

    def test_upgrade_paid_reconciliation_requires_delivery_timestamp_and_never_rebuys(self):
        from purchase import OrderObservation

        email = "private@example.com"
        self.catalog.store([SupplierProduct(
            "upgrade-sku", "Upgrade", 159000, 4, "upgrade_account", "[]",
            '{"customerAccounts":true}',
        )], 100)
        product_id = self.catalog.read()[1][0]["id"]
        invoice = self.checkout.quote(12, product_id, 1, purchase_inputs={"customer_email": email})
        event = dict(currency="XTR", total_amount=invoice["prices"][0]["amount"],
                     invoice_payload=invoice["payload"], id="upgrade-pending-query",
                     telegram_payment_charge_id="upgrade-pending-charge")
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        buy = Mock(return_value=PurchaseResult(
            "UPGRADE-PENDING", "PENDING", (), Decimal("159000"), "VND", Decimal("841000"), "processing",
        ))
        self.assertEqual(self.fulfillment.process_one(buy), "NEEDS_REVIEW")
        self.fulfillment.reconcile(order, Mock(return_value=OrderObservation(
            "UPGRADE-PENDING", "completed", 1,
        )))
        self.assertFalse(self.stars.deliver_one(Mock()))
        with closing(self.checkout.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT state FROM supplier_jobs WHERE order_id=?", (order,)).fetchone()[0],
                             "NEEDS_REVIEW")
        self.fulfillment.reconcile(order, Mock(return_value=OrderObservation(
            "UPGRADE-PENDING", "completed", 1, "2026-12-11T10:00:00Z",
        )))
        send = Mock()
        self.assertTrue(self.stars.deliver_one(send))
        self.assertEqual(send.call_args.kwargs["chat_id"], 12)
        self.assertNotIn(email, send.call_args.kwargs["text"])
        self.assertIsNone(self.fulfillment.process_one(Mock(side_effect=AssertionError("must not repurchase"))))
        buy.assert_called_once()

    def test_live_worker_reconciles_and_delivers_completed_slot_without_repurchase(self):
        from live_commerce import LiveCommerce
        from purchase import OrderObservation

        email = "buyer@example.com"
        requirements = '{"allowedMonths":[1,3,6],"customerEmail":true,"slotMonths":true}'
        self.catalog.store([SupplierProduct(
            "slot_chatgpt_business", "Business Slot", 159000, 4, "slot", "[]", requirements,
        )], 100)
        buy = Mock(return_value=PurchaseResult(
            "SLOT-LIVE-MOCK", "PENDING", (), Decimal("159000"), "VND", Decimal("4841000"),
            "waiting_seller",
        ))
        lookup = Mock(return_value=OrderObservation(
            "SLOT-LIVE-MOCK", "completed", 1, "2026-12-11T10:00:00.000Z",
        ))
        commerce = LiveCommerce(
            self.stars.shop, self.catalog, Mock(), buy, bytes(32), 1000,
            clock=lambda: 101, lookup=lookup,
        )
        commerce.checkout.balance.record_manual(1_000_000, "VND", 99, "mock supplier balance")
        product_id = self.catalog.read()[1][0]["id"]
        invoice = commerce.create_invoice(12, product_id, 1,
                                          purchase_inputs={"customer_email": email, "slot_months": 3})
        event = {"currency": "XTR", "total_amount": invoice["prices"][0]["amount"],
                 "invoice_payload": invoice["payload"], "id": "slot-live-mock-query",
                 "telegram_payment_charge_id": "slot-live-mock-charge"}
        self.assertTrue(commerce.checkout.precheckout(12, event))
        commerce.stars.paid(12, event)

        send = Mock()
        self.assertTrue(commerce.work(send))
        self.assertEqual(buy.call_count, 1)
        lookup.assert_called_once_with("SLOT-LIVE-MOCK")
        self.assertEqual(send.call_args.kwargs["chat_id"], 12)
        self.assertIn(email, send.call_args.kwargs["text"])
        self.assertFalse(commerce.work(send))
        self.assertEqual(buy.call_count, 1)
        lookup.assert_called_once()

    def test_live_worker_honors_supplier_retry_after_before_next_slot_lookup(self):
        from live_commerce import LiveCommerce
        from purchase import PurchaseNeedsReview, PurchaseResult

        self.catalog.store([SupplierProduct(
            "slot_chatgpt_business", "Business Slot", 159000, 4, "slot", "[]",
            '{"allowedMonths":[1,3,6],"customerEmail":true,"slotMonths":true}',
        )], 100)
        now = [101]
        buy = Mock(return_value=PurchaseResult(
            "SLOT-RATE-LIMIT", "PENDING", (), Decimal("159000"), "VND", Decimal("4841000"),
            "waiting_seller",
        ))
        lookup = Mock(side_effect=PurchaseNeedsReview("429", retry_after=300))
        commerce = LiveCommerce(
            self.stars.shop, self.catalog, Mock(), buy, bytes(32), 1000,
            clock=lambda: now[0], lookup=lookup,
        )
        commerce.checkout.balance.record_manual(1_000_000, "VND", 99, "mock supplier balance")
        product_id = self.catalog.read()[1][0]["id"]
        invoice = commerce.create_invoice(12, product_id, 1,
                                          purchase_inputs={"customer_email": "buyer@example.com",
                                                           "slot_months": 3})
        event = {"currency": "XTR", "total_amount": invoice["prices"][0]["amount"],
                 "invoice_payload": invoice["payload"], "id": "slot-rate-limit-query",
                 "telegram_payment_charge_id": "slot-rate-limit-charge"}
        self.assertTrue(commerce.checkout.precheckout(12, event))
        commerce.stars.paid(12, event)

        self.assertFalse(commerce.work(Mock()))
        self.assertEqual(lookup.call_count, 1)
        now[0] = 400
        restarted = LiveCommerce(
            self.stars.shop, self.catalog, Mock(), buy, bytes(32), 1000,
            clock=lambda: now[0], lookup=lookup,
        )
        self.assertFalse(restarted.work(Mock()))
        self.assertEqual(lookup.call_count, 1)
        now[0] = 401
        self.assertFalse(restarted.work(Mock()))
        self.assertEqual(lookup.call_count, 2)
        self.assertEqual(buy.call_count, 1)

    def test_slot_checkout_rejects_bad_email_duration_and_quantity(self):
        self.catalog.store([SupplierProduct(
            "slot_chatgpt_business", "Business Slot", 159000, 4, "slot", "[]",
            '{"allowedMonths":[1,3,6],"customerEmail":true,"slotMonths":true}',
        )], 100)
        slot_id = self.catalog.read()[1][0]["id"]
        for inputs in (
            {"customer_email": "invalid", "slot_months": 3},
            {"customer_email": "buyer@example.com", "slot_months": 2},
        ):
            with self.assertRaises(ValueError):
                self.checkout.quote(12, slot_id, 1, purchase_inputs=inputs)
        with self.assertRaises(ValueError):
            self.checkout.quote(12, slot_id, 2, purchase_inputs={
                "customer_email": "buyer@example.com", "slot_months": 3,
            })

    def test_private_slot_buy_command_is_idempotent_for_replayed_telegram_update(self):
        from live_commerce import LiveCommerce

        self.catalog.store([SupplierProduct(
            "slot_chatgpt_business", "Business Slot", 159000, 4, "slot", "[]",
            '{"allowedMonths":[1,3,6],"customerEmail":true,"slotMonths":true}',
        )], 100)
        slot_id = self.catalog.read()[1][0]["id"]
        commerce = LiveCommerce(
            self.checkout.shop, self.catalog, lambda: (), Mock(), bytes(32), 1000,
            clock=lambda: 100,
        )
        commerce.checkout.balance.record_manual(1_000_000, "VND", 99, "mock supplier balance")
        update = {"message": {
            "message_id": 88, "chat": {"type": "private", "id": 12},
            "from": {"id": 12},
            "text": f"/buy {slot_id} 1 buyer@example.com 3",
        }}
        call = Mock()
        self.assertTrue(commerce.handle(update, call))
        self.assertTrue(commerce.handle(update, call))
        with closing(self.checkout.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1)
        self.assertEqual(call.call_count, 2)
        self.assertTrue(all(item.args[0] == "sendInvoice" for item in call.call_args_list))

    def test_paid_slot_is_held_if_supplier_allowed_durations_change(self):
        original = '{"allowedMonths":[1,3,6],"customerEmail":true,"slotMonths":true}'
        changed = '{"allowedMonths":[1,3,6,12],"customerEmail":true,"slotMonths":true}'
        self.catalog.store([SupplierProduct(
            "slot_chatgpt_business", "Business Slot", 159000, 4, "slot", "[]", original,
        )], 100)
        slot_id = self.catalog.read()[1][0]["id"]
        invoice = self.checkout.quote(12, slot_id, 1, purchase_inputs={
            "customer_email": "buyer@example.com", "slot_months": 3,
        })
        event = dict(currency="XTR", total_amount=invoice["prices"][0]["amount"],
                     invoice_payload=invoice["payload"], id="slot-change-query",
                     telegram_payment_charge_id="slot-change-charge")
        self.assertTrue(self.checkout.precheckout(12, event))
        self.stars.paid(12, event)
        self.catalog.store([SupplierProduct(
            "slot_chatgpt_business", "Business Slot", 159000, 4, "slot", "[]", changed,
        )], 101)
        self.now = 102
        buy = Mock(side_effect=AssertionError("changed quote must not reach supplier"))
        state = self.fulfillment.process_one(
            buy, balance_book=self.checkout.balance,
            purchase_guard=self.checkout.purchase_guard,
        )
        self.assertEqual(state, "NEEDS_REVIEW")
        buy.assert_not_called()

    def test_precheckout_rejects_requirements_added_after_quote(self):
        event = self.event()
        self.catalog.store([SupplierProduct(
            "fixture-sku", "Fixture", 159000, 4, "account", "[]", '{"customerEmail":true}',
        )], 100)
        self.assertFalse(self.checkout.precheckout(12, event))

    def test_idempotent_invoice_resume_rejects_new_supplier_requirements(self):
        self.checkout.quote(12, 1, 1, idempotency_key="supplier-safe-replay")
        self.catalog.store([SupplierProduct(
            "fixture-sku", "Fixture", 159000, 4, "account", "[]", '{"customerEmail":true}',
        )], 100)
        with self.assertRaisesRegex(ValueError, "Danh mục hoặc giá đã thay đổi"):
            self.checkout.quote(12, 1, 1, idempotency_key="supplier-safe-replay")

    def test_worker_holds_paid_order_if_supplier_requirements_change(self):
        event = self.event()
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        self.catalog.store([SupplierProduct(
            "fixture-sku", "Fixture", 159000, 4, "account", "[]", '{"customerEmail":true}',
        )], 100)
        buy = Mock(side_effect=AssertionError("unsupported supplier order must not be sent"))

        state = self.fulfillment.process_one(
            buy, balance_book=self.checkout.balance,
            purchase_guard=self.checkout.purchase_guard,
        )

        self.assertEqual(state, "NEEDS_REVIEW")
        buy.assert_not_called()
        with closing(self.checkout.shop.connect()) as db:
            states = db.execute("SELECT s.state,s.review_reason,j.state AS payment "
                                "FROM supplier_jobs s JOIN stars_jobs j USING(order_id) "
                                "WHERE s.order_id=?", (order,)).fetchone()
        self.assertEqual(tuple(states), ("NEEDS_REVIEW", "CATALOG_CHANGED", "NEEDS_REVIEW"))

    def test_missing_balance_blocks_quote(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        shop = Shop(Path(directory.name) / "no-balance.sqlite")
        stars = Stars(shop, bytes(32))
        fulfillment = Fulfillment(stars)
        catalog = CatalogSnapshot(shop)
        catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 4, "account")], 99)
        checkout = SupplierCheckout(shop, catalog, stars, fulfillment, 1000, clock=lambda: 100)
        with self.assertRaisesRegex(ValueError, "Chưa có số dư"):
            checkout.quote(12, 1, 1)

    def test_stale_balance_blocks_quote(self):
        self.checkout.balance.freshness_seconds = 30
        self.now = 131
        with self.assertRaisesRegex(ValueError, "Chưa có số dư"):
            self.checkout.quote(12, 1, 1)

    def test_stale_balance_blocks_precheckout(self):
        event = self.event()
        self.assertTrue(self.checkout.precheckout(12, event))
        self.checkout.balance.freshness_seconds = 30
        self.now = 131
        self.assertFalse(self.checkout.precheckout(12, event))

    def test_balance_without_matching_checkout_currency_blocks_precheckout(self):
        event = self.event()
        self.checkout.balance.record_manual(Decimal("1000"), "USD", 99, "mock other currency")
        self.assertFalse(self.checkout.precheckout(12, event))

    def test_unknown_balance_after_verified_payment_does_not_stick_paid_order(self):
        event = self.event()
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        self.checkout.balance.freshness_seconds = 30
        self.now = 131
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED", (("one", "fixture"),)))
        state = self.fulfillment.process_one(buy)
        self.assertEqual(state, "READY")
        buy.assert_called_once_with("fixture-sku", 2, order)

    def test_confirmed_balance_depletion_does_not_strand_paid_job(self):
        event = self.event()
        self.assertTrue(self.checkout.precheckout(12, event))
        self.stars.paid(12, event)
        self.checkout.balance.record_manual(100, "VND", 99, "mock balance depleted")
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED", (("one", "fixture"),)))
        self.assertEqual(self.fulfillment.process_one(buy), "READY")
        buy.assert_called_once_with("fixture-sku", 2, unittest.mock.ANY)

    def test_fresh_confirmed_insufficient_balance_holds_before_supplier_call(self):
        event = self.event()
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        self.checkout.balance.record_manual(100, "VND", 99, "mock balance depleted")
        buy = Mock(side_effect=AssertionError("supplier must not be called"))

        self.assertEqual(self.fulfillment.process_one(buy, balance_book=self.checkout.balance),
                         "NEEDS_REVIEW")
        buy.assert_not_called()
        with closing(self.checkout.shop.connect()) as db:
            states = db.execute("SELECT s.state,s.review_reason,s.supplier_order,j.state AS payment "
                                "FROM supplier_jobs s JOIN stars_jobs j USING(order_id) "
                                "WHERE s.order_id=?", (order,)).fetchone()
        self.assertEqual(tuple(states), ("NEEDS_REVIEW", "BALANCE_INSUFFICIENT", None, "NEEDS_REVIEW"))

    def test_fresh_sufficient_observation_resumes_balance_hold_once(self):
        event = self.event()
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        self.checkout.balance.record_manual(100, "VND", 99, "mock balance depleted")
        self.assertEqual(self.fulfillment.process_one(
            Mock(side_effect=AssertionError("held job must not purchase")),
            balance_book=self.checkout.balance,
        ), "NEEDS_REVIEW")
        self.checkout.balance.record_manual(1_000_000, "VND", 99, "owner refreshed balance")

        assessment = self.fulfillment.resume_balance_hold(
            order, self.checkout.balance, "owner verified fresh sufficient balance",
        )
        self.assertEqual(assessment.status, "SUFFICIENT")
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED", (("one", "fixture"),)))
        self.assertEqual(self.fulfillment.process_one(buy, balance_book=self.checkout.balance), "READY")
        buy.assert_called_once_with("fixture-sku", 2, order)
        with closing(self.checkout.shop.connect()) as db:
            audit = db.execute("SELECT evidence,observed_amount,currency FROM supplier_balance_resume_audit "
                               "WHERE order_id=?", (order,)).fetchone()
        self.assertEqual(tuple(audit), ("owner verified fresh sufficient balance", "1000000", "VND"))
        with self.assertRaisesRegex(ValueError, "balance-only hold"):
            self.fulfillment.resume_balance_hold(order, self.checkout.balance, "repeat attempt")

    def test_supplier_ambiguous_job_cannot_use_balance_resume(self):
        event = self.event()
        self.assertTrue(self.checkout.precheckout(12, event))
        order = self.stars.paid(12, event)
        from purchase import PurchaseNeedsReview
        self.assertEqual(self.fulfillment.process_one(
            Mock(side_effect=PurchaseNeedsReview), balance_book=self.checkout.balance,
        ), "NEEDS_REVIEW")
        with self.assertRaisesRegex(ValueError, "balance-only hold"):
            self.fulfillment.resume_balance_hold(order, self.checkout.balance, "not applicable")

    def test_price_change_and_stock_drop_reject_existing_quote(self):
        event = self.event()
        self.catalog.store([SupplierProduct("fixture-sku", "Fixture", 170000, 4, "account")], 100)
        self.assertFalse(self.checkout.precheckout(12, event))
        self.catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 1, "account")], 100)
        self.assertFalse(self.checkout.precheckout(12, event))

    def test_live_telegram_route_with_mock_transports(self):
        from live_commerce import LiveCommerce

        fetch = Mock(return_value=[SupplierProduct("fixture-sku", "Fixture", 159000, 4, "account")])
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED", (("one", "fixture"),)))
        commerce = LiveCommerce(self.stars.shop, self.catalog, fetch, buy, bytes(32), 1000,
                                clock=lambda: 100)
        commerce.checkout.balance.record_manual(1_000_000, "VND", 99, "mock supplier balance")
        telegram = Mock()
        message = {"chat": {"type": "private", "id": 12}, "from": {"id": 12}}
        self.assertTrue(commerce.handle({"message": dict(message, text="/buy 1 1")}, telegram))
        self.assertEqual(telegram.call_args.args, ("sendInvoice",))
        event = dict(currency="XTR", total_amount=180,
                     invoice_payload=telegram.call_args.kwargs["payload"])
        query = dict(event, id="q", **{"from": {"id": 12}})
        commerce.handle({"pre_checkout_query": query}, telegram)
        self.assertTrue(telegram.call_args.kwargs["ok"])
        self.stars.shop.languages.set(12, "en")
        stale_query = dict(query, total_amount=179, id="rejected-query")
        commerce.payment_update({"pre_checkout_query": stale_query}, telegram)
        self.assertFalse(telegram.call_args.kwargs["ok"])
        self.assertEqual(
            telegram.call_args.kwargs["error_message"],
            "The catalog changed or expired. Create a new invoice.",
        )
        commerce.handle({"message": dict(message, successful_payment=dict(
            event, telegram_payment_charge_id="fixture-charge"
        ))}, telegram)
        self.assertTrue(commerce.work(telegram))
        self.assertEqual(telegram.call_args.args, ("sendMessage",))
        self.assertEqual(telegram.call_args.kwargs["chat_id"], 12)
        self.assertFalse(commerce.work(telegram))
        buy.assert_called_once()

    def test_checkout_adapter_never_executes_refund_commands(self):
        from live_commerce import LiveCommerce

        fetch = Mock(return_value=[SupplierProduct("fixture-sku", "Fixture", 159000, 4, "account")])
        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED", (("one", "fixture"),)))
        commerce = LiveCommerce(self.stars.shop, self.catalog, fetch, buy, bytes(32), 1000,
                                clock=lambda: 100, admin_ids={99})
        telegram = Mock(return_value=True)
        invoice = commerce.create_invoice(12, 1, 1)
        amount = invoice["prices"][0]["amount"]
        payment = dict(currency="XTR", total_amount=amount, invoice_payload=invoice["payload"],
                       telegram_payment_charge_id="fixture-charge")
        query = dict(payment, id="query", **{"from": {"id": 12}})
        commerce.payment_update({"pre_checkout_query": query}, telegram)
        self.assertTrue(telegram.call_args.kwargs["ok"])
        commerce.handle({"message": {"chat": {"type": "private", "id": 12},
                                     "from": {"id": 12}, "successful_payment": payment}}, telegram)
        order = commerce.stars.history(12)[0]["order_id"]

        handled = commerce.handle({"message": {"chat": {"type": "private", "id": 12},
                                               "from": {"id": 12}, "text": f"/refund {order} test"}}, telegram)
        self.assertFalse(handled)
        self.assertFalse(any(call.args == ("refundStarPayment",) for call in telegram.call_args_list))

        handled = commerce.handle({"message": {"chat": {"type": "private", "id": 99},
                                               "from": {"id": 99}, "text": f"/refund {order} test"}}, telegram)
        refunds = [call for call in telegram.call_args_list if call.args == ("refundStarPayment",)]
        self.assertFalse(handled)
        self.assertEqual(refunds, [])
        self.assertEqual(commerce.stars.history(12)[0]["state"], "QUEUED")

    def test_supplier_restock_button_creates_live_invoice_only_in_checkout_mode(self):
        from unittest.mock import Mock
        from live_commerce import LiveCommerce
        from restock import handle_restock_callback
        from supplier_restock import SupplierRestock

        feed = SupplierRestock(self.stars.shop, checkout=True)
        feed.subscribe(12, 1)
        self.catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 5, "account")], 100)
        notification = Mock()
        self.assertTrue(feed.deliver_one(notification))
        button = notification.call_args.kwargs["reply_markup"]["inline_keyboard"][0][0]

        buy = Mock(return_value=PurchaseResult("fixture-1", "COMPLETED", (("one", "fixture"),)))
        commerce = LiveCommerce(self.stars.shop, self.catalog, Mock(), buy, bytes(32), 1000,
                                clock=lambda: 100)
        telegram = Mock()
        query = {
            "id": "supplier-callback", "from": {"id": 12},
            "message": {"message_id": 13, "chat": {"type": "private", "id": 12}},
            "data": button["callback_data"],
        }
        handle_restock_callback(query, feed, self.stars.shop, commerce, "LIVE_PURCHASE", telegram)
        sent = [index for index, call in enumerate(telegram.call_args_list) if call.args == ("sendInvoice",)]
        answered = [index for index, call in enumerate(telegram.call_args_list)
                    if call.args == ("answerCallbackQuery",)]
        self.assertEqual(len(sent), 1)
        self.assertEqual(len(answered), 1)
        self.assertLess(answered[0], sent[0])
        self.assertFalse(any(call.args == ("refundStarPayment",) for call in telegram.call_args_list))
        buy.assert_not_called()
        invoice_payload = next(call.kwargs["payload"] for call in telegram.call_args_list
                               if call.args == ("sendInvoice",))
        handle_restock_callback(query, feed, self.stars.shop, commerce, "LIVE_PURCHASE", telegram)
        invoices = [call for call in telegram.call_args_list if call.args == ("sendInvoice",)]
        self.assertEqual(len(invoices), 2)
        self.assertTrue(all(call.kwargs["payload"] == invoice_payload for call in invoices))
        with closing(self.stars.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1)

    def test_price_rules_match_catalog_checkout_and_existing_quote(self):
        event = self.event()
        rules = self.checkout.pricing
        rules.set_rule(1, "shop", "*", 1500)
        rules.set_rule(1, "kind", "account", 2000)
        rules.set_rule(1, "sku", "fixture-sku", 2500)
        text = self.catalog.show(None, None, 1, "", clock=lambda: 100)
        self.assertIn("198,750 đ", text)
        self.assertFalse(self.checkout.precheckout(12, event))
        invoice = self.checkout.quote(12, 1, 2)
        self.assertEqual(invoice["prices"][0]["amount"], 398)

    def test_category_price_is_quoted_and_revalidated_before_payment(self):
        category = self.stars.shop.categories.create("AI plans")
        self.stars.shop.categories.assign("CANBOSO", "fixture-sku", category)
        self.checkout.pricing.set_rule(7, "kind", "account", 2000)
        self.checkout.pricing.set_rule(7, "category", category, 2500)

        catalog_text = self.catalog.show(None, None, 1, "", clock=lambda: 100)
        self.assertIn("198,750 đ", catalog_text)
        invoice = self.checkout.quote(12, 1, 2)
        self.assertEqual(invoice["prices"][0]["amount"], 398)
        query = dict(currency="XTR", total_amount=398, invoice_payload=invoice["payload"], id="cat-q1")

        self.checkout.pricing.set_rule(7, "category", category, 2600)
        self.assertFalse(self.checkout.precheckout(12, query))
        updated = self.checkout.quote(12, 1, 2)
        self.assertEqual(updated["prices"][0]["amount"], 401)
        self.assertTrue(self.checkout.precheckout(12, dict(
            currency="XTR", total_amount=401, invoice_payload=updated["payload"], id="cat-q2",
        )))

        self.stars.shop.categories.unassign("CANBOSO", "fixture-sku")
        fallback = self.checkout.quote(12, 1, 2)
        self.assertEqual(fallback["prices"][0]["amount"], 382)

    def test_live_checkout_requires_current_terms_before_invoice_and_precheckout(self):
        from live_commerce import LiveCommerce
        from terms import Terms

        terms = Terms(self.stars.shop)
        buy = Mock()
        commerce = LiveCommerce(self.stars.shop, self.catalog, Mock(), buy,
                                bytes(32), 1000, clock=lambda: 100, terms=terms)
        with self.assertRaisesRegex(ValueError, "not configured"):
            commerce.create_invoice(12, 1, 1)

        terms.set_text("Owner-authored Terms version 1", actor_id=0, actor_is_admin=True)
        with self.assertRaisesRegex(ValueError, "accept"):
            commerce.create_invoice(12, 1, 1)
        first = terms.current()
        self.assertTrue(terms.accept(12, first["version"]))
        invoice = commerce.create_invoice(12, 1, 1)
        query = dict(currency="XTR", total_amount=invoice["prices"][0]["amount"],
                     invoice_payload=invoice["payload"], id="terms-precheckout",
                     **{"from": {"id": 12}})
        telegram = Mock()
        commerce.payment_update({"pre_checkout_query": query}, telegram)
        self.assertTrue(telegram.call_args.kwargs["ok"])

        terms.set_text("Owner-authored Terms version 2", actor_id=0, actor_is_admin=True)
        commerce.payment_update({"pre_checkout_query": dict(query, id="old-terms")}, telegram)
        self.assertFalse(telegram.call_args.kwargs["ok"])
        buy.assert_not_called()
