from contextlib import closing
import tempfile
import unittest
from pathlib import Path

from shop import Shop
from terms import MAX_TERMS_CHARACTERS, TERMS_VERSION_HEX_LENGTH, Terms


class TermsTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.shop = Shop(Path(self.tempdir.name) / "terms.sqlite")
        self.terms = Terms(self.shop)

    def tearDown(self):
        self.tempdir.cleanup()

    def test_empty_terms_are_not_accepted_or_acceptible(self):
        self.assertIsNone(self.terms.current())
        self.assertFalse(self.terms.accepted(123456))
        with self.assertRaisesRegex(ValueError, "not configured"):
            self.terms.require_accepted(123456)
        self.assertFalse(self.terms.accept(123456, "0" * TERMS_VERSION_HEX_LENGTH))
        for body in ("", " \n ", None, "\x00terms"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.terms.set_text(body, 987654, True)

    def test_only_admin_with_valid_actor_can_configure_owner_text(self):
        with self.assertRaises(PermissionError):
            self.terms.set_text("Owner terms", 987654)
        with self.assertRaises(PermissionError):
            self.terms.set_text("Owner terms", 987654, 1)
        for actor_id in (None, -1, True, 2**63):
            with self.subTest(actor_id=actor_id), self.assertRaises(ValueError):
                self.terms.set_text("Owner terms", actor_id, True)

    def test_admin_audit_accepts_existing_web_sentinel_actor_zero(self):
        saved = self.terms.set_text("Owner-authored terms.", 0, True)
        self.assertEqual(saved["updated_by"], 0)
        audit = self.terms.audit_history()
        self.assertEqual(len(audit), 1)
        self.assertEqual(audit[0]["actor"], 0)

    def test_owner_terms_are_versioned_and_user_acceptance_is_persisted(self):
        body = "Customer terms, authored by the owner.\nRead before purchase."
        saved = self.terms.set_text(body, 987654, True)
        expected_version = Terms.version_for(body)
        self.assertEqual(saved["body"], body)
        self.assertEqual(saved["version"], expected_version)
        self.assertEqual(len(expected_version), TERMS_VERSION_HEX_LENGTH)
        self.assertEqual(saved["updated_by"], 987654)
        self.assertFalse(self.terms.accepted(123456))

        self.assertTrue(self.terms.accept(123456, expected_version))
        self.assertTrue(self.terms.accepted(123456))
        self.assertFalse(self.terms.accepted(123457))
        self.terms.require_accepted(123456)

        reopened = Terms(Shop(self.shop.path))
        self.assertTrue(reopened.accepted(123456))
        self.assertTrue(reopened.accept(123456, expected_version))
        with closing(self.shop.connect()) as db:
            count = db.execute("SELECT COUNT(*) FROM terms_acceptances").fetchone()[0]
        self.assertEqual(count, 1)

    def test_content_edits_invalidate_old_acceptance_and_reject_stale_version(self):
        first = self.terms.set_text("Version one from owner.", 987654, True)
        self.assertTrue(self.terms.accept(123456, first["version"]))
        self.assertTrue(self.terms.accepted(123456))

        second = self.terms.set_text("Version two from owner.", 987654, True)
        self.assertNotEqual(first["version"], second["version"])
        self.assertEqual(self.terms.version(first["version"])["body"], "Version one from owner.")
        self.assertFalse(self.terms.accepted(123456))
        self.assertFalse(self.terms.accept(123456, first["version"]))
        self.assertTrue(self.terms.accept(123456, second["version"]))
        self.assertTrue(self.terms.accepted(123456))

    def test_configuration_is_idempotent_and_audit_is_append_only(self):
        first = self.terms.set_text("Owner-authored terms.", 987654, True)
        same = self.terms.set_text("  Owner-authored terms.  ", 987654, True)
        self.assertEqual(first["version"], same["version"])
        self.assertEqual(len(self.terms.audit_history()), 1)
        with closing(self.shop.connect()) as db, db, self.assertRaises(Exception):
            db.execute("UPDATE terms_audit SET actor=123")

    def test_text_is_bounded_and_rejects_telegram_control_characters(self):
        with self.assertRaisesRegex(ValueError, "at most"):
            self.terms.set_text("x" * (MAX_TERMS_CHARACTERS + 1), 987654, True)
        with self.assertRaisesRegex(ValueError, "printable"):
            self.terms.set_text("terms\x07text", 987654, True)
        saved = self.terms.set_text("Readable terms\nSecond line\twith tab.", 987654, True)
        self.assertEqual(saved["body"], "Readable terms\nSecond line\twith tab.")

    def test_acceptance_requires_positive_telegram_user_id(self):
        self.terms.set_text("Owner-authored terms.", 987654, True)
        for user_id in (0, -1, True, 2**63):
            with self.subTest(user_id=user_id), self.assertRaises(ValueError):
                self.terms.accept(user_id, "0" * TERMS_VERSION_HEX_LENGTH)
            with self.subTest(user_id=user_id), self.assertRaises(ValueError):
                self.terms.accepted(user_id)
        with self.assertRaises(ValueError):
            self.terms.accept(123456, "bad")


if __name__ == "__main__":
    unittest.main()
