"""Show owned order summaries and export them as an Excel-compatible UTF-8 CSV."""
import csv
import io
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from secrets import token_hex

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from bot_locale import PAYMENT_STATES, tr
from brand import BRAND_NAME


MIN_EXPORT_ORDERS = 11
MAX_EXPORT_ORDERS = 10000
MAX_ADMIN_EXPORT_ORDERS = 100000
STARS_MODES = ("STARS_TEST", "LIVE_PURCHASE")
EXPORT_STATUSES = ("PENDING", "PAID", "DELIVERED", "NEEDS_REVIEW", "REFUND_PENDING", "REFUND_REVIEW", "REFUNDED")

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
            lines.append(tr(locale, "Tải lịch sử CSV/XLSX: /orders_export [csv|xlsx]",
                            "Download CSV/XLSX history: /orders_export [csv|xlsx]"))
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


@dataclass(frozen=True)
class ExportFilters:
    date_from: str | None = None
    date_to: str | None = None
    status: str | None = None
    product_id: str | None = None


def export_filters(*, date_from="", date_to="", status="", product_id=""):
    def parse_day(value):
        if not value:
            return None
        try:
            if (not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-"):
                raise ValueError
            return date.fromisoformat(value).isoformat()
        except (TypeError, ValueError) as error:
            raise ValueError("Ngày cần theo định dạng YYYY-MM-DD.") from error

    start, end = parse_day(date_from), parse_day(date_to)
    if start and end and start > end:
        raise ValueError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
    status = status.upper() if status else None
    if status and status not in EXPORT_STATUSES:
        raise ValueError("Trạng thái lọc không hợp lệ.")
    if product_id and (len(product_id) > 128 or any(ord(char) < 32 for char in product_id)):
        raise ValueError("Mã sản phẩm lọc không hợp lệ.")
    return ExportFilters(start, end, status, product_id or None)


def query_export_rows(shop, *, owner=None, mode="ALL", filters=None):
    if mode not in ("ALL", "MOCK", *STARS_MODES):
        raise ValueError("Không có lịch sử thanh toán trong chế độ chỉ xem.")
    filters = filters or ExportFilters()
    results = []
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        mock_enabled = mode in ("ALL", "MOCK")
        stars_enabled = mode == "ALL" or mode in STARS_MODES
        has_stars = "stars_invoices" in tables
        if stars_enabled and mode != "ALL" and not has_stars:
            raise ValueError("Lịch sử Stars chưa được khởi tạo.")
        if mock_enabled:
            where, params = ["1=1"], []
            mock_status = (
                "CASE WHEN o.delivery IS NOT NULL THEN 'DELIVERED' "
                "WHEN m.order_id IS NOT NULL THEN 'PAID' ELSE 'PENDING' END"
            )
            if owner is not None:
                where.append("o.owner=?")
                params.append(owner)
            if mode in ("ALL", "MOCK") and has_stars:
                where.append("NOT EXISTS (SELECT 1 FROM stars_invoices si WHERE si.order_id=o.id)")
            if filters.date_from:
                where.append("COALESCE(o.created_at,m.confirmed_at)>=?")
                params.append(filters.date_from + " 00:00:00")
            if filters.date_to:
                where.append("COALESCE(o.created_at,m.confirmed_at)<=?")
                params.append(filters.date_to + " 23:59:59")
            if filters.product_id:
                where.append("CAST(o.product AS TEXT)=?")
                params.append(filters.product_id)
            if filters.status:
                where.append(f"({mock_status})=?")
                params.append(filters.status)
            rows = db.execute(f"""
                SELECT o.id,o.owner,CAST(o.product AS TEXT),p.name,o.qty,o.total,'VND',
                       CASE WHEN o.delivery IS NOT NULL THEN 'DELIVERED'
                            WHEN m.order_id IS NOT NULL THEN 'PAID' ELSE 'PENDING' END,
                       COALESCE(o.created_at,m.confirmed_at),m.order_id IS NOT NULL
                FROM orders o JOIN products p ON p.id=o.product
                LEFT JOIN mock_payments m ON m.order_id=o.id
                WHERE {' AND '.join(where)} ORDER BY o.rowid DESC LIMIT ?
            """, (*params, MAX_ADMIN_EXPORT_ORDERS + 1)).fetchall()
            results.extend(tuple(row) for row in rows)

        if stars_enabled and has_stars:
            supplier_join = "LEFT JOIN supplier_quotes q ON q.order_id=o.id" if "supplier_quotes" in tables else ""
            product_id = "COALESCE(q.catalog_id,CAST(o.product AS TEXT))" if "supplier_quotes" in tables else "CAST(o.product AS TEXT)"
            supplier_state = "s.state" if "supplier_jobs" in tables else "NULL"
            supplier_join += " LEFT JOIN supplier_jobs s ON s.order_id=o.id" if "supplier_jobs" in tables else ""
            stars_status = (
                "CASE WHEN r.state='REFUNDED' THEN 'REFUNDED' "
                "WHEN r.state='NEEDS_REVIEW' THEN 'REFUND_REVIEW' "
                "WHEN r.state='REQUESTING' THEN 'REFUND_PENDING' "
                f"WHEN j.state='NEEDS_REVIEW' OR {supplier_state}='NEEDS_REVIEW' THEN 'NEEDS_REVIEW' "
                "WHEN j.state='SENT' THEN 'DELIVERED' "
                "WHEN i.charge_id IS NOT NULL THEN 'PAID' ELSE 'PENDING' END"
            )
            where, params = ["1=1"], []
            if owner is not None:
                where.append("o.owner=?")
                params.append(owner)
            if filters.date_from:
                where.append("COALESCE(o.created_at,i.paid_at)>=?")
                params.append(filters.date_from + " 00:00:00")
            if filters.date_to:
                where.append("COALESCE(o.created_at,i.paid_at)<=?")
                params.append(filters.date_to + " 23:59:59")
            if filters.product_id:
                where.append(f"({product_id}=? OR CAST(o.product AS TEXT)=?)")
                params.extend((filters.product_id, filters.product_id))
            if filters.status:
                where.append(f"({stars_status})=?")
                params.append(filters.status)
            rows = db.execute(f"""
                SELECT o.id,o.owner,{product_id},p.name,o.qty,i.amount,'XTR',
                       {stars_status},
                       COALESCE(o.created_at,i.paid_at),
                       i.charge_id IS NOT NULL AND r.order_id IS NULL
                FROM orders o JOIN products p ON p.id=o.product
                JOIN stars_invoices i ON i.order_id=o.id
                LEFT JOIN stars_jobs j ON j.order_id=o.id
                LEFT JOIN stars_refunds r ON r.order_id=o.id {supplier_join}
                WHERE {' AND '.join(where)} ORDER BY o.rowid DESC LIMIT ?
            """, (*params, MAX_ADMIN_EXPORT_ORDERS + 1)).fetchall()
            results.extend(tuple(row) for row in rows)
    if len(results) > MAX_ADMIN_EXPORT_ORDERS:
        raise ValueError("Có hơn 100.000 đơn phù hợp. Hãy thêm bộ lọc để thu hẹp kết quả.")
    results.sort(key=lambda row: row[8] or "", reverse=True)
    return results


def _require_export_range(rows, *, minimum=MIN_EXPORT_ORDERS, maximum=MAX_EXPORT_ORDERS):
    if len(rows) < minimum:
        raise ValueError("Có thể xuất lịch sử khi bạn có ít nhất 11 đơn. Xem đơn hiện có bằng /orders.")
    if len(rows) > maximum:
        raise ValueError("Lịch sử vượt giới hạn 10.000 đơn. Dùng /orders để xem theo trang.")


def export_orders(shop, owner, mode, locale="vi", *, filters=None):
    rows = query_export_rows(shop, owner=owner, mode=mode, filters=filters)
    _require_export_range(rows)
    stars = mode in STARS_MODES
    csv_file = io.StringIO(newline="")
    writer = csv.writer(csv_file)
    writer.writerow(tr(
        locale,
        ("Mã đơn", "Mã sản phẩm", "Số lượng", "Số tiền", "Đơn vị", "Trạng thái"),
        ("Order ID", "Product ID", "Quantity", "Amount", "Currency", "Status"),
    ))
    for order, _, product, _, quantity, amount, currency, state, _, _paid in rows:
        writer.writerow(tuple(spreadsheet_text(value) for value in
                              (order, product, quantity, amount, currency or ("XTR" if stars else "VND"), state)))
    return csv_file.getvalue().encode("utf-8-sig")


def spreadsheet_text(value):
    """Force untrusted text to remain text in Excel and other spreadsheet apps."""
    text = str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def build_xlsx(rows, locale="vi", *, include_owner=False):
    """Build an XLSX workbook from rows (id, owner, product id/name, qty, amount, currency, state, time)."""
    english = locale == "en"
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary" if english else "Tổng quan"
    orders = workbook.create_sheet("Orders" if english else "Đơn hàng")
    summary["A1"] = f"{BRAND_NAME} · " + ("Revenue summary" if english else "Tổng quan doanh thu")
    summary["A1"].font = Font(bold=True, size=14)
    summary.append([])
    summary.append(["Currency", "Orders", "Revenue"] if english else ["Đơn vị", "Số đơn", "Doanh thu"])

    headers = (["Order ID", "Customer ID", "Product ID", "Product", "Quantity", "Amount",
                "Currency", "Status", "Created at"] if english else
               ["Mã đơn", "Khách hàng", "Mã sản phẩm", "Sản phẩm", "Số lượng", "Số tiền",
                "Đơn vị", "Trạng thái", "Thời gian tạo"])
    if not include_owner:
        headers.remove("Customer ID" if english else "Khách hàng")
    orders.append(headers)
    totals = {}
    for order_id, owner, product_id, product_name, quantity, amount, currency, state, created_at, paid in rows:
        totals[currency] = totals.get(currency, [0, 0])
        totals[currency][0] += 1
        if paid:
            totals[currency][1] += amount
        values = [spreadsheet_text(order_id)]
        if include_owner:
            values.append(int(owner))
        values.extend((
            spreadsheet_text(product_id), spreadsheet_text(product_name), int(quantity), int(amount),
            spreadsheet_text(currency), spreadsheet_text(state),
            datetime.fromisoformat(created_at) if created_at else None,
        ))
        orders.append(values)

    for currency in sorted(totals):
        count, revenue = totals[currency]
        summary.append([spreadsheet_text(currency), count, revenue])
    if not totals:
        summary.append(["", 0, 0])

    for sheet in (summary, orders):
        sheet.freeze_panes = "A2" if sheet is orders else "A4"
        sheet.auto_filter.ref = sheet.dimensions if sheet is orders else "A3:C" + str(sheet.max_row)
        for cell in sheet[1 if sheet is orders else 3]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="5B4B8A")
        for column in sheet.columns:
            letter = get_column_letter(column[0].column)
            width = max((len(str(cell.value)) if cell.value is not None else 0 for cell in column), default=0)
            sheet.column_dimensions[letter].width = min(max(width + 2, 12), 42)
    if orders.max_row > 1:
        date_index = headers.index("Created at" if english else "Thời gian tạo") + 1
        for row in orders.iter_rows(min_row=2, min_col=date_index, max_col=date_index):
            row[0].number_format = "yyyy-mm-dd hh:mm:ss"
        amount_index = headers.index("Amount" if english else "Số tiền") + 1
        for row in orders.iter_rows(min_row=2, min_col=amount_index, max_col=amount_index):
            row[0].number_format = "#,##0"
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_xlsx_orders(shop, owner, mode, locale="vi", *, filters=None):
    rows = query_export_rows(shop, owner=owner, mode=mode, filters=filters)
    _require_export_range(rows)
    return build_xlsx(rows, locale, include_owner=False)


