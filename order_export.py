"""Export owned order history as an Excel-compatible UTF-8 CSV."""
import csv
import io
from contextlib import closing
from secrets import token_hex


def export_orders(shop, owner, mode):
    with closing(shop.connect()) as db:
        stars = mode in ("STARS_TEST", "LIVE_PURCHASE")
        if stars:
            rows = db.execute("""
                SELECT o.id,o.product,o.qty,i.amount,
                       COALESCE('REFUND_' || r.state,j.state,'WAITING_PAYMENT') AS state
                FROM orders o JOIN stars_invoices i ON i.order_id=o.id
                LEFT JOIN stars_jobs j ON j.order_id=o.id
                LEFT JOIN stars_refunds r ON r.order_id=o.id
                WHERE o.owner=? ORDER BY o.rowid DESC LIMIT 10001
            """, (owner,)).fetchall()
        elif mode == "MOCK":
            rows = db.execute("""
                SELECT o.id,o.product,o.qty,o.total,
                    CASE WHEN o.delivery IS NOT NULL THEN 'MOCK_DELIVERED'
                         WHEN p.order_id IS NOT NULL THEN 'MOCK_PAID' ELSE 'PENDING' END AS state
                FROM orders o LEFT JOIN mock_payments p ON p.order_id=o.id
                WHERE o.owner=? ORDER BY o.rowid DESC LIMIT 10001
            """, (owner,)).fetchall()
        else:
            raise ValueError("Không có lịch sử thanh toán trong chế độ chỉ xem.")
    if len(rows) > 10000:
        raise ValueError("Lịch sử vượt giới hạn 10.000 đơn. Dùng /orders để xem theo trang.")
    csv_file = io.StringIO(newline="")
    writer = csv.writer(csv_file)
    writer.writerow(("Mã đơn", "Mã sản phẩm", "Số lượng", "Số tiền", "Đơn vị", "Trạng thái"))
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
