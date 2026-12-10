import base64
import re
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
from unittest.mock import Mock, patch

from admin_web import handler_for
from care import CustomerCare
from product_details import ProductDetails
from shop import Shop


class AdminTests(unittest.TestCase):
    def test_operations_reports_only_paid_orders_with_immutable_cost_basis(self):
        from admin_web import operations

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "margin.sqlite")
            shop.seed()
            CustomerCare(shop)
            cost = shop.catalog()[0]["cost"]
            order, total = shop.checkout(17, 1, 2)
            shop.pay_mock(17, order)
            html = operations(shop, "MOCK")
            self.assertIn("Biên gộp ước tính từ đơn đã thanh toán", html)
            self.assertIn(f"<td>1 / 1</td><td>{total:,}</td><td>{cost * 2:,}</td>"
                          f"<td>{total - cost * 2:,}</td>", html)

            with closing(shop.connect()) as db, db:
                db.execute("UPDATE products SET cost=cost+50000 WHERE id=1")
            html = operations(shop, "MOCK")
            self.assertIn(f"<td>1 / 1</td><td>{total:,}</td><td>{cost * 2:,}</td>", html)

    def test_operations_shows_safe_audit_records_without_freeform_private_values(self):
        from admin_web import operations
        from fulfillment import Fulfillment
        from pricing import Pricing
        from product_admin import ProductAdmin
        from reseller import Resellers, digest
        from stars import Stars
        from telegram_admin import TelegramAdmin

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "audit.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            admin = TelegramAdmin(shop, [901], mock=True)
            self.assertIn("Đã lưu", admin.reply(901, ["/admin_stock", "1", "21"]))
            Pricing(shop).set_rule(901, "shop", "*", 1500)
            ProductAdmin(shop).save(1, "Changed fixture", 110000, 19)

            stars = Stars(shop, bytes(32))
            fulfillment = Fulfillment(stars)
            order, _ = shop.checkout(10, 1, 1)
            invoice = stars.invoice(10, order, 20)
            payment = dict(currency="XTR", total_amount=20, invoice_payload=invoice["payload"],
                           id="audit-query", telegram_payment_charge_id="charge-secret-fixture")
            self.assertTrue(stars.precheckout(10, payment))
            stars.paid(10, payment)
            fulfillment.bind(10, order, "audit-sku")
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE stars_jobs SET state='NEEDS_REVIEW' WHERE order_id=?", (order,))
                db.execute("INSERT INTO supplier_observations(order_id,supplier_order,status) VALUES (?,?,?)",
                           (order, "provider-order-secret", "PENDING"))
            stars.review_delivery(order, "confirm-sent", "private-evidence-secret")

            reseller = Resellers(shop)
            _, token = reseller.issue("audit-agent")
            html = operations(shop, "STARS_TEST")
            self.assertIn("Thay đổi quản trị gần đây", html)
            self.assertIn("Thay đổi quy tắc giá", html)
            self.assertIn("Thay đổi danh mục giả lập", html)
            self.assertIn("Đối soát gửi gần đây", html)
            self.assertIn("Quan sát đơn nhà cung cấp", html)
            self.assertIn("confirm-sent", html)
            for secret in (token, digest(token), "charge-secret-fixture", "provider-order-secret",
                           "private-evidence-secret", invoice["payload"]):
                self.assertNotIn(secret, html)

    def test_operations_lists_customers_and_reseller_metadata(self):
        from admin_web import operations
        from reseller import Resellers, digest

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "ops.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            for owner in range(1, 52):
                care.register(owner)
            joined = care.register(51)
            shop.checkout(51, 1, 2)
            shop.checkout(51, 1, 1)
            care.create(51, "private-ticket-fixture")
            api = Resellers(shop)
            _, token = api.issue("Retail <A>")
            old, old_token = api.issue("Former partner")
            api.revoke(old)

            html = operations(shop, "MOCK")
            self.assertIn(f"<td>51</td><td>{joined}</td><td>2</td><td>1</td>", html)
            self.assertNotIn("<td>1</td><td>" + joined, html)
            self.assertIn("<td>Retail &lt;A&gt;</td><td>Đang hoạt động</td>", html)
            self.assertIn("<td>Former partner</td><td>Đã thu hồi</td>", html)
            for value in (token, old_token, digest(token), digest(old_token), "private-ticket-fixture"):
                self.assertNotIn(value, html)

    def test_operations_reports_snapshot_timestamp_and_active_product_count(self):
        from admin_web import operations
        from catalog_snapshot import CatalogSnapshot
        from supplier import SupplierProduct

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "ops.sqlite")
            CustomerCare(shop)
            catalog = CatalogSnapshot(shop)
            self.assertIn("Chưa đồng bộ danh mục.", operations(shop, "LIVE_READ_ONLY"))
            item = SupplierProduct("item", "Demo", 10000, 2, "account")
            catalog.store([item, SupplierProduct("old", "Old", 1000, 0, "account")], 100)
            catalog.store([item], 120)
            with patch("admin_web.time", return_value=150):
                html = operations(shop, "LIVE_READ_ONLY")
            self.assertIn("<td>1970-01-01 00:02:00</td><td>30</td><td>1</td>", html)
            self.assertIn("LIVE_READ_ONLY", html)
            self.assertNotIn("50 khóa đại lý", html)

    def test_operations_shows_review_queue_beyond_recent_orders_without_payloads(self):
        from admin_web import operations
        from stars_sandbox import StarsSandbox

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "ops.sqlite")
            shop.seed()
            CustomerCare(shop)
            sandbox = StarsSandbox(shop, bytes(32), 5)
            orders = []
            for i in range(3):
                invoice = sandbox.create_invoice(7, 1, 1)
                event = dict(currency="XTR", total_amount=5, invoice_payload=invoice["payload"],
                             id=f"query-{i}", telegram_payment_charge_id=f"charge-fixture-{i}")
                self.assertTrue(sandbox.stars.precheckout(7, event))
                orders.append(sandbox.stars.paid(7, event))
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE supplier_jobs SET state='NEEDS_REVIEW',supplier_order='private-reference' "
                           "WHERE order_id=?", (orders[0],))
                db.execute("UPDATE stars_jobs SET state='SENDING',body='private-delivery' "
                           "WHERE order_id=?", (orders[1],))
            sandbox.refunds.request(orders[2], "private-reason", Mock(side_effect=TimeoutError))
            for _ in range(51):
                shop.checkout(8, 1, 1)
            html = operations(shop, "STARS_TEST")
            self.assertIn(f"<td>{orders[0]}</td><td>Mua từ nhà cung cấp</td><td>NEEDS_REVIEW</td>", html)
            self.assertIn(f"<td>{orders[1]}</td><td>Giao qua Telegram</td><td>SENDING</td>", html)
            self.assertIn(f"<td>{orders[2]}</td><td>Hoàn Stars</td><td>NEEDS_REVIEW</td>", html)
            for value in ("charge-fixture", "private-reference", "private-delivery", "private-reason",
                          invoice["payload"]):
                self.assertNotIn(value, html)

    def test_all_time_ledger_separates_mock_and_stars_and_pending_refunds(self):
        from admin_web import dashboard
        from stars_sandbox import StarsSandbox

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "report.sqlite")
            shop.seed()
            CustomerCare(shop)
            sandbox = StarsSandbox(shop, bytes(32), 5)
            for idx, quantity in enumerate((1, 2, 3)):
                invoice = sandbox.create_invoice(3, 1, quantity)
                payment = dict(id=f"fixture-{idx}", currency="XTR", total_amount=5 * quantity,
                               invoice_payload=invoice["payload"], telegram_payment_charge_id=f"test-charge-{idx}")
                self.assertTrue(sandbox.stars.precheckout(3, payment))
                order = sandbox.stars.paid(3, payment)
                self.assertEqual(sandbox.stars.paid(3, payment), order)
                if idx == 1:
                    sandbox.refunds.request(order, "confirmed", Mock(return_value=True))
                if idx == 2:
                    sandbox.refunds.request(order, "unknown", Mock(side_effect=TimeoutError))
            sandbox.create_invoice(3, 1, 4)
            confirmed, total = shop.checkout(6, 1, 1)
            shop.confirm_mock(6, confirmed)
            for _ in range(51):
                shop.checkout(6, 1, 1)
            html = dashboard(shop, "test")
            self.assertNotIn(confirmed, html)
            for channel, state, count, amount in (("VND giả lập", "Đã xác nhận", 1, f"{total:,} đ"),
                    ("Telegram Stars", "Đã thu (trước hoàn)", 3, "30 XTR"),
                    ("Telegram Stars", "Đã hoàn", 1, "10 XTR"),
                    ("Telegram Stars", "Hoàn tiền chờ kết quả", 1, "15 XTR")):
                self.assertIn(f"<th>{channel}</th><td>{state}</td><td>{count}</td><td>{amount}</td>", html)
            self.assertNotIn("test-charge-", html)
            self.assertNotIn(invoice["payload"], html)

    def test_dashboard_charts_keep_currency_and_order_states_separate(self):
        from admin_web import dashboard
        from stars_sandbox import StarsSandbox

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "charts.sqlite")
            shop.seed()
            CustomerCare(shop)
            mock_order, mock_total = shop.checkout(3, 1, 2)
            shop.pay_mock(3, mock_order)

            stars = StarsSandbox(shop, bytes(32), 7)
            invoice = stars.create_invoice(4, 1, 1)
            payment = dict(id="chart-query", currency="XTR", total_amount=7,
                           invoice_payload=invoice["payload"],
                           telegram_payment_charge_id="chart-charge")
            self.assertTrue(stars.stars.precheckout(4, payment))
            stars.stars.paid(4, payment)

            html = dashboard(shop, "csrf", mode="STARS_TEST")
            self.assertIn("VND giả lập đã xác nhận · 7 ngày UTC gần nhất", html)
            self.assertIn("Telegram Stars đã thu · 7 ngày UTC gần nhất", html)
            self.assertIn(f"{mock_total:,} đ", html)
            self.assertIn("7 XTR", html)
            self.assertIn("Đơn hàng theo trạng thái", html)
            self.assertIn("Đang xử lý", html)
            self.assertIn("Đã giao", html)
            self.assertIn("1 đơn", html)
            self.assertIn("Tồn kho thấp nhất", html)
            self.assertNotIn("7 đ", html)
            self.assertNotIn("chart-charge", html)
            self.assertNotIn(invoice["payload"], html)

    def test_dashboard_stock_chart_uses_active_supplier_snapshot_in_live_mode(self):
        from admin_web import dashboard
        from catalog_snapshot import CatalogSnapshot
        from supplier import SupplierProduct

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "live-charts.sqlite")
            shop.seed()
            CustomerCare(shop)
            catalog = CatalogSnapshot(shop)
            catalog.store([
                SupplierProduct("live-one", "CanBoSo <One>", 1000, 2, "account"),
                SupplierProduct("live-two", "Unknown stock", 2000, None, "account"),
            ], 100)

            html = dashboard(shop, "csrf", mode="LIVE_READ_ONLY")
            self.assertIn("CanBoSo &lt;One&gt; · CanBoSo", html)
            self.assertNotIn("Unknown stock · CanBoSo", html)

    def test_notification_counts_respect_delivery_state_and_source(self):
        from admin_web import dashboard
        from catalog_snapshot import CatalogSnapshot
        from restock import Restock
        from supplier import SupplierProduct
        from supplier_restock import SupplierRestock

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "notifications.sqlite")
            shop.seed()
            CustomerCare(shop)
            feed = Restock(shop)
            snapshot = CatalogSnapshot(shop)
            supplier_feed = SupplierRestock(shop)
            snapshot.store([SupplierProduct("sku", "Demo", 30000, 0, "account")], 1)
            supplier_feed.subscribe(4, 1)
            snapshot.store([SupplierProduct("sku", "Demo", 30000, 1, "account")], 2)
            for owner in range(1, 6):
                feed.subscribe(owner, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE products SET stock=21 WHERE id=1")
            event = feed.unread(1)[0]["id"]
            feed.acknowledge(1, event)
            feed.unsubscribe(2, 1)
            self.assertTrue(feed.deliver_one(Mock()))
            self.assertFalse(feed.deliver_one(Mock(side_effect=TimeoutError)))
            html = dashboard(shop, "test")
            self.assertIn("<th>Kho giả lập</th><td>1</td><td>0</td><td>1</td><td>1</td>", html)
            self.assertIn("<th>CanBoSo</th><td>1</td><td>0</td><td>0</td><td>0</td>", html)

    def test_entrypoint_opens_the_selected_shop_database(self):
        from admin_web import main

        for mode, option in (("MOCK", "SHOP_DB"), ("LIVE_READ_ONLY", "SHOP_DB"),
                             ("STARS_TEST", "STARS_TEST_DB"), ("LIVE_PURCHASE", "LIVE_SHOP_DB")):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                path = str(Path(folder) / "active.sqlite")
                with patch.dict("os.environ", {"ADMIN_PASSWORD": "fixture", "SHOP_MODE": mode,
                                               option: path}, clear=True), patch("admin_web.ThreadingHTTPServer"):
                    main()
                with closing(Shop(path).connect()) as db:
                    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                self.assertIn("tickets", tables)
                self.assertEqual("restock_inbox" in tables, mode == "MOCK")

    def test_ticket_management_requires_auth_and_csrf(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            care = CustomerCare(shop)
            shop.seed()
            order, _ = shop.checkout(9, 1, 1)
            shop.pay_mock(9, order)
            ident = care.create(9, "<script>unsafe</script>", order)
            with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(shop, "test-password")) as server:
                worker = Thread(target=server.serve_forever)
                worker.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    try:
                        conn.request("GET", "/")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 401)
                        self.assertNotIn("Thanh toán", response.read().decode())
                        conn.request("GET", "/operations")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 401)
                        self.assertNotIn("50 khách", response.read().decode())
                        auth = {"Authorization": "Basic " + base64.b64encode(
                            b"admin:test-password").decode()}
                        conn.request("GET", "/operations", headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertIn("50 khách", response.read().decode())
                        conn.request("GET", "/", headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        html = response.read().decode()
                        self.assertIn('href="/operations"', html)
                        self.assertIn("<th>VND giả lập</th><td>Đã xác nhận</td><td>1</td><td>180,000 đ</td>", html)
                        self.assertIn("Hàng đợi thông báo nhập kho", html)
                        self.assertNotIn("Telegram Stars", html)
                        self.assertNotIn("<script>unsafe", html)
                        self.assertIn("&lt;script&gt;unsafe", html)
                        csrf = re.search(r'name="csrf" value="([^"]+)"', html)[1]
                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/tickets/close",
                                         urlencode({"id": ident, "csrf": token}), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        self.assertEqual(care.list(9)[0]["status"], "CLOSED")
                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/pricing",
                                         urlencode({"scope": "sku", "target": "mock:1",
                                                    "points": 2500, "csrf": token}), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/products",
                                         urlencode({"id": 0, "name": "Sản phẩm mẫu", "cost": 20000,
                                                    "stock": 5, "csrf": token}), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/product-details", urlencode({
                                "catalog": "MOCK", "product_key": "1",
                                "description": "Email đăng nhập", "duration": "30 ngày",
                                "warranty_policy": "7 ngày theo chính sách BWD", "csrf": token,
                            }), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        details = ProductDetails(shop)
                        self.assertEqual(details.get("MOCK", 1)["duration"], "30 ngày")
                        conn.request("POST", "/product-details", urlencode({
                            "catalog": "MOCK", "product_key": "1", "description": "",
                            "duration": "", "warranty_policy": "", "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 303)
                        response.read()
                        self.assertEqual(details.get("MOCK", 1)["description"], "")
                        conn.request("GET", "/operations", headers=auth)
                        response = conn.getresponse()
                        self.assertIn("Thay đổi thông tin sản phẩm", response.read().decode())
                        conn.request("POST", "/product-details", urlencode({
                            "catalog": "MOCK", "product_key": "999",
                            "description": "Không tồn tại", "duration": "",
                            "warranty_policy": "", "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 404)
                        response.read()
                        self.assertEqual(len(shop.catalog()), 2)
                        self.assertEqual(shop.catalog()[1]["stock"], 5)
                        _, updated = shop.checkout(9, 1, 1)
                        self.assertEqual(updated, 199000)
                        self.assertEqual(shop.orders(9)[1]["total"], 180000)
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_dashboard_ticket_thread_reply_requires_auth_csrf_and_open_ticket(self):
        from admin_web import close_ticket

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            ticket = care.create(77, "Customer <question>")
            with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(shop, "test-password")) as server:
                worker = Thread(target=server.serve_forever)
                worker.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    try:
                        auth = {"Authorization": "Basic " + base64.b64encode(
                            b"admin:test-password").decode()}
                        conn.request("GET", "/")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 401)
                        response.read()

                        conn.request("GET", "/", headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        html = response.read().decode()
                        self.assertIn("Customer &lt;question&gt;", html)
                        self.assertNotIn("Customer <question>", html)
                        csrf = re.search(r'name="csrf" value="([^"]+)"', html)[1]
                        form = {"id": ticket, "message": "<script>Dashboard reply</script>", "csrf": csrf}

                        for token, status in (("wrong", 403), (csrf, 303)):
                            conn.request("POST", "/tickets/reply",
                                         urlencode({**form, "csrf": token}), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()

                        conn.request("GET", "/", headers=auth)
                        response = conn.getresponse()
                        html = response.read().decode()
                        self.assertIn("&lt;script&gt;Dashboard reply&lt;/script&gt;", html)
                        self.assertNotIn("<script>Dashboard reply", html)
                        with closing(shop.connect()) as db:
                            audit = db.execute(
                                "SELECT actor,action,target,value FROM admin_actions WHERE action='reply_ticket'"
                            ).fetchone()
                        self.assertEqual(tuple(audit), (0, "reply_ticket", ticket, None))

                        conn.request("POST", "/tickets/reply", urlencode({
                            "id": ticket, "message": "x" * 501, "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 400)
                        response.read()

                        self.assertTrue(close_ticket(shop, ticket))
                        conn.request("POST", "/tickets/reply", urlencode({
                            "id": ticket, "message": "late reply", "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 409)
                        response.read()
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_reseller_key_management_shows_secrets_once_and_audits_lifecycle(self):
        from reseller import digest

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "reseller-admin.sqlite")
            shop.seed()
            with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(shop, "test-password")) as server:
                worker = Thread(target=server.serve_forever)
                worker.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    auth = {"Authorization": "Basic " + base64.b64encode(
                        b"admin:test-password").decode()}
                    try:
                        conn.request("GET", "/resellers", headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        html = response.read().decode()
                        csrf = re.search(r'name="csrf" value="([^"]+)"', html)[1]

                        conn.request("POST", "/resellers/issue",
                                     urlencode({"label": "Test Agency", "csrf": csrf}), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        issued = response.read().decode()
                        token = re.search(r"<code>([^<]+)</code>", issued)[1]
                        with closing(shop.connect()) as db:
                            key_id, stored_hash = db.execute(
                                "SELECT id,hash FROM reseller_keys WHERE label='Test Agency'"
                            ).fetchone()
                            actions = db.execute(
                                "SELECT action,target FROM admin_actions ORDER BY id"
                            ).fetchall()
                        self.assertEqual(stored_hash, digest(token))
                        self.assertNotIn(token, issued.split("<code>", 1)[0])
                        self.assertEqual(tuple(actions[0]), ("issue_reseller_key", key_id))

                        conn.request("GET", "/resellers", headers=auth)
                        response = conn.getresponse()
                        listing = response.read().decode()
                        self.assertNotIn(token, listing)
                        self.assertIn("Test Agency", listing)
                        conn.request("POST", "/resellers/rotate",
                                     urlencode({"id": key_id, "csrf": csrf}), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        rotated_html = response.read().decode()
                        rotated = re.search(r"<code>([^<]+)</code>", rotated_html)[1]
                        self.assertNotEqual(rotated, token)
                        with closing(shop.connect()) as db:
                            self.assertEqual(db.execute(
                                "SELECT hash FROM reseller_keys WHERE id=?", (key_id,)
                            ).fetchone()[0], digest(rotated))

                        conn.request("POST", "/resellers/revoke",
                                     urlencode({"id": key_id, "csrf": csrf}), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        revoked = response.read().decode()
                        self.assertIn("Đã thu hồi", revoked)
                        self.assertNotIn(rotated, revoked)
                        with closing(shop.connect()) as db:
                            state, count = db.execute(
                                "SELECT revoked,(SELECT COUNT(*) FROM admin_actions) "
                                "FROM reseller_keys WHERE id=?", (key_id,)
                            ).fetchone()
                        self.assertEqual((state, count), (1, 3))
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_delivery_review_requires_mode_key_and_needs_review_state(self):
        from stars import Stars

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "delivery-review.sqlite")
            shop.seed()
            key = bytes(range(32))
            stars = Stars(shop, key)
            order, _ = shop.checkout(7, 1, 1)
            invoice = stars.invoice(7, order, 10)
            payment = {"currency": "XTR", "total_amount": 10, "invoice_payload": invoice["payload"],
                       "id": "review-query", "telegram_payment_charge_id": "review-charge"}
            self.assertTrue(stars.precheckout(7, payment))
            stars.paid(7, payment)
            stars.prepare_delivery(order, "delivery-body-not-shown")
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE stars_jobs SET state='NEEDS_REVIEW' WHERE order_id=?", (order,))

            with patch.dict("os.environ", {"STARS_TEST_DELIVERY_KEY": key.hex()}, clear=True):
                with ThreadingHTTPServer(("127.0.0.1", 0),
                                         handler_for(shop, "test-password", mode="STARS_TEST")) as server:
                    worker = Thread(target=server.serve_forever)
                    worker.start()
                    try:
                        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                        auth = {"Authorization": "Basic " + base64.b64encode(
                            b"admin:test-password").decode()}
                        try:
                            conn.request("GET", "/operations", headers=auth)
                            response = conn.getresponse()
                            html = response.read().decode()
                            self.assertEqual(response.status, 200)
                            self.assertIn("/delivery-review", html)
                            self.assertNotIn("delivery-body-not-shown", html)
                            csrf = re.search(r'name="csrf" value="([^"]+)"', html)[1]
                            for token, status in (("wrong", 403), (csrf, 200)):
                                conn.request("POST", "/delivery-review", urlencode({
                                    "order": order, "action": "retry", "evidence": "Chat đã kiểm tra",
                                    "csrf": token,
                                }), headers=auth)
                                response = conn.getresponse()
                                self.assertEqual(response.status, status)
                                body = response.read().decode()
                                if status == 200:
                                    self.assertNotIn("delivery-body-not-shown", body)
                            with closing(shop.connect()) as db:
                                state = db.execute(
                                    "SELECT state FROM stars_jobs WHERE order_id=?", (order,)
                                ).fetchone()[0]
                                review = db.execute(
                                    "SELECT decision,evidence FROM delivery_review_log WHERE order_id=?", (order,)
                                ).fetchone()
                            self.assertEqual(state, "READY")
                            self.assertEqual(tuple(review), ("retry", "Chat đã kiểm tra"))

                            conn.request("POST", "/delivery-review", urlencode({
                                "order": order, "action": "retry", "evidence": "Chat đã kiểm tra",
                                "csrf": csrf,
                            }), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, 409)
                            response.read()
                        finally:
                            conn.close()
                    finally:
                        server.shutdown()
                        worker.join()

            with closing(shop.connect()) as db, db:
                db.execute("UPDATE stars_jobs SET state='NEEDS_REVIEW' WHERE order_id=?", (order,))
            with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(shop, "test-password")) as server:
                worker = Thread(target=server.serve_forever)
                worker.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    auth = {"Authorization": "Basic " + base64.b64encode(
                        b"admin:test-password").decode()}
                    try:
                        conn.request("GET", "/operations", headers=auth)
                        response = conn.getresponse()
                        html = response.read().decode()
                        self.assertIn("Cần cấu hình khóa giao hàng phù hợp", html)
                        conn.request("GET", "/", headers=auth)
                        response = conn.getresponse()
                        root = response.read().decode()
                        csrf = re.search(r'name="csrf" value="([^"]+)"', root)[1]
                        conn.request("POST", "/delivery-review", urlencode({
                            "order": order, "action": "confirm-sent", "evidence": "manual check", "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 403)
                        response.read()
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_restock_review_is_authenticated_csrf_protected_and_audited(self):
        from restock import Restock

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "restock-review.sqlite")
            shop.seed()
            feed = Restock(shop)
            feed.subscribe(7, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE products SET stock=21 WHERE id=1")
                first_event = db.execute("SELECT MAX(id) FROM restock_events").fetchone()[0]
                db.execute(
                    "UPDATE restock_inbox SET send_state='NEEDS_REVIEW' "
                    "WHERE owner=7 AND event=?", (first_event,),
                )

            with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(shop, "test-password")) as server:
                worker = Thread(target=server.serve_forever)
                worker.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    auth = {"Authorization": "Basic " + base64.b64encode(
                        b"admin:test-password").decode()}
                    try:
                        conn.request("GET", "/operations")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 401)
                        response.read()

                        conn.request("GET", "/operations", headers=auth)
                        response = conn.getresponse()
                        html = response.read().decode()
                        self.assertEqual(response.status, 200)
                        self.assertIn("/restock-review", html)
                        self.assertIn("Đối soát thông báo nhập kho", html)
                        csrf = re.search(r"name='csrf' value='([^']+)'", html)[1]
                        form = {
                            "source": "mock", "owner": "7", "event": str(first_event),
                            "action": "confirm-sent", "evidence": "đã kiểm tra thủ công",
                        }
                        conn.request("POST", "/restock-review", urlencode({
                            **form, "csrf": "wrong",
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 403)
                        response.read()

                        conn.request("POST", "/restock-review", urlencode({
                            **form, "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        body = response.read().decode()
                        self.assertEqual(response.status, 200)
                        self.assertIn("Đối soát thông báo đã lưu: SENT", body)
                        with closing(shop.connect()) as db:
                            state = db.execute(
                                "SELECT send_state FROM restock_inbox WHERE owner=7 AND event=?",
                                (first_event,),
                            ).fetchone()[0]
                            review = db.execute(
                                "SELECT decision,evidence,actor FROM restock_delivery_reviews "
                                "WHERE owner=7 AND event=?", (first_event,),
                            ).fetchone()
                        self.assertEqual(state, "SENT")
                        self.assertEqual(tuple(review), ("confirm-sent", "đã kiểm tra thủ công", 0))

                        conn.request("POST", "/restock-review", urlencode({
                            **form, "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 409)
                        response.read()

                        with closing(shop.connect()) as db, db:
                            db.execute("UPDATE products SET stock=22 WHERE id=1")
                            retry_event = db.execute("SELECT MAX(id) FROM restock_events").fetchone()[0]
                            db.execute(
                                "UPDATE restock_inbox SET send_state='NEEDS_REVIEW' "
                                "WHERE owner=7 AND event=?", (retry_event,),
                            )
                        conn.request("POST", "/restock-review", urlencode({
                            "source": "mock", "owner": "7", "event": str(retry_event),
                            "action": "retry", "evidence": "đã xác nhận chưa gửi", "csrf": csrf,
                        }), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        response.read()
                        with closing(shop.connect()) as db:
                            state = db.execute(
                                "SELECT send_state FROM restock_inbox WHERE owner=7 AND event=?",
                                (retry_event,),
                            ).fetchone()[0]
                        self.assertEqual(state, "PENDING")
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_dashboard_marks_supplier_review_without_showing_payment_identifiers(self):
        from admin_web import dashboard
        from fulfillment import Fulfillment
        from purchase import PurchaseNeedsReview
        from stars import Stars

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            CustomerCare(shop)
            stars = Stars(shop, bytes(32))
            fulfillment = Fulfillment(stars)
            order, _ = shop.checkout(1, 1, 2)
            invoice = stars.invoice(1, order, 25)
            fulfillment.bind(1, order, "fixture")
            event = dict(currency="XTR", total_amount=25, invoice_payload=invoice["payload"],
                         id="query", telegram_payment_charge_id="payment-fixture")
            self.assertTrue(stars.precheckout(1, event))
            stars.paid(1, event)

            def buy(*args):
                raise PurchaseNeedsReview

            fulfillment.process_one(buy)
            html = dashboard(shop, "csrf-fixture")
            self.assertIn(order, html)
            self.assertIn("25 XTR", html)
            self.assertIn("Nhà cung cấp: NEEDS_REVIEW", html)
            self.assertNotIn("payment-fixture", html)

    def test_inventory_update_triggers_restock_and_preserves_placed_order_price(self):
        from product_admin import ProductAdmin
        from restock import Restock

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "shop.sqlite")
            shop.seed()
            order, total = shop.checkout(5, 1, 1)
            admin = ProductAdmin(shop)
            feed = Restock(shop)
            feed.subscribe(5, 1)
            self.assertEqual(admin.save(1, "Mẫu mới", 299000, 25), 1)
            self.assertEqual(shop.orders(5)[0]["id"], order)
            self.assertEqual(shop.orders(5)[0]["total"], total)
            self.assertEqual(feed.unread(5)[0]["added"], 5)
            self.assertIsNone(admin.save(99, "Thiếu", 100, 0))
