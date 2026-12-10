from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from cart import Cart, ProductView
from shop import Shop
from telegram_ui import TelegramUI, cart_screen, catalog_keyboard, product_screen


class TelegramInlineUITests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.shop = Shop(Path(self.folder.name) / "shop.sqlite")
        self.shop.seed()
        self.cart = Cart(
            self.shop, "MOCK",
            lambda product: ProductView("Fixture", self.shop.mock_price(self.shop.catalog()[0]), 20)
            if product == 1 else None,
        )
        self.ui = TelegramUI(self.shop, self.cart)

    @staticmethod
    def query(owner, data, message_id=11, *, chat_type="private"):
        return {
            "id": f"callback-{message_id}-{data}", "from": {"id": owner}, "data": data,
            "message": {"message_id": message_id, "chat": {"type": chat_type, "id": owner}},
        }

    def test_catalog_keyboard_uses_same_page_size_and_only_ids(self):
        products = [{"id": ident, "name": f"Fixture {ident}"} for ident in range(1, 10)]
        first = catalog_keyboard(products, 1, "Fixture", locale="en")
        self.assertEqual(len(first["inline_keyboard"]), 8)
        self.assertEqual(first["inline_keyboard"][0][0]["callback_data"], "shop:product:1")
        self.assertEqual(first["inline_keyboard"][-1][0]["callback_data"], "shop:product:8")
        second = catalog_keyboard(products, 2, "Fixture")
        self.assertEqual(second["inline_keyboard"][0][0]["callback_data"], "shop:product:9")
        self.assertLessEqual(len(second["inline_keyboard"][0][0]["callback_data"].encode()), 64)
        self.assertIsNone(catalog_keyboard(products, 3, "Fixture"))

    def test_product_screen_shows_only_curated_optional_information(self):
        self.cart.product = lambda product: ProductView(
            "Fixture", 180000, 2, True, "Tài khoản", "1 tháng", "Theo chính sách BWD"
        ) if product == 1 else None
        text, _ = product_screen(self.cart, 7, 1, checkout=True, mode="MOCK", locale="en")
        self.assertIn("Description: Tài khoản", text)
        self.assertIn("Duration: 1 tháng", text)
        self.assertIn("Warranty: Theo chính sách BWD", text)

        self.cart.product = lambda product: ProductView("Bare", 100, 1) if product == 1 else None
        text, _ = product_screen(self.cart, 7, 1, checkout=True, mode="MOCK", locale="en")
        self.assertNotIn("Description:", text)
        self.assertNotIn("Duration:", text)
        self.assertNotIn("Warranty:", text)

    def test_cart_screen_renders_per_item_controls_and_read_only_view_is_static(self):
        self.cart.set(7, 1, 2)
        text, markup = cart_screen(self.cart, 7, checkout=True, mode="MOCK", locale="en")
        self.assertIn("Fixture", text)
        self.assertIn("Order an item with", text)
        buttons = [button for row in markup["inline_keyboard"] for button in row]
        callbacks = [button["callback_data"] for button in buttons]
        self.assertIn("shop:cartqty:1:down", callbacks)
        self.assertIn("shop:cartqty:1:up", callbacks)
        self.assertIn("shop:cartremove:1", callbacks)
        self.assertIn("shop:cartbuy:1", callbacks)

        readonly, readonly_markup = cart_screen(
            self.cart, 7, checkout=False, mode="LIVE_READ_ONLY", locale="en"
        )
        self.assertIn("read-only", readonly)
        self.assertIsNone(readonly_markup)

        self.cart.set(8, 1, 12)
        stars_text, stars_markup = cart_screen(
            self.cart, 8, checkout=True, mode="STARS_TEST", locale="en"
        )
        self.assertIn("reduce quantity to 10 or less", stars_text)
        self.assertNotIn("shop:cartbuy:1", [
            button["callback_data"] for row in stars_markup["inline_keyboard"] for button in row
        ])

    def test_mock_product_quantity_and_checkout_replay_create_one_order(self):
        self.shop.languages.set(7, "en")
        call = Mock()
        self.ui.handle_callback(self.query(7, "shop:product:1", 10), None, "MOCK", call)
        detail = next(value for value in call.call_args_list if value.args == ("sendMessage",))
        buttons = detail.kwargs["reply_markup"]["inline_keyboard"]
        self.assertEqual(buttons[-1][0]["callback_data"], "shop:buy:1")
        self.assertEqual(buttons[-1][0]["style"], "primary")

        self.ui.handle_callback(self.query(7, "shop:quantity:1:2", 11), None, "MOCK", call)
        self.assertEqual(self.cart.quantity(7, 1), 2)
        edit = next(value for value in call.call_args_list if value.args == ("editMessageText",))
        self.assertIn("Quantity: 2", edit.kwargs["text"])

        self.ui.handle_callback(self.query(7, "shop:buy:1", 11), None, "MOCK", call)
        first_order_message = next(value.kwargs["text"] for value in call.call_args_list
                                   if value.args == ("sendMessage",) and value.kwargs["text"].startswith("Test order"))
        self.ui.handle_callback(self.query(7, "shop:buy:1", 11), None, "MOCK", call)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        repeated_order_message = [value.kwargs["text"] for value in call.call_args_list
                                  if value.args == ("sendMessage",) and value.kwargs["text"].startswith("Test order")][-1]
        self.assertEqual(repeated_order_message, first_order_message)
        with closing(self.shop.connect()) as db:
            rows = db.execute("SELECT owner,qty FROM orders").fetchall()
        self.assertEqual([(row["owner"], row["qty"]) for row in rows], [(7, 2)])

    def test_stars_test_product_button_creates_invoice_and_dedupes_screen(self):
        from stars_sandbox import StarsSandbox

        sandbox = StarsSandbox(self.shop, bytes(32), 10)
        call = Mock()
        query = self.query(9, "shop:buy:1", 21)
        self.ui.handle_callback(query, sandbox, "STARS_TEST", call)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        invoices = [value for value in call.call_args_list if value.args == ("sendInvoice",)]
        self.assertEqual(len(invoices), 1)
        self.assertEqual(invoices[0].kwargs["currency"], "XTR")
        self.ui.handle_callback(self.query(9, "shop:buy:1", 21), sandbox, "STARS_TEST", call)
        invoices = [value for value in call.call_args_list if value.args == ("sendInvoice",)]
        self.assertEqual(len(invoices), 2)
        self.assertEqual(invoices[0].kwargs["payload"], invoices[1].kwargs["payload"])
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=9").fetchone()[0], 1)

    def test_invoice_send_timeout_can_retry_same_intent_without_another_order(self):
        from stars_sandbox import StarsSandbox

        sandbox = StarsSandbox(self.shop, bytes(32), 10)
        query = self.query(21, "shop:buy:1", 71)
        sent = []

        def first_send(method, **payload):
            if method == "sendInvoice":
                sent.append(payload)
                raise OSError("transport timeout")

        with self.assertRaises(OSError):
            self.ui.handle_callback(query, sandbox, "STARS_TEST", first_send)

        retry = Mock()
        self.ui.handle_callback(query, sandbox, "STARS_TEST", retry)
        invoice = next(value for value in retry.call_args_list if value.args == ("sendInvoice",))
        self.assertEqual(invoice.kwargs["payload"], sent[0]["payload"])
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=21").fetchone()[0], 1)

    def test_live_purchase_uses_existing_supplier_quote_and_never_calls_supplier_inline(self):
        from catalog_snapshot import CatalogSnapshot
        from live_commerce import LiveCommerce
        from purchase import PurchaseResult
        from supplier import SupplierProduct

        live_shop = Shop(Path(self.folder.name) / "live.sqlite")
        catalog = CatalogSnapshot(live_shop)
        catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 3, "account")], 100)
        buy = Mock(return_value=PurchaseResult("fixture", "COMPLETED", (("demo", "example"),)))
        commerce = LiveCommerce(live_shop, catalog, Mock(), buy, bytes(32), 1000, clock=lambda: 100)
        live_cart = Cart(live_shop, "canboso", lambda product: ProductView("Fixture", 180000, 3)
                         if product == 1 else None)
        ui = TelegramUI(live_shop, live_cart)
        call = Mock()

        ui.handle_callback(self.query(14, "shop:buy:1", 31), commerce, "LIVE_PURCHASE", call)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        invoice = next(value for value in call.call_args_list if value.args == ("sendInvoice",))
        self.assertEqual(invoice.kwargs["currency"], "XTR")
        self.assertEqual(invoice.kwargs["chat_id"], 14)
        buy.assert_not_called()
        with closing(live_shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM supplier_jobs").fetchone()[0], 1)

    def test_group_callback_is_rejected_and_read_only_does_not_checkout(self):
        call = Mock()
        group = self.query(7, "shop:buy:1", 41, chat_type="group")
        group["message"]["chat"]["id"] = -100
        self.ui.handle_callback(group, None, "MOCK", call)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
        self.assertIn("private chat", call.call_args.kwargs["text"])

        readonly_text, readonly_markup = product_screen(
            self.cart, 7, 1, checkout=False, mode="LIVE_READ_ONLY", locale="en"
        )
        self.assertIn("read-only", readonly_text)
        self.assertIsNone(readonly_markup)
        self.ui.handle_callback(self.query(7, "shop:buy:1", 42), None, "LIVE_READ_ONLY", call)
        self.assertEqual(self.shop.orders(7), [])

    def test_stale_supplier_snapshot_rejects_inline_invoice(self):
        from catalog_snapshot import CatalogSnapshot
        from live_commerce import LiveCommerce
        from supplier import SupplierProduct

        live_shop = Shop(Path(self.folder.name) / "stale.sqlite")
        catalog = CatalogSnapshot(live_shop)
        catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 3, "account")], 80)
        commerce = LiveCommerce(live_shop, catalog, Mock(), Mock(), bytes(32), 1000, clock=lambda: 100)
        live_cart = Cart(live_shop, "canboso", lambda product: ProductView("Fixture", 180000, 3)
                         if product == 1 else None)
        ui = TelegramUI(live_shop, live_cart)
        call = Mock()
        ui.handle_callback(self.query(15, "shop:buy:1", 51), commerce, "LIVE_PURCHASE", call)
        self.assertFalse(any(value.args == ("sendInvoice",) for value in call.call_args_list))
        with closing(live_shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)

    def test_unsupported_supplier_kind_and_empty_mock_stock_have_no_checkout(self):
        from catalog_snapshot import CatalogSnapshot
        from live_commerce import LiveCommerce
        from supplier import SupplierProduct
        live_shop = Shop(Path(self.folder.name) / "slot.sqlite")
        catalog = CatalogSnapshot(live_shop)
        catalog.store([SupplierProduct("slot-sku", "Slot", 159000, 3, "slot")], 100)
        commerce = LiveCommerce(live_shop, catalog, Mock(), Mock(), bytes(32), 1000, clock=lambda: 100)
        live_cart = Cart(live_shop, "canboso", lambda product: ProductView("Slot", 180000, 3, False)
                         if product == 1 else None)
        text, markup = product_screen(live_cart, 16, 1, checkout=True, mode="LIVE_PURCHASE", locale="en")
        self.assertIn("does not support automatic purchase", text)
        self.assertIsNone(markup)
        call = Mock()
        TelegramUI(live_shop, live_cart).handle_callback(
            self.query(16, "shop:buy:1", 61), commerce, "LIVE_PURCHASE", call
        )
        with closing(live_shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)

        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE products SET stock=0 WHERE id=1")
        self.cart.product = lambda product: ProductView("Fixture", 180000, 0) if product == 1 else None
        text, markup = product_screen(self.cart, 17, 1, checkout=True, mode="MOCK", locale="en")
        self.assertIn("out of stock", text)
        self.assertIsNone(markup)
        self.ui.handle_callback(self.query(17, "shop:buy:1", 62), None, "MOCK", call)
        self.assertEqual(self.shop.orders(17), [])

    def test_stars_test_screen_clamps_saved_quantity_to_checkout_limit(self):
        self.cart.set(18, 1, 12)
        text, markup = product_screen(self.cart, 18, 1, checkout=True, mode="STARS_TEST", locale="en")
        self.assertIn("Quantity: 10", text)
        self.assertEqual(self.cart.quantity(18, 1), 10)
        self.assertIsNotNone(markup)

    def test_cart_callbacks_adjust_remove_and_reject_read_only_or_other_owner(self):
        self.shop.languages.set(7, "en")
        self.cart.set(7, 1, 2)
        self.cart.product = lambda product: ProductView("Fixture", 180000, 1) if product == 1 else None
        call = Mock()
        self.ui.handle_callback(self.query(7, "shop:cartqty:1:down", 81), None, "MOCK", call)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        self.assertEqual(self.cart.quantity(7, 1), 1)
        self.assertTrue(any(value.args == ("editMessageText",) for value in call.call_args_list))

        call.reset_mock()
        readonly = self.query(7, "shop:cartremove:1", 82)
        self.ui.handle_callback(readonly, None, "LIVE_READ_ONLY", call)
        self.assertEqual(self.cart.quantity(7, 1), 1)
        self.assertIn("read-only", call.call_args.kwargs["text"])

        call.reset_mock()
        wrong_owner = self.query(8, "shop:cartremove:1", 83)
        wrong_owner["from"]["id"] = 7
        self.ui.handle_callback(wrong_owner, None, "MOCK", call)
        self.assertEqual(self.cart.quantity(7, 1), 1)
        self.assertIn("private chat", call.call_args.kwargs["text"])

        call.reset_mock()
        self.ui.handle_callback(self.query(7, "shop:cartremove:1", 84), None, "MOCK", call)
        with self.assertRaises(ValueError):
            self.cart.quantity(7, 1)
        edit = next(value for value in call.call_args_list if value.args == ("editMessageText",))
        self.assertEqual(edit.kwargs["reply_markup"], {"inline_keyboard": []})

    def test_cart_mock_buy_and_callback_replay_create_one_order(self):
        self.shop.languages.set(7, "en")
        self.cart.set(7, 1, 2)
        call = Mock()
        query = self.query(7, "shop:cartbuy:1", 91)
        self.ui.handle_callback(query, None, "MOCK", call)
        first = next(value.kwargs["text"] for value in call.call_args_list
                     if value.args == ("sendMessage",) and value.kwargs["text"].startswith("Test order"))
        self.ui.handle_callback(query, None, "MOCK", call)
        replay = [value.kwargs["text"] for value in call.call_args_list
                  if value.args == ("sendMessage",) and value.kwargs["text"].startswith("Test order")][-1]
        self.assertEqual(first, replay)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        with closing(self.shop.connect()) as db:
            rows = db.execute("SELECT owner,product,qty FROM orders").fetchall()
        self.assertEqual([(row["owner"], row["product"], row["qty"]) for row in rows], [(7, 1, 2)])

    def test_cart_stars_invoice_replay_is_idempotent_and_stock_is_checked(self):
        from stars_sandbox import StarsSandbox

        self.cart.set(22, 1, 2)
        sandbox = StarsSandbox(self.shop, bytes(32), 10)
        call = Mock()
        query = self.query(22, "shop:cartbuy:1", 92)
        self.ui.handle_callback(query, sandbox, "STARS_TEST", call)
        self.ui.handle_callback(query, sandbox, "STARS_TEST", call)
        invoices = [value for value in call.call_args_list if value.args == ("sendInvoice",)]
        self.assertEqual(len(invoices), 2)
        self.assertEqual(invoices[0].kwargs["payload"], invoices[1].kwargs["payload"])
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=22").fetchone()[0], 1)

        self.cart.set(23, 1, 2)
        self.cart.product = lambda product: ProductView("Fixture", 180000, 1) if product == 1 else None
        blocked = Mock()
        self.ui.handle_callback(self.query(23, "shop:cartbuy:1", 93), sandbox, "STARS_TEST", blocked)
        self.assertFalse(any(value.args == ("sendInvoice",) for value in blocked.call_args_list))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=23").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
