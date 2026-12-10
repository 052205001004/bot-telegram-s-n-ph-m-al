import io
import json
import os
import tempfile
import unittest
from contextlib import closing, nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from catalog_snapshot import CatalogSnapshot
from product_details import ProductDetails
from restock import Restock
from shop import Shop, main
from stars_sandbox import StarsSandbox
from supplier import SupplierProduct
from supplier_restock import SupplierRestock


class PollingFinished(Exception):
    pass


def message(update_id, owner, text, *, private=True):
    return {
        "update_id": update_id,
        "message": {
            "chat": {"id": owner if private else -100, "type": "private" if private else "group"},
            "from": {"id": owner},
            "text": text,
        },
    }


def poll(db, updates, *, environment=None, disable_background=False):
    sent = []
    batches = iter([updates])

    def telegram(request, **kwargs):
        method = request.full_url.rsplit("/", 1)[-1]
        if method == "getUpdates":
            result = next(batches, None)
            if result is None:
                raise PollingFinished
        else:
            sent.append((method, json.loads(request.data)))
            result = {}
        return io.BytesIO(json.dumps({"ok": True, "result": result}).encode())

    env = {"SHOP_MODE": "MOCK", "SHOP_DB": str(db), "BOT_TOKEN": "unit-fixture"}
    env.update(environment or {})
    background = patch("background.background", return_value=nullcontext()) if disable_background else nullcontext()
    with patch.dict(os.environ, env, clear=True):
        with patch("urllib.request.urlopen", side_effect=telegram):
            with background:
                try:
                    main()
                except PollingFinished:
                    pass
    return sent


def labels(reply):
    return {button["text"] for row in reply["reply_markup"]["keyboard"] for button in row}


