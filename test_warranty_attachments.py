import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from cryptography.exceptions import InvalidTag

from care import CustomerCare
from shop import Shop
from warranty_attachments import WarrantyAttachments


class WarrantyAttachmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.shop = Shop(Path(self.temp.name) / "attachments.sqlite")
        self.shop.seed()
        self.care = CustomerCare(self.shop)
        order, _ = self.shop.checkout(773, 1, 1)
        self.shop.pay_mock(773, order)
        self.ticket = self.care.create(773, "Evidence fixture", order)
        self.attachments = WarrantyAttachments(self.shop, bytes(range(32)))
        self.payload = b"\x89PNG\r\n\x1a\n" + b"synthetic-image-payload"

    def tearDown(self):
        self.temp.cleanup()

    def test_encrypted_owner_scoped_deduplicated_and_audited_lifecycle(self):
        attachment_id = self.attachments.add(
            773, self.ticket, "evidence.png", "image/png", self.payload, actor=773,
        )
        self.assertEqual(self.attachments.add(
            773, self.ticket, "evidence.png", "image/png", self.payload, actor=773,
        ), attachment_id)
        self.assertEqual(len(self.attachments.list_for_owner(773, self.ticket)), 1)
        self.assertEqual(self.attachments.list_for_owner(774, self.ticket), [])
        with closing(self.shop.connect()) as db:
            raw = db.execute(
                "SELECT nonce,ciphertext FROM warranty_attachments WHERE id=?", (attachment_id,),
            ).fetchone()
            self.assertNotIn(self.payload, raw["ciphertext"])
            self.assertEqual(len(raw["nonce"]), 12)
        with self.assertRaisesRegex(ValueError, "thuộc khách hàng"):
            self.attachments.add(774, self.ticket, "copy.png", "image/png", self.payload, actor=774)

        self.assertEqual(self.attachments.read_admin(
            attachment_id, actor=99, evidence="reviewing warranty case",
        ), {"filename": "evidence.png", "mime_type": "image/png", "data": self.payload})
        with closing(self.shop.connect()) as db:
            actions = [row[0] for row in db.execute(
                "SELECT action FROM warranty_attachment_audit WHERE attachment_id=? ORDER BY id",
                (attachment_id,),
            )]
        self.assertEqual(actions, ["ADD", "VIEW"])
        self.assertTrue(self.attachments.delete_admin(
            attachment_id, actor=99, evidence="case closed and evidence retention ended",
        ))
        with self.assertRaisesRegex(ValueError, "Không tìm thấy"):
            self.attachments.read_admin(attachment_id, actor=99, evidence="review")
        with closing(self.shop.connect()) as db:
            nonce, ciphertext, action = db.execute(
                "SELECT a.nonce,a.ciphertext,l.action FROM warranty_attachments a "
                "JOIN warranty_attachment_audit l ON l.attachment_id=a.id "
                "WHERE a.id=? ORDER BY l.id DESC LIMIT 1", (attachment_id,),
            ).fetchone()
        self.assertEqual((nonce, ciphertext, action), (None, None, "DELETE"))

    def test_file_policy_rejects_path_mime_signature_size_and_bad_key(self):
        with self.assertRaisesRegex(ValueError, "32 bytes"):
            WarrantyAttachments(self.shop, b"short")
        for filename, mime, payload in (
            ("../evidence.png", "image/png", self.payload),
            ("evidence.png", "image/jpeg", self.payload),
            ("evidence.exe", "application/octet-stream", b"MZ"),
            ("evidence.pdf", "application/pdf", b"not pdf"),
            ("evidence.png", "image/png", b"x" * (WarrantyAttachments.MAX_BYTES + 1)),
        ):
            with self.subTest(filename=filename, mime=mime), self.assertRaises(ValueError):
                self.attachments.add(773, self.ticket, filename, mime, payload, actor=773)

    def test_attachment_limit_and_tampered_ciphertext_fail_closed(self):
        ids = []
        for index in range(WarrantyAttachments.MAX_PER_TICKET):
            payload = b"\x89PNG\r\n\x1a\n" + f"fixture-{index}".encode()
            ids.append(self.attachments.add(
                773, self.ticket, f"evidence-{index}.png", "image/png", payload, actor=773,
            ))
        with self.assertRaisesRegex(ValueError, "tối đa 5"):
            self.attachments.add(
                773, self.ticket, "evidence-6.png", "image/png", b"\x89PNG\r\n\x1a\nextra", actor=773,
            )
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE warranty_attachments SET ciphertext=? WHERE id=?", (b"corrupt", ids[0]))
        with self.assertRaises(InvalidTag):
            self.attachments.read_admin(ids[0], actor=99, evidence="integrity check")


if __name__ == "__main__":
    unittest.main()
