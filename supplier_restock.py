"""Opt-in restock notifications for the CanBoSo catalog."""
import re
from contextlib import closing

from restock import Restock


class SupplierRestock(Restock):
    def __init__(self, shop, *, checkout=False):
        self.checkout = checkout
        super().__init__(shop)

    def sql(self, statement):
        statement = re.sub(r"\brestock_", "supplier_restock_", statement)
        statement = re.sub(r"\bproducts\b", "canboso_products", statement)
        statement = statement.replace("products_restock", "canboso_products_restock")
        return statement.replace(
            "WHEN NEW.stock > OLD.stock", "WHEN NEW.active=1 AND NEW.stock > OLD.stock"
        )

    def format_event(self, event):
        with closing(self.shop.connect()) as db:
            product = db.execute(
                "SELECT sku, kind FROM canboso_products WHERE id=?", (event["product"],)
            ).fetchone()
        retail = self.shop.pricing.resolve(event["cost"], product["sku"], product["kind"])
        action = f"/buy {event['product']} 1" if self.checkout else "/catalog"
        return (
            f"#{event['id']} · {event['name'][:120]}\n"
            f"Thêm {event['added']} · Còn {event['stock']} · {retail:,} đ\n"
            f"{event['occurred_at']} UTC · {action}"
        )
