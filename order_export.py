"""Show owned order summaries and export them as an Excel-compatible UTF-8 CSV."""
import csv
import io
from contextlib import closing
from secrets import token_hex

from bot_locale import PAYMENT_STATES, tr


MIN_EXPORT_ORDERS = 11
MAX_EXPORT_ORDERS = 10000
STARS_MODES = ("STARS_TEST", "LIVE_PURCHASE")

MOCK_ORDERS = """
    SELECT o.id, o.product, o.qty, o.total AS amount,
           CASE WHEN o.delivery IS NOT NULL THEN 'MOCK_DELIVERED'
                WHEN p.order_id IS NOT NULL THEN 'MOCK_PAID' ELSE 'PENDING' END AS state
    FROM orders o LEFT JOIN mock_payments p ON p.order_id=o.id
"""
STARS_ORDERS = """
    SELECT o.id, o.product, o.qty, i.amount,
           COALESCE('REFUND_' || r.state,j.state,'WAITING_PAYMENT') AS state
    FROM orders o JOIN stars_invoices i ON i.order_id=o.id
    LEFT JOIN stars_jobs j ON j.order_id=o.id
    LEFT JOIN stars_refunds r ON r.order_id=o.id
"""
ORDER_STATES = {
    **PAYMENT_STATES,
    "MOCK_DELIVERED": ("Đã giao thử", "Test delivery complete"),
    "MOCK_PAID": ("Đã xác nhận thử", "Test payment confirmed"),
    "PENDING": ("Chờ xác nhận", "Awaiting confirmation"),
}


def history_footer(shop, owner, page, locale, *, stars=False, checkout=True, has_orders):
    lines = [f"{tr(locale, 'Trang', 'Page')} {page} · /orders {page + 1}"]
    if has_orders:
        lines.append(tr(locale, "Xem chi tiết: /order <mã đơn>", "View details: /order <order ID>"))
    if checkout:
        source = ("orders o JOIN stars_invoices i ON i.order_id=o.id" if stars else "orders o")
        with closing(shop.connect()) as db:
            eligible = db.execute(
                f"SELECT 1 FROM {source} WHERE o.owner=? LIMIT 1 OFFSET ?",
                (owner, MIN_EXPORT_ORDERS - 1),
            ).fetchone()
        if eligible:
            lines.append(tr(locale, "Tải lịch sử CSV: /orders_export", "Download CSV history: /orders_export"))
    return "\n".join(lines)


def order_detail(shop, owner, order_id, mode, locale):
    stars = mode in STARS_MODES
    query = STARS_ORDERS if stars else MOCK_ORDERS
    with closing(shop.connect()) as db:
        row = db.execute(query + "WHERE o.owner=? AND o.id=?", (owner, order_id)).fetchone()
        catalog = None
        if row is not None and mode == "LIVE_PURCHASE":
            catalog = db.execute(
                "SELECT catalog_id FROM supplier_quotes WHERE order_id=?", (order_id,),
            ).fetchone()
    if row is None:
        raise ValueError("Không tìm thấy đơn hàng.")
    product = catalog["catalog_id"] if catalog else row["product"]
    currency = "XTR" if stars else "VND"
    return "\n".join([
        f"{tr(locale, 'Đơn hàng', 'Order')} {row['id']}",
        f"{tr(locale, 'Mã sản phẩm', 'Product ID')}: {product}",
        f"{tr(locale, 'Số lượng', 'Quantity')}: {row['qty']}",
        f"{tr(locale, 'Số tiền', 'Amount')}: {row['amount']:,} {currency}",
        f"{tr(locale, 'Trạng thái', 'Status')}: {tr(locale, *ORDER_STATES[row['state']])}",
        tr(locale, "Về lịch sử: /orders", "Back to history: /orders"),
    ])


def export_orders(shop, owner, mode, locale="vi"):
    if mode not in ("MOCK", *STARS_MODES):
        raise ValueError("Không có lịch sử thanh toán trong chế độ chỉ xem.")
    stars = mode in STARS_MODES
    query = STARS_ORDERS if stars else MOCK_ORDERS
    with closing(shop.connect()) as db:
        rows = db.execute(
            query + "WHERE o.owner=? ORDER BY o.rowid DESC LIMIT ?", (owner, MAX_EXPORT_ORDERS + 1),
        ).fetchall()
    if len(rows) < MIN_EXPORT_ORDERS:
        raise ValueError("Có thể xuất CSV khi bạn có ít nhất 11 đơn. Xem đơn hiện có bằng /orders.")
    if len(rows) > MAX_EXPORT_ORDERS:
        raise ValueError("Lịch sử vượt giới hạn 10.000 đơn. Dùng /orders để xem theo trang.")
    csv_file = io.StringIO(newline="")
    writer = csv.writer(csv_file)
    writer.writerow(tr(
        locale,
        ("Mã đơn", "Mã sản phẩm", "Số lượng", "Số tiền", "Đơn vị", "Trạng thái"),
        ("Order ID", "Product ID", "Quantity", "Amount", "Currency", "Status"),
    ))
    for order, product, quantity, amount, state in rows:
        writer.writerow((order, product, quantity, amount, "XTR" if stars else "VND", state))
    return csv_file.getvalue().encode("utf-8-sig")


def telegram_csv(chat_id, document):
    boundary = token_hex(24)
    fields = {"chat_id": str(int(chat_id)), "protect_content": "true"}
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields.items()
    ]
    parts.extend([
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="bwd-orders.csv"\r\n'
        'Content-Type: text/csv; charset=utf-8\r\n\r\n'.encode(),
        document, f"\r\n--{boundary}--\r\n".encode(),
    ])
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
