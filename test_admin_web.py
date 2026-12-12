import base64
import json
import re
import tempfile
import unittest
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
from unittest.mock import Mock, patch
from time import time

from admin_web import admin_translation_missing_keys, handler_for, translate_admin_html
from care import CustomerCare
from product_details import ProductDetails
from shop import Shop


@contextmanager
def running_admin(shop, mode="MOCK", *, balance_fetcher=None, storefront_reconciliation_reader=None):
    password = "test-dashboard-password"
    auth = {"Authorization": "Basic " + base64.b64encode(
        f"admin:{password}".encode()).decode()}
    with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(
            shop, password, mode=mode, balance_fetcher=balance_fetcher,
            storefront_reconciliation_reader=storefront_reconciliation_reader)) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)

        def request(method, path, form=None, *, authenticated=True, raw_body=None, content_type=None,
                    extra_headers=None):
            headers = dict(auth) if authenticated else {}
            headers.update(extra_headers or {})
            body = raw_body
            if form is not None:
                body = urlencode(form)
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            elif content_type:
                headers["Content-Type"] = content_type
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            content_type = response.getheader("Content-Type", "")
            content = response.read()
            request.last_headers = {key.lower(): value for key, value in response.getheaders()}
            result = response.status, (content.decode() if content_type.startswith("text/") else content)
            return result

        try:
            yield request
        finally:
            connection.close()
            server.shutdown()
            worker.join()


