import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from catalog_snapshot import CatalogSnapshot
from fulfillment import Fulfillment
from purchase import PurchaseResult
from shop import Shop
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
