import tempfile
import unittest
from pathlib import Path
from urllib.request import Request

from care import CustomerCare
from shop import Shop
from warranty_attachments import WarrantyAttachments
from warranty_telegram import download_telegram_file, ingest_warranty_message


class _Response:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, limit=-1):
        return self.data[:limit]


class TelegramWarrantyIngressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.shop = Shop(Path(self.temp.name) / "telegram-warranty.sqlite")
        self.shop.seed()
        care = CustomerCare(self.shop)
        order, _ = self.shop.checkout(773, 1, 1)
        self.shop.pay_mock(773, order)
        self.ticket = care.create(773, "Evidence fixture", order)
        self.attachments = WarrantyAttachments(self.shop, bytes(range(32)))
        self.png = b"\x89PNG\r\n\x1a\n" + b"synthetic-image"

    def tearDown(self):
        self.temp.cleanup()

    def test_explicit_caption_downloads_once_and_is_idempotent(self):
        calls = []
        jpeg = b"\xff\xd8\xff" + b"synthetic-image"

        def lookup(file_id):
            calls.append(("lookup", file_id))
            return {"file_path": "photos/file_1.jpg", "file_size": len(jpeg)}

        def download(path):
            calls.append(("download", path))
            return jpeg

        message = {
            "caption": f"/warranty_attach {self.ticket}",
            "photo": [{"file_id": "photo-id", "file_size": len(jpeg)}],
        }
        first = ingest_warranty_message(self.attachments, 773, message,
                                        lookup_file=lookup, download_file=download)
        second = ingest_warranty_message(self.attachments, 773, message,
                                         lookup_file=lookup, download_file=download)
        self.assertEqual(first, second)
        self.assertEqual(len(self.attachments.list_for_owner(773, self.ticket)), 1)
        self.assertEqual([call[0] for call in calls], ["lookup", "download", "lookup", "download"])

    def test_unrequested_or_foreign_ticket_media_is_not_stored(self):
        calls = []
        lookup = lambda _file_id: calls.append("lookup") or {"file_path": "a.png"}
        download = lambda _path: calls.append("download") or self.png
        message = {"caption": "just a photo", "photo": [{"file_id": "p"}]}
        self.assertIsNone(ingest_warranty_message(
            self.attachments, 773, message, lookup_file=lookup, download_file=download))
        self.assertEqual(calls, [])
        message["caption"] = f"/warranty_attach {self.ticket}"
        self.assertIn("không thể lưu", ingest_warranty_message(
            self.attachments, 774, message, lookup_file=lookup, download_file=download).lower())
        self.assertEqual(self.attachments.list_for_owner(773, self.ticket), [])

    def test_rejects_oversize_before_download_and_rejects_bad_file_signature(self):
        calls = []
        oversized = {
            "caption": f"/warranty_attach {self.ticket}",
            "document": {"file_id": "doc", "file_name": "proof.png", "mime_type": "image/png",
                         "file_size": WarrantyAttachments.MAX_BYTES + 1},
        }
        response = ingest_warranty_message(
            self.attachments, 773, oversized,
            lookup_file=lambda _file_id: calls.append("lookup"),
            download_file=lambda _path: calls.append("download"),
        )
        self.assertIn("giới hạn 5 MiB", response)
        self.assertEqual(calls, [])

        bad_signature = {"caption": f"/warranty_attach {self.ticket}",
                         "document": {"file_id": "doc", "file_name": "proof.png",
                                      "mime_type": "image/png"}}
        response = ingest_warranty_message(
            self.attachments, 773, bad_signature,
            lookup_file=lambda _file_id: {"file_path": "proof.png"},
            download_file=lambda _path: b"not an image",
        )
        self.assertIn("Kiểm tra ticket", response)
        self.assertEqual(self.attachments.list_for_owner(773, self.ticket), [])

    def test_file_download_bounds_response_and_rejects_unsafe_path(self):
        calls = []

        def opener(request, *, timeout):
            self.assertIsInstance(request, Request)
            calls.append((request.full_url, timeout))
            return _Response(b"x" * (WarrantyAttachments.MAX_BYTES + 1))

        with self.assertRaisesRegex(ValueError, "5 MiB"):
            download_telegram_file("123:secret", "documents/file.pdf", opener=opener)
        self.assertIn("https://api.telegram.org/file/bot123:secret/documents/file.pdf", calls[0][0])
        self.assertEqual(calls[0][1], 20)
        with self.assertRaises(ValueError):
            download_telegram_file("123:secret", "../leak", opener=opener)
        with self.assertRaises(ValueError):
            download_telegram_file("123:secret/attacker", "photos/a.png", opener=opener)
        with self.assertRaises(ValueError):
            download_telegram_file("123:secret", "/photos/a.png", opener=opener)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
