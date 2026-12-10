import unittest

from admin_settings import runtime_settings_snapshot


class AdminSettingsTests(unittest.TestCase):
    def test_snapshot_defaults_to_safe_off_flags_and_uses_supplied_mode(self):
        rows = runtime_settings_snapshot("MOCK", {})

        self.assertEqual(rows[0]["status"], "MOCK")
        self.assertEqual([row["enabled"] for row in rows[1:]], [False, False, False, False])
        self.assertEqual([row["status"] for row in rows[1:]], ["Tắt", "Tắt", "Tắt", "Tắt"])

    def test_snapshot_converts_only_allowlisted_flags_to_booleans(self):
        rows = runtime_settings_snapshot("LIVE_PURCHASE", {
            "BWD_ENABLE_LIVE_PURCHASE": "1",
            "MOCK_RESTOCK_PUSH": "true",
            "LIVE_RESTOCK_PUSH": "off",
            "UNRELATED_FLAG": "yes",
        })

        self.assertEqual([row["enabled"] for row in rows[1:]], [True, True, False, False])
        self.assertEqual([row["status"] for row in rows[1:]], ["Bật", "Bật", "Tắt", "Tắt"])
        self.assertNotIn("UNRELATED_FLAG", repr(rows))

    def test_snapshot_never_returns_secrets_paths_or_raw_environment_values(self):
        secrets = {
            "BOT_TOKEN": "bot-token-secret",
            "CANBOSO_API_KEY": "supplier-key-secret",
            "LIVE_DELIVERY_KEY": "delivery-secret",
            "STARS_TEST_DELIVERY_KEY": "stars-secret",
            "ADMIN_PASSWORD": "admin-secret",
            "SHOP_DB": "C:/private/customer-data.sqlite",
            "UNKNOWN_SETTING": "unknown-secret",
            "BWD_ENABLE_LIVE_PURCHASE": "malicious raw value",
            "INTERNAL_INVENTORY_KEY": "01" * 32,
        }

        rows = runtime_settings_snapshot("MOCK", secrets)
        rendered = repr(rows)

        for value in secrets.values():
            self.assertNotIn(value, rendered)
        self.assertNotIn("BOT_TOKEN", rendered)
        self.assertNotIn("CANBOSO_API_KEY", rendered)
        self.assertNotIn("ADMIN_PASSWORD", rendered)
        self.assertEqual(rows[1]["enabled"], False)

    def test_unknown_mode_is_not_reflected_to_dashboard(self):
        rows = runtime_settings_snapshot("<img src=x onerror=alert(1)>", {})

        self.assertEqual(rows[0]["status"], "UNKNOWN")
        self.assertNotIn("<img", repr(rows))


if __name__ == "__main__":
    unittest.main()
