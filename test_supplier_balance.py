import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from shop import Shop
from supplier import SupplierBalance
from supplier_balance import SupplierBalanceBook


class SupplierBalanceBookTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.shop = Shop(Path(self.temp.name) / "balance.sqlite")
        self.now = 1_800_000_000
        self.book = SupplierBalanceBook(self.shop, clock=lambda: self.now, freshness_seconds=300)

    def test_missing_and_stale_balance_are_unknown_not_zero(self):
        self.assertEqual(self.book.assess(100, "VND").status, "UNKNOWN")
        self.book.record_manual(Decimal("500"), "VND", 99, "owner checked mock wallet")
        self.now += 301
        result = self.book.assess(100, "VND")
        self.assertEqual(result.status, "UNKNOWN")
        self.assertEqual(result.amount, Decimal("500"))

    def test_fresh_confirmed_insufficient_balance_is_distinct_from_unknown(self):
        self.book.record_manual(Decimal("99"), "VND", 99, "mock provider balance")
        result = self.book.assess(100, "VND")
        self.assertEqual(result.status, "INSUFFICIENT")
        self.assertEqual(result.low, None)

    def test_owner_threshold_and_balance_currency_are_reported_without_conversion(self):
        self.book.set_threshold(Decimal("10"), "USD", 99)
        self.book.record_buyer_key(SupplierBalance(
            "USD", Decimal("9.5"), datetime.fromtimestamp(self.now, timezone.utc)
        ))
        result = self.book.assess(1, "USD")
        self.assertEqual((result.status, result.currency, result.low), ("SUFFICIENT", "USD", True))
        mismatch = self.book.assess(1, "VND")
        self.assertEqual(mismatch.status, "UNKNOWN")
        self.assertEqual(mismatch.currency, "USD")

    def test_manual_balance_requires_owner_and_evidence(self):
        with self.assertRaises(ValueError):
            self.book.record_manual(1, "VND", None, "fixture")
        with self.assertRaises(ValueError):
            self.book.record_manual(1, "VND", 99, " ")


if __name__ == "__main__":
    unittest.main()
