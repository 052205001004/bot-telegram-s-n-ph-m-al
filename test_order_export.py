import csv
import io
import json
import tempfile
import unittest
from contextlib import closing, nullcontext
from email import policy
from email.parser import BytesParser
from functools import partial
from pathlib import Path
from unittest.mock import Mock, patch

from catalog_snapshot import CatalogSnapshot
from live_commerce import LiveCommerce
from order_export import export_orders, telegram_csv
from shop import Shop, main
from stars_sandbox import StarsSandbox
from supplier import SupplierProduct
from test_bot_locale import PollingFinished, message


def telegram_responses(db, mode, updates):
    env = {
        "SHOP_MODE": mode, "SHOP_DB": str(db), "STARS_TEST_DB": str(db), "LIVE_SHOP_DB": str(db),
        "BOT_TOKEN": "unit-fixture", "TELEGRAM_TEST_BOT_TOKEN": "unit-fixture",
        "STARS_TEST_DELIVERY_KEY": "00" * 32, "LIVE_DELIVERY_KEY": "00" * 32,
        "BWD_ENABLE_LIVE_PURCHASE": "1", "LIVE_VND_PER_STAR": "1000", "CANBOSO_API_KEY": "fixture",
    }
    outgoing = []
    batches = iter([updates])

    def telegram(request, **kwargs):
        method = request.full_url.rsplit("/", 1)[-1]
        if method == "getUpdates":
            result = next(batches, None)
            if result is None:
                raise PollingFinished
        else:
            if method == "sendDocument":
                uploaded = multipart_parts(request.data, request.get_header("Content-type"))
                outgoing.append((method, uploaded[2].get_payload(decode=True)))
            else:
                outgoing.append((method, json.loads(request.data)["text"]))
            result = {}
        return io.BytesIO(json.dumps({"ok": True, "result": result}).encode())

    with (
        patch.dict("os.environ", env, clear=True),
        patch("urllib.request.urlopen", side_effect=telegram),
        patch("background.background", return_value=nullcontext()),
    ):
        try:
            main()
        except PollingFinished:
            pass
    return outgoing


def multipart_parts(data, content_type):
    upload = BytesParser(policy=policy.default).parsebytes(
        f"Content-Type: {content_type}\r\n\r\n".encode() + data
    )
    return list(upload.iter_parts())


def csv_rows(document):
    return list(csv.reader(io.StringIO(document.decode("utf-8-sig"))))


