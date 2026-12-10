import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from care import CustomerCare, customer_reply
from shop import Shop
from telegram_admin import TelegramAdmin


class AdminTelegramTests(unittest.TestCase):
    def test_english_admin_covers_warranty_and_reply_success_messages(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "admin-english-actions.sqlite")
            shop.seed()
            admin = TelegramAdmin(shop, [99], mock=True)
            self.assertEqual(admin.reply(99, ["/admin_reseller_approve", "bad"], locale="en"),
                             "Usage: /admin_reseller_approve <Telegram ID>.")
            with patch.object(admin.care, "transition_warranty", return_value="OPEN"), \
                 patch.object(admin.care, "assign_warranty"), \
                 patch.object(admin.care, "set_warranty_expiry", return_value="ELIGIBLE"), \
                 patch.object(admin.care, "append_admin_message", return_value=True):
                self.assertEqual(admin.reply(99, ["/admin_warranty_state", "5", "OPEN", "review"],
                                             locale="en"), "Updated warranty case #5: OPEN.")
                self.assertEqual(admin.reply(99, ["/admin_warranty_assign", "5", "7", "review"],
                                             locale="en"), "Assigned warranty case #5 to administrator 7.")
                self.assertEqual(admin.reply(99, ["/admin_warranty_expiry", "5", "none", "policy"],
                                             locale="en"), "Recorded warranty policy for case #5: ELIGIBLE.")
                self.assertEqual(admin.reply(99, ["/admin_reply", "5", "Thanks"], locale="en"),
                                 "Reply sent for ticket #5.")

    def test_admin_reply_uses_selected_language_and_preserves_untranslated_user_values(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "admin-locale.sqlite")
            shop.seed()
            admin = TelegramAdmin(shop, [99], mock=True)
            self.assertIn("LHBAppPremiumAI Shop administration", admin.reply(99, ["/admin"], locale="en"))
            self.assertEqual(admin.reply(7, ["/admin"], locale="en"),
                             "You do not have administrator access.")
            self.assertEqual(admin.reply(99, ["/admin_customer", "bad"], locale="en"),
                             "Usage: /admin_customer <Telegram ID>.")
            care = CustomerCare(shop)
            care.register(42)
            order, _ = shop.checkout(42, 1, 1)
            self.assertIn("Customer 42 ·", admin.reply(99, ["/admin_customer", "42"], locale="en"))
            self.assertIn("Total ", admin.reply(99, ["/admin_order", order], locale="en"))
            self.assertIn("LHBAppPremiumAI Shop administration", admin.reply(99, ["/admin"], locale="en"))
            self.assertEqual(admin.reply(99, ["/admin"], locale="vi").splitlines()[0],
                             "Quản trị LHBAppPremiumAI Shop")

    def test_admin_markup_supports_only_existing_bwd_categories(self):
        from product_categories import ProductCategories

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "markup.sqlite")
            shop.seed()
            admin = TelegramAdmin(shop, [99])
            help_text = admin.reply(99, ["/admin"])
            self.assertIn("<shop|kind|category|sku>", help_text)

            self.assertIn("không có quyền", admin.reply(7, ["/admin_markup", "category", "999", "2500"]))
            self.assertEqual(
                admin.reply(99, ["/admin_markup", "category", "999", "2500"]),
                "Không tìm thấy nhóm sản phẩm.",
            )
            with closing(shop.connect()) as db:
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM pricing_rules WHERE scope='category'"
                ).fetchone()[0], 0)
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM pricing_changes WHERE scope='category'"
                ).fetchone()[0], 0)

            category = ProductCategories(shop).create("Accounts")
            self.assertEqual(
                admin.reply(99, ["/admin_markup", "category", str(category), "2500"]),
                "Đã lưu quy tắc giá.",
            )
            with closing(shop.connect()) as db:
                rule = db.execute(
                    "SELECT target,basis_points FROM pricing_rules WHERE scope='category'"
                ).fetchone()
                history = db.execute(
                    "SELECT actor,target,basis_points FROM pricing_changes WHERE scope='category'"
                ).fetchone()
            self.assertEqual(tuple(rule), (str(category), 2500))
            self.assertEqual(tuple(history), (99, str(category), 2500))

    def test_admin_markup_cleans_rule_if_category_is_deleted_during_write(self):
        from unittest.mock import patch
        from product_categories import ProductCategories

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "markup-race.sqlite")
            shop.seed()
            categories = ProductCategories(shop)
            category = categories.create("Accounts")
            admin = TelegramAdmin(shop, [99])

            checks = 0

            def disappear_before_postcheck(manager, ident):
                nonlocal checks
                checks += 1
                if checks == 1:
                    return True
                # Remove only the category row to exercise the handler's
                # cleanup path independently of ProductCategories.delete().
                with closing(shop.connect()) as db, db:
                    db.execute("DELETE FROM product_categories WHERE id=?", (ident,))
                return False

            with patch.object(ProductCategories, "exists", autospec=True,
                              side_effect=disappear_before_postcheck):
                reply = admin.reply(99, ["/admin_markup", "category", str(category), "2500"])

            self.assertEqual(reply, "Không tìm thấy nhóm sản phẩm.")
            with closing(shop.connect()) as db:
                self.assertIsNone(db.execute(
                    "SELECT 1 FROM pricing_rules WHERE scope='category' AND target=?",
                    (str(category),),
                ).fetchone())
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM pricing_changes WHERE scope='category' AND target=?",
                    (str(category),),
                ).fetchone()[0], 1)

    def test_admin_customer_reports_are_allowlisted_paged_and_scoped(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "customers.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            for owner in range(1, 13):
                care.register(owner)
            order, _ = shop.checkout(12, 1, 1)
            care.create(12, "support request")
            admin = TelegramAdmin(shop, [99])

            self.assertIn("không có quyền", admin.reply(12, ["/admin_customers"]))
            page = admin.reply(99, ["/admin_customers"])
            self.assertIn("/admin_customers 2", page)
            self.assertIn("#12 · 1 đơn · 1 yêu cầu mở", page)
            second = admin.reply(99, ["/admin_customers", "2"])
            self.assertIn("#2 · 0 đơn · 0 yêu cầu mở", second)
            detail = admin.reply(99, ["/admin_customer", "12"])
            self.assertIn("Khách 12", detail)
            self.assertIn(order, admin.reply(99, ["/admin_order", order]))
            self.assertEqual(admin.reply(99, ["/admin_customers", "0"]),
                             "Dùng /admin_customers <trang>.")
            self.assertEqual(admin.reply(99, ["/admin_customer", "12x"]),
                             "Dùng /admin_customer <Telegram ID>.")

    def test_admin_reseller_report_shows_metadata_without_key_material(self):
        from reseller import Resellers

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "resellers.sqlite")
            shop.seed()
            resellers = Resellers(shop)
            ident, token = resellers.issue("Agency One")
            with closing(shop.connect()) as db:
                key_hash = db.execute("SELECT hash FROM reseller_keys WHERE id=?", (ident,)).fetchone()[0]
            admin = TelegramAdmin(shop, [99])

            self.assertIn("không có quyền", admin.reply(5, ["/admin_resellers"]))
            output = admin.reply(99, ["/admin_resellers"])
            self.assertIn(f"Khóa #{ident} · Agency One · đang hoạt động", output)
            self.assertNotIn(token, output)
            self.assertNotIn(key_hash, output)
            self.assertEqual(admin.reply(99, ["/admin_resellers", "x"]),
                             "Dùng /admin_resellers <trang>.")

    def test_admin_restock_subscribers_report_separate_sources_without_secrets(self):
        from catalog_snapshot import CatalogSnapshot
        from restock import Restock
        from supplier import SupplierProduct
        from supplier_restock import SupplierRestock

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "subscribers.sqlite")
            shop.seed()
            Restock(shop).subscribe(10, 1)
            snapshot = CatalogSnapshot(shop)
            snapshot.store([SupplierProduct("sku-private", "Supplier product", 1234, 5, "account")], 1)
            SupplierRestock(shop).subscribe(11, 1)
            admin = TelegramAdmin(shop, [99])

            self.assertIn("không có quyền", admin.reply(10, ["/admin_subscribers"]))
            report = admin.reply(99, ["/admin_subscribers"])
            self.assertIn("Khách 10 · mock · #1", report)
            self.assertIn("Khách 11 · CanBoSo · #1 · Supplier product", report)
            self.assertNotIn("sku-private", report)

    def test_admin_operational_lists_paginate_and_handle_missing_optional_tables(self):
        from reseller import Resellers

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "pagination.sqlite")
            shop.seed()
            resellers = Resellers(shop)
            for index in range(11):
                resellers.issue(f"Agency {index}")
            admin = TelegramAdmin(shop, [99])
            first = admin.reply(99, ["/admin_resellers"])
            self.assertIn("/admin_resellers 2", first)
            self.assertEqual(len([line for line in first.splitlines() if line.startswith("Khóa #")]), 10)
            self.assertIn("Khóa #1", admin.reply(99, ["/admin_resellers", "2"]))
            self.assertEqual(admin.reply(99, ["/admin_subscribers"]),
                             "Chưa có đăng ký thông báo nhập kho.")

    def test_admin_can_unsubscribe_customer_and_cancel_pending_restock_notices(self):
        from restock import Restock

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "unsubscribe.sqlite")
            shop.seed()
            feed = Restock(shop)
            feed.subscribe(10, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE products SET stock=21 WHERE id=1")
            admin = TelegramAdmin(shop, [99], mock=True)

            self.assertIn("không có quyền", admin.reply(10, ["/admin_unsubscribe", "10", "mock", "1"]))
            result = admin.reply(99, ["/admin_unsubscribe", "10", "mock", "1"])
            self.assertEqual(result, "Đã hủy đăng ký thông báo nhập kho.")
            self.assertEqual(admin.reply(99, ["/admin_unsubscribe", "10", "mock", "1"]),
                             "Không tìm thấy đăng ký thông báo.")
            with closing(shop.connect()) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM restock_subscriptions").fetchone()[0], 0)
                self.assertEqual(db.execute("SELECT send_state FROM restock_inbox").fetchone()[0], "CANCELED")
                action = db.execute(
                    "SELECT actor,action,target,value FROM admin_actions"
                ).fetchone()
            self.assertEqual(tuple(action), (99, "unsubscribe_mock", 10, 1))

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
            self.assertIn("đã đóng", customer_reply(care, 1, ["/ticket_reply", ticket, "Late"]))
            self.assertNotIn(payload, reply)
            self.assertNotIn("Different reply", reply)
            self.assertNotIn("Issue resolved", customer_reply(care, 2, ["/ticket", ticket]))
            self.assertNotIn(f"#{ticket} ·", admin.reply(99, ["/admin_warranties"]))

    def test_admin_can_reply_to_open_ticket_and_closed_ticket_rejects_messages(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            ticket = care.create(3, "Customer question")
            admin = TelegramAdmin(shop, [99])

            self.assertIn("không có quyền", admin.reply(4, ["/admin_ticket", str(ticket)]))
            self.assertIn("không có quyền", admin.reply(4, ["/admin_reply", str(ticket), "No"]))
            self.assertEqual(
                admin.reply(99, ["/admin_reply", str(ticket), "Admin", "answer"]),
                f"Đã gửi phản hồi cho yêu cầu #{ticket}.",
            )
            thread = admin.reply(99, ["/admin_ticket", str(ticket)])
            self.assertIn("Customer question", thread)
            self.assertIn("Admin answer", thread)
            with closing(shop.connect()) as db:
                audit = db.execute(
                    "SELECT actor,action,target,value FROM admin_actions WHERE action='reply_ticket'"
                ).fetchone()
            self.assertEqual(tuple(audit), (99, "reply_ticket", ticket, None))
            self.assertIn("Đã lưu thay đổi.", admin.reply(99, ["/admin_close", str(ticket)]))
            self.assertIn("đã đóng", admin.reply(99, ["/admin_reply", str(ticket), "Late"]))
            self.assertNotIn("Late", admin.reply(99, ["/admin_ticket", str(ticket)]))
            self.assertIn("500", admin.reply(99, ["/admin_reply", str(ticket), "x" * 501]))

    def test_admin_reply_and_audit_are_atomic_when_audit_insert_fails(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            ticket = care.create(3, "Customer question")
            admin = TelegramAdmin(shop, [99])
            with closing(shop.connect()) as db, db:
                db.execute("""
                    CREATE TRIGGER reject_ticket_audit BEFORE INSERT ON admin_actions
                    WHEN NEW.action='reply_ticket'
                    BEGIN SELECT RAISE(ABORT, 'audit unavailable'); END
                """)

            with self.assertRaises(sqlite3.IntegrityError):
                admin.reply(99, ["/admin_reply", str(ticket), "Must rollback"])

            self.assertEqual(care.messages(ticket), [])
            with closing(shop.connect()) as db:
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM admin_actions WHERE action='reply_ticket'"
                ).fetchone()[0], 0)

    def test_ticket_conversation_view_is_capped_to_latest_five_messages(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            ticket = care.create(3, "Question " + "q" * 480)
            admin = TelegramAdmin(shop, [99])
            for number in range(7):
                result = admin.reply(99, ["/admin_reply", str(ticket), f"reply{number}", "x" * 480])
                self.assertIn("Đã gửi phản hồi", result)

            detail = admin.reply(99, ["/admin_ticket", str(ticket)])

            self.assertIn("reply2", detail)
            self.assertIn("reply6", detail)
            self.assertNotIn("reply1", detail)
            self.assertIn("còn phản hồi cũ hơn", detail)
            self.assertLess(len(detail), 4096)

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
