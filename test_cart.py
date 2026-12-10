import tempfile
import unittest
from pathlib import Path

from cart import Cart, ProductView
from shop import Shop


class CartTests(unittest.TestCase):
    def test_optional_product_information_is_shown_without_guessing(self):
        item = ProductView("Curated", 180000, 3, True, "Email đăng nhập", "30 ngày", "7 ngày")
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "details.sqlite")
            cart = Cart(shop, "MOCK", lambda ident: item if ident == 1 else None)

            vietnamese = cart.reply(7, ["/product", "1"])
            self.assertIn("Mô tả: Email đăng nhập", vietnamese)
            self.assertIn("Thời hạn: 30 ngày", vietnamese)
            self.assertIn("Bảo hành: 7 ngày", vietnamese)
            english = cart.reply(7, ["/product", "1"], locale="en")
            self.assertIn("Description: Email đăng nhập", english)
            self.assertIn("Duration: 30 ngày", english)
            self.assertIn("Warranty: 7 ngày", english)

    def test_slot_product_details_show_private_checkout_command(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "slot.sqlite")
            item = ProductView(
                "Business Slot", 180000, 3, False,
                checkout_command="/buy 1 1 <email> <months>",
            )
            cart = Cart(shop, "CANBOSO", lambda ident: item if ident == 1 else None)
            reply = cart.reply(7, ["/product", "1"], checkout=True, locale="en")
            self.assertIn("/buy 1 1 <email> <months>", reply)
            self.assertNotIn("does not support automatic purchase", reply)

    def test_cart_persists_and_does_not_leak_across_users_or_catalogs(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "cart.sqlite")
            view = lambda ident: ProductView("Fixture", 180000, 3) if ident == 1 else None
            cart = Cart(shop, "MOCK", view)
            self.assertIn("180,000", cart.reply(7, ["/product", "1"]))
            self.assertIn("read-only", cart.reply(7, ["/product", "1"], checkout=False, locale="en"))
            self.assertNotIn("Add to cart", cart.reply(7, ["/product", "1"], checkout=False, locale="en"))
            self.assertIn("read-only", cart.reply(7, ["/cart_set", "1", "1"], checkout=False, locale="en"))
            self.assertEqual(cart.items(7), [])
            with self.assertRaises(ValueError):
                cart.set(7, 1, 4)
            cart.set(7, 1, 2)
            self.assertEqual(Cart(shop, "MOCK", view).quantity(7, 1), 2)
            self.assertEqual(cart.items(7), [(1, 2)])
            self.assertEqual(cart.items(8), [])
            self.assertIn("360,000", cart.reply(7, ["/cart"]))
            for other, owner in [(cart, 8), (Cart(shop, "canboso", view), 7)]:
                with self.assertRaises(ValueError):
                    other.quantity(owner, 1)
            cart.set(7, 1, 0)
            self.assertEqual(cart.reply(7, ["/cart"]), "Giỏ hàng trống.")