class CustomerLanguageTests(unittest.TestCase):
    def test_invalid_category_page_error_is_translated(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "shop.sqlite"
            replies = poll(db, [
                message(1, 12, "/language en"),
                message(2, 12, "/category bwd-1 0"),
            ])

            self.assertEqual(replies[-1][1]["text"], "Invalid category page.")

    def test_mock_shop_wires_curated_product_details_into_customer_message(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "shop.sqlite"
            shop = Shop(db)
            shop.seed()
            ProductDetails(shop).set("MOCK", 1, "Email đăng nhập", "30 ngày", "Bảo hành 7 ngày")

            replies = poll(db, [message(1, 12, "/product 1")])

            self.assertEqual(len(replies), 1)
            self.assertIn("Mô tả: Email đăng nhập", replies[0][1]["text"])
            self.assertIn("Thời hạn: 30 ngày", replies[0][1]["text"])
            self.assertIn("Bảo hành: Bảo hành 7 ngày", replies[0][1]["text"])

    def test_default_selection_and_language_buttons_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "shop.sqlite"
            replies = [payload for _, payload in poll(db, [
                message(1, 12, "/start"),
                message(2, 12, "Ngôn ngữ"),
                message(3, 12, "English", private=False),
                message(4, 12, "English"),
                message(5, 12, "/language fr"),
                message(6, 13, "/start"),
            ])]
            self.assertEqual(len(replies), 5)
            self.assertIn("LHBAppPremiumAI Shop", replies[0]["text"])
            self.assertIn("Mọi ứng dụng Premium", replies[0]["text"])
            self.assertIn("Danh mục", labels(replies[0]))
            self.assertEqual(labels(replies[1]), {"Tiếng Việt", "English", "Menu chính"})
            self.assertEqual(replies[2]["text"], "English selected.")
            self.assertIn("Catalog", labels(replies[2]))
            self.assertEqual(replies[3]["text"], "Use /language vi or /language en.")
            self.assertIn("Danh mục", labels(replies[4]))
            self.assertEqual(Shop(db).languages.get(12), "en")
            self.assertEqual(Shop(db).languages.get(13), "vi")

            replies = [payload for _, payload in poll(db, [
                message(7, 12, "Danh mục"),
                message(8, 12, "Language"),
                message(9, 12, "Main menu"),
                message(10, 12, "/language vi"),
                message(11, 12, "Catalog"),
            ])]
            self.assertIn("LHBAppPremiumAI Shop · Catalog", replies[0]["text"])
            self.assertEqual(labels(replies[1]), {"Tiếng Việt", "English", "Main menu"})
            self.assertIn("Choose Catalog", replies[2]["text"])
            english_db = Path(folder) / "english.sqlite"
            greeting = poll(english_db, [message(12, 12, "/language en"),
                                        message(13, 12, "/start")], environment={"SHOP_MODE": "MOCK"})
            self.assertIn("LHBAppPremiumAI Shop", greeting[1][1]["text"])
            self.assertIn("All Your Premium Apps", greeting[1][1]["text"])
            self.assertEqual(replies[3]["text"], "Đã chọn Tiếng Việt.")
            self.assertIn("LHBAppPremiumAI Shop · Danh mục", replies[4]["text"])
            self.assertEqual(Shop(db).languages.get(12), "vi")

    def test_customer_screens_and_commands_use_selected_locale(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "shop.sqlite"
            commands = [
                ("/language en", "English selected."),
                ("Catalog", "LHBAppPremiumAI Shop · Catalog"),
                ("/categories", "Product categories"),
                ("/search absent", "No products found."),
                ("/product 1", "Estimated price"),
                ("/cart_set 1 1", "Cart updated."),
                ("Cart", "Order an item with"),
                ("Account", "Orders placed: 0"),
                ("My orders", "There are no orders"),
                ("Wallet", "No transactions yet."),
                ("Notifications", "No new restock notifications."),
                ("Support", "Open a ticket"),
                ("/support Please help", "Support ticket #1 is open."),
                ("Warranty", "Find a delivered order"),
                ("/warranty missing help", "Your delivered order could not be found."),
                ("/tickets", "#1 · Support · Open"),
                ("API", "Use /api_register"),
                ("/buy 1 100", "Quantity must be between 1 and 99."),
                ("/buy 1 1", "Test order 179,670 VND"),
                ("My orders", "Awaiting confirmation"),
            ]
            replies = poll(db, [message(index, 12, command)
                                for index, (command, _) in enumerate(commands, start=1)])
            self.assertEqual(len(replies), len(commands))
            for (method, payload), (_, expected) in zip(replies, commands):
                with self.subTest(expected=expected):
                    self.assertEqual(method, "sendMessage")
                    self.assertIn(expected, payload["text"])
            cart_buttons = [
                button for row in replies[6][1]["reply_markup"]["inline_keyboard"] for button in row
            ]
        self.assertIn("shop:cartbuy:1:1", [button["callback_data"] for button in cart_buttons])

    def test_stars_invoice_and_history_use_selected_locale(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "stars.sqlite")
            shop.seed()
            shop.languages.set(12, "en")
            service = StarsSandbox(shop, b"K" * 32, 20)
            telegram = Mock()

            self.assertTrue(service.handle(message(1, 12, "/buy 1 2"), telegram))
            method, = telegram.call_args.args
            invoice = telegram.call_args.kwargs
            self.assertEqual(method, "sendInvoice")
            self.assertEqual(invoice["title"], "LHBAppPremiumAI Shop")
            self.assertEqual(invoice["prices"], [{"label": "Order", "amount": 40}])
            self.assertEqual(invoice["currency"], "XTR")
            self.assertTrue(service.handle(message(2, 12, "My orders"), telegram))
            self.assertIn("40 XTR · Awaiting payment", telegram.call_args.kwargs["text"])
            self.assertTrue(service.handle(message(3, 13, "Đơn của tôi"), telegram))
            self.assertIn("Không có đơn Stars", telegram.call_args.kwargs["text"])

    def test_main_routes_stars_buy_and_history_to_owner_scoped_invoice_history(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "stars.sqlite"
            replies = poll(db, [
                message(1, 12, "/language en"),
                message(2, 12, "/buy 1 2"),
                message(3, 12, "/cart_set 1 3"),
                message(4, 12, "/confirm_cart 1"),
                message(5, 12, "/orders"),
                message(6, 13, "/language en"),
                message(7, 13, "/orders"),
            ], environment={
                "SHOP_MODE": "STARS_TEST",
                "STARS_TEST_DB": str(db),
                "TELEGRAM_TEST_BOT_TOKEN": "unit-fixture",
                "STARS_TEST_DELIVERY_KEY": bytes(32).hex(),
                "STARS_TEST_UNIT_PRICE": "10",
            }, disable_background=True)

            invoices = [payload for method, payload in replies if method == "sendInvoice"]
            histories = [payload["text"] for method, payload in replies if method == "sendMessage"]
            self.assertEqual(len(invoices), 2)
            self.assertTrue(all(invoice["currency"] == "XTR" for invoice in invoices))
            self.assertIn("Awaiting payment", next(text for text in histories if "XTR" in text))
            self.assertIn("There are no Stars orders", histories[-1])
            with closing(Shop(db).connect()) as conn:
                rows = conn.execute("SELECT owner,qty FROM orders").fetchall()
            self.assertEqual([(row["owner"], row["qty"]) for row in rows], [(12, 2), (12, 3)])
            self.assertFalse(any(
                method == "sendMessage" and payload["text"].startswith("Test order")
                for method, payload in replies
            ))

    def test_main_routes_live_purchase_buy_and_history_without_real_network(self):
        from time import time

        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "live.sqlite"
            shop = Shop(db)
            CatalogSnapshot(shop).store([
                SupplierProduct("fixture-sku", "Fixture", 159000, 3, "account"),
            ], time())
            from supplier_balance import SupplierBalanceBook
            SupplierBalanceBook(shop).record_manual(1_000_000, "VND", 22, "fresh test balance")
            from terms import Terms
            terms = Terms(shop)
            document = terms.set_text("Owner-authored test Terms.", actor_id=0, actor_is_admin=True)
            terms.accept(22, document["version"])

            replies = poll(db, [
                message(1, 22, "/language en"),
                message(2, 22, "/buy 1 2"),
                message(3, 22, "/cart_set 1 1"),
                message(4, 22, "/confirm_cart 1"),
                message(5, 22, "/orders"),
            ], environment={
                "SHOP_MODE": "LIVE_PURCHASE",
                "LIVE_SHOP_DB": str(db),
                "BWD_ENABLE_LIVE_PURCHASE": "1",
                "CANBOSO_API_KEY": "fixture-key",
                "LIVE_DELIVERY_KEY": bytes(32).hex(),
                "LIVE_VND_PER_STAR": "1000",
                "BOT_TOKEN": "unit-fixture",
            }, disable_background=True)

            invoices = [payload for method, payload in replies if method == "sendInvoice"]
            histories = [payload["text"] for method, payload in replies if method == "sendMessage"]
            self.assertEqual(len(invoices), 2)
            self.assertTrue(all(invoice["currency"] == "XTR" for invoice in invoices))
            self.assertIn("Awaiting payment", next(text for text in histories if "XTR" in text))
            with closing(shop.connect()) as conn:
                orders = conn.execute("SELECT owner,qty FROM orders ORDER BY rowid").fetchall()
                jobs = conn.execute("SELECT COUNT(*) FROM supplier_jobs").fetchone()[0]
            self.assertEqual([(order["owner"], order["qty"]) for order in orders], [(22, 2), (22, 1)])
            self.assertEqual(jobs, 2)

    def test_supplier_catalog_keeps_product_names_and_translates_screen(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "catalog.sqlite")
            snapshot = CatalogSnapshot(shop)
            snapshot.store([SupplierProduct("sku", "Tên gói", 159000, None, "account")], 100)
            result = snapshot.show(None, None, 1, "", clock=lambda: 101, locale="en")
            self.assertIn("LHBAppPremiumAI Shop · Catalog · Page 1/1", result)
            self.assertIn("Tên gói · 179,670 VND · Stock Unknown", result)
            self.assertIn("This catalog is read-only.", result)

    def test_customer_mock_categories_are_bounded_searchable_and_use_category_price(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "shop.sqlite"
            shop = Shop(db)
            shop.seed()
            with closing(shop.connect()) as conn, conn:
                conn.execute("INSERT INTO products(id,name,cost,stock) VALUES (2,'Other item',159000,4)")
            category = shop.categories.create("AI plans")
            shop.categories.assign("MOCK", 1, category)
            shop.pricing.set_rule(7, "shop", "*", 1500)
            shop.pricing.set_rule(7, "category", category, 2500)

            replies = poll(db, [
                message(1, 12, "/categories"),
                message(2, 12, f"/category bwd-{category}"),
                message(3, 12, f"/category bwd-{category} 1 thử nghiệm"),
                message(4, 12, "/product 1"),
            ])

            self.assertIn(f"AI plans · /category bwd-{category}", replies[0][1]["text"])
            self.assertIn("198,750 đ", replies[1][1]["text"])
            self.assertIn("Gói số thử nghiệm", replies[1][1]["text"])
            self.assertNotIn("Other item", replies[1][1]["text"])
            self.assertEqual(
                replies[1][1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"],
                "shop:product:1",
            )
            self.assertIn("Gói số thử nghiệm", replies[2][1]["text"])
            self.assertIn("Giá tham khảo 198,750 đ", replies[3][1]["text"])

    def test_customer_canboso_categories_use_local_snapshot_without_provider_fetch(self):
        from time import time

        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "live.sqlite"
            shop = Shop(db)
            snapshot = CatalogSnapshot(shop)
            snapshot.store([
                SupplierProduct("sku-a", "Fixture A", 159000, 5, "account"),
                SupplierProduct("sku-b", "Fixture B", 159000, 6, "account"),
            ], time())
            category = shop.categories.create("AI plans")
            shop.categories.assign("CANBOSO", "sku-a", category)
            shop.pricing.set_rule(7, "kind", "account", 2000)
            shop.pricing.set_rule(7, "category", category, 2500)

            with patch("supplier.fetch_products", side_effect=AssertionError("provider fetch forbidden")) as fetch:
                replies = poll(db, [
                    message(1, 12, "/language en"),
                    message(2, 12, "/categories"),
                    message(3, 12, f"/category bwd-{category}"),
                    message(4, 12, "/product 1"),
                ], environment={
                    "SHOP_MODE": "LIVE_READ_ONLY", "CANBOSO_API_KEY": "fixture-key",
                }, disable_background=True)
                fetch.assert_not_called()

            self.assertIn(f"AI plans · /category bwd-{category}", replies[1][1]["text"])
            self.assertIn("Fixture A · 198,750 VND", replies[2][1]["text"])
            self.assertNotIn("Fixture B", replies[2][1]["text"])
            self.assertIn("This catalog is read-only.", replies[2][1]["text"])
            self.assertIn("Estimated price 198,750 VND", replies[3][1]["text"])



    def test_restock_inbox_and_push_use_current_language(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "shop.sqlite"
            shop = Shop(db)
            shop.seed()
            notifications = Restock(shop)
            notifications.subscribe(12, 1)
            with closing(shop.connect()) as connection, connection:
                connection.execute("UPDATE products SET stock=21 WHERE id=1")

            replies = poll(db, [message(1, 12, "/language en"), message(2, 12, "Notifications")])
            self.assertIn("Added 1 · Stock 21 · 179,670 VND", replies[1][1]["text"])
            self.assertIn("/buy 1 1", replies[1][1]["text"])
            telegram = Mock()
            self.assertTrue(notifications.deliver_one(telegram))
            self.assertEqual(telegram.call_args.kwargs["chat_id"], 12)
            self.assertIn("Added 1 · Stock 21 · 179,670 VND", telegram.call_args.kwargs["text"])

    def test_supplier_restock_push_preserves_read_only_action(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "catalog.sqlite")
            snapshot = CatalogSnapshot(shop)
            snapshot.store([SupplierProduct("sku", "Gói số", 159000, 1, "account")], 100)
            notifications = SupplierRestock(shop, checkout=False)
            notifications.subscribe(12, 1)

            snapshot.store([SupplierProduct("sku", "Gói số", 159000, 2, "account")], 101)
            shop.languages.set(12, "en")
            telegram = Mock()
            self.assertTrue(notifications.deliver_one(telegram))
            self.assertEqual(telegram.call_args.kwargs["chat_id"], 12)
            self.assertIn("Added 1 · Stock 2 · 179,670 VND", telegram.call_args.kwargs["text"])
            self.assertTrue(telegram.call_args.kwargs["text"].endswith("UTC · /catalog"))
