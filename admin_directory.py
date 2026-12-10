"""Read-only, owner-scoped customer directory queries for the admin dashboard."""
from contextlib import closing


DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100
MAX_PAGE_NUMBER = 10**9
MAX_DETAIL_ROWS = 100


def _bounded_integer(value, name, minimum, maximum, *, default=None):
    if value is None and default is not None:
        return default
    if type(value) is int:
        number = value
    elif isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 12:
        number = int(value)
    else:
        raise ValueError(f"{name} must be an integer.")
    return min(max(number, minimum), maximum)


def _owner_search(value):
    if value is None or value == "":
        return None
    if type(value) is int:
        if not 0 < value < 2**63:
            raise ValueError("Owner search must be a positive numeric ID.")
        return str(value)
    if (not isinstance(value, str) or not value.isascii() or not value.isdigit()
            or not 0 < len(value) <= 19 or int(value) >= 2**63 or int(value) <= 0):
        raise ValueError("Owner search must be a positive numeric ID prefix.")
    return value


def _owner_id(value):
    if type(value) is int:
        number = value
    elif isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 19:
        number = int(value)
    else:
        raise ValueError("Owner must be a positive numeric ID.")
    if not 0 < number < 2**63:
        raise ValueError("Owner must be a positive numeric ID.")
    return number


class AdminDirectory:
    """Read customer summaries and recent activity without exposing delivery data."""

    def __init__(self, shop):
        self.shop = shop

    @staticmethod
    def _tables(db):
        return {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}

    def list_customers(self, *, page=1, page_size=DEFAULT_PAGE_SIZE, owner_search=None):
        """Return ``{items,total,page,page_size}``, with owner ID prefix filtering."""
        page = _bounded_integer(page, "page", 1, MAX_PAGE_NUMBER, default=1)
        page_size = _bounded_integer(page_size, "page_size", 1, MAX_PAGE_SIZE,
                                     default=DEFAULT_PAGE_SIZE)
        owner_search = _owner_search(owner_search)
        if owner_search is None:
            where, params = "", ()
        else:
            where, params = "WHERE CAST(c.id AS TEXT) LIKE ?", (owner_search + "%",)

        with closing(self.shop.connect()) as db:
            tables = self._tables(db)
            if "customers" not in tables:
                return {"items": [], "total": 0, "page": 1, "page_size": page_size}

            total = db.execute("SELECT COUNT(*) FROM customers c " + where, params).fetchone()[0]
            last_page = max(1, (total + page_size - 1) // page_size)
            page = min(page, last_page)
            offset = min((page - 1) * page_size, max(0, total - 1)) if total else 0

            order_join = ("LEFT JOIN orders o ON o.owner=c.id" if "orders" in tables else "")
            order_id = "o.id" if "orders" in tables else "NULL"
            ticket_join = ("LEFT JOIN tickets t ON t.owner=c.id" if "tickets" in tables else "")
            ticket_id = "t.id" if "tickets" in tables else "NULL"
            ticket_status = "t.status" if "tickets" in tables else "NULL"
            username_expr = "c.username" if "username" in {
                item[1] for item in db.execute("PRAGMA table_info(customers)")
            } else "NULL"
            rows = db.execute(
                f"SELECT c.id AS owner,c.joined_at,{username_expr} AS username,"
                f"COUNT(DISTINCT {order_id}) AS order_count,"
                f"COUNT(DISTINCT CASE WHEN {ticket_status}='OPEN' THEN {ticket_id} END) AS open_ticket_count "
                f"FROM customers c {order_join} {ticket_join} {where} "
                "GROUP BY c.id,c.joined_at ORDER BY c.joined_at DESC,c.id DESC LIMIT ? OFFSET ?",
                (*params, page_size, offset),
            ).fetchall()
        return {
            "items": [dict(row) for row in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def customer_detail(self, owner, *, order_limit=10, ticket_limit=10):
        """Return one customer's summary and recent records, or ``None`` if absent."""
        owner = _owner_id(owner)
        order_limit = _bounded_integer(order_limit, "order_limit", 1, MAX_DETAIL_ROWS,
                                       default=10)
        ticket_limit = _bounded_integer(ticket_limit, "ticket_limit", 1, MAX_DETAIL_ROWS,
                                        default=10)

        with closing(self.shop.connect()) as db:
            tables = self._tables(db)
            if "customers" not in tables:
                return None
            username_expr = "username" if "username" in {
                item[1] for item in db.execute("PRAGMA table_info(customers)")
            } else "NULL"
            customer = db.execute(
                f"SELECT id AS owner,joined_at,{username_expr} AS username FROM customers WHERE id=?", (owner,)
            ).fetchone()
            if customer is None:
                return None

            orders = []
            if "orders" in tables:
                orders = [dict(row) for row in db.execute(
                    "SELECT o.id AS order_id,o.product,p.name AS product_name,o.qty AS quantity,"
                    "o.total,(o.delivery IS NOT NULL) AS delivered "
                    "FROM orders o LEFT JOIN products p ON p.id=o.product "
                    "WHERE o.owner=? ORDER BY o.rowid DESC LIMIT ?",
                    (owner, order_limit),
                ).fetchall()]

            tickets = []
            if "tickets" in tables:
                rows = db.execute(
                    "SELECT id AS ticket_id,order_id,status,body,resolution FROM tickets "
                    "WHERE owner=? ORDER BY id DESC LIMIT ?", (owner, ticket_limit),
                ).fetchall()
                tickets = [dict(row) for row in rows]

        return {"customer": dict(customer), "orders": orders, "tickets": tickets}
