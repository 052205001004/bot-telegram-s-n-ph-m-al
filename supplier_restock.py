"""Opt-in restock notifications for the CanBoSo catalog."""
import re
from contextlib import closing

from restock import Restock, render_event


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

    def format_event(self, event, locale="vi"):
        with closing(self.shop.connect()) as db:
            product = db.execute(
                "SELECT p.sku,p.kind,a.category_id FROM canboso_products p "
                "LEFT JOIN product_category_assignments a "
                "ON a.catalog='CANBOSO' AND a.product_key=p.sku WHERE p.id=?",
                (event["product"],),
            ).fetchone()
        retail = self.shop.pricing.resolve(
            event["cost"], product["sku"], product["kind"],
            category_id=product["category_id"],
        )
        action = f"/buy {event['product']} 1" if self.checkout else "/catalog"
        return render_event(event, retail, action, locale)
