import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from care import CustomerCare, customer_reply
from shop import Shop
from telegram_admin import TelegramAdmin


class AdminTelegramTests(unittest.TestCase):
    def test_admin_order_report_is_allowlisted_and_handles_mock_only_schema(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "orders.sqlite")
            shop.seed()
            order, total = shop.checkout(5, 1, 2)
            delivery = shop.pay_mock(5, order)
            admin = TelegramAdmin(shop, [99], mock=True)
            with closing(shop.connect()) as db:
                before = {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}

            self.assertIn("không có quyền", admin.reply(5, ["/admin_order", order]))
            self.assertIn("không có quyền", admin.reply(5, ["/admin_orders"]))
            detail = admin.reply(99, ["/admin_order", order])
            self.assertIn(f"Tổng {total:,} VND", detail)
            self.assertIn("Thanh toán thử: đã xác nhận", detail)
            self.assertIn("Giao hàng: đã giao", detail)
            self.assertNotIn(delivery, detail)
            self.assertIn(order, admin.reply(99, ["/admin_orders"]))
            self.assertEqual(admin.reply(99, ["/admin_order", "missing"]), "Không tìm thấy đơn.")
            with closing(shop.connect()) as db:
                after = {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertEqual(before, after)
            self.assertNotIn("stars_jobs", after)

    def test_admin_order_report_summarizes_stars_without_sensitive_fields(self):
        from stars_sandbox import StarsSandbox

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "stars.sqlite")
            shop.seed()
            sandbox = StarsSandbox(shop, bytes(32), 5)
            invoice = sandbox.create_invoice(7, 1, 1)
            payment = {
                "currency": "XTR", "total_amount": 5, "invoice_payload": invoice["payload"],
                "id": "query-1", "telegram_payment_charge_id": "charge-secret",
            }
            self.assertTrue(sandbox.stars.precheckout(7, payment))
            order = sandbox.stars.paid(7, payment)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE supplier_jobs SET state='NEEDS_REVIEW',supplier_order=? WHERE order_id=?",
                           ("supplier-secret", order))
                db.execute("UPDATE stars_jobs SET state='NEEDS_REVIEW',body=? WHERE order_id=?",
                           ("delivery-secret", order))
                db.execute("UPDATE stars_invoices SET charge_id=? WHERE order_id=?",
                           ("charge-secret", order))
                db.execute("INSERT INTO stars_refunds(order_id,state,reason) VALUES (?,'NEEDS_REVIEW',?)",
                           (order, "refund-reason-secret"))
            admin = TelegramAdmin(shop, [99])
            detail = admin.reply(99, ["/admin_order", order])
            self.assertIn("5 XTR", detail)
            self.assertIn("Stars: đã trả", detail)
            self.assertIn("Mua nhà cung cấp: NEEDS_REVIEW", detail)
            self.assertIn("Giao hàng: chờ đối soát", detail)
            self.assertIn("Hoàn Stars: NEEDS_REVIEW", detail)
            for secret in (invoice["payload"], "charge-secret", "supplier-secret",
                           "delivery-secret", "refund-reason-secret"):
                self.assertNotIn(secret, detail)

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
