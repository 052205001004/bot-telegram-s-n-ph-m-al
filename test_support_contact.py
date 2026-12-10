import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from shop import Shop
from support_contact import SupportContact


class SupportContactTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.shop = Shop(Path(self.tempdir.name) / "support.sqlite")

    def tearDown(self):
        self.tempdir.cleanup()

    def test_environment_defaults_are_validated_and_secret_free(self):
        support = SupportContact(self.shop, {
            "SUPPORT_USERNAME": "@BwdSupport_1",
            "OWNER_TELEGRAM_ID": "123456789",
            "SUPPORT_DISPLAY_NAME": "BWD Help",
            "BOT_TOKEN": "must-not-be-exposed",
        })
        result = support.get()
        self.assertEqual(result["username"], "BwdSupport_1")
        self.assertEqual(result["username_display"], "@BwdSupport_1")
        self.assertEqual(result["url"], "https://t.me/BwdSupport_1")
        self.assertEqual(result["display_name"], "BWD Help")
        self.assertEqual(support.owner_id, 123456789)
        self.assertEqual(result["owner_telegram_id"], 123456789)
        self.assertNotIn("BOT_TOKEN", result)
        self.assertNotIn("must-not-be-exposed", repr(result))

    def test_defaults_when_environment_is_empty(self):
        support = SupportContact(self.shop, {})
        self.assertEqual(support.get(), {
            "username": "Lehoaibao09", "username_display": "@Lehoaibao09",
            "url": "https://t.me/Lehoaibao09",
            "display_name": "LHBAppPremiumAI Shop Support", "owner_telegram_id": None,
        })

    def test_username_validation_rejects_urls_spaces_unicode_and_short_values(self):
        support = SupportContact(self.shop, {})
        for username in ("", "abc", "https://t.me/supportname", "a bcd", "éabcde", "1abcde", "a" * 33):
            with self.subTest(username=username), self.assertRaises(ValueError):
                support.set_username(username, 987, actor_is_admin=True)
        for environ in (
            {"SUPPORT_USERNAME": "bad username"},
            {"SUPPORT_USERNAME": "https://t.me/username"},
            {"OWNER_TELEGRAM_ID": "0"},
            {"OWNER_TELEGRAM_ID": "12x"},
            {"SUPPORT_DISPLAY_NAME": "\n"},
        ):
            with self.subTest(environ=environ), self.assertRaises(ValueError):
                SupportContact(self.shop, environ)

    def test_override_is_audited_persists_after_reopen_and_can_reset(self):
        support = SupportContact(self.shop, {"SUPPORT_USERNAME": "DefaultHelp"})
        saved = support.set_username("@BwdOwner", 987, actor_is_admin=True)
        self.assertEqual(saved["username"], "BwdOwner")

        reopened = SupportContact(Shop(self.shop.path), {"SUPPORT_USERNAME": "DefaultHelp"})
        self.assertEqual(reopened.get()["username"], "BwdOwner")
        history = reopened.audit_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(tuple(history[0]), (1, 987, "DefaultHelp", "BwdOwner", "SET", history[0]["changed_at"]))
        self.assertTrue(history[0]["changed_at"])

        reset = reopened.reset_username(actor_id=987, actor_is_admin=True)
        self.assertEqual(reset["username"], "DefaultHelp")
        self.assertEqual(reopened.audit_history()[0]["operation"], "RESET")

    def test_admin_gate_and_immutable_audit(self):
        support = SupportContact(self.shop, {})
        with self.assertRaises(PermissionError):
            support.set_username("BwdOwner", 987)
        with self.assertRaises(PermissionError):
            support.reset_username(actor_id=987)
        with self.assertRaises(ValueError):
            support.set_username("BwdOwner", -1, actor_is_admin=True)
        support.set_username("BwdOwner", 987, actor_is_admin=True)
        with self.assertRaises(Exception):
            with closing(support.shop.connect()) as db, db:
                db.execute("UPDATE support_contact_audit SET new_username='other'")

    def test_localized_panel_has_contact_orders_warranty_and_back_buttons(self):
        support = SupportContact(self.shop, {
            "SUPPORT_USERNAME": "BwdOwner", "SUPPORT_DISPLAY_NAME": "BWD Care",
        })
        text, keyboard = support.customer_panel(
            "vi", orders_callback="orders:mine", warranty_callback="warranty:new",
            back_callback_data="home",
        )
        self.assertIn("HỖ TRỢ KHÁCH HÀNG", text)
        self.assertIn("@BwdOwner", text)
        self.assertIn("Mã đơn hàng", text)
        self.assertEqual(keyboard[0][0]["url"], "https://t.me/BwdOwner")
        callbacks = {button.get("callback_data") for row in keyboard for button in row
                     if button.get("callback_data") is not None}
        self.assertEqual(callbacks, {"orders:mine", "warranty:new", "home"})

        english, _ = support.customer_panel("en-US")
        self.assertIn("CUSTOMER SUPPORT", english)
        self.assertIn("Order ID", english)

    def test_missing_username_omits_contact_button_but_keeps_customer_navigation(self):
        text, keyboard = SupportContact(self.shop, {"SUPPORT_USERNAME": ""}).customer_panel("en")
        self.assertIn("not configured", text)
        self.assertEqual(len(keyboard), 2)
        self.assertTrue(all("url" not in button for row in keyboard for button in row))


if __name__ == "__main__":
    unittest.main()
