from pathlib import Path
import tempfile
import unittest

from admin_directory import AdminDirectory
from care import CustomerCare
from shop import Shop


class AdminDirectoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.shop.seed()
        self.care = CustomerCare(self.shop)
        self.directory = AdminDirectory(self.shop)

    def test_customer_list_is_paginated_and_reports_order_and_ticket_counts(self):
        for owner in (101, 102, 103, 104):
            self.care.register(owner)

        order, _ = self.shop.checkout(103, 1, 2)
        self.shop.pay_mock(103, order)
        self.care.create(103, "Open warranty report", order)
        self.care.create(103, "Another support request")
        self.shop.checkout(103, 1, 1)

        first = self.directory.list_customers(page=1, page_size=2)
        second = self.directory.list_customers(page=2, page_size=2)

        self.assertEqual(first["total"], 4)
        self.assertEqual([row["owner"] for row in first["items"]], [104, 103])
        self.assertEqual([row["owner"] for row in second["items"]], [102, 101])
        customer = next(row for row in first["items"] if row["owner"] == 103)
        self.assertEqual(customer["order_count"], 2)
        self.assertEqual(customer["open_ticket_count"], 2)

    def test_numeric_owner_prefix_search_and_exact_detail_are_scoped(self):
        self.care.register(1201)
        self.care.register(1202)
        self.care.register(2201)

        prefix = self.directory.list_customers(owner_search="12")
        exact = self.directory.list_customers(owner_search=2201)

        self.assertEqual(prefix["total"], 2)
        self.assertEqual({row["owner"] for row in prefix["items"]}, {1201, 1202})
        self.assertEqual([row["owner"] for row in exact["items"]], [2201])
        self.assertIsNone(self.directory.customer_detail(9999))

    def test_customer_detail_contains_only_owned_recent_orders_and_tickets(self):
        owner, other = 31, 32
        self.care.register(owner)
        self.care.register(other)
        owned_order, _ = self.shop.checkout(owner, 1, 1)
        self.shop.pay_mock(owner, owned_order)
        other_order, _ = self.shop.checkout(other, 1, 1)
        self.shop.pay_mock(other, other_order)
        owned_ticket = self.care.create(owner, "Owner issue", owned_order)
        self.care.create(other, "Other issue", other_order)

        detail = self.directory.customer_detail(owner)

        self.assertEqual(detail["customer"]["owner"], owner)
        self.assertEqual([row["order_id"] for row in detail["orders"]], [owned_order])
        self.assertEqual([row["ticket_id"] for row in detail["tickets"]], [owned_ticket])
        self.assertTrue(detail["orders"][0]["delivered"])
        self.assertNotIn("delivery", detail["orders"][0])
        self.assertNotIn(other_order, {row["order_id"] for row in detail["orders"]})

    def test_paging_is_clamped_and_search_filters_are_validated(self):
        self.care.register(51)
        self.care.register(52)

        clamped = self.directory.list_customers(page=999999, page_size=1000)
        self.assertEqual(clamped["page"], 1)
        self.assertEqual(clamped["page_size"], 100)
        self.assertEqual(self.directory.list_customers(page=-5, page_size=0)["page"], 1)
        self.assertEqual(self.directory.list_customers(page=-5, page_size=0)["page_size"], 1)

        for invalid in ("12%", "+12", "１２", "0", "9223372036854775808", -1):
            with self.subTest(owner_search=invalid), self.assertRaises(ValueError):
                self.directory.list_customers(owner_search=invalid)
        for invalid in (0, "abc", True):
            with self.subTest(owner=invalid), self.assertRaises(ValueError):
                self.directory.customer_detail(invalid)

    def test_empty_directory_does_not_create_tables_or_fail(self):
        bare_shop = Shop(Path(self.shop.path).with_name("bare.sqlite"))
        bare = AdminDirectory(bare_shop)

        self.assertEqual(bare.list_customers()["items"], [])
        self.assertIsNone(bare.customer_detail(1))


if __name__ == "__main__":
    unittest.main()