def export_admin_orders(shop, *, filters=None, format_name="xlsx", locale="vi"):
    rows = query_export_rows(shop, mode="ALL", filters=filters)
    if len(rows) > MAX_ADMIN_EXPORT_ORDERS:
        raise ValueError("Có hơn 100.000 đơn phù hợp. Hãy thêm bộ lọc để thu hẹp kết quả.")
    if format_name == "xlsx":
        return build_xlsx(rows, locale, include_owner=True)
    if format_name != "csv":
        raise ValueError("Định dạng chỉ hỗ trợ csv hoặc xlsx.")
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("Order ID", "Customer ID", "Product ID", "Product", "Quantity", "Amount",
                     "Currency", "Status", "Created at"))
    for order_id, owner, product_id, name, quantity, amount, currency, status, created, _paid in rows:
        writer.writerow((spreadsheet_text(order_id), owner, spreadsheet_text(product_id),
                         spreadsheet_text(name), quantity, amount, spreadsheet_text(currency),
                         spreadsheet_text(status), spreadsheet_text(created or "")))
    return output.getvalue().encode("utf-8-sig")


def telegram_csv(chat_id, document):
    return telegram_document(chat_id, document, "lhbapppremiumai-orders.csv", "text/csv; charset=utf-8")


def telegram_xlsx(chat_id, document):
    return telegram_document(
        chat_id, document, "lhbapppremiumai-orders.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def telegram_document(chat_id, document, filename, mime_type):
    boundary = token_hex(24)
    fields = {"chat_id": str(int(chat_id)), "protect_content": "true"}
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields.items()
    ]
    parts.extend([
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{filename}"\r\n'
        f'Content-Type: {mime_type}\r\n\r\n'.encode(),
        document, f"\r\n--{boundary}--\r\n".encode(),
    ])
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
