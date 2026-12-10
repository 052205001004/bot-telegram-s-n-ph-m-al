"""Immutable product-cost snapshots captured when orders are created."""

from schema import migrate


class OrderCostSnapshots:
    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "order_cost_snapshots", ((
            """CREATE TABLE order_cost_snapshots (
                order_id TEXT PRIMARY KEY REFERENCES orders(id),
                unit_cost INTEGER NOT NULL CHECK(unit_cost >= 0),
                quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 99),
                total_cost INTEGER NOT NULL CHECK(total_cost >= 0),
                captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TRIGGER order_cost_capture AFTER INSERT ON orders
                BEGIN
                    INSERT OR IGNORE INTO order_cost_snapshots
                        (order_id,unit_cost,quantity,total_cost)
                    SELECT NEW.id,p.cost,NEW.qty,p.cost*NEW.qty
                    FROM products p WHERE p.id=NEW.product;
                END""",
        ),))
