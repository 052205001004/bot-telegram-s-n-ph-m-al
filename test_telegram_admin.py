import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from care import CustomerCare, customer_reply
from shop import Shop
from telegram_admin import TelegramAdmin


class AdminTelegramTests(unittest.TestCase):
    def test_admin_warranty_followup_visible_to_customer(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            order, _ = shop.checkout(1, 1, 1)
            payload = shop.pay_mock(1, order)
            ticket = str(care.create(1, "Report from buyer", order))
            support = care.create(2, "General support")
            admin = TelegramAdmin(shop, [99], mock=True)
            for command in (["/admin_ticket", ticket], ["/admin_warranties"], ["/admin_close", ticket, "Denied"]):
                self.assertIn("không có quyền", admin.reply(1, command))
            queue = admin.reply(99, ["/admin_warranties"])
            self.assertIn(f"#{ticket} ·", queue)
            self.assertNotIn(f"#{support} ·", queue)
            detail = admin.reply(99, ["/admin_ticket", ticket])
            self.assertIn("Report from buyer", detail)
            self.assertNotIn(payload, detail)
            admin.reply(99, ["/admin_close", ticket, "x" * 501])
            self.assertEqual(care.ticket(1, int(ticket))["status"], "OPEN")
            admin.reply(99, ["/admin_close", ticket, "Issue resolved"])
            admin.reply(99, ["/admin_close", ticket, "Different reply"])
            reply = customer_reply(care, 1, ["/ticket", ticket], locale="en")
            self.assertIn("Closed", reply)
            self.assertIn("Issue resolved", reply)
            self.assertNotIn(payload, reply)
            self.assertNotIn("Different reply", reply)
            self.assertNotIn("Issue resolved", customer_reply(care, 2, ["/ticket", ticket]))
            self.assertNotIn(f"#{ticket} ·", admin.reply(99, ["/admin_warranties"]))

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
