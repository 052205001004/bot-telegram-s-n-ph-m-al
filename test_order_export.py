import csv
import io
import tempfile
import unittest
from email import policy
from email.parser import BytesParser
from pathlib import Path

from order_export import export_orders, telegram_csv
from shop import Shop


class OrderExportTests(unittest.TestCase):
    def test_export_is_owned_and_multipart_document_preserves_utf8(self):
        with tempfile.TemporaryDirectory() as folder:
            shop = Shop(Path(folder) / "test.sqlite")
            shop.seed()
            mine, _ = shop.checkout(12, 1, 1)
            other, _ = shop.checkout(13, 1, 1)
            credential = shop.pay_mock(12, mine)
            file = export_orders(shop, 12, "MOCK")
            rows = list(csv.reader(io.StringIO(file.decode("utf-8-sig"))))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1][0], mine)
            self.assertNotIn(other, file.decode())
            self.assertNotIn(credential, file.decode())
            data, content_type = telegram_csv(12, file)
            message = BytesParser(policy=policy.default).parsebytes(
                f"Content-Type: {content_type}\r\n\r\n".encode() + data
            )
            parts = list(message.iter_parts())
            self.assertEqual(parts[0].get_payload(decode=True), b"12")
            self.assertEqual(parts[2].get_filename(), "bwd-orders.csv")
            self.assertEqual(parts[2].get_payload(decode=True), file)
            with self.assertRaises(ValueError):
                export_orders(shop, 12, "LIVE_READ_ONLY")
