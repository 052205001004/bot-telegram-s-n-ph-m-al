import hashlib
import hmac
import json
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from sepay_payments import InvalidWebhook, SePayConfig, SePayPayments


class SePayPaymentsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "sepay.sqlite"
        self.now = int(datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc).timestamp())
        self.secret = "fixture-webhook-secret"
        self.config = SePayConfig(
            enabled=True, mode="SANDBOX", bank_code="OCB", account_number="0123456789",
            virtual_account="SBSEPAYX9KA2B7MN4QR", account_name="TEST ACCOUNT", webhook_secret=self.secret,
            event_encryption_key=bytes(range(32)),
        )
        self.payments = SePayPayments(self.path, self.config)

    def tearDown(self):
        self.temp.cleanup()

    def intent(self, reference="ORDER123", amount=100000, expires=None):
        return self.payments.create_intent(reference, amount, expires or self.now + 600)

    def event(self, transaction_id=1001, **overrides):
        payload = {
            "id": transaction_id,
            "gateway": "OCB",
            "transactionDate": "2027-01-01 19:00:00",
            "accountNumber": "0123456789",
            "subAccount": "SBSEPAYX9KA2B7MN4QR",
            "code": "ORDER123",
            "content": "ORDER123",
            "transferType": "in",
            "transferAmount": 100000,
            "referenceCode": "BANK-REF-1001",
        }
        payload.update(overrides)
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        timestamp = str(self.now)
        signature = "sha256=" + hmac.new(
            self.secret.encode(), timestamp.encode() + b"." + raw, hashlib.sha256,
        ).hexdigest()
        return raw, timestamp, signature

    def send(self, transaction_id=1001, **overrides):
        raw, timestamp, signature = self.event(transaction_id, **overrides)
        return self.payments.receive_webhook(raw, timestamp, signature, now=self.now)

    def test_exact_ocb_va_payment_verifies_once_and_persists_encrypted_event(self):
        self.intent()
        result = self.send()
        self.assertEqual((result.http_status, result.success, result.outcome), (200, True, "VERIFIED"))
        self.assertEqual(self.payments.intent("ORDER123")["state"], "PAID")
        self.assertEqual(self.send(), result)
        with closing(sqlite3.connect(self.path)) as db, db:
            row = db.execute(
                "SELECT account_last4,encrypted_payload,payload_sha256 FROM sepay_webhook_events"
            ).fetchone()
        self.assertEqual(row[0], "6789")
        self.assertNotIn(b"0123456789", row[1])
        self.assertNotIn(b"SBSEPAYX9KA2B7MN4QR", row[1])
        self.assertEqual(len(row[2]), 64)

    def test_same_provider_id_with_changed_payload_is_rejected(self):
        self.intent()
        first = self.send(1001)
        changed = self.send(1001, transferAmount=200000)
        self.assertTrue(first.success)
        self.assertEqual((changed.http_status, changed.success, changed.outcome),
                         (409, False, "CONFLICTING_DUPLICATE"))

    def test_only_one_of_two_concurrent_transfers_can_pay_one_intent(self):
        self.intent()
        barrier = threading.Barrier(2)

        def receive(transaction_id):
            raw, timestamp, signature = self.event(transaction_id)
            barrier.wait()
            return self.payments.receive_webhook(raw, timestamp, signature, now=self.now)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(receive, (1001, 1002)))
        self.assertEqual(sum(result.success for result in results), 1)
        self.assertEqual(
            {result.outcome for result in results}, {"VERIFIED", "ALREADY_PAID"},
        )
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sepay_webhook_events").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sepay_payment_intents WHERE state='PAID'").fetchone()[0], 1)

    def test_wrong_bank_account_virtual_account_bank_direction_and_amount_stay_unpaid(self):
        cases = (
            ("ACCOUNT_MISMATCH", {"accountNumber": "9999999999"}),
            ("VA_MISMATCH", {"subAccount": "VA999999"}),
            ("BANK_MISMATCH", {"gateway": "OtherBank"}),
            ("DIRECTION_MISMATCH", {"transferType": "out"}),
            ("AMOUNT_MISMATCH", {"transferAmount": 99999}),
        )
        for index, (expected, payload) in enumerate(cases, 1):
            with self.subTest(expected=expected):
                reference = f"ORD{index:03d}"
                self.intent(reference=reference)
                result = self.send(1000 + index, code=reference, **payload)
                self.assertEqual((result.success, result.outcome), (False, expected))
                self.assertEqual(self.payments.intent(reference)["state"], "PENDING")

    def test_bank_name_must_match_ocb_exactly(self):
        self.intent()
        result = self.send(gateway="NOTOCB")
        self.assertFalse(result.success)
        self.assertEqual("BANK_MISMATCH", result.outcome)
        self.assertEqual(self.payments.intent("ORDER123")["state"], "PENDING")

    def test_future_transaction_time_stays_unpaid(self):
        self.intent()
        result = self.send(transactionDate="2027-01-02 19:00:00")
        self.assertFalse(result.success)
        self.assertEqual("TIME_INVALID", result.outcome)
        self.assertEqual(self.payments.intent("ORDER123")["state"], "PENDING")

    def test_database_failure_leaves_intent_pending_and_provider_retry_can_commit(self):
        self.intent()
        raw, timestamp, signature = self.event()
        with patch.object(self.payments, "_connect", side_effect=sqlite3.OperationalError("fixture failure")):
            with self.assertRaises(sqlite3.OperationalError):
                self.payments.receive_webhook(raw, timestamp, signature, now=self.now)
        self.assertEqual(self.payments.intent("ORDER123")["state"], "PENDING")
        retried = self.payments.receive_webhook(raw, timestamp, signature, now=self.now)
        self.assertTrue(retried.success)
        self.assertEqual("VERIFIED", retried.outcome)

    def test_unknown_or_malformed_reference_is_recorded_unmatched_without_guessing(self):
        self.intent()
        unknown = self.send(code="UNKNOWN99")
        malformed = self.send(1002, code="bad reference")
        self.assertEqual(unknown.outcome, "UNMATCHED")
        self.assertEqual(malformed.outcome, "UNMATCHED")
        self.assertFalse(unknown.success or malformed.success)
        self.assertEqual(self.payments.intent("ORDER123")["state"], "PENDING")

    def test_expired_intent_and_late_transfer_remain_review_only(self):
        expiry = self.now - 1
        self.intent(expires=expiry)
        self.assertEqual(self.payments.expire_pending(now=self.now), 1)
        result = self.send()
        self.assertEqual((result.success, result.outcome), (False, "EXPIRED"))
        self.assertEqual(self.payments.intent("ORDER123")["state"], "EXPIRED")

    def test_signature_and_timestamp_fail_closed(self):
        self.intent()
        raw, timestamp, signature = self.event()
        with self.assertRaises(InvalidWebhook):
            self.payments.receive_webhook(raw, timestamp, "sha256=invalid", now=self.now)
        with self.assertRaises(InvalidWebhook):
            self.payments.receive_webhook(raw, str(self.now - 301), signature, now=self.now)
        with self.assertRaises(InvalidWebhook):
            self.payments.receive_webhook(raw, timestamp, signature, now=self.now + 301)
        self.assertEqual(self.payments.intent("ORDER123")["state"], "PENDING")

    def test_empty_secret_or_live_mode_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "configuration is incomplete"):
            SePayPayments(self.path, SePayConfig(
                enabled=True, mode="SANDBOX", bank_code="OCB", account_number="0123456789",
                virtual_account="SBSEPAYX9KA2B7MN4QR", account_name="TEST ACCOUNT", webhook_secret="",
                event_encryption_key=bytes(range(32)),
            ))
        with self.assertRaisesRegex(ValueError, "configuration is incomplete"):
            SePayPayments(self.path, SePayConfig(
                enabled=True, mode="LIVE_VERIFIED", bank_code="OCB", account_number="0123456789",
                virtual_account="SBSEPAYX9KA2B7MN4QR", account_name="TEST ACCOUNT", webhook_secret=self.secret,
                event_encryption_key=bytes(range(32)),
            ))

    def test_reusing_payment_reference_with_changed_terms_is_rejected(self):
        self.intent()
        with self.assertRaisesRegex(ValueError, "different checkout terms"):
            self.payments.create_intent("ORDER123", 100001, self.now + 600)

    def test_sepay_configuration_defaults_to_disabled_mock_and_masks_account_values(self):
        config = SePayConfig(enabled=True, mode="SANDBOX", bank_code="OCB",
                             account_number="0123456789", virtual_account="SBSEPAYX9KA2B7MN4QR",
                             account_name="PRIVATE NAME", webhook_secret="PRIVATE SECRET",
                             event_encryption_key=bytes(range(32)))
        status = config.safe_status()
        self.assertEqual(status["mode"], "SANDBOX")
        self.assertEqual(status["account_last4"], "6789")
        self.assertEqual(status["virtual_account_last4"], "N4QR")
        self.assertNotIn("PRIVATE NAME", repr(config))
        self.assertNotIn("PRIVATE SECRET", repr(config))


if __name__ == "__main__":
    unittest.main()
