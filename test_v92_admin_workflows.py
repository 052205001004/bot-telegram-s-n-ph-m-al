import base64
import re
import tempfile
import unittest
from contextlib import contextmanager, closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
from unittest.mock import patch

from openpyxl import load_workbook
from io import BytesIO

from admin_web import handler_for
from customer_credit import CustomerCredit
from refund_approval import RefundApprovals
from shop import Shop
from care import CustomerCare
from admin_directory import AdminDirectory
from stars import Stars
from fulfillment import Fulfillment
from support_contact import SupportContact
from telegram_admin import TelegramAdmin
from refunds import Refunds
from refund_approval import RefundApprovals
from stars_sandbox import StarsSandbox
from shop import handle_support_callback


@contextmanager
def admin_http(shop, *, mode="MOCK", telegram_call=None, notify_customer=None):
    password = "test-admin-password"
    auth = {"Authorization": "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()}
    handler = handler_for(shop, password, mode=mode, telegram_call=telegram_call,
                          notify_customer=notify_customer)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)

        def request(method, path, form=None, *, authenticated=True):
            headers = dict(auth) if authenticated else {}
            body = None
            if form is not None:
                body = urlencode(form)
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            client.request(method, path, body=body, headers=headers)
            response = client.getresponse()
            content_type = response.getheader("Content-Type", "")
            body = response.read()
            return response.status, body if "spreadsheet" in content_type else body.decode()

        try:
            yield request
        finally:
            client.close()
            server.shutdown()
            worker.join()


def csrf_token(html):
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def field(html, name):
    return re.search(rf'name="{name}" value="([^"]+)"', html).group(1)