class AdminTests(unittest.TestCase):
    def test_storefront_reconciliation_is_authenticated_mock_only_read_only_and_redacted(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "storefront-reconciliation.sqlite")
            shop.seed()
            fixture = {
                "orders": [
                    {"id": "fixture-order-12345678", "state": "paid", "amount_vnd": 180000,
                     "customer_email": "private@example.test", "delivery_payload": "PRIVATE-PAYLOAD"},
                    {"id": "fixture-order-abcd9876", "state": "fulfilled", "amount_vnd": 180000,
                     "customer_email": "other@example.test"},
                    {"id": "fixture-order-missing", "state": "fulfilled", "amount_vnd": 180000},
                ],
                "ledger": [
                    {"order_id": "fixture-order-12345678", "entry_type": "customer_payment",
                     "amount_vnd": 100000, "bank_account": "PRIVATE-BANK"},
                    {"order_id": "fixture-order-abcd9876", "entry_type": "customer_payment", "amount_vnd": 180000},
                    {"order_id": "fixture-order-abcd9876", "entry_type": "mock_supplier_cost", "amount_vnd": 159000},
                    {"order_id": "fixture-order-missing", "entry_type": "customer_payment", "amount_vnd": 180000},
                ],
                "jobs": [{"order_id": "fixture-order-abcd9876", "state": "delivered", "mode": "MOCK",
                          "delivery_payload": "PRIVATE-DELIVERY"},
                         {"order_id": "fixture-order-12345678", "state": "pending", "mode": "MOCK"}],
                "reviews": [{"order_id": "fixture-order-abcd9876", "details": "PRIVATE-REVIEW-DETAILS"}],
            }
            original = repr(fixture)
            with running_admin(shop, storefront_reconciliation_reader=lambda: fixture) as request:
                self.assertEqual(request("GET", "/storefront-reconciliation", authenticated=False)[0], 401)
                status, page = request("GET", "/storefront-reconciliation")
                self.assertEqual(status, 200)
                self.assertIn("…12345678", page)
                self.assertIn("Cần kiểm tra payment ledger", page)
                self.assertIn("…abcd9876", page)
                self.assertIn("159000", page)
                self.assertIn("…-missing", page)
                self.assertIn("Cần kiểm tra fulfillment MOCK", page)
                for secret in ("private@example.test", "PRIVATE-PAYLOAD", "PRIVATE-BANK",
                               "PRIVATE-DELIVERY", "PRIVATE-REVIEW-DETAILS"):
                    self.assertNotIn(secret, page)
                self.assertEqual(request("POST", "/storefront-reconciliation")[0], 404)
            self.assertEqual(repr(fixture), original)
            with running_admin(shop, mode="LIVE_PURCHASE",
                               storefront_reconciliation_reader=lambda: fixture) as request:
                self.assertEqual(request("GET", "/storefront-reconciliation")[0], 403)

    def test_storefront_reconciliation_without_local_mock_adapter_shows_no_source_data(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "storefront-no-adapter.sqlite")
            shop.seed()
            with running_admin(shop) as request:
                status, page = request("GET", "/storefront-reconciliation")
            self.assertEqual(status, 200)
            self.assertIn("Nguồn storefront MOCK cục bộ chưa được cấu hình", page)
            self.assertNotIn("web_store_orders", page)

    def test_brand_logo_is_served_only_after_dashboard_authentication(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "brand-logo.sqlite")
            with running_admin(shop) as request:
                self.assertEqual(request("GET", "/brand/logo.png", authenticated=False)[0], 401)
                status, content = request("GET", "/brand/logo.png")
                self.assertEqual(status, 200)
                self.assertTrue(content.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertEqual(request.last_headers["content-type"], "image/png")
                _, page = request("GET", "/")
                self.assertIn("LHBAppPremiumAI Shop", page)
                self.assertIn('src="/brand/logo.png"', page)

    def test_owner_configures_purchase_terms_in_authenticated_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "owner-terms.sqlite")
            shop.seed()
            from terms import Terms

            with running_admin(shop) as request:
                self.assertEqual(request("POST", "/settings/terms", {"terms": "not authorized"},
                                         authenticated=False)[0], 401)
                status, page = request("GET", "/settings")
                self.assertEqual(status, 200)
                self.assertIn('action="/settings/terms"', page)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', page)[1]
                owner_text = "Điều khoản bán hàng do owner cung cấp.\nKhông thu thập mật khẩu."
                status, page = request("POST", "/settings/terms", {
                    "csrf": csrf, "terms": owner_text,
                })
                self.assertEqual(status, 200)
                self.assertIn("Điều khoản mua hàng", page)
            current = Terms(shop).current()
            self.assertEqual(current["body"], owner_text)
            with closing(shop.connect()) as db:
                self.assertEqual(db.execute(
                    "SELECT action,value FROM admin_actions WHERE action='set_purchase_terms'"
                ).fetchone()[0], "set_purchase_terms")

    def test_english_page_catalog_audit_and_dynamic_text_preservation(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "admin-translation-audit.sqlite")
            shop.seed()
            CustomerCare(shop)
            self.assertEqual(translate_admin_html("<p>From date: Từ ngày</p>"),
                             "<p>From date: Từ ngày</p>")
            self.assertEqual(translate_admin_html(">Từ ngày<"), ">From<")
            with running_admin(shop) as request:
                request("GET", "/language?lang=en")
                cookie = request.last_headers["set-cookie"].split(";", 1)[0]
                for path in ("/", "/operations", "/resellers", "/customers",
                             "/internal-inventory", "/orders", "/payments", "/wallet",
                             "/refunds", "/settings"):
                    with self.subTest(path=path):
                        status, page = request("GET", path, extra_headers={"Cookie": cookie})
                        self.assertEqual(status, 200)
                        self.assertIn('<html lang="en">', page)
                        self.assertEqual(admin_translation_missing_keys(page), ())

    def test_admin_language_switch_sets_http_only_cookie_and_translates_payments_ui(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "admin-language.sqlite")
            shop.seed()
            with running_admin(shop) as request:
                status, _ = request("GET", "/language?lang=en")
                self.assertEqual(status, 303)
                cookie = request.last_headers["set-cookie"]
                self.assertIn("HttpOnly", cookie)
                self.assertIn("SameSite=Strict", cookie)
                status, html = request("GET", "/payments", extra_headers={"Cookie": cookie.split(";", 1)[0]})
                self.assertEqual(status, 200)
                self.assertIn('<html lang="en">', html)
                self.assertIn("Payments", html)
                self.assertIn("Payment records (charge IDs hidden)", html)
                self.assertIn("Search order/product", html)
                self.assertIn("Record evidence-backed expense", html)
                self.assertIn("Expense type", html)
                self.assertIn("Payment fee", html)
                self.assertIn("Warranty expense", html)
                self.assertNotIn("Thanh toán", html)

    def test_warranty_attachment_upload_download_and_audit_are_admin_scoped(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "warranty-file.sqlite")
            shop.seed()
            shop.configure_warranty_attachments(bytes(range(32)))
            care = CustomerCare(shop)
            order, _ = shop.checkout(991, 1, 1)
            shop.pay_mock(991, order)
            ticket = care.create(991, "Attachment fixture", order)
            payload = b"\x89PNG\r\n\x1a\n" + b"fake-image-evidence"
            with running_admin(shop) as request:
                status, page = request("GET", "/")
                self.assertEqual(status, 200)
                csrf = re.search(r'name="csrf" value="([^"]+)"', page)[1]
                boundary = "bwd-warranty-upload"
                fields = {"csrf": csrf, "ticket": str(ticket), "evidence": "checked customer evidence"}
                chunks = []
                for name, value in fields.items():
                    chunks.extend([
                        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n".encode(),
                        value.encode(), b"\r\n",
                    ])
                chunks.extend([
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"evidence.png\"\r\nContent-Type: image/png\r\n\r\n".encode(),
                    payload, f"\r\n--{boundary}--\r\n".encode(),
                ])
                status, page = request(
                    "POST", "/warranty/attachment", raw_body=b"".join(chunks),
                    content_type=f"multipart/form-data; boundary={boundary}",
                )
                self.assertEqual(status, 200)
                self.assertIn("evidence.png", page)
                attachment_id = shop.warranty_attachments.list_for_owner(991, ticket)[0]["id"]
                status, data = request(
                    "GET", f"/warranty-attachments/{attachment_id}?evidence=case+review",
                )
                self.assertEqual((status, data), (200, payload))
                self.assertIn("image/png", request.last_headers["content-type"])
                self.assertNotIn("evidence-private", data.decode("latin-1"))
                with closing(shop.connect()) as db:
                    audit = [row[0] for row in db.execute(
                        "SELECT action FROM warranty_attachment_audit WHERE attachment_id=? ORDER BY id",
                        (attachment_id,),
                    )]
                self.assertEqual(audit, ["ADD", "VIEW"])

    def test_warranty_supplier_reference_is_csrf_protected_and_audited_once(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "warranty-supplier-ref.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            order, _ = shop.checkout(992, 1, 1)
            shop.pay_mock(992, order)
            ticket = care.create(992, "Supplier warranty case", order)
            with running_admin(shop) as request:
                status, page = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("Lưu tham chiếu NCC", page)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', page)[1]
                form = {"csrf": csrf, "id": str(ticket), "supplier_reference": "SUP-CASE-992",
                        "evidence": "owner opened supplier case"}
                self.assertEqual(request("POST", "/warranty/supplier-reference", {
                    **form, "csrf": "wrong",
                })[0], 403)
                self.assertEqual(request("POST", "/warranty/supplier-reference", form)[0], 303)
                self.assertEqual(request("POST", "/warranty/supplier-reference", form)[0], 303)
                status, page = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("Supplier ref: SUP-CASE-992", page)
                self.assertIn("SUP-CASE-992 · owner opened supplier case", page)
            history = care.warranty_supplier_reference_history(ticket)
            self.assertEqual(len(history), 1)
            self.assertEqual((history[0]["supplier_reference"], history[0]["evidence"]),
                             ("SUP-CASE-992", "owner opened supplier case"))
            with closing(shop.connect()) as db:
                audit_count = db.execute(
                    "SELECT COUNT(*) FROM admin_actions WHERE action='warranty_supplier_reference'"
                ).fetchone()[0]
            self.assertEqual(audit_count, 1)

    def test_admin_order_filters_and_xlsx_export_are_authenticated_and_readable(self):
        from openpyxl import load_workbook
        import io

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "orders.sqlite")
            shop.seed()
            order, _ = shop.checkout(41, 1, 1)
            shop.confirm_mock(41, order)
            other, _ = shop.checkout(42, 1, 1)
            with closing(shop.connect()) as db, db:
                db.execute("UPDATE orders SET created_at=? WHERE id=?", ("2026-12-01 09:00:00", order))
                db.execute("UPDATE orders SET created_at=? WHERE id=?", ("2026-12-02 09:00:00", other))
                db.execute("UPDATE products SET name=? WHERE id=1", ("=HYPERLINK(\"https://bad\")",))
            with running_admin(shop) as request:
                status, page = request("GET", "/orders?date_from=2026-12-01&date_to=2026-12-01&status=PAID&product_id=1")
                self.assertEqual(status, 200)
                self.assertIn(order, page)
                self.assertNotIn(other, page)
                status, data = request("GET", "/orders/export?format=xlsx&date_from=2026-12-01&date_to=2026-12-01&status=PAID&product_id=1")
                self.assertEqual(status, 200)
                self.assertEqual(request.last_headers["content-type"],
                                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                self.assertIn('filename="bwd-orders.xlsx"', request.last_headers["content-disposition"])
                self.assertIsInstance(data, bytes)
                workbook = load_workbook(io.BytesIO(data), data_only=False)
                orders = workbook["Đơn hàng"]
                self.assertEqual(orders.max_row, 2)
                self.assertEqual(orders["A2"].value, order)
                self.assertEqual(orders["B2"].value, 41)
                self.assertEqual(orders["D2"].value, "'=HYPERLINK(\"https://bad\")")
                self.assertNotEqual(orders["D2"].data_type, "f")
                self.assertEqual(request("GET", "/orders/export?format=bad")[0], 400)
                self.assertEqual(request("GET", "/orders/export?format=xlsx", authenticated=False)[0], 401)

    def test_financial_ledger_csv_xlsx_exports_are_authenticated_filtered_and_formula_safe(self):
        import csv
        import io
        from openpyxl import load_workbook

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "financial-export.sqlite")
            shop.seed()
            order, _ = shop.checkout(41, 1, 1)
            shop.pay_mock(41, order)
            other, _ = shop.checkout(42, 1, 1)
            shop.pay_mock(42, other)
            shop.financial_ledger.record(
                idempotency_key="fixture:fee:1", event_type="PAYMENT_FEE", amount=-25,
                currency="VND", source="admin-fixture", order_id=order, actor=0,
                evidence="=HYPERLINK(\"https://bad\")",
            )
            shop.financial_ledger.record(
                idempotency_key="fixture:stars-refund:1", event_type="REFUND", amount=-5,
                currency="XTR", source="TELEGRAM_STARS_REFUND", order_id=order,
                reference="charge-must-not-export",
            )
            with running_admin(shop) as request:
                self.assertEqual(request("GET", "/payments/export.csv", authenticated=False)[0], 401)
                status, csv_bytes = request("GET", "/payments/export.csv?owner=41&status=PAYMENT_FEE")
                self.assertEqual(status, 200)
                self.assertEqual(request.last_headers["content-type"], "text/csv; charset=utf-8")
                self.assertIn("bwd-financial-ledger.csv", request.last_headers["content-disposition"])
                csv_text = csv_bytes.decode("utf-8-sig") if isinstance(csv_bytes, bytes) else csv_bytes.lstrip("\ufeff")
                csv_rows = list(csv.reader(io.StringIO(csv_text)))
                self.assertEqual(len(csv_rows), 2)
                self.assertEqual(csv_rows[1][1], "fixture:fee:1")
                self.assertEqual(csv_rows[1][2], order)
                self.assertEqual(csv_rows[1][5:8], ["PAYMENT_FEE", "-25", "VND"])
                self.assertEqual(csv_rows[1][11], "'=HYPERLINK(\"https://bad\")")
                self.assertNotIn(other, csv_text)
                status, xlsx_bytes = request("GET", "/payments/export.xlsx?owner=41&status=REFUND")
                self.assertEqual(status, 200)
                self.assertEqual(request.last_headers["content-type"],
                                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                workbook = load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
                sheet = workbook["Financial ledger"]
                self.assertEqual(sheet.max_row, 2)
                self.assertEqual(sheet["B2"].value, "[redacted]")
                self.assertEqual(sheet["C2"].value, order)
                self.assertEqual(sheet["G2"].value, -5)
                self.assertEqual(sheet["H2"].value, "XTR")
                self.assertIsNone(sheet["J2"].value, "Telegram Stars charge references stay redacted")
                self.assertNotIn("charge-must-not-export",
                                 "\n".join(str(cell.value) for row in sheet.iter_rows() for cell in row))
                self.assertEqual(request("GET", "/payments/export.bad")[0], 404)

    def test_internal_inventory_admin_imports_encrypted_codes_only_in_mock_mode(self):
        from product_admin import ProductAdmin

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "internal-inventory.sqlite")
            shop.seed()
            shop.configure_internal_inventory(bytes(range(32)))
            product = ProductAdmin(shop).save(0, "License stock", 10000, 0)
            with running_admin(shop) as request:
                status, page = request("GET", "/internal-inventory")
                self.assertEqual(status, 200)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', page)[1]
                self.assertEqual(request("POST", "/internal-inventory/enable", {
                    "csrf": csrf, "product": str(product),
                })[0], 200)
                preview_status, preview_bytes = request("POST", "/internal-inventory/preview", {
                    "csrf": csrf, "product": str(product), "codes": "private-code-1\nprivate-code-2",
                })
                self.assertEqual(preview_status, 200)
                preview = json.loads(preview_bytes)
                self.assertEqual((preview["count"], preview["duplicate_count"], preview["ready"]), (2, 0, True))
                self.assertNotIn("private-code-1", preview_bytes.decode())
                status, page = request("POST", "/internal-inventory/import", {
                    "csrf": csrf, "product": str(product), "cost_vnd": "2300",
                    "codes": "private-code-1\nprivate-code-2",
                })
                self.assertEqual(status, 200)
                self.assertIn("Đã nhập 2 mã", page)
                self.assertNotIn("private-code-1", page)
                self.assertNotIn("private-code-2", page)
                status, report = request("GET", "/internal-inventory/export.csv")
                self.assertEqual(status, 200)
                self.assertIn("mock-inventory-report.csv", request.last_headers["content-disposition"])
                self.assertIn("2300", report)
                self.assertNotIn("private-code-1", report)
                self.assertIn("Xem trước lô nhập", request("GET", "/internal-inventory")[1])
                self.assertEqual(request("GET", "/internal-inventory", authenticated=False)[0], 401)
            order, _ = shop.checkout(41, product, 1)
            shop.pay_mock(41, order)
            self.assertEqual(shop.fulfill_mock(order), "Mã sản phẩm:\nprivate-code-1")

    def test_internal_inventory_admin_accepts_xlsx_file_upload(self):
        from io import BytesIO
        from openpyxl import Workbook
        from product_admin import ProductAdmin

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "inventory-upload.sqlite")
            shop.seed()
            inventory = shop.configure_internal_inventory(bytes(range(32)))
            product = ProductAdmin(shop).save(0, "Uploaded keys", 10000, 0)
            inventory.enable(product)
            workbook = Workbook()
            workbook.active.append(["Code"])
            workbook.active.append(["xlsx-license-1"])
            stream = BytesIO()
            workbook.save(stream)
            with running_admin(shop) as request:
                _, page = request("GET", "/internal-inventory")
                csrf = re.search(r'name="csrf" value="([^\"]+)"', page)[1]
                boundary = "bwd-test-boundary"
                parts = [
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"csrf\"\r\n\r\n{csrf}\r\n".encode(),
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"product\"\r\n\r\n{product}\r\n".encode(),
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"codes\"\r\n\r\n\r\n".encode(),
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"keys.xlsx\"\r\nContent-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n".encode(),
                    stream.getvalue(), f"\r\n--{boundary}--\r\n".encode(),
                ]
                form_body = b"".join(parts)
                preview_status, preview_bytes = request("POST", "/internal-inventory/preview", raw_body=form_body,
                                       content_type=f"multipart/form-data; boundary={boundary}")
                self.assertEqual(preview_status, 200)
                preview = json.loads(preview_bytes)
                self.assertEqual((preview["count"], preview["ready"]), (1, True))
                self.assertNotIn("xlsx-license-1", preview_bytes.decode())
                status, page = request("POST", "/internal-inventory/import", raw_body=form_body,
                                       content_type=f"multipart/form-data; boundary={boundary}")
                self.assertEqual(status, 200)
                self.assertIn("Đã nhập 1 mã", page)
                self.assertNotIn("xlsx-license-1", page)
            order, _ = shop.checkout(43, product, 1)
            shop.pay_mock(43, order)
            self.assertEqual(shop.fulfill_mock(order), "Mã sản phẩm:\nxlsx-license-1")

    def test_internal_inventory_admin_route_is_blocked_outside_mock(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "live.sqlite")
            with running_admin(shop, mode="LIVE_READ_ONLY") as request:
                self.assertEqual(request("GET", "/internal-inventory")[0], 403)
                self.assertEqual(request("POST", "/internal-inventory/import", {
                    "csrf": "unused", "product": "1", "codes": "secret",
                })[0], 403)

    def test_mock_delivery_review_route_requires_auth_csrf_and_restored_stock(self):
        from product_admin import ProductAdmin

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "delivery-review.sqlite")
            shop.seed()
            shop.configure_internal_inventory(bytes(range(32)))
            product = ProductAdmin(shop).save(0, "Reviewable license", 10000, 0)
            shop.internal_inventory.enable(product)
            shop.internal_inventory.add(product, "review-license")
            order, _ = shop.checkout(42, product, 1)
            shop.confirm_mock(42, order)
            wrong_worker = Shop(shop.path)
            wrong_worker.configure_internal_inventory(b"q" * 32)
            self.assertIsNone(wrong_worker.fulfill_mock(order))

            with running_admin(shop) as request:
                status, page = request("GET", "/operations")
                self.assertEqual(status, 200)
                self.assertIn("Đối soát giao MOCK", page)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', page)[1]
                self.assertEqual(request("POST", "/mock-delivery-review", {
                    "csrf": "bad", "order": order, "evidence": "key checked",
                })[0], 403)
                self.assertEqual(request("POST", "/mock-delivery-review", {
                    "csrf": csrf, "order": order, "evidence": "key checked",
                })[0], 200)
            self.assertEqual(shop.fulfill_mock(order), "Mã sản phẩm:\nreview-license")

    def test_dashboard_category_markup_applies_to_inventory_and_deletion_clears_rule(self):
        from admin_web import dashboard
        from product_categories import ProductCategories

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "category-pricing.sqlite")
            shop.seed()
            CustomerCare(shop)
            categories = ProductCategories(shop)
            category = categories.create("Accounts")
            categories.assign("MOCK", 1, category)
            initial = dashboard(shop, "test-csrf", mock_products=True)
            self.assertIn('value="category">Nhóm BWD', initial)
            self.assertIn(f'option value="{category}">Accounts · #{category}', initial)

            with running_admin(shop) as request:
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', html)[1]
                self.assertEqual(request("POST", "/pricing", {
                    "csrf": "wrong", "scope": "category", "category_id": category,
                    "target": "*", "points": "2500",
                })[0], 403)
                self.assertEqual(request("POST", "/pricing", {
                    "csrf": csrf, "scope": "category", "category_id": "999",
                    "target": "*", "points": "2500",
                })[0], 400)
                self.assertEqual(request("POST", "/pricing", {
                    "csrf": csrf, "scope": "category", "category_id": category,
                    "target": "ignored", "points": "2500",
                })[0], 303)
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn(f"category · {category} · Accounts · 2500 điểm cơ bản", html)
                self.assertIn("198,750 đ", html)
                self.assertEqual(request("POST", "/pricing", {
                    "csrf": csrf, "scope": "category", "category_id": category,
                    "target": "ignored", "pricing_mode": "amount", "pricing_value": "21000",
                })[0], 303)
                self.assertEqual(shop.pricing.resolve(159000, "sku-fixture", "account",
                                                       category_id=category), 180000)
                self.assertEqual(request("POST", "/pricing", {
                    "csrf": csrf, "scope": "sku", "target": "sku-fixture",
                    "pricing_mode": "fixed", "pricing_value": "181000",
                })[0], 303)
                self.assertEqual(shop.pricing.resolve(159000, "sku-fixture", "account",
                                                       category_id=category), 181000)

                self.assertEqual(request("POST", "/categories/delete", {
                    "csrf": csrf, "id": str(category),
                })[0], 303)

            replacement = categories.create("Replacement")
            self.assertGreater(replacement, category)
            with closing(shop.connect()) as db:
                self.assertIsNone(db.execute(
                    "SELECT 1 FROM pricing_rules WHERE scope='category' AND target=?",
                    (str(category),),
                ).fetchone())
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM pricing_changes WHERE scope='category' AND target=?",
                    (str(category),),
                ).fetchone()[0], 2)
            self.assertEqual(shop.pricing.resolve(100000, "mock:1", None,
                                                  category_id=replacement), 113000)

    def test_payment_page_labels_a_requesting_refund_as_in_progress(self):
        from admin_web import order_detail_page, payments_page
        from stars import Stars

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "requesting-refund.sqlite")
            shop.seed()
            stars = Stars(shop, bytes(32))
            order, _ = shop.checkout(17, 1, 1)
            invoice = stars.invoice(17, order, 12)
            payment = {
                "currency": "XTR", "total_amount": 12, "invoice_payload": invoice["payload"],
                "id": "requesting-refund-fixture", "telegram_payment_charge_id": "charge-fixture",
            }
            self.assertTrue(stars.precheckout(17, payment))
            stars.paid(17, payment)
            with closing(shop.connect()) as db, db:
                db.execute(
                    "INSERT INTO stars_refunds(order_id,state,reason) VALUES (?,'REQUESTING','fixture')",
                    (order,),
                )

            html = payments_page(shop)
            self.assertIn("Đang hoàn tiền", html)
            self.assertIn("Sổ sự kiện tài chính", html)
            self.assertIn("TELEGRAM_STARS", html)
            self.assertIn("Sổ tài chính: XTR: 12", html)
            self.assertNotIn("Đã thanh toán</td>", html)
            self.assertNotIn("charge-fixture", html)
            filtered = payments_page(shop, filters={
                "owner": "17", "status": "Đang hoàn tiền", "search": order[:8],
            })
            self.assertIn(order, filtered)
            self.assertIn('name="date_from"', filtered)
            self.assertNotIn("charge-fixture", filtered)
            with self.assertRaises(ValueError):
                payments_page(shop, filters={"date_from": "2026-12-31", "date_to": "2026-01-01"})

            detail = order_detail_page(shop, order)
            self.assertIn("Đang hoàn tiền", detail)
            self.assertNotIn("Đã hoàn: REQUESTING", detail)

    def test_dashboard_category_actions_accept_valid_19_digit_ids(self):
        from product_categories import ProductCategories

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "large-category-id.sqlite")
            shop.seed()
            categories = ProductCategories(shop)
            with closing(shop.connect()) as db, db:
                db.execute(
                    "UPDATE product_category_sequence SET last_id=? WHERE singleton=1",
                    (999999999999999999,),
                )
            category = categories.create("Long ID group")
            category_text = str(category)
            self.assertEqual(len(category_text), 19)

            with running_admin(shop) as request:
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', html)[1]
                self.assertEqual(request("POST", "/categories/rename", {
                    "csrf": csrf, "id": category_text, "name": "Renamed group",
                })[0], 303)
                self.assertEqual(request("POST", "/categories/assign", {
                    "csrf": csrf, "catalog": "MOCK", "product_key": "1",
                    "category_id": category_text,
                })[0], 303)
                self.assertEqual(request("POST", "/pricing", {
                    "csrf": csrf, "scope": "category", "category_id": category_text,
                    "target": "ignored", "points": "2500",
                })[0], 303)
                self.assertEqual(request("POST", "/categories/delete", {
                    "csrf": csrf, "id": category_text,
                })[0], 303)

            self.assertIsNone(categories.for_product("MOCK", "1"))
            with closing(shop.connect()) as db:
                self.assertIsNone(db.execute(
                    "SELECT 1 FROM pricing_rules WHERE scope='category' AND target=?",
                    (category_text,),
                ).fetchone())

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
            self.assertIn("Tổng doanh thu và giá vốn API theo cùng tiền tệ", html)
            self.assertIn("Chưa ghi nhận", html)
            self.assertIn("Unavailable", html)
            self.assertNotIn(f"{total - cost * 2:,}", html)

            with closing(shop.connect()) as db, db:
                db.execute("UPDATE products SET cost=cost+50000 WHERE id=1")
            html = operations(shop, "MOCK")
            self.assertIn(f"<td>VND</td><td>1</td><td>{total:,}</td><td>0</td><td>0</td><td>Unavailable</td>", html)

    def test_profit_dashboard_pairs_confirmed_supplier_cost_per_order_and_currency(self):
        from admin_web import operations
        from fulfillment import Fulfillment
        from stars import Stars

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "paired-profit.sqlite")
            shop.seed()
            CustomerCare(shop)
            Stars(shop, bytes(32))
            order, total = shop.checkout(17, 1, 2)
            shop.pay_mock(17, order)
            stars = Stars(shop, bytes(32))
            flow = Fulfillment(stars)
            with closing(shop.connect()) as db, db:
                db.execute("INSERT INTO stars_invoices(payload,order_id,amount) VALUES ('fixture-unpaid',?,100)",
                           (order,))
            flow.bind(17, order, "fixture-sku")
            with closing(shop.connect()) as db, db:
                db.execute("INSERT INTO supplier_purchase_charges(order_id,supplier_order,amount,currency) "
                           "VALUES (?,?,?,'VND')", (order, "SUP-1", "318000"))
            shop.financial_ledger.record(idempotency_key="payment-fee:" + order,
                event_type="PAYMENT_FEE", amount=-700, currency="VND", source="admin",
                order_id=order, actor=0, evidence="fee statement fixture")
            shop.financial_ledger.record(idempotency_key="warranty-cost:" + order,
                event_type="WARRANTY_EXPENSE", amount=-900, currency="VND", source="admin",
                order_id=order, actor=0, evidence="replacement fixture")
            shop.financial_ledger.record(idempotency_key="operating-cost:" + order,
                event_type="OPERATING_EXPENSE", amount=-1200, currency="VND", source="admin",
                order_id=order, actor=0, evidence="allocated service cost fixture")
            html = operations(shop, "MOCK")
            self.assertIn(f"<td>VND</td><td>1</td><td>{total:,}</td><td>1</td>"
                          f"<td>318,000</td><td>{total-318000:,}</td>", html)
            self.assertIn("Biên gộp theo ngày UTC", html)
            self.assertIn("Biên gộp theo tháng UTC", html)
            self.assertIn("Biên gộp theo sản phẩm", html)
            self.assertIn("Doanh thu, giá vốn và biên gộp từng đơn", html)
            self.assertIn("VND 700", html)
            self.assertIn("VND 900", html)
            self.assertIn("VND 1,200", html)
            self.assertIn("Unavailable", html)
            self.assertIn("Phí ghi nhận", html)
            self.assertIn("Bảo hành ghi nhận", html)
            self.assertGreaterEqual(html.count("<td>VND 700</td>"), 4)
            self.assertGreaterEqual(html.count("<td>VND 900</td>"), 4)
            self.assertGreaterEqual(html.count("<td>VND 1,200</td>"), 4)
            self.assertIn("Phí thanh toán đã ghi nhận", html)
            self.assertIn("Chi phí bảo hành đã ghi nhận", html)
            self.assertIn("Chi phí vận hành đã ghi nhận", html)
            self.assertIn("<td>VND 700</td><td>VND 900</td><td>VND 1,200</td>", html)

    def test_owner_can_record_manual_supplier_balance_and_threshold(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "supplier-balance-admin.sqlite")
            shop.seed()
            with running_admin(shop) as request:
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("Liên kết key với tài khoản nạp HitMeow chưa được xác minh", html)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', html)[1]
                self.assertEqual(request("POST", "/supplier-balance/manual", {
                    "csrf": csrf, "amount": "250000", "currency": "VND",
                    "evidence": "owner checked mock supplier wallet",
                })[0], 303)
                self.assertEqual(request("POST", "/supplier-balance/threshold", {
                    "csrf": csrf, "amount": "100000", "currency": "VND",
                })[0], 303)
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("250,000 VND", html)
                self.assertIn("100000 VND", html)

    def test_authenticated_admin_can_resume_only_balance_held_supplier_order(self):
        from catalog_snapshot import CatalogSnapshot
        from fulfillment import Fulfillment
        from stars import Stars
        from supplier import SupplierProduct
        from supplier_checkout import SupplierCheckout

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "supplier-balance-resume.sqlite")
            shop.seed()
            stars = Stars(shop, bytes(32))
            fulfillment = Fulfillment(stars)
            catalog = CatalogSnapshot(shop)
            catalog.store([SupplierProduct("resume-sku", "Resume fixture", 159000, 4, "account")], time())
            checkout = SupplierCheckout(shop, catalog, stars, fulfillment, 1000)
            checkout.balance.record_manual(1_000_000, "VND", 99, "initial sufficient fixture")
            invoice = checkout.quote(17, 1, 1)
            event = dict(currency="XTR", total_amount=180, invoice_payload=invoice["payload"],
                         id="resume-query", telegram_payment_charge_id="resume-charge")
            self.assertTrue(checkout.precheckout(17, event))
            order = stars.paid(17, event)
            checkout.balance.record_manual(100, "VND", 99, "confirmed depleted fixture")
            self.assertEqual(fulfillment.process_one(Mock(), balance_book=checkout.balance), "NEEDS_REVIEW")
            with closing(shop.connect()) as db:
                state = db.execute("SELECT review_reason FROM supplier_jobs WHERE order_id=?", (order,)).fetchone()[0]
            self.assertEqual(state, "BALANCE_INSUFFICIENT")

            with patch.dict("os.environ", {"LIVE_DELIVERY_KEY": "11" * 32}):
                with running_admin(shop, mode="LIVE_PURCHASE") as request:
                    self.assertIn(order, request("GET", "/")[1])
                    self.assertEqual(request("POST", "/supplier-balance/resume", {
                        "csrf": "invalid", "order": order, "evidence": "verified",
                    }, authenticated=False)[0], 401)
                    csrf = re.search(r'name="csrf" value="([^\"]+)"', request("GET", "/")[1])[1]
                    self.assertEqual(request("POST", "/supplier-balance/resume", {
                        "csrf": csrf, "order": order, "evidence": "verified fresh funds",
                    })[0], 409)
                    checkout.balance.record_manual(1_000_000, "VND", 99, "fresh sufficient fixture")
                    status, body = request("POST", "/supplier-balance/resume", {
                        "csrf": csrf, "order": order, "evidence": "owner verified balance",
                    })
                    self.assertEqual(status, 303, body)
            with closing(shop.connect()) as db:
                state = db.execute("SELECT state,review_reason FROM supplier_jobs WHERE order_id=?",
                                   (order,)).fetchone()
                audit = db.execute("SELECT evidence FROM supplier_balance_resume_audit WHERE order_id=?",
                                   (order,)).fetchone()[0]
                action = db.execute("SELECT action FROM admin_actions WHERE target=? ORDER BY id DESC LIMIT 1",
                                    (order,)).fetchone()[0]
            self.assertEqual(tuple(state), ("WAITING_PAYMENT", None))
            self.assertEqual(audit, "owner verified balance")
            self.assertEqual(action, "resume_supplier_balance_hold")

    def test_owner_triggered_balance_read_uses_fake_transport_and_labels_key_scope(self):
        from datetime import datetime, timezone
        from decimal import Decimal
        from supplier import SupplierBalance

        fetcher = Mock(return_value=SupplierBalance(
            "VND", Decimal("750000"), datetime.now(timezone.utc)
        ))
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", {"CANBOSO_API_KEY": "fixture-key"}):
            shop = Shop(Path(folder) / "supplier-balance-api.sqlite")
            shop.seed()
            with running_admin(shop, mode="LIVE_READ_ONLY", balance_fetcher=fetcher) as request:
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("/supplier-balance/refresh", html)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', html)[1]
                self.assertEqual(request("POST", "/supplier-balance/refresh", {"csrf": csrf})[0], 303)
                fetcher.assert_called_once_with("fixture-key")
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("750,000 VND · nguồn BUYER_KEY", html)
                self.assertIn("HitMeow chưa được xác minh", html)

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

            queued = []
            for i in range(51):
                more = sandbox.create_invoice(7, 1, 1)
                payment = dict(currency="XTR", total_amount=5, invoice_payload=more["payload"],
                               id=f"queue-query-{i}",
                               telegram_payment_charge_id=f"queue-charge-{i}")
                self.assertTrue(sandbox.stars.precheckout(7, payment))
                queued.append(sandbox.stars.paid(7, payment))
            with closing(shop.connect()) as db, db:
                db.executemany("UPDATE supplier_jobs SET state='NEEDS_REVIEW',review_reason='SUPPLIER_OUTCOME_UNKNOWN' "
                               "WHERE order_id=?", [(order,) for order in queued])
            page_two = operations(shop, "STARS_TEST", reconciliation_page=2)
            self.assertIn("Tác vụ cần đối soát hoặc đang xử lý (tối đa 50)", page_two)
            self.assertIn(queued[-1], page_two)
            self.assertIn("Trang 2/2", page_two)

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

    def test_supplier_expense_entry_requires_csrf_evidence_and_is_idempotent(self):
        from urllib.parse import urlencode

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "expense.sqlite")
            shop.seed()
            order, _ = shop.checkout(77, 1, 1)
            with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(shop, "test-password")) as server:
                worker = Thread(target=server.serve_forever)
                worker.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    try:
                        auth = {"Authorization": "Basic " + base64.b64encode(
                            b"admin:test-password").decode()}
                        conn.request("GET", "/payments", headers=auth)
                        response = conn.getresponse()
                        html = response.read().decode()
                        self.assertEqual(response.status, 200)
                        self.assertIn("chi phí vận hành toàn cửa hàng", html.lower())
                        self.assertRegex(html, r'name="order_id" maxlength="128"(?! required)')
                        csrf = re.search(r'name="csrf" value="([^"]+)"', html)[1]
                        request_id = re.search(r'name="request_id" value="([^"]+)"', html)[1]
                        fields = {
                            "csrf": csrf, "request_id": request_id, "order_id": order,
                            "amount": "12345", "currency": "VND", "reference": "fixture-invoice",
                            "evidence": "Verified supplier invoice fixture",
                        }
                        conn.request("POST", "/financial-events/expense",
                                     urlencode({**fields, "csrf": "wrong"}), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 403)
                        response.read()
                        for _ in range(2):
                            conn.request("POST", "/financial-events/expense", urlencode(fields), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, 200)
                            response.read()
                        with closing(shop.connect()) as db:
                            rows = db.execute(
                                "SELECT event_type,amount,currency,actor,evidence FROM financial_events "
                                "WHERE idempotency_key=?", ("admin-expense:" + request_id,),
                            ).fetchall()
                        self.assertEqual(len(rows), 1)
                        self.assertEqual(tuple(rows[0]), (
                            "SUPPLIER_EXPENSE", -12345, "VND", 0, "Verified supplier invoice fixture"))
                        for index, event_type in enumerate(
                            ("PAYMENT_FEE", "WARRANTY_EXPENSE", "OPERATING_EXPENSE"), start=1,
                        ):
                            fields.update(request_id=f"typed-expense-request-{index}", event_type=event_type,
                                          amount=str(500 * index), currency="XTR",
                                          evidence=f"verified {event_type.lower()} fixture")
                            for _ in range(2):
                                conn.request("POST", "/financial-events/expense", urlencode(fields), headers=auth)
                                response = conn.getresponse()
                                self.assertEqual(response.status, 200)
                                response.read()
                            with closing(shop.connect()) as db:
                                typed = db.execute(
                                    "SELECT event_type,amount,currency,actor,evidence FROM financial_events "
                                    "WHERE idempotency_key=?", ("admin-expense:" + fields["request_id"],),
                                ).fetchall()
                            self.assertEqual(len(typed), 1)
                            self.assertEqual(tuple(typed[0]), (event_type, -500 * index, "XTR", 0,
                                                               f"verified {event_type.lower()} fixture"))
                        shop_fields = {
                            **fields, "request_id": "shop-level-rent-fixture", "order_id": "",
                            "event_type": "OPERATING_EXPENSE", "amount": "250000", "currency": "VND",
                            "reference": "rent-invoice-fixture", "evidence": "Verified shop rent invoice fixture",
                        }
                        for _ in range(2):
                            conn.request("POST", "/financial-events/expense", urlencode(shop_fields), headers=auth)
                            response = conn.getresponse()
                            self.assertEqual(response.status, 200)
                            response.read()
                        with closing(shop.connect()) as db:
                            shop_event = db.execute(
                                "SELECT order_id,event_type,amount,currency,actor,evidence FROM financial_events "
                                "WHERE idempotency_key=?", ("admin-expense:shop-level-rent-fixture",),
                            ).fetchone()
                            audit = db.execute(
                                "SELECT action,target FROM admin_actions WHERE action='shop_expense' ORDER BY id DESC LIMIT 1"
                            ).fetchone()
                        self.assertEqual(tuple(shop_event), (None, "OPERATING_EXPENSE", -250000, "VND", 0,
                                                             "Verified shop rent invoice fixture"))
                        self.assertEqual(tuple(audit), ("shop_expense", "STORE"))
                        invalid_shop_fee = {
                            **shop_fields, "request_id": "shop-level-fee-rejected", "event_type": "PAYMENT_FEE",
                        }
                        conn.request("POST", "/financial-events/expense", urlencode(invalid_shop_fee), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 400,
                                         "orderless fees cannot be detached from the order they belong to")
                        response.read()
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_dashboard_routes_categories_and_payment_pages_are_authenticated_and_bounded(self):
        from admin_web import payments_page
        from product_categories import ProductCategories
        from stars import Stars

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "dashboard.sqlite")
            shop.seed()
            care = CustomerCare(shop)
            care.register(77)
            first_order, _ = shop.checkout(77, 1, 1)
            second_order, _ = shop.checkout(77, 1, 1)
            shop.pay_mock(77, first_order)
            shop.pay_mock(77, second_order)
            stars = Stars(shop, bytes(32))
            stars_order, _ = shop.checkout(77, 1, 1)
            invoice = stars.invoice(77, stars_order, 12)
            payment = {
                "currency": "XTR", "total_amount": 12, "invoice_payload": invoice["payload"],
                "id": "dashboard-fixture", "telegram_payment_charge_id": "charge-secret-fixture",
            }
            self.assertTrue(stars.precheckout(77, payment))
            stars.paid(77, payment)
            pending_order, _ = shop.checkout(77, 1, 1)
            stars.invoice(77, pending_order, 13)
            with closing(shop.connect()) as db, db:
                db.executemany(
                    "INSERT INTO products(id,name,cost,stock) VALUES (?,?,?,?)",
                    ((ident, f"Catalog {ident:03d}", 10000, 8) for ident in range(2, 57)),
                )
                db.execute("INSERT INTO products(id,name,cost,stock) VALUES (57,?,?,?)",
                           ("Catalog 057 %_ <script>", 10000, 8))
            categories = ProductCategories(shop)
            category = categories.create("Customer accounts")
            categories.assign("MOCK", 1, category)

            with running_admin(shop) as request:
                status, _ = request("GET", "/settings", authenticated=False)
                self.assertEqual(status, 401)
                status, html = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("Gán nhóm cho sản phẩm (57)", html)
                self.assertIn("Customer accounts", html)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', html)[1]
                self.assertEqual(request("POST", "/categories/create", {
                    "csrf": "wrong", "name": "Blocked category",
                })[0], 403)
                self.assertEqual(request("POST", "/categories/create", {
                    "csrf": csrf, "name": "Web category",
                })[0], 303)
                self.assertEqual(request("POST", "/categories/assign", {
                    "csrf": "wrong", "catalog": "MOCK", "product_key": "2",
                    "category_id": str(category),
                })[0], 403)
                self.assertEqual(request("POST", "/categories/assign", {
                    "csrf": csrf, "catalog": "MOCK", "product_key": "2",
                    "category_id": str(category),
                })[0], 303)
                self.assertEqual(categories.for_product("MOCK", 2),
                                 {"id": category, "name": "Customer accounts"})

                status, second_inventory_page = request("GET", "/?inventory_page=2")
                self.assertEqual(status, 200)
                self.assertIn("Catalog 056", second_inventory_page)
                self.assertIn("Trang 2/2", second_inventory_page)
                status, filtered_inventory = request("GET", "/?inventory_q=Catalog%20054")
                self.assertEqual(status, 200)
                self.assertIn("Catalog 054", filtered_inventory)
                self.assertNotIn("Catalog 053", filtered_inventory)
                status, second_category_page = request("GET", "/?category_page=2")
                self.assertEqual(status, 200)
                self.assertIn("Catalog 056", second_category_page)
                self.assertIn("Trang 2/2", second_category_page)
                status, filtered_categories = request("GET", "/?category_q=Catalog%20054")
                self.assertEqual(status, 200)
                self.assertIn("Catalog 054", filtered_categories)
                self.assertNotIn("Catalog 053", filtered_categories)
                status, literal_percent = request("GET", "/?inventory_q=%25")
                self.assertEqual(status, 200)
                self.assertIn("Catalog 057 %_ &lt;script&gt;", literal_percent)
                self.assertNotIn("<script>", literal_percent)
                status, literal_underscore = request("GET", "/?category_q=%5F")
                self.assertEqual(status, 200)
                self.assertIn("Catalog 057 %_ &lt;script&gt;", literal_underscore)
                self.assertNotIn("Catalog 056", literal_underscore)

                with patch.dict("os.environ", {
                    "BOT_TOKEN": "bot-token-secret-fixture",
                    "CANBOSO_API_KEY": "supplier-key-secret-fixture",
                    "ADMIN_PASSWORD": "admin-password-secret-fixture",
                    "SHOP_DB": "private-path-secret-fixture",
                }):
                    status, settings = request("GET", "/settings")
                self.assertEqual(status, 200)
                for secret in ("bot-token-secret-fixture", "supplier-key-secret-fixture",
                               "admin-password-secret-fixture", "private-path-secret-fixture"):
                    self.assertNotIn(secret, settings)
                for path in ("/customers?owner=77", f"/customers/77", "/orders", f"/orders/{first_order}",
                             "/payments", "/operations?reconciliation_page=1"):
                    status, body = request("GET", path)
                    self.assertEqual(status, 200, path)
                    self.assertNotIn("charge-secret-fixture", body)
                    self.assertNotIn("delivered-secret", body)
                for path in ("/operations?reconciliation_page=0", "/operations?reconciliation_page=bad",
                             "/operations?reconciliation_page=9999999999"):
                    self.assertEqual(request("GET", path)[0], 400, path)

            queries = []
            original_connect = shop.connect

            class TracedConnection:
                def __init__(self, connection):
                    self.connection = connection

                def execute(self, sql, parameters=()):
                    queries.append(sql)
                    return self.connection.execute(sql, parameters)

                def close(self):
                    self.connection.close()

            with patch.object(shop, "connect", side_effect=lambda: TracedConnection(original_connect())):
                page_one = payments_page(shop, page_size=1)
                page_two = payments_page(shop, page=2, page_size=1)
                page_three = payments_page(shop, page=3, page_size=1)
                last_page = payments_page(shop, page=4, page_size=1)
            settled_orders = {first_order, second_order, stars_order}
            payment_tables = [body.split("</table>", 1)[0] for body in
                              (page_one, page_two, page_three)]
            page_orders = [
                {ident for ident in settled_orders if ident in body}
                for body in payment_tables
            ]
            self.assertTrue(all(len(page) == 1 for page in page_orders))
            self.assertEqual(set.union(*page_orders), settled_orders)
            self.assertFalse(page_orders[0] & page_orders[1])
            self.assertFalse(page_orders[0] & page_orders[2])
            self.assertFalse(page_orders[1] & page_orders[2])
            self.assertIn(pending_order, last_page)
            self.assertIn("4 hồ sơ", page_one + page_two + page_three)
            self.assertNotIn("charge-secret-fixture", page_one + page_two + page_three)
            self.assertTrue(any("UNION ALL" in query and "LIMIT ? OFFSET ?" in query for query in queries))
            self.assertTrue(any("COUNT(*) FROM (" in query and "UNION ALL" in query for query in queries))

    def test_live_inventory_and_health_read_only_pages_use_local_snapshot(self):
        from catalog_snapshot import CatalogSnapshot
        from supplier import SupplierProduct
        from supplier_health import SupplierHealth

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "live-read-only.sqlite")
            shop.seed()
            products = [
                SupplierProduct(f"sku-{ident:03d}", f"Supplier item {ident:03d}", 10000, ident, "account")
                for ident in range(1, 52)
            ]
            snapshot = CatalogSnapshot(shop)
            self.assertEqual(snapshot.refresh(lambda: products, clock=time), 51)
            self.assertEqual(SupplierHealth(shop).snapshot(time())["status"], "FRESH")

            with running_admin(shop, mode="LIVE_READ_ONLY") as request:
                status, _ = request("GET", "/", authenticated=False)
                self.assertEqual(status, 401)
                with patch("supplier.fetch_products", side_effect=AssertionError("Dashboard requested supplier")):
                    status, html = request("GET", "/")
                    self.assertEqual(status, 200)
                    self.assertIn("Danh mục mới", html)
                    self.assertIn("Lần thử gần nhất", html)
                    self.assertIn("Làm mới thành công gần nhất", html)
                    self.assertNotIn('action="/products"', html)
                    self.assertNotIn("Lưu sản phẩm", html)
                    self.assertIn("Supplier item 001", html)
                    status, second_page = request("GET", "/?inventory_page=2")
                    self.assertEqual(status, 200)
                    self.assertIn("sku-051", second_page)
                    self.assertIn("Trang 2/2", second_page)
                    status, filtered = request("GET", "/?inventory_q=sku-050")
                    self.assertEqual(status, 200)
                    inventory = filtered.split('<h2>Sản phẩm CANBOSO (1)</h2>', 1)[1].split('</table>', 1)[0]
                    self.assertIn("sku-050", inventory)
                    self.assertNotIn("sku-049", inventory)
                    status, category_page = request("GET", "/?category_page=2")
                    self.assertEqual(status, 200)
                    self.assertIn("sku-051", category_page)
                    self.assertIn("Trang 2/2", category_page)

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
                        self.assertIn("<th>VND giả lập</th><td>Đã xác nhận</td><td>1</td><td>179,670 đ</td>", html)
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
                        self.assertEqual(updated, 198750)
                        self.assertEqual(shop.orders(9)[1]["total"], 179670)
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
        from reseller import Resellers, digest

        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "reseller-admin.sqlite")
            shop.seed()
            Resellers(shop).apply(8801, "Self Service Agency")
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
                        self.assertIn("Self Service Agency", html)
                        conn.request("POST", "/reseller-profiles/approve",
                                     urlencode({"owner": 8801, "csrf": csrf}), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        approved = response.read().decode()
                        self.assertIn("APPROVED", approved)
                        conn.request("POST", "/reseller-profiles/suspend",
                                     urlencode({"owner": 8801, "csrf": csrf}), headers=auth)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        suspended = response.read().decode()
                        self.assertIn("SUSPENDED", suspended)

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
                                "SELECT action,target FROM admin_actions WHERE action='issue_reseller_key'"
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
                                "SELECT revoked,(SELECT COUNT(*) FROM admin_actions "
                                "WHERE action IN ('issue_reseller_key','rotate_reseller_key','revoke_reseller_key')) "
                                "FROM reseller_keys WHERE id=?", (key_id,)
                            ).fetchone()
                        self.assertEqual((state, count), (1, 3))
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    worker.join()

    def test_warranty_notification_review_is_authenticated_audited_and_one_shot(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "warranty-notice.sqlite")
            shop.seed()
            order, _ = shop.checkout(77, 1, 1)
            shop.pay_mock(77, order)
            care = CustomerCare(shop)
            ticket = care.create(77, "Warranty issue", order)
            care.transition_warranty(ticket, "WAITING_CUSTOMER", 9, "Need details")
            with closing(shop.connect()) as db, db:
                notice_id = db.execute("SELECT id FROM warranty_notifications").fetchone()[0]
                db.execute("UPDATE warranty_notifications SET state='NEEDS_REVIEW' WHERE id=?", (notice_id,))

            with running_admin(shop) as request:
                status, page = request("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("Đối soát thông báo bảo hành", page)
                self.assertIn(f'value="{notice_id}"', page)
                csrf = re.search(r'name="csrf" value="([^\"]+)"', page)[1]
                form = {"csrf": csrf, "id": notice_id, "decision": "retry", "evidence": "checked delivery log"}
                self.assertEqual(request("POST", "/warranty/notification-review", {
                    **form, "csrf": "wrong",
                })[0], 403)
                self.assertEqual(request("POST", "/warranty/notification-review", form)[0], 303)
                self.assertEqual(request("POST", "/warranty/notification-review", form)[0], 409)

            with closing(shop.connect()) as db:
                state, reviews = db.execute(
                    "SELECT state,(SELECT COUNT(*) FROM warranty_notification_reviews) "
                    "FROM warranty_notifications WHERE id=?", (notice_id,),
                ).fetchone()
                audit = db.execute(
                    "SELECT action,target FROM admin_actions WHERE action='warranty_notification_review'"
                ).fetchone()
            self.assertEqual((state, reviews), ("PENDING", 1))
            self.assertEqual(tuple(audit), ("warranty_notification_review", notice_id))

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