class OrderExportTests(unittest.TestCase):
    def test_export_is_owned_and_multipart_document_preserves_utf8(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            mine, _ = shop.checkout(12, 1, 1)
            other, _ = shop.checkout(13, 1, 1)
            credential = shop.pay_mock(12, mine)
            for _ in range(10):
                shop.checkout(12, 1, 1)
            file = export_orders(shop, 12, "MOCK")
            rows = csv_rows(file)
            self.assertEqual(len(rows), 12)
            self.assertEqual(rows[-1][0], mine)
            self.assertNotIn(other, file.decode())
            self.assertNotIn(credential, file.decode())
            data, content_type = telegram_csv(12, file)
            parts = multipart_parts(data, content_type)
            self.assertEqual(parts[0].get_payload(decode=True), b"12")
            self.assertEqual(parts[1].get_payload(decode=True), b"true")
            self.assertEqual(parts[2].get_filename(), "bwd-orders.csv")
            self.assertEqual(parts[2].get_payload(decode=True), file)
            with self.assertRaises(ValueError):
                export_orders(shop, 12, "LIVE_READ_ONLY")

    def test_telegram_export_threshold_and_headers_in_checkout_modes(self):
        for mode in ("MOCK", "STARS_TEST", "LIVE_PURCHASE"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                shop = Shop(Path(folder) / "test.sqlite")
                shop.seed()
                shop.languages.set(12, "en")
                if mode == "STARS_TEST":
                    service = StarsSandbox(shop, bytes(32), 10)
                    make_order = partial(service.create_invoice, product=1, quantity=1)
                elif mode == "LIVE_PURCHASE":
                    catalog = CatalogSnapshot(shop)
                    catalog.store([SupplierProduct("fixture", "Fixture", 159000, 4, "account")], 99)
                    service = LiveCommerce(shop, catalog, Mock(), Mock(), bytes(32), 1000, clock=lambda: 100)
                    make_order = partial(service.create_invoice, product=1, quantity=1)
                else:
                    make_order = partial(shop.checkout, product=1, qty=1)
                for _ in range(10):
                    make_order(12)
                make_order(13)
                if mode != "MOCK":
                    # An order without a Stars invoice cannot appear in Stars history.
                    shop.checkout(12, 1, 1)
                early = telegram_responses(shop.path, mode, [
                    message(1, 12, "/orders"), message(2, 12, "/orders_export"),
                ])
                self.assertEqual([method for method, _ in early], ["sendMessage", "sendMessage"])
                self.assertNotIn("/orders_export", early[0][1])
                self.assertIn("/order <order ID>", early[0][1])
                self.assertIn("at least 11 orders", early[1][1])
                make_order(12)
                eligible = telegram_responses(shop.path, mode, [
                    message(1, 12, "/orders"), message(2, 12, "/orders_export"),
                    message(3, 12, "/language vi"), message(4, 12, "/orders_export"),
                ])
                self.assertIn("/orders_export", eligible[0][1])
                self.assertEqual(eligible[1][0], "sendDocument")
                self.assertEqual(eligible[3][0], "sendDocument")
                for reply, heading in ((eligible[1], "Order ID"), (eligible[3], "Mã đơn")):
                    self.assertTrue(reply[1].startswith(b"\xef\xbb\xbf"))
                    rows = csv_rows(reply[1])
                    self.assertEqual(rows[0][0], heading)
                    self.assertEqual(len(rows), 12)
                    self.assertEqual({row[4] for row in rows[1:]}, {"VND" if mode == "MOCK" else "XTR"})

    def test_detail_uses_owner_and_chat_boundary_and_omits_mock_delivery(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            order, _ = shop.checkout(12, 1, 2)
            credential = shop.pay_mock(12, order)
            shop.languages.set(12, "en")
            replies = telegram_responses(shop.path, "MOCK", [
                message(1, 12, f"/order {order}", private=False),
                message(2, 12, f"/order {order}"),
                message(3, 13, f"/order {order}"),
                message(4, 13, "/order absent"),
                message(5, 12, "/order"),
            ])
            self.assertEqual(len(replies), 4)
            details = replies[0][1]
            self.assertIn(order, details)
            self.assertIn("Product ID: 1\nQuantity: 2\nAmount: 360,000 VND", details)
            self.assertIn("Test delivery complete", details)
            self.assertNotIn(credential, details)
            self.assertEqual(replies[1][1], "Không tìm thấy đơn hàng.")
            self.assertEqual(replies[1], replies[2])
            self.assertEqual(replies[3][1], "Use /order <order ID>.")

    def test_stars_detail_does_not_show_charge_or_delivery_body(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            service = StarsSandbox(shop, bytes(32), 10)
            invoice = service.create_invoice(12, 1, 2)
            event = dict(id="query", currency="XTR", total_amount=20, invoice_payload=invoice["payload"],
                         telegram_payment_charge_id="fixture-charge")
            self.assertTrue(service.stars.precheckout(12, event))
            order = service.stars.paid(12, event)
            self.assertTrue(service.stars.prepare_delivery(order, "fixture-delivery"))
            replies = telegram_responses(shop.path, "STARS_TEST", [
                message(1, 12, f"/order {order}"),
                message(2, 13, f"/order {order}"),
            ])
            self.assertIn("Số tiền: 20 XTR\nTrạng thái: Chờ gửi", replies[0][1])
            for secret in ("fixture-charge", "fixture-delivery", invoice["payload"]):
                self.assertNotIn(secret, replies[0][1])
            self.assertEqual(replies[1][1], "Không tìm thấy đơn hàng.")

    def test_read_only_disables_export_even_with_enough_orders(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            for _ in range(11):
                shop.checkout(12, 1, 1)
            replies = telegram_responses(shop.path, "LIVE_READ_ONLY", [
                message(1, 12, "/orders"), message(2, 12, "/orders_export"),
            ])
            self.assertEqual([method for method, _ in replies], ["sendMessage", "sendMessage"])
            self.assertNotIn("/orders_export", replies[0][1])
            self.assertEqual(replies[1][1], "Không có lịch sử thanh toán trong chế độ chỉ xem.")

    def test_live_detail_uses_customer_facing_catalog_id(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            catalog = CatalogSnapshot(shop)
            catalog.store([SupplierProduct("fixture", "Fixture", 159000, 4, "account")], 99)
            buy = Mock()
            service = LiveCommerce(shop, catalog, Mock(), buy, bytes(32), 1000, clock=lambda: 100)
            invoice = service.create_invoice(12, 1, 2)
            with closing(shop.connect()) as db:
                order = db.execute("SELECT id, product FROM orders WHERE owner=12").fetchone()
            self.assertNotEqual(order["product"], 1)
            replies = telegram_responses(shop.path, "LIVE_PURCHASE", [
                message(1, 12, f"/order {order['id']}"),
            ])
            self.assertIn("Mã sản phẩm: 1\nSố lượng: 2\nSố tiền: 360 XTR", replies[0][1])
            self.assertNotIn(invoice["payload"], replies[0][1])
            buy.assert_not_called()

    def test_export_preserves_the_10000_order_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            with closing(shop.connect()) as db, db:
                db.executemany(
                    "INSERT INTO orders VALUES (?, 12, 1, 1, 1000, NULL)",
                    ((f"order-{i}",) for i in range(10000)),
                )
            self.assertEqual(len(csv_rows(export_orders(shop, 12, "MOCK"))), 10001)
            shop.checkout(12, 1, 1)
            with self.assertRaisesRegex(ValueError, r"10\.000"):
                export_orders(shop, 12, "MOCK")
