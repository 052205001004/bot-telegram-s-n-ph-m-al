import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from care import CustomerCare
from shop import Shop
from telegram_admin import TelegramAdmin


class AdminTelegramTests(unittest.TestCase):
    def test_allowlist_ticket_and_stock_with_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            ident = care.create(5, "fixture")
            admin = TelegramAdmin(shop, [12], mock=True)
            self.assertIn("không có quyền", admin.reply(5, ["/admin_close", str(ident)]))
            self.assertEqual(care.list(5)[0]["status"], "OPEN")
            self.assertEqual(admin.reply(12, ["/admin_close", str(ident)]), "Đã lưu thay đổi.")
            self.assertEqual(care.list(5)[0]["status"], "CLOSED")
            live = TelegramAdmin(shop, [12])
            live.reply(12, ["/admin_stock", "1", "99"])
            self.assertEqual(shop.catalog()[0]["stock"], 20)
            self.assertEqual(admin.reply(12, ["/admin_stock", "1", "99"]), "Đã lưu thay đổi.")
            self.assertEqual(shop.catalog()[0]["stock"], 99)
            with closing(shop.connect()) as db:
                rows = db.execute("SELECT actor, action FROM admin_actions ORDER BY id").fetchall()
            self.assertEqual([tuple(r) for r in rows], [(12, "close_ticket"), (12, "set_stock")])