class V92AdminWorkflowTests(unittest.TestCase):
    def test_wallet_adjustment_requires_web_auth_csrf_and_confirmation_and_exports_xlsx(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "wallet-admin.sqlite")
            shop.seed()
            with admin_http(shop) as request:
                self.assertEqual(request("GET", "/wallet", authenticated=False)[0], 401)
                status, page = request("GET", "/wallet")
                self.assertEqual(status, 200)
                csrf = csrf_token(page)
                data = {"csrf": csrf, "owner": "42", "credit_type": "COMPENSATION_CREDIT",
                        "operation": "ADD", "amount": "180000", "order_id": "", "reason": "Defect review"}
                self.assertEqual(request("POST", "/wallet/prepare", data, authenticated=False)[0], 401)
                bad = dict(data, csrf="bad")
                self.assertEqual(request("POST", "/wallet/prepare", bad)[0], 403)
                self.assertEqual(CustomerCredit(shop).balance(42, "COMPENSATION_CREDIT"), 0)
                status, confirmation = request("POST", "/wallet/prepare", data)
                self.assertEqual(status, 200)
                self.assertIn("0 → 180,000", confirmation)
                token = field(confirmation, "token")
                status, result = request("POST", "/wallet/confirm", {"csrf": csrf, "token": token})
                self.assertEqual(status, 200)
                self.assertIn("180,000", result)
                self.assertEqual(CustomerCredit(shop).balance(42, "COMPENSATION_CREDIT"), 180000)
                request("POST", "/wallet/confirm", {"csrf": csrf, "token": token})
                self.assertEqual(CustomerCredit(shop).balance(42, "COMPENSATION_CREDIT"), 180000)
                status, workbook = request("GET", "/wallet/export.xlsx")
                self.assertEqual(status, 200)
                sheet = load_workbook(BytesIO(workbook), read_only=True).active
                rows = list(sheet.iter_rows(values_only=True))
                self.assertEqual(rows[1][1:4], (42, "COMPENSATION_CREDIT", "ADD"))
                self.assertEqual(rows[1][7], 180000)

    def test_admin_support_contact_update_is_persisted_and_audited(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
                "os.environ", {"SUPPORT_USERNAME": "BwdInitial", "OWNER_TELEGRAM_ID": "77"}):
            shop = Shop(Path(folder) / "support-admin.sqlite")
            with admin_http(shop) as request:
                status, page = request("GET", "/settings")
                self.assertEqual(status, 200)
                self.assertIn("@BwdInitial", page)
                csrf = csrf_token(page)
                self.assertEqual(request("POST", "/settings/support",
                                         {"csrf": csrf, "username": "BwdNewOwner"},
                                         authenticated=False)[0], 401)
                status, _ = request("POST", "/settings/support",
                                    {"csrf": csrf, "username": "BwdNewOwner"})
                self.assertEqual(status, 200)
                self.assertEqual(SupportContact(shop).get()["url"], "https://t.me/BwdNewOwner")
                with closing(shop.connect()) as db:
                    audit = db.execute("SELECT actor,operation,new_username FROM support_contact_audit").fetchone()
                self.assertEqual(tuple(audit), (0, "SET", "BwdNewOwner"))

    def test_web_refund_confirmation_uses_existing_stars_adapter_once(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
                "os.environ", {"STARS_TEST_DELIVERY_KEY": bytes(range(32)).hex()}):
            shop = Shop(Path(folder) / "refund-admin.sqlite")
            shop.seed()
            stars = Stars(shop, bytes(range(32)))
            Fulfillment(stars)
            order, _ = shop.checkout(73, 1, 1)
            invoice = stars.invoice(73, order, 20)
            event = {"id": "query", "currency": "XTR", "total_amount": 20,
                     "invoice_payload": invoice["payload"], "telegram_payment_charge_id": "test-charge"}
            self.assertTrue(stars.precheckout(73, event))
            stars.paid(73, event)
            request = RefundApprovals(shop).request(73, order, "Product failed", idempotency_key="req-73")
            calls, notices = [], []

            def fake_telegram(method, **payload):
                calls.append((method, payload))
                return True

            with admin_http(shop, mode="STARS_TEST", telegram_call=fake_telegram,
                            notify_customer=lambda owner, text: notices.append((owner, text))) as http:
                status, page = http("GET", "/refunds")
                self.assertEqual(status, 200)
                csrf = csrf_token(page)
                status, confirm_page = http("POST", "/refunds/action", {
                    "csrf": csrf, "request_id": str(request["id"]), "action": "REFUND",
                    "amount": "", "note": "Approved after review",
                })
                self.assertEqual(status, 200)
                token = field(confirm_page, "token")
                status, result = http("POST", "/refunds/confirm", {"csrf": csrf, "token": token})
                self.assertEqual(status, 200)
                self.assertEqual(RefundApprovals(shop).get(request["id"])["state"], "REFUNDED")
                self.assertEqual(calls[0][0], "refundStarPayment")
                self.assertEqual(calls[0][1]["user_id"], 73)
                self.assertTrue(any(owner == 73 and "20 Stars" in text for owner, text in notices))
                http("POST", "/refunds/confirm", {"csrf": csrf, "token": token})
                self.assertEqual(sum(method == "refundStarPayment" for method, _ in calls), 1)
            with closing(shop.connect()) as db:
                self.assertEqual(db.execute("SELECT state FROM stars_refunds WHERE order_id=?", (order,)).fetchone()[0],
                                 "REFUNDED")
                self.assertEqual(db.execute("SELECT COUNT(*) FROM financial_events WHERE order_id=? AND event_type='REFUND'",
                                            (order,)).fetchone()[0], 1)

    def test_web_can_open_admin_review_from_order_without_financial_side_effect(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "open-refund-review.sqlite")
            shop.seed()
            order, _ = shop.checkout(91, 1, 1)
            with admin_http(shop) as request:
                status, page = request("GET", "/refunds")
                self.assertEqual(status, 200)
                form = {"csrf": csrf_token(page), "idempotency_key": field(page, "idempotency_key"),
                        "order_id": order, "reason": "Owner opened review after direct support contact"}
                self.assertEqual(request("POST", "/refunds/request", form, authenticated=False)[0], 401)
                self.assertEqual(request("POST", "/refunds/request", form)[0], 200)
                self.assertEqual(request("POST", "/refunds/request", form)[0], 200)
            rows = RefundApprovals(shop).list()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["state"], "REQUESTED")
            self.assertEqual(RefundApprovals(shop).history(rows[0]["id"])[0]["actor_is_admin"], 1)
            with closing(shop.connect()) as db:
                tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                self.assertNotIn("stars_refunds", tables)

    def test_telegram_credit_command_prepares_then_confirms_idempotently(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "telegram-credit.sqlite")
            shop.seed()
            admin = TelegramAdmin(shop, [900])
            prepared = admin.reply(900, ["/addbalance", "82", "55000", "PROMOTIONAL_CREDIT", "Loyalty", "grant"])
            self.assertIn("/confirm_finance", prepared)
            self.assertEqual(CustomerCredit(shop).balance(82, "PROMOTIONAL_CREDIT"), 0)
            token = prepared.rsplit(" ", 1)[-1]
            self.assertIn("không có quyền", admin.reply(42, ["/confirm_finance", token]))
            result = admin.reply(900, ["/confirm_finance", token])
            self.assertIn("55,000", result)
            self.assertIn("đã được xử lý", admin.reply(900, ["/confirm_finance", token]))
            self.assertEqual(CustomerCredit(shop).balance(82, "PROMOTIONAL_CREDIT"), 55000)

    def test_telegram_refund_uses_approval_flow_and_only_one_stars_call(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "telegram-refund.sqlite")
            shop.seed()
            stars = Stars(shop, bytes(range(32)))
            Fulfillment(stars)
            order, _ = shop.checkout(83, 1, 1)
            invoice = stars.invoice(83, order, 25)
            payment = {"id": "query", "currency": "XTR", "total_amount": 25,
                       "invoice_payload": invoice["payload"], "telegram_payment_charge_id": "tg-test-charge"}
            self.assertTrue(stars.precheckout(83, payment))
            stars.paid(83, payment)
            request = RefundApprovals(shop).request(83, order, "Broken item", idempotency_key="telegram-request")
            admin = TelegramAdmin(shop, [900])
            fake_calls = []
            def call(method, **payload):
                fake_calls.append((method, payload))
                return True
            prepared = admin.reply(900, ["/refund_action", str(request["id"]), "REFUND", "Reviewed"],
                                   refunds=Refunds(stars), payment_call=call)
            token = prepared.rsplit(" ", 1)[-1]
            self.assertNotIn("refundStarPayment", [method for method, _ in fake_calls])
            result = admin.reply(900, ["/confirm_finance", token], refunds=Refunds(stars), payment_call=call)
            self.assertIn("REFUNDED", result)
            self.assertEqual([method for method, _ in fake_calls], ["refundStarPayment"])
            self.assertEqual(RefundApprovals(shop).get(request["id"])["state"], "REFUNDED")
            admin.reply(900, ["/confirm_finance", token], refunds=Refunds(stars), payment_call=call)
            self.assertEqual([method for method, _ in fake_calls], ["refundStarPayment"])

    def test_stars_refunded_payment_reconciles_approval_state(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "refund-reconcile.sqlite")
            shop.seed()
            sandbox = StarsSandbox(shop, bytes(range(32)), 25)
            order, _ = shop.checkout(84, 1, 1)
            invoice = sandbox.stars.invoice(84, order, 25)
            paid = {"id": "query", "currency": "XTR", "total_amount": 25,
                    "invoice_payload": invoice["payload"], "telegram_payment_charge_id": "tg-reconciled"}
            self.assertTrue(sandbox.stars.precheckout(84, paid))
            sandbox.stars.paid(84, paid)
            request = RefundApprovals(shop).request(84, order, "Issue", idempotency_key="reconcile-request")
            event = {"currency": "XTR", "total_amount": 25,
                     "invoice_payload": invoice["payload"], "telegram_payment_charge_id": "tg-reconciled"}
            self.assertTrue(sandbox.handle({"message": {"chat": {"type": "private", "id": 84},
                                            "refunded_payment": event}}, lambda *a, **kw: True))
            self.assertEqual(RefundApprovals(shop).get(request["id"])["state"], "REFUNDED")
            history = RefundApprovals(shop).history(request["id"])
            self.assertEqual(history[-1]["actor_id"], 0)
            self.assertEqual(history[-1]["actor_is_admin"], 0)

    def test_support_inline_callback_is_private_scoped_and_localized(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "support-callback.sqlite")
            shop.seed()
            support = SupportContact(shop, {"SUPPORT_USERNAME": "BwdSupport"})
            messages = []
            query = {"id": "callback-1", "from": {"id": 85}, "data": "support:warranty",
                     "message": {"chat": {"type": "private", "id": 85}}}
            handle_support_callback(query, shop, support,
                                    lambda method, **payload: messages.append((method, payload)))
            self.assertIn("/warranty <mã đơn>", messages[-1][1]["text"])
            self.assertEqual(messages[0][0], "answerCallbackQuery")
            messages.clear()
            query["message"]["chat"]["id"] = 999
            handle_support_callback(query, shop, support,
                                    lambda method, **payload: messages.append((method, payload)))
            self.assertEqual(messages[0][1]["show_alert"], True)

    def test_telegram_compensation_links_approval_and_customer_profile_migration_keeps_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "legacy-customer.sqlite"
            shop = Shop(database)
            with closing(shop.connect()) as db, db:
                db.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, joined_at TEXT NOT NULL)")
                db.execute("INSERT INTO customers VALUES (88,'2020-01-02 03:04:05')")
            care = CustomerCare(shop)
            self.assertEqual(care.register(88, "BwdCustomer"), "2020-01-02 03:04:05")
            self.assertEqual(AdminDirectory(shop).customer_detail(88)["customer"]["username"], "BwdCustomer")
            with closing(shop.connect()) as db:
                self.assertEqual(db.execute("SELECT joined_at FROM customers WHERE id=88").fetchone()[0],
                                 "2020-01-02 03:04:05")

            shop.seed()
            order, _ = shop.checkout(88, 1, 1)
            refund = RefundApprovals(shop).request(88, order, "Service issue", idempotency_key="comp-request")
            admin = TelegramAdmin(shop, [901])
            prepared = admin.reply(901, ["/compensate", order, "24000", "Approved", "compensation"])
            token = prepared.rsplit(" ", 1)[-1]
            self.assertEqual(CustomerCredit(shop).balance(88, "COMPENSATION_CREDIT"), 0)
            admin.reply(901, ["/confirm_finance", token])
            self.assertEqual(CustomerCredit(shop).balance(88, "COMPENSATION_CREDIT"), 24000)
            self.assertEqual(RefundApprovals(shop).get(refund["id"])["state"], "CREDIT_COMPENSATED")


if __name__ == "__main__":
    unittest.main()
