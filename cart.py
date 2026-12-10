"""Persistent cart shared by local and supplier catalog views."""
from contextlib import closing
from dataclasses import dataclass

from bot_locale import tr
from schema import migrate


@dataclass(frozen=True)
class ProductView:
    name: str
    price: int
    stock: int | None
    checkout: bool = True
    description: str = ""
    duration: str = ""
    warranty_policy: str = ""
    checkout_command: str = ""


class Cart:
    def __init__(self, shop, namespace, product):
        self.shop = shop
        self.namespace = namespace
        self.product = product
        migrate(shop.path, "cart", ((
            """CREATE TABLE cart_items (
                namespace TEXT NOT NULL,
                owner INTEGER NOT NULL,
                product INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 99),
                PRIMARY KEY(namespace,owner,product)
            )""",
        ),))

    def set(self, owner, product, quantity, *, enforce_stock=True):
        if not 0 <= quantity <= 99 or not 0 < product < 2**63:
            raise ValueError("Mã hoặc số lượng không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if quantity == 0:
                db.execute("DELETE FROM cart_items WHERE namespace=? AND owner=? AND product=?",
                           (self.namespace, owner, product))
                return
            if not enforce_stock:
                existing = db.execute(
                    "SELECT quantity FROM cart_items WHERE namespace=? AND owner=? AND product=?",
                    (self.namespace, owner, product),
                ).fetchone()
                if existing is None or quantity >= existing[0]:
                    raise ValueError("Số lượng không hợp lệ.")
            item = self.product(product)
            if enforce_stock and (item is None or item.stock is None or item.stock < quantity):
                raise ValueError("Sản phẩm chưa đủ hàng.")
            exists = db.execute(
                "SELECT COUNT(*), COUNT(CASE WHEN product=? THEN 1 END) FROM cart_items "
                "WHERE namespace=? AND owner=?", (product, self.namespace, owner)
            ).fetchone()
            if exists[0] >= 10 and not exists[1]:
                raise ValueError("Giỏ hàng có tối đa 10 sản phẩm.")
            db.execute("""
                INSERT INTO cart_items VALUES (?,?,?,?)
                ON CONFLICT(namespace,owner,product) DO UPDATE SET quantity=excluded.quantity
            """, (self.namespace, owner, product, quantity))

    def quantity(self, owner, product):
        if not 0 < product < 2**63:
            raise ValueError("Mã sản phẩm không hợp lệ.")
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT quantity FROM cart_items WHERE namespace=? AND owner=? AND product=?",
                (self.namespace, owner, product),
            ).fetchone()
        if row is None:
            raise ValueError("Sản phẩm không có trong giỏ của bạn.")
        return row[0]

    def items(self, owner):
        """Return only the requesting customer's rows in this catalog."""
        with closing(self.shop.connect()) as db:
            rows = db.execute(
                "SELECT product,quantity FROM cart_items WHERE namespace=? AND owner=? ORDER BY product",
                (self.namespace, owner),
            ).fetchall()
        return [(row[0], row[1]) for row in rows]

    def reply(self, owner, args, checkout=True, *, locale="vi"):
        match args:
            case ["/product", product]:
                ident = int(product)
                if not 0 < ident < 2**63:
                    raise ValueError("Mã sản phẩm không hợp lệ.")
                item = self.product(ident)
                if item is None:
                    return tr(locale, "Không tìm thấy sản phẩm.", "Product not found.")
                stock = item.stock if item.stock is not None else tr(locale, "chưa rõ", "unknown")
                details = tr(locale, f"Giá tham khảo {item.price:,} đ · Tồn {stock}",
                             f"Estimated price {item.price:,} VND · Stock {stock}")
                lines = [f"#{ident} · {item.name[:160]}", details]
                if item.description:
                    lines.append(tr(locale, f"Mô tả: {item.description}", f"Description: {item.description}"))
                if item.duration:
                    lines.append(tr(locale, f"Thời hạn: {item.duration}", f"Duration: {item.duration}"))
                if item.warranty_policy:
                    lines.append(tr(locale, f"Bảo hành: {item.warranty_policy}",
                                    f"Warranty: {item.warranty_policy}"))
                if not checkout:
                    action = tr(locale, "Danh mục chỉ xem.", "This catalog is read-only.")
                elif not item.checkout:
                    action = (tr(locale, f"Mua slot bằng: {item.checkout_command}",
                                 f"Order this slot with: {item.checkout_command}")
                              if item.checkout_command else
                              tr(locale, "Sản phẩm chưa hỗ trợ mua tự động.",
                                 "This product does not support automatic purchase."))
                elif item.stock is None or item.stock < 1:
                    action = tr(locale, "Sản phẩm hiện hết hàng.", "This product is currently out of stock.")
                else:
                    add = tr(locale, "Thêm vào giỏ", "Add to cart")
                    action = f"{add}: /cart_set {ident} 1"
                return "\n".join([*lines, action])
            case ["/cart_set", product, quantity]:
                if not checkout:
                    return tr(locale, "Danh mục đang ở chế độ chỉ xem.", "This catalog is read-only.")
                self.set(owner, int(product), int(quantity))
                return tr(locale, "Đã cập nhật giỏ hàng. Xem bằng /cart.", "Cart updated. View it with /cart.")
            case ["/cart"] | ["Giỏ", "hàng"]:
                with closing(self.shop.connect()) as db:
                    rows = db.execute(
                        "SELECT product,quantity FROM cart_items WHERE namespace=? AND owner=? ORDER BY product",
                        (self.namespace, owner),
                    ).fetchall()
                lines = []
                currency = tr(locale, "đ", "VND")
                unavailable = tr(locale, "Không còn trong danh mục", "Removed from catalog")
                for ident, count in rows:
                    item = self.product(ident)
                    label = item.name[:120] if item else unavailable
                    amount = f" · {item.price * count:,} {currency}" if item else ""
                    lines.append(f"#{ident} · {label} × {count}{amount}")
                if not lines:
                    return tr(locale, "Giỏ hàng trống.", "Your cart is empty.")
                hint = (tr(locale, "Đặt từng sản phẩm: /confirm_cart <mã>.", "Order an item with /confirm_cart <ID>.")
                        if checkout else tr(locale, "Danh mục đang ở chế độ chỉ xem.", "This catalog is read-only."))
                remove = tr(locale, "Xóa: /cart_set <mã> 0", "Remove an item with /cart_set <ID> 0")
                return "\n".join([*lines, hint, *([remove] if checkout else [])])
            case _:
                return None
