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
        self.assertIn("shop:cartbuy:1:2", callbacks)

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

    def test_multi_item_cart_has_snapshot_bound_group_checkout_button(self):
        self.shop.seed()
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO products(id,name,cost,stock) VALUES (2,'Second',50000,5)")
        self.cart.product = lambda product: ProductView(
            f"Fixture {product}", self.shop.mock_price(self.shop.catalog()[product - 1]), 20
        ) if product in (1, 2) else None
        self.cart.set(7, 1, 2)
        self.cart.set(7, 2, 1)
        _, markup = cart_screen(self.cart, 7, checkout=True, mode="MOCK", locale="en")
        buttons = [button for row in markup["inline_keyboard"] for button in row]
        group = next(button for button in buttons if button["callback_data"].startswith("shop:cartgroup:"))
        self.assertIn("Checkout all", group["text"])
        self.assertLessEqual(len(group["callback_data"].encode()), 64)

    def test_group_callback_replay_creates_one_group_and_binds_cart_snapshot(self):
        from telegram_ui import cart_fingerprint

        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO products(id,name,cost,stock) VALUES (2,'Second',50000,5)")
        self.cart.product = lambda product: ProductView(
            f"Fixture {product}", self.shop.mock_price(self.shop.catalog()[product - 1]), 20
        ) if product in (1, 2) else None
        self.shop.languages.set(31, "en")
        self.cart.set(31, 1, 2)
        self.cart.set(31, 2, 1)
        snapshot = cart_fingerprint(self.cart.items(31), self.cart)
        query = self.query(31, f"shop:cartgroup:{snapshot}", 311)
        call = Mock()

        self.ui.handle_callback(query, None, "MOCK", call)
        self.ui.handle_callback(query, None, "MOCK", call)

        with closing(self.shop.connect()) as db:
            groups = db.execute("SELECT id,total FROM order_groups WHERE owner=31").fetchall()
            orders = db.execute("SELECT id FROM orders WHERE owner=31").fetchall()
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(orders), 2)
        self.assertEqual(len(self.shop.group_order_ids(31, groups[0]["id"])), 2)

        self.cart.set(31, 2, 0)
        stale = Mock()
        self.ui.handle_callback(query, None, "MOCK", stale)
        self.assertTrue(any(value.args == ("sendMessage",) and "cart changed" in value.kwargs.get("text", "")
                            for value in stale.call_args_list))

    def test_stars_group_sends_sequential_child_invoices_and_resumes_unpaid_child(self):
        from stars_sandbox import StarsSandbox
        from telegram_ui import cart_fingerprint

        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO products(id,name,cost,stock) VALUES (2,'Second',50000,5)")
        self.cart.product = lambda product: ProductView(
            f"Fixture {product}", self.shop.mock_price(self.shop.catalog()[product - 1]), 20
        ) if product in (1, 2) else None
        self.cart.set(41, 1, 1)
        self.cart.set(41, 2, 2)
        sandbox = StarsSandbox(self.shop, b"s" * 32, 2)
        call = Mock()
        query = self.query(41, f"shop:cartgroup:{cart_fingerprint(self.cart.items(41), self.cart)}", 411)
        self.ui.handle_callback(query, sandbox, "STARS_TEST", call)
        first = next(value.kwargs for value in call.call_args_list if value.args == ("sendInvoice",))
        with closing(self.shop.connect()) as db:
            group_id = db.execute("SELECT id FROM order_groups WHERE owner=41").fetchone()[0]
        rows = sandbox.stars.group_orders(41, group_id)
        self.assertEqual(len(rows), 2)
        first_order = rows[0]["order_id"]
        with self.assertRaisesRegex(ValueError, "hóa đơn Stars"):
            self.shop.confirm_mock_group(41, group_id)
        first_payload = first["payload"]
        first_query = {"id": "pre-1", "invoice_payload": first_payload, "currency": "XTR",
                       "total_amount": first["prices"][0]["amount"]}
        self.assertTrue(sandbox.stars.precheckout(41, first_query))
        paid_update = {"message": {"from": {"id": 41}, "successful_payment": {
            **first_query, "telegram_payment_charge_id": "charge-group-1",
        }}}
        sandbox.payment_update(paid_update, call)
        sandbox.payment_update(paid_update, call)
        self.assertEqual(self.shop.order_group(41, group_id)["group"]["state"], "PARTIAL")
        second_invoice = [value.kwargs for value in call.call_args_list
                          if value.args == ("sendInvoice",)][-1]
        self.assertNotEqual(second_invoice["payload"], first_payload)
        self.assertNotEqual(first_order, rows[1]["order_id"])
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM stars_jobs").fetchone()[0], 1)

        # Replaying the original callback resumes the unpaid child rather than the paid one.
        replay = Mock()
        self.ui.handle_callback(query, sandbox, "STARS_TEST", replay)
        replay_invoice = next(value.kwargs for value in replay.call_args_list
                              if value.args == ("sendInvoice",))
        self.assertEqual(replay_invoice["payload"], second_invoice["payload"])
        self.assertEqual(sandbox.stars.next_group_invoice(41, group_id)["payload"], second_invoice["payload"])

        second_query = {"id": "pre-2", "invoice_payload": second_invoice["payload"], "currency": "XTR",
                        "total_amount": second_invoice["prices"][0]["amount"]}
        self.assertTrue(sandbox.stars.precheckout(41, second_query))
        sandbox.payment_update({"message": {"from": {"id": 41}, "successful_payment": {
            **second_query, "telegram_payment_charge_id": "charge-group-2",
        }}}, call)
        self.assertEqual(self.shop.order_group(41, group_id)["group"]["state"], "PAID")
        self.assertEqual(len(sandbox.stars.history(41)), 2)

        complete_replay = Mock()
        self.ui.handle_callback(query, sandbox, "STARS_TEST", complete_replay)
        self.assertFalse(any(value.args == ("sendInvoice",) for value in complete_replay.call_args_list))

    def test_mock_product_quantity_and_checkout_replay_create_one_order(self):
        self.shop.languages.set(7, "en")
        call = Mock()
        self.ui.handle_callback(self.query(7, "shop:product:1", 10), None, "MOCK", call)
        detail = next(value for value in call.call_args_list if value.args == ("sendMessage",))
        buttons = detail.kwargs["reply_markup"]["inline_keyboard"]
        self.assertEqual(buttons[-1][0]["callback_data"], "shop:buy:1:1")
        self.assertEqual(buttons[-1][0]["style"], "primary")

        self.ui.handle_callback(self.query(7, "shop:quantity:1:2", 11), None, "MOCK", call)
        self.assertEqual(self.cart.quantity(7, 1), 2)
        edit = next(value for value in call.call_args_list if value.args == ("editMessageText",))
        self.assertIn("Quantity: 2", edit.kwargs["text"])
        self.assertEqual(edit.kwargs["reply_markup"]["inline_keyboard"][-1][0]["callback_data"],
                         "shop:buy:1:2")

        self.ui.handle_callback(self.query(7, "shop:buy:1:2", 11), None, "MOCK", call)
        first_order_message = next(value.kwargs["text"] for value in call.call_args_list
                                   if value.args == ("sendMessage",) and value.kwargs["text"].startswith("Test order"))
        self.ui.handle_callback(self.query(7, "shop:buy:1:2", 11), None, "MOCK", call)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        repeated_order_message = [value.kwargs["text"] for value in call.call_args_list
                                  if value.args == ("sendMessage",) and value.kwargs["text"].startswith("Test order")][-1]
        self.assertEqual(repeated_order_message, first_order_message)
        with closing(self.shop.connect()) as db:
            rows = db.execute("SELECT owner,qty FROM orders").fetchall()
        self.assertEqual([(row["owner"], row["qty"]) for row in rows], [(7, 2)])

    def test_product_buy_uses_quantity_shown_on_its_own_screen(self):
        self.shop.languages.set(29, "en")
        self.cart.set(29, 1, 2)
        screen = product_screen(self.cart, 29, 1, checkout=True, mode="MOCK", locale="en")[1]
        buy = next(button for row in screen["inline_keyboard"] for button in row
                   if button["callback_data"].startswith("shop:buy:"))
        self.cart.set(29, 1, 4)
        call = Mock()

        self.ui.handle_callback(self.query(29, buy["callback_data"], 29), None, "MOCK", call)

        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT qty FROM orders WHERE owner=29").fetchone()
        self.assertEqual(row["qty"], 2)

    def test_same_screen_allows_a_new_quantity_but_replays_each_quantity_once(self):
        first = self.query(30, "shop:buy:1:1", 30)
        second = self.query(30, "shop:buy:1:2", 30)
        call = Mock()

        self.ui.handle_callback(first, None, "MOCK", call)
        self.ui.handle_callback(second, None, "MOCK", call)
        self.ui.handle_callback(second, None, "MOCK", call)

        with closing(self.shop.connect()) as db:
            quantities = [row[0] for row in db.execute(
                "SELECT qty FROM orders WHERE owner=30 ORDER BY rowid"
            )]
        self.assertEqual(quantities, [1, 2])

    def test_interrupted_mock_checkout_resumes_same_order_after_restart(self):
        from unittest.mock import patch

        self.shop.languages.set(31, "en")
        query = self.query(31, "shop:buy:1:1", 81)
        with patch.object(self.ui, "finish_checkout", side_effect=RuntimeError("crash")):
            with self.assertRaisesRegex(RuntimeError, "crash"):
                self.ui.handle_callback(query, None, "MOCK", Mock())
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE ui_checkout_requests SET processing_at='2000-01-01 00:00:00' "
                "WHERE owner=31 AND message_id=81 AND product=1 AND quantity=1"
            )
            db.execute("UPDATE products SET stock=0 WHERE id=1")

        restarted = TelegramUI(self.shop, self.cart)
        call = Mock()
        restarted.handle_callback(query, None, "MOCK", call)

        self.assertEqual(len(self.shop.orders(31)), 1)
        self.assertEqual(sum(value.args == ("sendMessage",) for value in call.call_args_list), 1)
        response = next(value.kwargs["text"] for value in call.call_args_list
                        if value.args == ("sendMessage",))
        self.assertTrue(response.startswith("Test order"))
        with closing(self.shop.connect()) as db:
            state = db.execute(
                "SELECT state FROM ui_checkout_requests WHERE owner=31 AND message_id=81 "
                "AND product=1 AND quantity=1"
            ).fetchone()[0]
        self.assertEqual(state, "CREATED")

    def test_recent_inline_checkout_remains_claimed_until_stale_threshold(self):
        claimed, _ = self.ui.claim_checkout(35, 85, 1, 1)

        self.assertTrue(claimed)
        claimed_again, state = self.ui.claim_checkout(35, 85, 1, 1)

        self.assertFalse(claimed_again)
        self.assertEqual(state["state"], "PROCESSING")

    def test_interrupted_stars_checkout_resends_same_invoice_after_restart(self):
        from stars_sandbox import StarsSandbox
        from unittest.mock import patch

        sandbox = StarsSandbox(self.shop, bytes(32), 10)
        query = self.query(32, "shop:buy:1:1", 82)
        with patch.object(self.ui, "finish_checkout", side_effect=RuntimeError("crash")):
            with self.assertRaisesRegex(RuntimeError, "crash"):
                self.ui.handle_callback(query, sandbox, "STARS_TEST", Mock())
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE ui_checkout_requests SET processing_at='2000-01-01 00:00:00' "
                "WHERE owner=32 AND message_id=82 AND product=1 AND quantity=1"
            )

        restarted = TelegramUI(self.shop, self.cart)
        call = Mock()
        restarted.handle_callback(query, StarsSandbox(self.shop, bytes(32), 10), "STARS_TEST", call)

        invoice = next(value for value in call.call_args_list if value.args == ("sendInvoice",))
        self.assertEqual(len(self.shop.orders(32)), 1)
        with closing(self.shop.connect()) as db:
            record = db.execute(
                "SELECT order_id FROM stars_invoices WHERE payload=?", (invoice.kwargs["payload"],)
            ).fetchone()
            count = db.execute("SELECT COUNT(*) FROM stars_invoices WHERE order_id=?", (record[0],)).fetchone()[0]
        self.assertEqual(record[0], self.shop.orders(32)[0]["id"])
        self.assertEqual(count, 1)

    def test_interrupted_live_checkout_does_not_resume_expired_catalog_quote(self):
        from catalog_snapshot import CatalogSnapshot
        from live_commerce import LiveCommerce
        from supplier import SupplierProduct
        from unittest.mock import patch

        live_shop = Shop(Path(self.folder.name) / "stale-recovery.sqlite")
        catalog = CatalogSnapshot(live_shop)
        catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 3, "account")], 100)
        now = {"value": 100}
        commerce = LiveCommerce(live_shop, catalog, Mock(), Mock(), bytes(32), 1000,
                                clock=lambda: now["value"])
        commerce.checkout.balance.record_manual(1_000_000, "VND", 34, "test fixture")
        cart = Cart(live_shop, "canboso", lambda product: ProductView("Fixture", 180000, 3)
                    if product == 1 else None)
        ui = TelegramUI(live_shop, cart)
        query = self.query(34, "shop:buy:1:1", 84)

        with patch.object(commerce.checkout.stars, "invoice", side_effect=RuntimeError("crash")):
            with self.assertRaisesRegex(RuntimeError, "crash"):
                ui.handle_callback(query, commerce, "LIVE_PURCHASE", Mock())
        with closing(live_shop.connect()) as db, db:
            db.execute(
                "UPDATE ui_checkout_requests SET processing_at='2000-01-01 00:00:00' "
                "WHERE owner=34 AND message_id=84 AND product=1 AND quantity=1"
            )
        now["value"] = 160
        call = Mock()

        TelegramUI(live_shop, cart).handle_callback(query, commerce, "LIVE_PURCHASE", call)

        self.assertFalse(any(value.args == ("sendInvoice",) for value in call.call_args_list))
        self.assertEqual(len(live_shop.orders(34)), 1)
        with closing(live_shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM stars_invoices").fetchone()[0], 0)
            state = db.execute(
                "SELECT state,response FROM ui_checkout_requests WHERE owner=34 AND message_id=84 "
                "AND product=1 AND quantity=1"
            ).fetchone()
        self.assertEqual(state["state"], "FAILED")
        self.assertIn("hết hạn", state["response"])

    def test_interrupted_live_checkout_does_not_resume_changed_supplier_price(self):
        from catalog_snapshot import CatalogSnapshot
        from live_commerce import LiveCommerce
        from supplier import SupplierProduct
        from unittest.mock import patch

        live_shop = Shop(Path(self.folder.name) / "changed-recovery.sqlite")
        catalog = CatalogSnapshot(live_shop)
        catalog.store([SupplierProduct("fixture-sku", "Fixture", 159000, 3, "account")], 100)
        now = {"value": 100}
        commerce = LiveCommerce(live_shop, catalog, Mock(), Mock(), bytes(32), 1000,
                                clock=lambda: now["value"])
        commerce.checkout.balance.record_manual(1_000_000, "VND", 37, "test fixture")
        cart = Cart(live_shop, "canboso", lambda product: ProductView("Fixture", 180000, 3)
                    if product == 1 else None)
        ui = TelegramUI(live_shop, cart)
        query = self.query(37, "shop:buy:1:1", 87)

        with patch.object(commerce.checkout.stars, "invoice", side_effect=RuntimeError("crash")):
            with self.assertRaisesRegex(RuntimeError, "crash"):
                ui.handle_callback(query, commerce, "LIVE_PURCHASE", Mock())
        catalog.store([SupplierProduct("fixture-sku", "Fixture", 179000, 3, "account")], 110)
        with closing(live_shop.connect()) as db, db:
            db.execute(
                "UPDATE ui_checkout_requests SET processing_at='2000-01-01 00:00:00' "
                "WHERE owner=37 AND message_id=87 AND product=1 AND quantity=1"
            )
        now["value"] = 110
        call = Mock()

        TelegramUI(live_shop, cart).handle_callback(query, commerce, "LIVE_PURCHASE", call)

        self.assertFalse(any(value.args == ("sendInvoice",) for value in call.call_args_list))
        self.assertEqual(len(live_shop.orders(37)), 1)
        with closing(live_shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM stars_invoices").fetchone()[0], 0)

    def test_legacy_processing_checkout_is_not_replayed_after_migration(self):
        with closing(self.shop.connect()) as db, db:
            db.execute("""
                INSERT INTO ui_checkout_intents(owner,message_id,product,state)
                VALUES (33,83,1,'PROCESSING')
            """)
            db.execute("DROP TABLE ui_checkout_requests")
            db.execute("ALTER TABLE ui_checkout_intents DROP COLUMN processing_at")
            db.execute("UPDATE schema_versions SET version=2 WHERE component='telegram_ui'")

        restarted = TelegramUI(self.shop, self.cart)
        claimed, row = restarted.claim_checkout(33, 83, 1, 1)

        self.assertFalse(claimed)
        self.assertEqual(row["state"], "FAILED")
        self.assertIn("mở lại sản phẩm", row["response"])
        self.assertEqual(self.shop.orders(33), [])

    def test_stars_test_product_button_creates_invoice_and_dedupes_screen(self):
        from stars_sandbox import StarsSandbox

        sandbox = StarsSandbox(self.shop, bytes(32), 10)
        call = Mock()
        query = self.query(9, "shop:buy:1:1", 21)
        self.ui.handle_callback(query, sandbox, "STARS_TEST", call)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        invoices = [value for value in call.call_args_list if value.args == ("sendInvoice",)]
        self.assertEqual(len(invoices), 1)
        self.assertEqual(invoices[0].kwargs["currency"], "XTR")
        self.ui.handle_callback(self.query(9, "shop:buy:1:1", 21), sandbox, "STARS_TEST", call)
        invoices = [value for value in call.call_args_list if value.args == ("sendInvoice",)]
        self.assertEqual(len(invoices), 2)
        self.assertEqual(invoices[0].kwargs["payload"], invoices[1].kwargs["payload"])
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=9").fetchone()[0], 1)

    def test_invoice_send_timeout_can_retry_same_intent_without_another_order(self):
        from stars_sandbox import StarsSandbox

        sandbox = StarsSandbox(self.shop, bytes(32), 10)
        query = self.query(21, "shop:buy:1:1", 71)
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
        commerce.checkout.balance.record_manual(1_000_000, "VND", 14, "test fixture")
        live_cart = Cart(live_shop, "canboso", lambda product: ProductView("Fixture", 180000, 3)
                         if product == 1 else None)
        ui = TelegramUI(live_shop, live_cart)
        call = Mock()

        ui.handle_callback(self.query(14, "shop:buy:1:1", 31), commerce, "LIVE_PURCHASE", call)
        self.assertEqual(call.call_args_list[0].args, ("answerCallbackQuery",))
        invoice = next(value for value in call.call_args_list if value.args == ("sendInvoice",))
        self.assertEqual(invoice.kwargs["currency"], "XTR")
        self.assertEqual(invoice.kwargs["chat_id"], 14)
        buy.assert_not_called()
        with closing(live_shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM supplier_jobs").fetchone()[0], 1)

    def test_group_callback_is_rejected_and_read_only_does_not_checkout(self):
        call = Mock()
        group = self.query(7, "shop:buy:1:1", 41, chat_type="group")
        group["message"]["chat"]["id"] = -100
        self.shop.languages.set(7, "en")
        self.ui.handle_callback(group, None, "MOCK", call)
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
        self.assertIn("private chat", call.call_args.kwargs["text"])

        self.shop.languages.set(7, "vi")
        call.reset_mock()
        self.ui.handle_callback(group, None, "MOCK", call)
        self.assertIn("chat riêng", call.call_args.kwargs["text"])

        readonly_text, readonly_markup = product_screen(
            self.cart, 7, 1, checkout=False, mode="LIVE_READ_ONLY", locale="en"
        )
        self.assertIn("read-only", readonly_text)
        self.assertIsNone(readonly_markup)
        self.ui.handle_callback(self.query(7, "shop:buy:1:1", 42), None, "LIVE_READ_ONLY", call)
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
        ui.handle_callback(self.query(15, "shop:buy:1:1", 51), commerce, "LIVE_PURCHASE", call)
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
            self.query(16, "shop:buy:1:1", 61), commerce, "LIVE_PURCHASE", call
        )
        with closing(live_shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)

        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE products SET stock=0 WHERE id=1")
        self.cart.product = lambda product: ProductView("Fixture", 180000, 0) if product == 1 else None
        text, markup = product_screen(self.cart, 17, 1, checkout=True, mode="MOCK", locale="en")
        self.assertIn("out of stock", text)
        self.assertIsNone(markup)
        self.ui.handle_callback(self.query(17, "shop:buy:1:1", 62), None, "MOCK", call)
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
        query = self.query(7, "shop:cartbuy:1:2", 91)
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
        query = self.query(22, "shop:cartbuy:1:2", 92)
        self.ui.handle_callback(query, sandbox, "STARS_TEST", call)
        self.ui.handle_callback(query, sandbox, "STARS_TEST", call)
        invoices = [value for value in call.call_args_list if value.args == ("sendInvoice",)]
        self.assertEqual(len(invoices), 2)
        self.assertEqual(invoices[0].kwargs["payload"], invoices[1].kwargs["payload"])
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=22").fetchone()[0], 1)

        self.cart.set(23, 1, 2)
        self.cart.product = lambda product: ProductView("Fixture", 180000, 1) if product == 1 else None
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE products SET stock=1 WHERE id=1")
        blocked = Mock()
        self.ui.handle_callback(self.query(23, "shop:cartbuy:1:2", 93), sandbox, "STARS_TEST", blocked)
        self.assertFalse(any(value.args == ("sendInvoice",) for value in blocked.call_args_list))
        with closing(self.shop.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders WHERE owner=23").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
