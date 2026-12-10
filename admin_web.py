"""Loopback-only administration for the local BWD database."""
import base64
import hmac
import os
import secrets
from contextlib import closing
from datetime import datetime, timedelta, timezone
from email import policy
from html import escape
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from email.parser import BytesParser
from time import time
from urllib.parse import parse_qs, quote, unquote, urlsplit
from urllib.parse import urlencode

from admin_directory import AdminDirectory
from admin_settings import runtime_settings_snapshot
from care import CustomerCare
from shop import Shop
from product_admin import ProductAdmin
from product_categories import ProductCategories
from product_details import ProductDetails
from restock import Restock
from reseller import Resellers
from telegram_admin import TelegramAdmin
from supplier_health import SupplierHealth
from order_export import export_admin_orders, export_filters, query_export_rows


def ticket_rows(shop):
    with closing(shop.connect()) as db:
        return db.execute(
            "SELECT t.id,t.owner,t.order_id,t.body,t.status,w.status AS warranty_status,"
            "w.eligibility,w.expires_at,w.assigned_admin,w.supplier_reference "
            "FROM tickets t LEFT JOIN warranty_cases w ON w.ticket_id=t.id "
            "ORDER BY t.id DESC LIMIT 100"
        ).fetchall()


def close_ticket(shop, ticket_id):
    with closing(shop.connect()) as db, db:
        return bool(db.execute(
            "UPDATE tickets SET status='CLOSED' WHERE id=?", (ticket_id,)
        ).rowcount)


def parse_inventory_upload(content_type, body):
    message = BytesParser(policy=policy.default).parsebytes(
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("ascii") + body
    )
    if not message.is_multipart():
        raise ValueError("Form tải tệp không hợp lệ.")
    fields, upload = {}, None
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        payload = part.get_payload(decode=True) or b""
        if name == "file":
            if upload is not None:
                raise ValueError("Chỉ tải lên một tệp mỗi lần.")
            upload = (part.get_filename() or "", part.get_content_type(), payload)
        elif name in ("csrf", "product", "codes", "expires_at", "ticket", "evidence") and name not in fields:
            if name == "codes":
                fields[name] = [payload.decode("utf-8")]
            else:
                fields[name] = [payload.decode("utf-8")]
        else:
            raise ValueError("Form tải tệp chứa trường không hợp lệ.")
    return fields, upload


def order_overview(db, tables, *, limit=50, offset=0):
    has_stars = {"stars_invoices", "stars_jobs", "stars_refunds"} <= tables
    joins = ""
    fields = "NULL AS xtr, NULL AS job, NULL AS refund, NULL AS supplier"
    if has_stars:
        joins = (
            " LEFT JOIN stars_invoices i ON i.order_id=o.id"
            " LEFT JOIN stars_jobs j ON j.order_id=o.id"
            " LEFT JOIN stars_refunds r ON r.order_id=o.id"
        )
        fields = "i.amount AS xtr,j.state AS job,r.state AS refund,NULL AS supplier"
        if "supplier_jobs" in tables:
            joins += " LEFT JOIN supplier_jobs s ON s.order_id=o.id"
            fields = fields.replace("NULL AS supplier", "s.state AS supplier")
    rows = db.execute(
        "SELECT o.id,o.qty,o.total,p.name,m.amount AS mock_paid,"
        "o.delivery IS NOT NULL AS mock_delivered," + fields +
        " FROM orders o JOIN products p ON p.id=o.product"
        " LEFT JOIN mock_payments m ON m.order_id=o.id" + joins +
        " ORDER BY o.rowid DESC LIMIT ? OFFSET ?", (limit, offset)
    ).fetchall()
    result = []
    for row in rows:
        if row["refund"]:
            status = "Hoàn tiền: " + row["refund"]
        elif row["supplier"] in ("NEEDS_REVIEW", "PURCHASING") and row["job"] == "QUEUED":
            status = "Nhà cung cấp: " + row["supplier"]
        elif row["job"]:
            status = "Giao Stars: " + row["job"]
        elif row["xtr"] is not None:
            status = "Chờ thanh toán Stars"
        elif row["mock_delivered"]:
            status = "Đã giao giả lập"
        elif row["mock_paid"] is not None:
            status = "Đã xác nhận giả lập"
        else:
            status = "Chờ xác nhận"
        amount = f"{row['xtr']:,} XTR" if row["xtr"] is not None else f"{row['total']:,} đ"
        result.append(
            f"<tr><td><a href='/orders/{quote(row['id'], safe='')}'>{escape(row['id'])}</a></td>"
            f"<td>{escape(row['name'])}</td>"
            f"<td>{row['qty']}</td><td>{amount}</td><td>{escape(status)}</td></tr>"
        )
    return "".join(result)


def order_detail_page(shop, order_id):
    if not isinstance(order_id, str) or not 1 <= len(order_id) <= 128 \
            or any(ord(character) < 33 for character in order_id):
        return admin_page("Đơn hàng", "<p>Mã đơn không hợp lệ.</p>")
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        row = db.execute("""
            SELECT o.id,o.owner,o.qty,o.total,p.name,o.delivery IS NOT NULL AS delivered,
                   EXISTS(SELECT 1 FROM mock_payments m WHERE m.order_id=o.id) AS mock_paid
            FROM orders o JOIN products p ON p.id=o.product WHERE o.id=?
        """, (order_id,)).fetchone()
        if row is None:
            return admin_page("Đơn hàng", "<p>Không tìm thấy đơn.</p>")
        stars = None
        refund = None
        supplier = None
        if "stars_invoices" in tables:
            stars = db.execute("SELECT amount,charge_id,paid_at FROM stars_invoices WHERE order_id=?",
                               (order_id,)).fetchone()
        if "stars_refunds" in tables:
            refund = db.execute("SELECT state FROM stars_refunds WHERE order_id=?", (order_id,)).fetchone()
        if "supplier_jobs" in tables:
            supplier = db.execute("SELECT state FROM supplier_jobs WHERE order_id=?", (order_id,)).fetchone()
    refund_labels = {
        "REFUNDED": "Đã hoàn",
        "NEEDS_REVIEW": "Hoàn cần đối soát",
        "REQUESTING": "Đang hoàn tiền",
    }
    refund_status = (refund_labels.get(refund["state"], "Hoàn tiền: " + refund["state"])
                     if refund else None)
    payment = (refund_status if refund_status else
               "Đã thanh toán Stars" if stars and stars["charge_id"] else
               "Chờ thanh toán Stars" if stars else
               "Đã xác nhận giả lập" if row["mock_paid"] else "Chưa xác nhận")
    state = ("Đã giao" if row["delivered"] else
             "Nhà cung cấp: " + supplier["state"] if supplier else "Chưa giao")
    details = report_table(
        "Chi tiết đơn (không hiển thị nội dung giao)",
        ("Mã đơn", "Khách", "Sản phẩm", "Số lượng", "Tổng VND", "Thanh toán", "Giao hàng"),
        [(row["id"], row["owner"], row["name"], row["qty"], f"{row['total']:,}", payment, state)], "",
    )
    return admin_page("Đơn hàng", details + f'<p><a href="/orders">Danh sách đơn</a></p>')


def orders_page(shop, page=1, *, page_size=50, filters=None):
    page = max(1, min(int(page), 10**9))
    rows = query_export_rows(shop, mode="ALL", filters=filters)
    total = len(rows)
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, pages)
    page_rows = rows[(page - 1) * page_size:page * page_size]
    labels = {
        "PENDING": "Chờ thanh toán", "PAID": "Đã thanh toán", "DELIVERED": "Đã giao",
        "NEEDS_REVIEW": "Chờ đối soát", "REFUND_PENDING": "Đang hoàn tiền",
        "REFUND_REVIEW": "Hoàn tiền chờ đối soát", "REFUNDED": "Đã hoàn tiền",
    }
    body_rows = "".join(
        f"<tr><td><a href='/orders/{quote(row[0], safe='')}'>{escape(row[0])}</a></td>"
        f"<td>{escape(row[3])}</td><td>{row[4]}</td><td>{row[5]:,} {row[6]}</td>"
        f"<td>{labels.get(row[7], escape(row[7]))}</td><td>{escape(row[8] or '')}</td></tr>"
        for row in page_rows
    )
    filters = filters or export_filters()
    query_values = {key: value for key, value in (
        ("date_from", filters.date_from), ("date_to", filters.date_to),
        ("status", filters.status), ("product_id", filters.product_id),
    ) if value}
    query_string = urlencode(query_values)
    query_suffix = "&" + query_string if query_string else ""
    export_links = " ".join(
        f'<a href="/orders/export?format={format_name}{query_suffix}">{format_name.upper()}</a>'
        for format_name in ("csv", "xlsx")
    )
    form = f"""<form method="get" action="/orders">
<label>Từ ngày <input type="date" name="date_from" value="{escape(filters.date_from or '', quote=True)}"></label>
<label>Đến ngày <input type="date" name="date_to" value="{escape(filters.date_to or '', quote=True)}"></label>
<label>Trạng thái <select name="status"><option value="">Tất cả</option>"""
    for status, label in labels.items():
        selected = " selected" if filters.status == status else ""
        form += f'<option value="{status}"{selected}>{label}</option>'
    form += (f"""</select></label><label>Mã sản phẩm <input name="product_id" maxlength="128"
value="{escape(filters.product_id or '', quote=True)}"></label><button>Lọc</button></form>
<p>Xuất kết quả: {export_links}</p>""")
    links = []
    if page > 1:
        links.append(f'<a href="/orders?page={page - 1}{query_suffix}">Trang trước</a>')
    if page < pages:
        links.append(f'<a href="/orders?page={page + 1}{query_suffix}">Trang sau</a>')
    contents = ("<p>Chi tiết chỉ có trạng thái; nội dung giao và mã thanh toán không hiển thị.</p>"
                + form +
                "<table><thead><tr><th>Mã đơn</th><th>Sản phẩm</th><th>SL</th><th>Giá trị</th>"
                f"<th>Trạng thái</th><th>Tạo lúc (UTC)</th></tr></thead><tbody>{body_rows}</tbody></table>"
                f"<p>Trang {page}/{pages} · {total} đơn {' · '.join(links)}</p>")
    return admin_page("Đơn hàng", contents)


def payments_page(shop, page=1, *, page_size=50, filters=None, csrf=""):
    page = max(1, min(int(page), 10**9))
    page_size = max(1, min(int(page_size), 100))
    filters = filters if isinstance(filters, dict) else {}
    date_from = str(filters.get("date_from", ""))[:10]
    date_to = str(filters.get("date_to", ""))[:10]
    if date_from:
        datetime.strptime(date_from, "%Y-%m-%d")
    if date_to:
        datetime.strptime(date_to, "%Y-%m-%d")
    if date_from and date_to and date_from > date_to:
        raise ValueError("Ngày bắt đầu phải không muộn hơn ngày kết thúc.")
    owner = str(filters.get("owner", ""))[:20]
    if owner and not (owner.lstrip("-").isdigit() and len(owner.lstrip("-")) <= 19):
        raise ValueError("Mã khách phải là số.")
    search = str(filters.get("search", ""))[:100].strip()
    status = str(filters.get("status", ""))[:64]
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        db.execute("BEGIN")
        sources = []
        if "mock_payments" in tables:
            sources.append("""
                SELECT m.confirmed_at AS occurred,o.id AS order_id,o.owner,p.name AS product,
                       m.amount,'VND' AS currency,'Đã xác nhận giả lập' AS status
                FROM mock_payments m JOIN orders o ON o.id=m.order_id
                JOIN products p ON p.id=o.product
            """)
        if "stars_invoices" in tables:
            refund_join = "LEFT JOIN stars_refunds r ON r.order_id=i.order_id" if "stars_refunds" in tables else ""
            refund_field = "r.state" if "stars_refunds" in tables else "NULL"
            sources.append(f"""
                SELECT i.paid_at AS occurred,o.id AS order_id,o.owner,p.name AS product,
                       i.amount,'XTR' AS currency,
                       CASE WHEN {refund_field}='REFUNDED' THEN 'Đã hoàn'
                            WHEN {refund_field}='NEEDS_REVIEW' THEN 'Hoàn cần đối soát'
                            WHEN {refund_field}='REQUESTING' THEN 'Đang hoàn tiền'
                            WHEN i.charge_id IS NOT NULL THEN 'Đã thanh toán'
                            ELSE 'Chờ thanh toán' END AS status
                FROM stars_invoices i JOIN orders o ON o.id=i.order_id
                JOIN products p ON p.id=o.product {refund_join}
            """)
        union = " UNION ALL ".join(sources)
        clauses, parameters = [], []
        if date_from:
            clauses.append("substr(occurred,1,10)>=?")
            parameters.append(date_from)
        if date_to:
            clauses.append("substr(occurred,1,10)<=?")
            parameters.append(date_to)
        if owner:
            clauses.append("CAST(owner AS TEXT)=?")
            parameters.append(owner)
        if status:
            clauses.append("status=?")
            parameters.append(status)
        if search:
            clauses.append("(CAST(order_id AS TEXT) LIKE ? OR product LIKE ?)")
            parameters.extend((f"%{search}%", f"%{search}%"))
        filter_sql = " WHERE " + " AND ".join(clauses) if clauses else ""
        total = (db.execute(f"SELECT COUNT(*) FROM ({union}) AS payment_rows{filter_sql}", parameters).fetchone()[0]
                 if union else 0)
        pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, pages)
        if union:
            items = db.execute(f"""
                SELECT occurred,order_id,owner,product,amount,currency,status
                FROM ({union}) AS payment_rows {filter_sql}
                ORDER BY occurred IS NULL,occurred DESC,order_id DESC,currency ASC
                LIMIT ? OFFSET ?
            """, (*parameters, page_size, (page - 1) * page_size)).fetchall()
        else:
            items = []
        ledger_items, ledger_count, ledger_totals = [], 0, {}
        if "financial_events" in tables:
            ledger_clauses, ledger_parameters = [], []
            if date_from:
                ledger_clauses.append("substr(f.created_at,1,10)>=?")
                ledger_parameters.append(date_from)
            if date_to:
                ledger_clauses.append("substr(f.created_at,1,10)<=?")
                ledger_parameters.append(date_to)
            if owner:
                ledger_clauses.append("CAST(o.owner AS TEXT)=?")
                ledger_parameters.append(owner)
            if status:
                ledger_clauses.append("f.event_type=?")
                ledger_parameters.append(status)
            if search:
                ledger_clauses.append("(f.order_id LIKE ? OR p.name LIKE ? OR f.source LIKE ? OR f.reference LIKE ?)")
                ledger_parameters.extend((f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%"))
            ledger_where = " WHERE " + " AND ".join(ledger_clauses) if ledger_clauses else ""
            ledger_from = ("FROM financial_events f LEFT JOIN orders o ON o.id=f.order_id "
                           "LEFT JOIN products p ON p.id=o.product")
            ledger_count = db.execute(
                f"SELECT COUNT(*) {ledger_from}{ledger_where}", ledger_parameters,
            ).fetchone()[0]
            ledger_items = db.execute(
                f"SELECT f.created_at,f.event_type,f.amount,f.currency,f.source,f.order_id,"
                f"CASE WHEN f.source LIKE 'TELEGRAM_STARS%' THEN NULL ELSE f.reference END AS reference,"
                f"o.owner,p.name AS product {ledger_from}{ledger_where} "
                "ORDER BY f.id DESC LIMIT ? OFFSET ?",
                (*ledger_parameters, page_size, (page - 1) * page_size),
            ).fetchall()
            ledger_totals = {row["currency"]: row["total"] for row in db.execute(
                f"SELECT f.currency,SUM(f.amount) AS total {ledger_from}{ledger_where} "
                "GROUP BY f.currency", ledger_parameters,
            )}
    statuses = ("Đã xác nhận giả lập", "Đã hoàn", "Hoàn cần đối soát", "Đang hoàn tiền",
                "Đã thanh toán", "Chờ thanh toán", "SALE", "REFUND", "SUPPLIER_EXPENSE",
                "BALANCE_ADJUSTMENT")
    form = (f'<form method="get" action="/payments"><label>Từ ngày <input type="date" name="date_from" '
            f'value="{escape(date_from, quote=True)}"></label><label>Đến ngày <input type="date" name="date_to" '
            f'value="{escape(date_to, quote=True)}"></label><label>Mã khách <input name="owner" maxlength="20" '
            f'value="{escape(owner, quote=True)}"></label><label>Tìm đơn/sản phẩm <input name="search" maxlength="100" '
            f'value="{escape(search, quote=True)}"></label><label>Trạng thái <select name="status">'
            '<option value="">Tất cả</option>')
    for option in statuses:
        selected = " selected" if status == option else ""
        form += f'<option value="{escape(option, quote=True)}"{selected}>{escape(option)}</option>'
    form += '</select></label><button>Lọc</button> <a href="/payments">Xóa lọc</a></form>'
    query_values = {key: value for key, value in {
        "date_from": date_from, "date_to": date_to, "owner": owner, "search": search, "status": status,
    }.items() if value}
    links = []
    if page > 1:
        links.append(f'<a href="/payments?{urlencode({**query_values, "page": page - 1})}">Trang trước</a>')
    if page < pages:
        links.append(f'<a href="/payments?{urlencode({**query_values, "page": page + 1})}">Trang sau</a>')
    table = report_table(
        "Sổ thanh toán (không hiển thị mã charge)",
        ("Thời điểm UTC", "Đơn", "Khách", "Sản phẩm", "Số tiền", "Đơn vị", "Trạng thái"),
        [(row["occurred"] or "Chưa thanh toán", row["order_id"], row["owner"], row["product"],
          f"{row['amount']:,}", row["currency"], row["status"]) for row in items],
        "Chưa có hóa đơn hoặc thanh toán.",
    )
    ledger_table = report_table(
        "Sổ sự kiện tài chính (số tiền âm là khoản chi/hoàn)",
        ("Thời điểm UTC", "Loại", "Số tiền", "Đơn vị", "Nguồn", "Đơn", "Khách", "Sản phẩm", "Tham chiếu"),
        [(row["created_at"], row["event_type"], f"{row['amount']:,}", row["currency"],
          row["source"], row["order_id"] or "—", row["owner"] or "—", row["product"] or "—",
          row["reference"] or "—") for row in ledger_items],
        "Chưa có sự kiện tài chính.",
    )
    ledger_summary = " · ".join(f"{currency}: {total:,}" for currency, total in sorted(ledger_totals.items()))
    expense_form = ""
    if csrf:
        expense_form = (
            '<h2>Ghi chi phí nhà cung cấp</h2><p>Nhập số tiền dương; sổ ghi thành khoản chi âm. '
            'Chỉ ghi sau khi có hóa đơn hoặc bằng chứng đối chiếu.</p>'
            '<form method="post" action="/financial-events/expense">'
            f'<input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
            f'<input type="hidden" name="request_id" value="{secrets.token_urlsafe(24)}">'
            '<label>Mã đơn BWD <input name="order_id" maxlength="128" required></label>'
            '<label>Chi phí <input name="amount" type="number" min="1" max="1000000000000" required></label>'
            '<label>Đơn vị <select name="currency"><option>VND</option><option>USD</option></select></label>'
            '<label>Tham chiếu hóa đơn <input name="reference" maxlength="200"></label>'
            '<label>Bằng chứng/ghi chú <input name="evidence" maxlength="500" required></label>'
            '<button>Ghi khoản chi</button></form>'
        )
    return admin_page("Thanh toán", form + table +
                      f'<p>Sổ tài chính: {escape(ledger_summary or "chưa có dữ liệu")} · '
                      f'{ledger_count} sự kiện</p>' + expense_form + ledger_table +
                      f'<p>Trang {page}/{pages} · {total} hồ sơ {" ".join(links)}</p>')


def payment_section(db, tables):
    mock = db.execute("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM mock_payments").fetchone()
    rows = [f"<tr><th>VND giả lập</th><td>Đã xác nhận</td><td>{mock[0]:,}</td><td>{mock[1]:,} đ</td></tr>"]
    if {"stars_invoices", "stars_refunds"} <= tables:
        payments = db.execute("""
            SELECT COUNT(i.charge_id), COALESCE(SUM(i.amount),0),
                   COUNT(*) FILTER (WHERE r.state='REFUNDED'),
                   COALESCE(SUM(i.amount) FILTER (WHERE r.state='REFUNDED'),0),
                   COUNT(*) FILTER (WHERE r.state IN ('REQUESTING','NEEDS_REVIEW')),
                   COALESCE(SUM(i.amount) FILTER (WHERE r.state IN ('REQUESTING','NEEDS_REVIEW')),0)
            FROM stars_invoices i LEFT JOIN stars_refunds r ON r.order_id=i.order_id
            WHERE i.charge_id IS NOT NULL
        """).fetchone()
        for label, count, amount in (("Đã thu (trước hoàn)", *payments[:2]),
                                     ("Đã hoàn", *payments[2:4]),
                                     ("Hoàn tiền chờ kết quả", *payments[4:])):
            rows.append(f"<tr><th>Telegram Stars</th><td>{label}</td><td>{count:,}</td><td>{amount:,} XTR</td></tr>")
    return ("<h2>Thanh toán từ khi mở sổ</h2><table><thead><tr><th>Kênh</th><th>Trạng thái</th>"
            "<th>Số đơn</th><th>Số tiền</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def bar_chart(title, rows, unit, *, empty):
    rows = [(label, value) for label, value in rows if value is not None]
    if not rows or not any(value for _, value in rows):
        return f'<figure class="chart-panel"><figcaption>{escape(title)}</figcaption><p>{escape(empty)}</p></figure>'
    maximum = max(value for _, value in rows)
    items = []
    for label, value in rows:
        width = max(0, min(100, value * 100 // maximum)) if maximum else 0
        items.append(
            f'<li><span>{escape(str(label))}</span>'
            f'<span class="bar-track" aria-hidden="true"><span class="bar-fill" style="width:{width}%"></span></span>'
            f'<strong>{value:,} {escape(unit)}</strong></li>'
        )
    return (f'<figure class="chart-panel"><figcaption>{escape(title)}</figcaption>'
            f'<ol class="bar-chart">{"".join(items)}</ol></figure>')


def daily_payment_values(db, tables, table, timestamp, today):
    if table not in tables:
        return []
    columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
    if timestamp not in columns:
        return []
    start = today - timedelta(days=6)
    daily = {start + timedelta(days=offset): 0 for offset in range(7)}
    rows = db.execute(
        f"SELECT substr({timestamp},1,10) AS day, SUM(amount) AS total FROM {table} "
        f"WHERE {timestamp} IS NOT NULL AND substr({timestamp},1,10) BETWEEN ? AND ? GROUP BY day",
        (start.isoformat(), today.isoformat()),
    )
    for row in rows:
        try:
            day = datetime.strptime(row["day"], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            continue
        if day in daily:
            daily[day] = row["total"] or 0
    return [(day.strftime("%m-%d"), amount) for day, amount in daily.items()]


def order_status_values(db, tables):
    stars_paid = "0"
    stars_state = "NULL"
    refund_state = "NULL"
    supplier_state = "NULL"
    joins = []
    if "stars_invoices" in tables:
        joins.append("LEFT JOIN stars_invoices i ON i.order_id=o.id")
        stars_paid = "COALESCE(i.charge_id IS NOT NULL,0)"
    if "stars_jobs" in tables:
        joins.append("LEFT JOIN stars_jobs sj ON sj.order_id=o.id")
        stars_state = "sj.state"
    if "stars_refunds" in tables:
        joins.append("LEFT JOIN stars_refunds sr ON sr.order_id=o.id")
        refund_state = "sr.state"
    if "supplier_jobs" in tables:
        joins.append("LEFT JOIN supplier_jobs sp ON sp.order_id=o.id")
        supplier_state = "sp.state"
    sql = ("SELECT o.delivery, EXISTS(SELECT 1 FROM mock_payments mp WHERE mp.order_id=o.id) AS mock_paid, "
           f"{stars_paid} AS stars_paid, {stars_state} AS stars_state, {refund_state} AS refund_state, "
           f"{supplier_state} AS supplier_state FROM orders o {' '.join(joins)}")
    counts = {"Chờ thanh toán": 0, "Đang xử lý": 0, "Đã giao": 0,
              "Cần đối soát": 0, "Đã hoàn": 0}
    for row in db.execute(sql):
        if row["refund_state"] == "REFUNDED":
            label = "Đã hoàn"
        elif row["stars_state"] == "NEEDS_REVIEW" or row["supplier_state"] == "NEEDS_REVIEW":
            label = "Cần đối soát"
        elif row["delivery"] or row["stars_state"] == "SENT":
            label = "Đã giao"
        elif row["mock_paid"] or row["stars_paid"]:
            label = "Đang xử lý"
        else:
            label = "Chờ thanh toán"
        counts[label] += 1
    return [(label, value) for label, value in counts.items() if value]


def stock_values(db, tables, mode):
    live_mode = mode in ("LIVE_READ_ONLY", "LIVE_PURCHASE")
    if live_mode and "canboso_products" in tables:
        rows = db.execute(
            "SELECT name,stock FROM canboso_products WHERE active=1 AND stock IS NOT NULL "
            "ORDER BY stock,name LIMIT 8"
        ).fetchall()
        return [(f"{row['name'][:36]} · CanBoSo", row["stock"]) for row in rows]
    if "products" not in tables:
        return []
    rows = db.execute("SELECT name,stock FROM products ORDER BY stock,name LIMIT 8").fetchall()
    return [(f"{row['name'][:36]} · mẫu", row["stock"]) for row in rows]


def dashboard_charts(db, tables, mode):
    today = datetime.now(timezone.utc).date()
    mock_payments = daily_payment_values(db, tables, "mock_payments", "confirmed_at", today)
    stars_payments = daily_payment_values(db, tables, "stars_invoices", "paid_at", today)
    charts = [
        bar_chart("VND giả lập đã xác nhận · 7 ngày UTC gần nhất", mock_payments, "đ",
                  empty="Chưa có thanh toán VND giả lập trong 7 ngày gần nhất."),
    ]
    if "stars_invoices" in tables:
        charts.append(bar_chart("Telegram Stars đã thu · 7 ngày UTC gần nhất", stars_payments, "XTR",
                                empty="Chưa có thanh toán Stars trong 7 ngày gần nhất."))
    charts.extend((
        bar_chart("Đơn hàng theo trạng thái", order_status_values(db, tables), "đơn",
                  empty="Chưa có đơn hàng."),
        bar_chart("Tồn kho thấp nhất · tối đa 8 sản phẩm", stock_values(db, tables, mode), "sản phẩm",
                  empty="Chưa có số liệu tồn kho."),
    ))
    return '<div class="chart-grid">' + "".join(charts) + "</div>"


def notification_section(db, tables, csrf):
    rows = []
    for table, source in (("restock_inbox", "Kho giả lập"), ("supplier_restock_inbox", "CanBoSo")):
        if table not in tables:
            continue
        if "send_state" not in {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}:
            rows.append(f'<tr><th>{source}</th><td colspan="4">Chưa có trạng thái gửi</td></tr>')
            continue
        counts = db.execute(f"""
            SELECT COUNT(*) FILTER (WHERE send_state='PENDING' AND read_at IS NULL),
                   COUNT(*) FILTER (WHERE send_state='SENDING'),
                   COUNT(*) FILTER (WHERE send_state='SENT'),
                   COUNT(*) FILTER (WHERE send_state='NEEDS_REVIEW')
            FROM {table}
        """).fetchone()
        cells = "".join(f"<td>{n:,}</td>" for n in counts)
        rows.append(f"<tr><th>{source}</th>{cells}</tr>")
    if not rows:
        result = ""
    else:
        result = ("<h2>Hàng đợi thông báo nhập kho</h2><table><thead><tr><th>Nguồn</th><th>Chờ gửi</th>"
            "<th>Đang gửi</th><th>Đã gửi</th><th>Cần đối soát</th></tr></thead><tbody>" +
            "".join(rows) + "</tbody></table>")
    if "warranty_notifications" in tables:
        pending = db.execute(
            "SELECT id,ticket_id,owner,attempts,created_at FROM warranty_notifications "
            "WHERE state='NEEDS_REVIEW' ORDER BY id DESC LIMIT 50"
        ).fetchall()
        review_rows = []
        for item in pending:
            review_rows.append(
                f'<tr><td>{item["id"]}</td><td>{item["ticket_id"]}</td><td>{item["owner"]}</td>'
                f'<td>{item["attempts"]}</td><td>{escape(item["created_at"])}</td><td>'
                f'<form method="post" action="/warranty/notification-review">'
                f'<input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
                f'<input type="hidden" name="id" value="{item["id"]}">'
                f'<label>Bằng chứng <input name="evidence" maxlength="200" required></label>'
                f'<button name="decision" value="confirm_sent">Xác nhận đã gửi</button>'
                f'<button name="decision" value="retry">Thử lại</button></form></td></tr>'
            )
        result += (
            "<h2>Đối soát thông báo bảo hành</h2><p>Kết quả gửi không rõ cần được kiểm tra trước "
            "khi xác nhận hoặc thử lại.</p><table><thead><tr><th>ID thông báo</th><th>Ticket</th>"
            "<th>Khách</th><th>Lần gửi</th><th>Tạo lúc</th><th>Thao tác</th></tr></thead><tbody>"
            + ("".join(review_rows) or '<tr><td colspan="6">Không có thông báo cần đối soát.</td></tr>')
            + "</tbody></table>"
        )
    return result


def supplier_health_section(shop, mode, *, now=None):
    if mode not in ("LIVE_READ_ONLY", "LIVE_PURCHASE"):
        return ""
    health = SupplierHealth(shop).snapshot(time() if now is None else now)
    labels = {
        "UNKNOWN": "Chưa có kết quả làm mới",
        "FRESH": "Danh mục mới",
        "STALE": "Danh mục đã cũ",
        "REFRESH_FAILED": "Lần làm mới gần nhất thất bại",
    }

    def timestamp(value):
        if value is None:
            return "Chưa có"
        try:
            return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        except (OverflowError, OSError, ValueError):
            return "Không hợp lệ"

    table = report_table(
        "Tình trạng nhà cung cấp",
        ("Trạng thái", "Lần thử gần nhất", "Làm mới thành công gần nhất", "Loại lỗi"),
        [(labels[health["status"]], timestamp(health["last_attempt_at"]),
          timestamp(health["last_success_at"]), health["error_type"] or "—")],
        "Chưa có lần làm mới.",
    )
    return table


def inventory_section(shop, csrf, *, mode="MOCK", editable=False, query="", page=1, page_size=50):
    query = query.strip()[:80]
    page = max(1, min(int(page), 10**9))
    page_size = max(1, min(int(page_size), 100))
    supplier = mode in ("LIVE_READ_ONLY", "LIVE_PURCHASE")
    catalog = "CANBOSO" if supplier else "MOCK"
    ProductCategories(shop)
    pattern = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if supplier and "canboso_products" not in tables:
            return "<h2>Sản phẩm CanBoSo</h2><p>Chưa có ảnh chụp danh mục.</p>"
        if supplier:
            where = "active=1 AND (name LIKE ? ESCAPE '\\' OR sku LIKE ? ESCAPE '\\')"
            params = (pattern, pattern)
            total = db.execute(f"SELECT COUNT(*) FROM canboso_products WHERE {where}", params).fetchone()[0]
        else:
            where = "name LIKE ? ESCAPE '\\' OR CAST(id AS TEXT) LIKE ?"
            params = (pattern, pattern)
            total = db.execute(f"SELECT COUNT(*) FROM products WHERE {where}", params).fetchone()[0]
        pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, pages)
        if supplier:
            products = db.execute(
                "SELECT p.sku AS product_key,p.name,p.cost,p.stock,p.kind,a.category_id "
                "FROM canboso_products p LEFT JOIN product_category_assignments a "
                "ON a.catalog='CANBOSO' AND a.product_key=p.sku "
                f"WHERE {where.replace('active=1', 'p.active=1').replace('name LIKE', 'p.name LIKE').replace('sku LIKE', 'p.sku LIKE')} "
                "ORDER BY p.name COLLATE NOCASE,p.sku LIMIT ? OFFSET ?",
                (*params, page_size, (page - 1) * page_size),
            ).fetchall()
        else:
            products = db.execute(
                "SELECT CAST(p.id AS TEXT) AS product_key,p.name,p.cost,p.stock,NULL AS kind,a.category_id "
                "FROM products p LEFT JOIN product_category_assignments a "
                "ON a.catalog='MOCK' AND a.product_key=CAST(p.id AS TEXT) "
                f"WHERE {where.replace('name LIKE', 'p.name LIKE').replace('CAST(id AS TEXT)', 'CAST(p.id AS TEXT)')} "
                "ORDER BY p.name COLLATE NOCASE,p.id LIMIT ? OFFSET ?",
                (*params, page_size, (page - 1) * page_size),
            ).fetchall()
        rows = []
        for product in products:
            sku = product["product_key"] if supplier else f"mock:{product['product_key']}"
            retail = shop.pricing.resolve(
                product["cost"], sku, product["kind"], db,
                category_id=product["category_id"],
            )
            stock = "Chưa rõ" if product["stock"] is None else str(product["stock"])
            rows.append(
                f"<tr><td>{escape(product['product_key'])}</td><td>{escape(product['name'])}</td>"
                f"<td>{stock}</td><td>{product['cost']:,} đ</td><td>{retail:,} đ</td></tr>"
            )
    encoded_query = quote(query, safe="")
    nav = ""
    if page > 1:
        nav += f'<a href="/?inventory_q={encoded_query}&inventory_page={page - 1}">Trang trước</a> '
    if page < pages:
        nav += f'<a href="/?inventory_q={encoded_query}&inventory_page={page + 1}">Trang sau</a>'
    section = f"""<h2>Sản phẩm {catalog} ({total})</h2>
<form method="get" action="/">
<label>Tìm theo {"SKU hoặc tên" if supplier else "ID hoặc tên"} <input name="inventory_q" maxlength="80" value="{escape(query, quote=True)}"></label>
<button>Tìm</button></form>
<table><thead><tr><th>Mã</th><th>Sản phẩm</th><th>Tồn kho</th><th>Giá nhập</th><th>Giá bán</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table><p>Trang {page}/{pages} · {total} sản phẩm {nav}</p>"""
    if not editable or supplier:
        return section
    return section + f"""<form method="post" action="/products">
<input type="hidden" name="csrf" value="{csrf}">
<label>ID (0 để tạo mới) <input name="id" type="number" min="0" value="0" required></label>
<label>Tên <input name="name" maxlength="120" required></label>
<label>Giá vốn <input name="cost" type="number" min="0" required></label>
<label>Tồn kho <input name="stock" type="number" min="0" required></label>
<button>Lưu sản phẩm</button></form>"""


def category_section(shop, csrf, mode, categories, *, query="", page=1, page_size=50):
    catalog = "CANBOSO" if mode in ("LIVE_READ_ONLY", "LIVE_PURCHASE") else "MOCK"
    query = query.strip()[:80]
    page = max(1, min(int(page), 10**9))
    page_size = max(1, min(int(page_size), 100))
    pattern = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    options = categories.categories()
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if catalog == "MOCK":
            where = "p.name LIKE ? ESCAPE '\\' OR CAST(p.id AS TEXT) LIKE ?"
            total = db.execute(f"SELECT COUNT(*) FROM products p WHERE {where}",
                               (pattern, pattern)).fetchone()[0]
            source_query = ("SELECT 'MOCK' AS catalog,CAST(p.id AS TEXT) AS product_key,p.name,c.id AS category_id "
                            "FROM products p LEFT JOIN product_category_assignments a "
                            "ON a.catalog='MOCK' AND a.product_key=CAST(p.id AS TEXT) "
                            "LEFT JOIN product_categories c ON c.id=a.category_id "
                            f"WHERE {where} ORDER BY p.name COLLATE NOCASE,p.id")
        elif "canboso_products" in tables:
            where = "p.active=1 AND (p.name LIKE ? ESCAPE '\\' OR p.sku LIKE ? ESCAPE '\\')"
            total = db.execute(f"SELECT COUNT(*) FROM canboso_products p WHERE {where}",
                               (pattern, pattern)).fetchone()[0]
            source_query = ("SELECT 'CANBOSO' AS catalog,p.sku AS product_key,p.name,c.id AS category_id "
                            "FROM canboso_products p LEFT JOIN product_category_assignments a "
                            "ON a.catalog='CANBOSO' AND a.product_key=p.sku "
                            "LEFT JOIN product_categories c ON c.id=a.category_id "
                            f"WHERE {where} ORDER BY p.name COLLATE NOCASE,p.sku")
        else:
            total = 0
            source_query = None
        pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, pages)
        if source_query is None:
            products = []
        else:
            products = db.execute(source_query + " LIMIT ? OFFSET ?",
                                  (pattern, pattern, page_size, (page - 1) * page_size)).fetchall()
    category_rows = []
    for category in options:
        ident = category["id"]
        category_rows.append(
            f"<tr><td>{ident}</td><td>{escape(category['name'])}</td>"
            f"<td>{category['product_count']}</td><td>"
            f"<form method='post' action='/categories/rename'><input type='hidden' name='csrf' "
            f"value='{escape(csrf, quote=True)}'><input type='hidden' name='id' value='{ident}'>"
            f"<input name='name' maxlength='80' value='{escape(category['name'], quote=True)}' required>"
            "<button>Đổi tên</button></form>"
            f"<form method='post' action='/categories/delete'><input type='hidden' name='csrf' "
            f"value='{escape(csrf, quote=True)}'><input type='hidden' name='id' value='{ident}'>"
            "<button>Xóa nhóm</button></form></td></tr>"
        )
    assignments = []
    for product in products:
        source, key, name, selected = (product["catalog"], product["product_key"],
                                       product["name"], product["category_id"])
        choices = '<option value="">Không phân nhóm</option>' + "".join(
            f'<option value="{row["id"]}"{" selected" if row["id"] == selected else ""}>'
            f'{escape(row["name"])}</option>' for row in options
        )
        assignments.append(
            f"<tr><td>{escape(key)}</td><td>{escape(name[:100])}</td><td>"
            f"<form method='post' action='/categories/assign'>"
            f"<input type='hidden' name='csrf' value='{escape(csrf, quote=True)}'>"
            f"<input type='hidden' name='catalog' value='{source}'>"
            f"<input type='hidden' name='product_key' value='{escape(key, quote=True)}'>"
            f"<select name='category_id'>{choices}</select><button>Lưu nhóm</button></form></td></tr>"
        )
    encoded_query = quote(query, safe="")
    nav = ""
    if page > 1:
        nav += f'<a href="/?category_q={encoded_query}&category_page={page - 1}">Trang trước</a> '
    if page < pages:
        nav += f'<a href="/?category_q={encoded_query}&category_page={page + 1}">Trang sau</a>'
    return f"""<h2>Quản lý nhóm sản phẩm BWD · {catalog}</h2>
<p>Nhóm và ánh xạ do BWD sở hữu; dữ liệu catalog CanBoSo chỉ được đọc.</p>
<form method="post" action="/categories/create"><input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">
<label>Tên nhóm <input name="name" maxlength="80" required></label><button>Tạo nhóm</button></form>
<table><thead><tr><th>ID</th><th>Tên nhóm</th><th>Sản phẩm</th><th>Thao tác</th></tr></thead>
<tbody>{''.join(category_rows)}</tbody></table>
<h3>Gán nhóm cho sản phẩm ({total})</h3>
<form method="get" action="/">
<label>Tìm mã hoặc tên <input name="category_q" maxlength="80" value="{escape(query, quote=True)}"></label>
<button>Tìm</button></form>
<table><thead><tr><th>Mã</th><th>Sản phẩm</th><th>Nhóm</th></tr></thead><tbody>{''.join(assignments)}</tbody></table>
<p>Trang {page}/{pages} {nav}</p>"""


def settings_section(mode, environ=None):
    rows = runtime_settings_snapshot(mode, environ)
    table = report_table("Cài đặt runtime (chỉ đọc)", ("Cấu hình", "Trạng thái"),
                         [(row["label"], row["status"]) for row in rows],
                         "Không có cài đặt runtime.")
    return admin_page(
        "Cài đặt", "<p>Chỉ hiển thị mode và các công tắc không bí mật; trang này không sửa cấu hình.</p>" + table
    )


def customers_page(shop, page=1, owner_search=None, *, page_size=25):
    try:
        data = AdminDirectory(shop).list_customers(
            page=page, page_size=page_size, owner_search=owner_search,
        )
    except ValueError:
        return admin_page("Khách hàng", "<p>Bộ lọc khách hàng không hợp lệ.</p>")
    pages = max(1, (data["total"] + page_size - 1) // page_size)
    body = []
    for customer in data["items"]:
        owner = customer["owner"]
        body.append(
            f'<tr><td><a href="/customers/{owner}">#{owner}</a></td>'
            f'<td>{escape(customer["joined_at"])}</td><td>{customer["order_count"]}</td>'
            f'<td>{customer["open_ticket_count"]}</td></tr>'
        )
    table = (
        "<h2>Khách hàng đã đăng ký</h2><table><thead><tr><th>Mã khách</th><th>Ngày tham gia UTC</th>"
        "<th>Đơn</th><th>Ticket mở</th></tr></thead><tbody>" + "".join(body) + "</tbody></table>"
        if body else "<h2>Khách hàng đã đăng ký</h2><p>Chưa có khách hàng.</p>"
    )
    search = "" if owner_search is None else str(owner_search)
    links = []
    if data["page"] > 1:
        links.append(f'<a href="/customers?page={data["page"] - 1}&owner={quote(search, safe="")}">Trang trước</a>')
    if data["page"] < pages:
        links.append(f'<a href="/customers?page={data["page"] + 1}&owner={quote(search, safe="")}">Trang sau</a>')
    return admin_page("Khách hàng", f"""<form method="get" action="/customers">
<label>Tìm theo tiền tố ID <input name="owner" inputmode="numeric" maxlength="19" value="{escape(search, quote=True)}"></label>
<button>Tìm</button></form>{table}<p>Trang {data['page']}/{pages} · {data['total']} khách {' · '.join(links)}</p>""")


def customer_detail_page(shop, owner):
    try:
        detail = AdminDirectory(shop).customer_detail(owner)
    except ValueError:
        return admin_page("Khách hàng", "<p>Mã khách không hợp lệ.</p>")
    if detail is None:
        return admin_page("Khách hàng", "<p>Không tìm thấy khách hàng.</p>")
    customer = detail["customer"]
    order_rows = "".join(
        f'<tr><td><a href="/orders/{quote(row["order_id"], safe="")}">{escape(row["order_id"])}</a></td>'
        f'<td>{escape(row["product_name"] or "(sản phẩm đã xóa)")}</td><td>{row["quantity"]}</td>'
        f'<td>{row["total"]:,}</td><td>{"Có" if row["delivered"] else "Chưa"}</td></tr>'
        for row in detail["orders"]
    )
    orders = ("<h2>Đơn gần đây</h2><table><thead><tr><th>Mã đơn</th><th>Sản phẩm</th><th>SL</th>"
              "<th>Tổng VND</th><th>Đã giao</th></tr></thead><tbody>" + order_rows + "</tbody></table>"
              if order_rows else "<h2>Đơn gần đây</h2><p>Khách chưa có đơn.</p>")
    tickets = report_table(
        "Ticket gần đây", ("ID", "Đơn", "Trạng thái", "Nội dung", "Phản hồi"),
        [(row["ticket_id"], row["order_id"] or "—", row["status"], row["body"], row["resolution"] or "—")
         for row in detail["tickets"]], "Khách chưa có ticket.",
    )
    return admin_page(
        "Khách hàng",
        f"<p>Khách #{customer['owner']} · tham gia UTC {escape(customer['joined_at'])}</p>"
        + orders + tickets + '<p><a href="/customers">Danh sách khách hàng</a></p>',
    )


def product_details_section(shop, csrf, mode):
    catalog = "CANBOSO" if mode in ("LIVE_READ_ONLY", "LIVE_PURCHASE") else "MOCK"
    details = ProductDetails(shop)
    if catalog == "MOCK":
        items = [(str(p["id"]), p["name"]) for p in shop.catalog()[:50]]
    else:
        with closing(shop.connect()) as db:
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if "canboso_products" not in tables:
                items = []
            else:
                items = [(row["sku"], row["name"]) for row in db.execute(
                    "SELECT sku,name FROM canboso_products WHERE active=1 ORDER BY id LIMIT 50")]
    forms = []
    for key, name in items:
        metadata = details.get(catalog, key) or {}
        forms.append(f"""<li><strong>{escape(key)} · {escape(name[:120])}</strong>
<form method="post" action="/product-details">
<input type="hidden" name="csrf" value="{csrf}">
<input type="hidden" name="catalog" value="{catalog}">
<input type="hidden" name="product_key" value="{escape(key)}">
<label>Mô tả <textarea name="description" maxlength="500">{escape(metadata.get('description',''))}</textarea></label>
<label>Thời hạn <input name="duration" maxlength="120" value="{escape(metadata.get('duration',''))}"></label>
<label>Chính sách bảo hành <textarea name="warranty_policy" maxlength="500">{escape(metadata.get('warranty_policy',''))}</textarea></label>
<button>Lưu thông tin</button></form></li>""")
    title = "thông tin CanBoSo" if catalog == "CANBOSO" else "thông tin sản phẩm mẫu"
    note = ("Các trường này do BWD quản lý và không được suy ra từ hợp đồng CanBoSo."
            if catalog == "CANBOSO" else "Thông tin do BWD quản lý cho từng sản phẩm mẫu.")
    return (f"<h2>Chi tiết sản phẩm · {title}</h2><p>{note}</p>"
            + ("<ul>" + "".join(forms) + "</ul>" if forms else "<p>Chưa có sản phẩm để chỉnh sửa.</p>"))


def reseller_section(shop, csrf, *, revealed=None):
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        rows = db.execute(
            "SELECT id,label,revoked,uses,profile_owner,expires_at,last_used_at FROM reseller_keys ORDER BY id DESC LIMIT 50"
        ).fetchall() if "reseller_keys" in tables else []
        profiles = db.execute(
            "SELECT owner,label,status,created_at FROM reseller_profiles ORDER BY created_at DESC LIMIT 50"
        ).fetchall() if "reseller_profiles" in tables else []
    items = []
    for row in rows:
        status = "Đã thu hồi" if row["revoked"] else "Đang hoạt động"
        actions = ""
        if not row["revoked"]:
            actions = f"""<form method="post" action="/resellers/rotate">
<input type="hidden" name="csrf" value="{csrf}"><button name="id" value="{row['id']}">Xoay khóa</button></form>
<form method="post" action="/resellers/revoke">
<input type="hidden" name="csrf" value="{csrf}"><button name="id" value="{row['id']}">Thu hồi</button></form>"""
        items.append(
            f"<tr><td>{row['id']}</td><td>{escape(row['label'][:120])}</td>"
            f"<td>{status}</td><td>{row['uses']}</td><td>{row['profile_owner'] or 'legacy'}</td>"
            f"<td>{escape(row['expires_at'] or 'legacy/no expiry')}</td>"
            f"<td>{escape(row['last_used_at'] or '—')}</td><td>{actions}</td></tr>"
        )
    applications = []
    for profile in profiles:
        action = ""
        if profile["status"] == "PENDING":
            action = f'<form method="post" action="/reseller-profiles/approve"><input type="hidden" name="csrf" value="{csrf}"><button name="owner" value="{profile["owner"]}">Duyệt</button></form>'
        elif profile["status"] == "APPROVED":
            action = f'<form method="post" action="/reseller-profiles/suspend"><input type="hidden" name="csrf" value="{csrf}"><button name="owner" value="{profile["owner"]}">Tạm dừng</button></form>'
        applications.append(
            f"<tr><td>{profile['owner']}</td><td>{escape(profile['label'][:120])}</td>"
            f"<td>{escape(profile['status'])}</td><td>{escape(profile['created_at'])}</td><td>{action}</td></tr>"
        )
    key_notice = (
        '<p role="status">Khóa mới chỉ hiển thị trong lần này. Hãy lưu ở nơi an toàn: '
        f"<code>{escape(revealed)}</code></p>" if revealed else ""
    )
    profile_rows = "".join(applications) or '<tr><td colspan="5">Chưa có hồ sơ.</td></tr>'
    return f"""<h2>Quản lý khóa API đại lý</h2>
{key_notice}
<p>Khóa chỉ hiện một lần khi tạo hoặc xoay. Bảng không hiển thị token hay hash.</p>
<form method="post" action="/resellers/issue">
<input type="hidden" name="csrf" value="{csrf}">
<label>Tên đại lý <input name="label" maxlength="120" required></label>
<button>Cấp khóa</button></form>
<table><thead><tr><th>ID</th><th>Đại lý</th><th>Trạng thái</th><th>Lượt trong phút hiện tại</th><th>Hồ sơ</th><th>Hết hạn</th><th>Dùng gần nhất</th>
<th>Thao tác</th></tr></thead><tbody>{''.join(items)}</tbody></table>
<h2>Hồ sơ đăng ký tự phục vụ</h2><table><thead><tr><th>Telegram owner</th><th>Đại lý</th><th>Trạng thái</th><th>Ngày tạo</th><th>Thao tác</th></tr></thead><tbody>{profile_rows}</tbody></table>"""


def record_reseller_action(shop, action, key_id):
    with closing(shop.connect()) as db, db:
        db.execute("""
            INSERT INTO admin_actions(actor,action,target,value) VALUES (0,?,?,NULL)
        """, (action, key_id))


def record_admin_change(shop, action, target, value=None):
    with closing(shop.connect()) as db, db:
        db.execute("INSERT INTO admin_actions(actor,action,target,value) VALUES (0,?,?,?)",
                   (action, str(target), value))


def report_table(title, columns, rows, empty):
    headers = "".join(f'<th scope="col">{escape(column)}</th>' for column in columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>"
        for row in rows
    )
    if not body:
        return f"<h2>{escape(title)}</h2><p>{escape(empty)}</p>"
    return f"<h2>{escape(title)}</h2><table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table>"


ADMIN_EN = {
    "Quản trị": "Administration", "Tổng quan": "Overview", "Vận hành": "Operations",
    "Đại lý": "Resellers", "API đại lý": "Reseller API", "Khách hàng": "Customers",
    "Kho mã": "License inventory", "Kho mã nội bộ": "Internal inventory",
    "Đơn hàng": "Orders", "Thanh toán": "Payments", "Cài đặt": "Settings",
    "Từ ngày": "From", "Đến ngày": "To", "Mã khách": "Customer ID",
    "Tìm đơn/sản phẩm": "Search order/product", "Trạng thái": "Status",
    "Tất cả": "All", "Lọc": "Filter", "Xóa lọc": "Clear filters",
    "Sổ thanh toán (không hiển thị mã charge)": "Payment records (charge IDs hidden)",
    "Thời điểm UTC": "Time (UTC)", "Đơn": "Order", "Khách": "Customer",
    "Sản phẩm": "Product", "Số tiền": "Amount", "Đơn vị": "Currency",
    "Chưa có hóa đơn hoặc thanh toán.": "No invoices or payments.",
    "Sổ sự kiện tài chính (số tiền âm là khoản chi/hoàn)": "Financial event ledger (negative values are expenses/refunds)",
    "Loại": "Type", "Nguồn": "Source", "Tham chiếu": "Reference",
    "Chưa có sự kiện tài chính.": "No financial events.",
    "Ghi chi phí nhà cung cấp": "Record supplier expense",
    "Nhập số tiền dương; sổ ghi thành khoản chi âm. Chỉ ghi sau khi có hóa đơn hoặc bằng chứng đối chiếu.":
        "Enter a positive amount; the ledger records it as an expense. Record only with an invoice or reconciliation evidence.",
    "Mã đơn BWD": "BWD order ID", "Chi phí": "Expense", "Tham chiếu hóa đơn": "Invoice reference",
    "Bằng chứng/ghi chú": "Evidence/note", "Ghi khoản chi": "Record expense",
    "Đang hoàn tiền": "Refund in progress", "Đã hoàn": "Refunded",
    "Hoàn cần đối soát": "Refund needs review", "Đã thanh toán": "Paid",
    "Chờ thanh toán": "Awaiting payment", "Đã xác nhận giả lập": "Mock confirmed",
    "Thay đổi quản trị gần đây": "Recent admin changes", "Người thực hiện": "Actor",
    "Thao tác": "Action", "Mục": "Item", "Giá trị": "Value", "Thời điểm UTC": "Time (UTC)",
    "Lịch sử giá gần đây": "Recent pricing changes", "Phạm vi": "Scope", "Mục tiêu": "Target",
    "Điểm cơ bản": "Basis points", "Chưa có thao tác quản trị.": "No admin actions.",
    "Chưa có thay đổi giá.": "No pricing changes.", "Sản phẩm CanBoSo": "CanBoSo products",
    "Chưa có ảnh chụp danh mục.": "No catalog snapshot is available.",
    "Tìm theo ": "Search by ", "SKU hoặc tên": "SKU or name", "ID hoặc tên": "ID or name",
    "Tìm": "Search", "Mã": "ID", "Tồn kho": "Stock", "Giá nhập": "Cost",
    "Giá bán": "Selling price", "ID (0 để tạo mới)": "ID (0 to create)", "Tên": "Name",
    "Giá vốn": "Cost", "Lưu sản phẩm": "Save product", "Đổi tên": "Rename",
    "Xóa nhóm": "Delete category", "Lưu nhóm": "Save category",
    "Quản lý nhóm sản phẩm BWD": "Manage BWD product categories", "Tạo nhóm": "Create category",
    "Tên nhóm": "Category name", "Nhóm": "Category", "Gán nhóm cho sản phẩm (": "Assign categories to products (",
    "Tìm mã hoặc tên": "Search ID or name", "Tên nhóm sản phẩm": "Product category",
    "Khách hàng đã đăng ký": "Registered customers", "Mã khách": "Customer ID",
    "Ngày tham gia UTC": "Joined (UTC)", "Ticket mở": "Open tickets", "Chưa có khách hàng.": "No customers.",
    "Tìm theo tiền tố ID": "Search by ID prefix", "Đơn gần đây": "Recent orders",
    "Khách chưa có đơn.": "This customer has no orders.", "Tổng VND": "Total VND", "Đã giao": "Delivered",
    "Mô tả": "Description", "Bảo hành": "Warranty", "Hỗ trợ": "Support",
    "Hiển thị ": "Showing ", " phản hồi mới nhất; còn ": " latest replies; ",
    " phản hồi cũ hơn.": " older replies.", "Quản trị": "Administration", "Khách": "Customer",
    "Đóng yêu cầu": "Close ticket", "Phản hồi": "Reply", "Gửi phản hồi": "Send reply",
    "Cập nhật bảo hành": "Update warranty", "Lý do": "Reason", "Gán phụ trách": "Assign owner",
    "Hạn ISO-8601 hoặc để trống": "Expiry (ISO-8601) or blank", "Chính sách/nguồn xác minh": "Verified policy/source",
    "Lưu eligibility": "Save eligibility", "Chưa có tệp bằng chứng.": "No evidence files.",
    "Bằng chứng mã hóa:": "Encrypted evidence:", "Tệp ảnh/PDF": "Image/PDF file",
    "Lý do/ghi chú": "Reason/note", "Lưu bằng chứng mã hóa": "Save encrypted evidence",
    "Đơn hàng gần đây": "Recent orders", "Số lượng": "Quantity", "Giá trị": "Value",
    "Quy tắc giá": "Pricing rules", "Toàn shop": "Entire shop", "Loại hàng": "Product type",
    "Nhóm BWD": "BWD category", "SKU": "SKU", "Chọn nhóm": "Select category",
    "Lưu quy tắc": "Save rule", "Yêu cầu mới nhất": "Latest tickets", "Nội dung": "Content",
    "Trao đổi": "Conversation", "Thao tác": "Actions", "Hàng đợi thông báo nhập kho": "Restock notification queue",
    "Chờ gửi": "Pending", "Đang gửi": "Sending", "Đã gửi": "Sent", "Cần đối soát": "Needs review",
    "Không có trạng thái gửi": "No delivery status", "Đối soát thông báo bảo hành": "Review warranty notifications",
    "Kết quả gửi không rõ cần được kiểm tra trước khi xác nhận hoặc thử lại.":
        "An uncertain send result must be reviewed before confirmation or retry.",
    "ID thông báo": "Notification ID", "Lần gửi": "Send attempt", "Tạo lúc": "Created",
    "Xác nhận đã gửi": "Confirm sent", "Thử lại": "Retry", "Bằng chứng": "Evidence",
    "Đối soát giao MOCK": "Review mock delivery", "Không có đơn cần đối soát.": "No orders need review.",
    "Thu hồi mã khả dụng": "Revoke available codes", "Nhập mã": "Import codes",
    "Nhập mỗi mã một dòng": "Enter one code per line", "Hết hạn (ISO-8601 kèm múi giờ)": "Expiry (ISO-8601 with timezone)",
    "Nhập mã đã mã hóa": "Import encrypted codes", "Tồn kho mã khả dụng": "Available code inventory",
    "Lô và trạng thái": "Batches and status", "ID nội bộ": "Internal ID",
    "Hiển thị ID nội bộ, không hiển thị giá trị mã. Tối đa 500 dòng gần nhất.":
        "Shows internal IDs, never code values. Up to the 500 most recent rows.",
    "ID mã": "Code ID", "Hết hạn": "Expires", "Lý do truy cập": "Access reason",
    "Kho mã nội bộ chưa bật. Cấu hình INTERNAL_INVENTORY_KEY 32-byte hex rồi khởi động lại.":
        "Internal inventory is disabled. Configure a 32-byte hex INTERNAL_INVENTORY_KEY and restart.",
    "Lưu cài đặt": "Save settings", "Cài đặt quản trị": "Admin settings", "Múi giờ": "Timezone",
    "Đại lý đã đăng ký": "Registered resellers", "Tạo khóa": "Issue key", "Thu hồi": "Revoke",
    "Xoay khóa": "Rotate key", "Phê duyệt": "Approve", "Tạm ngưng": "Suspend",
    "Đã hết hạn": "Expired", "Đang hoạt động": "Active", "Đang xem xét": "Under review",
    "Chờ khách hàng": "Waiting for customer", "Chờ nhà cung cấp": "Waiting for supplier",
    "Đã duyệt": "Approved", "Bị từ chối": "Rejected", "Đang chờ thay thế": "Replacement pending",
    "Đang chờ hoàn tiền": "Refund pending", "Đã xử lý": "Resolved", "Đã đóng": "Closed",
    "Đủ điều kiện": "Eligible", "Không đủ điều kiện": "Not eligible", "Chưa xác định": "Unknown",
    "VND giả lập": "Mock VND", "Đã xác nhận": "Confirmed", "Số đơn": "Orders",
    "Kênh": "Channel", "Thanh toán từ khi mở sổ": "Payments since ledger setup",
    "Chưa có": "None", "Không xác định": "Unknown", "Tổng quan 7 ngày": "7-day overview",
    "Lưu bằng chứng": "Save evidence", "Hoàn tiền": "Refund", "Đang xử lý": "Processing",
    "Tiếng Việt": "Vietnamese", "Quản lý khóa Reseller API": "Manage Reseller API keys",
    "Khóa chỉ hiện một lần khi tạo hoặc xoay. Bảng không hiển thị token hay hash.":
        "Keys are shown once when issued or rotated. Tokens and hashes are never displayed in tables.",
    "Tên đại lý": "Reseller name", "Cấp khóa": "Issue key", "Lượt trong phút hiện tại": "Requests this minute",
    "Hồ sơ": "Profile", "Dùng gần nhất": "Last used", "Hồ sơ đăng ký tự phục vụ": "Self-service applications",
    "Ngày tạo": "Created", "ID đơn": "Order ID", "Stock giả lập": "Mock stock",
    "Mock VND đã xác nhận · 7 ngày UTC gần nhất": "Confirmed mock VND · last 7 UTC days",
    "None thanh toán Mock VND trong 7 ngày gần nhất.": "No mock VND payments in the last 7 days.",
    "Orders theo trạng thái": "Orders by status", "None đơn hàng.": "No orders.",
    "Stock thấp nhất · tối đa 8 sản phẩm": "Lowest stock · up to 8 products",
    " sản phẩm": " products", " khách": " customers",
    "0 đ": "0 VND", "Kho giả lập": "Mock inventory", "Không có thông báo cần đối soát.": "No notifications need review.",
    "50 khách đăng ký gần nhất": "50 most recent customers", "None khách đăng ký.": "No registered customers.",
    "50 khóa đại lý cấp gần nhất": "50 most recently issued reseller keys",
    "Chưa cấp khóa đại lý.": "No reseller keys have been issued.",
    "Biên gộp ước tính từ đơn đã thanh toán (VND, chưa trừ phí)":
        "Estimated gross margin from paid orders (VND, before fees)",
    "Có giá vốn / đơn đã trả": "Orders with cost / paid", "Doanh thu đơn có ảnh chụp": "Revenue with captured cost",
    "Cost đã chụp": "Captured cost", "Biên gộp ước tính": "Estimated gross margin",
    "Thay đổi quy tắc giá": "Pricing rule changes", "None thay đổi quy tắc giá.": "No pricing rule changes.",
    "Thay đổi danh mục giả lập": "Mock catalog changes", "None thay đổi danh mục.": "No catalog changes.",
    "Thay đổi thông tin sản phẩm": "Product detail changes", "None thay đổi thông tin sản phẩm.": "No product detail changes.",
    "Chi tiết chỉ có trạng thái; nội dung giao và mã thanh toán không hiển thị.":
        "Only order status is shown; delivery content and payment identifiers are hidden.",
    "Chờ đối soát": "Needs review", "Refund chờ đối soát": "Refund needs review", "Refunded tiền": "Refunded",
    "ID sản phẩm": "Product ID", "Xuất kết quả:": "Export results:", " đơn": " orders", " hồ sơ": " profiles",
    "Sổ tài chính: chưa có dữ liệu · ": "Financial ledger: no data · ", " events": " events",
    "Chỉ hiển thị mode và các cổng tắc không bí mật; trang này không sửa cấu hình.":
        "Displays only the mode and non-secret feature switches; this page does not edit configuration.",
    "Settings runtime (chỉ đọc)": "Runtime settings (read-only)", "Cấu hình": "Setting",
    "Chế độ cửa hàng": "Shop mode", "Cho phép mua trực tiếp": "Live purchase enabled",
    "Gửi thông báo nhập kho giả lập": "Send mock restock notifications",
    "Gửi thông báo nhập kho CanBoSo": "Send CanBoSo restock notifications",
    "Internal inventory (chỉ MOCK)": "Internal inventory (MOCK only)", "Tắt": "Off",
    "Chờ thanh toán": "Awaiting payment", "Đã thanh toán": "Paid", "Đã giao": "Delivered",
    "Refund đang xử lý": "Refund in progress", "Refund cần đối soát": "Refund needs review",
    "Đã xác nhận giả lập": "Mock confirmed", "Đã hoàn": "Refunded",
    "Mã sản phẩm": "Product ID", "Xuất kết quả: CSV": "Export: CSV",
    "Quản lý khách hàng": "Customer management", "Danh mục": "Catalog", "Giá trị đơn": "Order value",
    "Không phân nhóm": "Uncategorized", "Chi tiết sản phẩm · thông tin sản phẩm mẫu": "Product details · mock product metadata",
    "Thông tin do BWD quản lý cho từng sản phẩm mẫu.": "BWD-managed metadata for each mock product.",
    "Thời hạn": "Duration", "Chính sách bảo hành": "Warranty policy", "Lưu thông tin": "Save details",
    "Category và ánh xạ do BWD sở hữu; dữ liệu catalog CanBoSo chỉ được đọc.":
        "Categories and mappings are owned by BWD; CanBoSo catalog data is read-only.",
    "BWD category (chỉ dùng khi phạm vi là nhóm)": "BWD category (only for category scope)",
    "Chế độ MOCK": "MOCK mode", "Page 1/1 · 1 sản phẩm": "Page 1/1 · 1 product",
    "Page 1/1 · 0 khách": "Page 1/1 · 0 customers", "Page 1/1 · 0 đơn": "Page 1/1 · 0 orders",
    "Stock giả lập": "Mock stock", "Mock VND đã xác nhận · 7 ngày UTC gần nhất": "Confirmed mock VND · last 7 UTC days",
    "None thanh toán Mock VND trong 7 ngày gần nhất.": "No mock VND payments in the last 7 days.",
    "Orders theo trạng thái": "Orders by status", "None đơn hàng.": "No orders.",
    "Stock thấp nhất · tối đa 8 sản phẩm": "Lowest stock · up to 8 products",
    "None khách đăng ký.": "No registered customers.", "Cost đã chụp": "Captured cost",
    "None thay đổi quy tắc giá.": "No pricing rule changes.", "None thay đổi danh mục.": "No catalog changes.",
    "None thay đổi thông tin sản phẩm.": "No product detail changes.",
    "Quản lý khóa Reseller API": "Manage Reseller API keys",
    "Hoàn tiền chờ đối soát": "Refund needs review", "Đã hoàn tiền": "Refunded",
    "Chỉ hiển thị mode và các công tắc không bí mật; trang này không sửa cấu hình.":
        "Displays only the mode and non-secret feature switches; this page does not edit configuration.",
    "Cài đặt runtime (chỉ đọc)": "Runtime settings (read-only)",
    "Kho mã nội bộ (chỉ MOCK)": "Internal inventory (MOCK only)",
    "Category và ánh xạ do BWD sở hữu; dữ liệu catalog CanBoSo chỉ được đọc.":
        "Categories and mappings are owned by BWD; CanBoSo catalog data is read-only.",
    "BWD category (chỉ dùng khi phạm vi là nhóm)": "BWD category (only for category scope)",
    "Không phân nhóm": "Uncategorized", "Thời hạn": "Duration", "Chính sách bảo hành": "Warranty policy",
    "Lưu thông tin": "Save details",
    "Tồn kho giả lập": "Mock stock",
    "VND giả lập đã xác nhận · 7 ngày UTC gần nhất": "Confirmed mock VND · last 7 UTC days",
    "Chưa có thanh toán VND giả lập trong 7 ngày gần nhất.": "No mock VND payments in the last 7 days.",
    "Telegram Stars đã thu · 7 ngày UTC gần nhất": "Telegram Stars collected · last 7 UTC days",
    "Chưa có thanh toán Stars trong 7 ngày gần nhất.": "No Stars payments in the last 7 days.",
    "Đơn hàng theo trạng thái": "Orders by status", "Chưa có đơn hàng.": "No orders.",
    "Tồn kho thấp nhất · tối đa 8 sản phẩm": "Lowest stock · up to 8 products",
    "Chưa có số liệu tồn kho.": "No stock data.", "Kho giả lập": "Mock inventory",
    "Quản lý khóa API đại lý": "Manage Reseller API keys",
    "Khóa chỉ hiện một lần khi tạo hoặc xoay. Bảng không hiển thị token hay hash.":
        "Keys are shown once when issued or rotated. Tokens and hashes are never displayed in tables.",
    "Chưa có khách đăng ký.": "No registered customers.",
    "Chưa cấp khóa đại lý.": "No reseller keys issued.", "ID khóa": "Key ID",
    "Ngày đăng ký (UTC)": "Registration date (UTC)", "Đơn đã tạo": "Orders created",
    "Yêu cầu đang mở": "Open tickets", "Thay đổi danh mục giả lập": "Mock catalog changes",
    "Chưa có thay đổi danh mục.": "No catalog changes.", "Chưa có thay đổi quy tắc giá.": "No pricing rule changes.",
    "Chưa có thay đổi thông tin sản phẩm.": "No product detail changes.",
    "Tên đại lý": "Reseller name", "Cấp khóa": "Issue key", "Lượt trong phút hiện tại": "Requests this minute",
    "Chưa đồng bộ danh mục.": "Catalog has not been synced.",
    "Chưa có sản phẩm để chỉnh sửa.": "No products available to edit.",
    "Chi tiết sản phẩm · thông tin sản phẩm mẫu": "Product details · mock product metadata",
    "Thông tin do BWD quản lý cho từng sản phẩm mẫu.": "BWD-managed metadata for each mock product.",
    "Nhóm BWD (chỉ dùng khi phạm vi là nhóm)": "BWD category (only for category scope)",
    "Không có trạng thái gửi": "No delivery status",
    "BWD · Quản trị": "BWD · Administration", "BWD Auto Shop · Quản trị": "BWD Auto Shop · Administration",
    "BWD · Vận hành": "BWD · Operations", "BWD Auto Shop · Vận hành": "BWD Auto Shop · Operations",
    "BWD · Đại lý": "BWD · Resellers", "BWD Auto Shop · Đại lý": "BWD Auto Shop · Resellers",
    "BWD · Khách hàng": "BWD · Customers", "BWD Auto Shop · Khách hàng": "BWD Auto Shop · Customers",
    "BWD · Kho mã": "BWD · License inventory", "BWD Auto Shop · Kho mã": "BWD Auto Shop · License inventory",
    "BWD · Đơn hàng": "BWD · Orders", "BWD Auto Shop · Đơn hàng": "BWD Auto Shop · Orders",
    "BWD · Thanh toán": "BWD · Payments", "BWD Auto Shop · Thanh toán": "BWD Auto Shop · Payments",
    "BWD · Cài đặt": "BWD · Settings", "BWD Auto Shop · Cài đặt": "BWD Auto Shop · Settings",
    "Từ ngày ": "From ", "Đến ngày ": "To ", "Trạng thái ": "Status ",
    "Tên đại lý ": "Reseller name ", "Chưa có hồ sơ.": "No applications.",
    "Mã đơn": "Order ID", "Mã khách": "Customer ID", "Mã sản phẩm": "Product ID",
    "Tìm theo ID hoặc tên": "Search by ID or name", "Tìm theo tiền tố ID": "Search by ID prefix",
    "Gán nhóm cho sản phẩm (1)": "Assign categories to products (1)", "Tìm mã hoặc tên": "Search ID or name",
    "Quản lý nhóm sản phẩm BWD · MOCK": "Manage BWD product categories · MOCK",
    "Nhóm và ánh xạ do BWD sở hữu; dữ liệu catalog CanBoSo chỉ được đọc.":
        "Categories and mappings are owned by BWD; CanBoSo catalog data is read-only.",
    "ID (0 để tạo mới)": "ID (0 to create)", "Tên ": "Name ", "Giá vốn ": "Cost ",
    "Tồn kho ": "Stock ", "Phạm vi ": "Scope ", "Mục ": "Target ",
    "Nhóm BWD (chỉ dùng khi phạm vi là nhóm) ": "BWD category (only for category scope) ",
    "Điểm cơ bản ": "Basis points ", "Xuất kết quả:": "Export results:",
    "Mã khách ": "Customer ID ", "Tìm đơn/sản phẩm ": "Search order/product ",
    "Mã đơn BWD ": "BWD order ID ", "Chi phí ": "Expense ", "Đơn vị ": "Currency ",
    "Tham chiếu hóa đơn ": "Invoice reference ", "Bằng chứng/ghi chú ": "Evidence/note ",
    "Tạo lúc (UTC)": "Created (UTC)", "Sổ tài chính: chưa có dữ liệu · 0 sự kiện": "Financial ledger: no data · 0 events",
    "Sổ tài chính: chưa có dữ liệu · 0 events": "Financial ledger: no data · 0 events",
    "Trang 1/1 · 0 khách": "Page 1/1 · 0 customers", "Trang 1/1 · 0 đơn": "Page 1/1 · 0 orders",
    "Trang 1/1 · 0 hồ sơ": "Page 1/1 · 0 records",
    "Trang 1/1 · 0 hồ sơ ": "Page 1/1 · 0 records ",
    "Giá vốn đã chụp": "Captured cost", "BWD category (chỉ dùng khi phạm vi là nhóm)": "BWD category (only for category scope)",
    "Trang ": "Page ", " hồ sơ": " records", " sự kiện": " events",
    "BWD Auto Shop · ": "BWD Auto Shop · ",
}


def translate_admin_html(body):
    """Translate exact known UI text nodes; leave dynamic and user-supplied text intact."""
    import re

    def translate_node(match):
        value = match.group(1)
        return ">" + ADMIN_EN.get(value, value) + "<"

    body = re.sub(r">([^<>]*)<", translate_node, body)
    body = body.replace('<html lang="vi">', '<html lang="en">')
    return body


def admin_translation_missing_keys(body):
    """Report catalogued Vietnamese text nodes still visible in an English page."""
    import re

    nodes = re.findall(r">([^<>]*)<", body)
    return tuple(sorted({node for node in nodes
                         if node in ADMIN_EN and ADMIN_EN[node] != node}))


def audit_sections(db, tables):
    sections = []
    if "admin_actions" in tables:
        rows = db.execute("""
            SELECT actor,action,target,value,created_at FROM admin_actions
            ORDER BY id DESC LIMIT 25
        """)
        sections.append(report_table(
            "Thay đổi quản trị gần đây", ("Người thực hiện", "Thao tác", "Mục", "Giá trị", "Thời điểm UTC"),
            rows, "Chưa có thao tác quản trị.",
        ))
    if "pricing_changes" in tables:
        rows = db.execute("""
            SELECT actor,scope,target,basis_points,created_at FROM pricing_changes
            ORDER BY id DESC LIMIT 25
        """)
        sections.append(report_table(
            "Thay đổi quy tắc giá", ("Người thực hiện", "Phạm vi", "Mục", "Điểm cơ bản", "Thời điểm UTC"),
            rows, "Chưa có thay đổi quy tắc giá.",
        ))
    if "product_changes" in tables:
        rows = db.execute("""
            SELECT product,operation,cost,stock,changed_at FROM product_changes
            ORDER BY id DESC LIMIT 25
        """)
        sections.append(report_table(
            "Thay đổi danh mục giả lập", ("Sản phẩm", "Thao tác", "Giá vốn", "Tồn kho", "Thời điểm UTC"),
            rows, "Chưa có thay đổi danh mục.",
        ))
    if "product_details_audit" in tables:
        rows = db.execute("""
            SELECT catalog,product_key,description_length,duration_length,
                   warranty_policy_length,changed_at
            FROM product_details_audit ORDER BY id DESC LIMIT 25
        """)
        sections.append(report_table(
            "Thay đổi thông tin sản phẩm", ("Danh mục", "Mã sản phẩm", "Mô tả (ký tự)",
                                            "Thời hạn (ký tự)", "Bảo hành (ký tự)", "Thời điểm UTC"),
            rows, "Chưa có thay đổi thông tin sản phẩm.",
        ))
    if "delivery_review_log" in tables:
        rows = db.execute("""
            SELECT order_id,decision,reviewed_at FROM delivery_review_log
            ORDER BY id DESC LIMIT 25
        """)
        sections.append(report_table(
            "Đối soát gửi gần đây", ("Đơn BWD", "Quyết định", "Thời điểm UTC"), rows,
            "Chưa có quyết định đối soát.",
        ))
    if "supplier_observations" in tables:
        rows = db.execute("""
            SELECT order_id,status,checked_at FROM supplier_observations
            ORDER BY id DESC LIMIT 25
        """)
        sections.append(report_table(
            "Quan sát đơn nhà cung cấp", ("Đơn BWD", "Trạng thái", "Thời điểm UTC"), rows,
            "Chưa có lần đối chiếu nhà cung cấp.",
        ))
    return "".join(sections)


def gross_contribution_section(db, tables):
    if "order_cost_snapshots" not in tables:
        return ""
    paid = []
    if "mock_payments" in tables:
        paid.append("EXISTS (SELECT 1 FROM mock_payments mp WHERE mp.order_id=o.id)")
    if "stars_invoices" in tables:
        refund_filter = (
            "AND NOT EXISTS (SELECT 1 FROM stars_refunds r "
            "WHERE r.order_id=i.order_id AND r.state='REFUNDED')"
            if "stars_refunds" in tables else ""
        )
        paid.append(
            "EXISTS (SELECT 1 FROM stars_invoices i WHERE i.order_id=o.id "
            "AND i.charge_id IS NOT NULL " + refund_filter + ")"
        )
    if not paid:
        return ""
    row = db.execute("""
        SELECT COUNT(*) AS paid_orders,COUNT(c.order_id) AS captured_orders,
               COALESCE(SUM(CASE WHEN c.order_id IS NOT NULL THEN o.total END),0) AS revenue,
               COALESCE(SUM(c.total_cost),0) AS cost,
               COALESCE(SUM(CASE WHEN c.order_id IS NOT NULL THEN o.total-c.total_cost END),0) AS contribution
        FROM orders o LEFT JOIN order_cost_snapshots c ON c.order_id=o.id
        WHERE (""" + " OR ".join(paid) + ")").fetchone()
    return report_table(
        "Biên gộp ước tính từ đơn đã thanh toán (VND, chưa trừ phí)",
        ("Có giá vốn / đơn đã trả", "Doanh thu đơn có ảnh chụp", "Giá vốn đã chụp", "Biên gộp ước tính"),
        [(f"{row['captured_orders']} / {row['paid_orders']}", f"{row['revenue']:,}",
          f"{row['cost']:,}", f"{row['contribution']:,}")],
        "Chưa có đơn đã thanh toán.",
    )


def delivery_review_section(shop, csrf, *, enabled):
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "stars_jobs" not in tables:
            return ""
        rows = db.execute("""
            SELECT j.order_id,o.owner,j.state FROM stars_jobs j
            JOIN orders o ON o.id=j.order_id
            WHERE j.state IN ('NEEDS_REVIEW','SENDING') ORDER BY o.rowid LIMIT 25
        """).fetchall()
    if not rows:
        return "<h2>Đối soát gửi Telegram</h2><p>Không có lượt gửi cần đối soát.</p>"
    items = []
    for row in rows:
        order, owner, state = row
        if state == "SENDING":
            action = "Đang gửi hoặc tiến trình dừng giữa chừng. Dừng worker; xử lý bằng review_delivery.py sau khi đối chiếu."
        elif enabled:
            action = f"""<form method="post" action="/delivery-review">
<input type="hidden" name="csrf" value="{csrf}">
<input type="hidden" name="order" value="{escape(order)}">
<label>Kết quả <select name="action"><option value="confirm-sent">Đã giao</option>
<option value="retry">Đã xác minh chưa giao, thử lại</option></select></label>
<label>Ghi chú đối soát <input name="evidence" maxlength="200" required></label>
<button>Lưu kết quả</button></form>"""
        else:
            action = "Cần cấu hình khóa giao hàng phù hợp để cập nhật."
        items.append(
            f"<tr><td>{escape(order)}</td><td>{owner}</td><td>{state}</td><td>{action}</td></tr>"
        )
    warning = ("Dừng worker trước khi đối soát. Chỉ chọn thử lại sau khi xác nhận khách chưa nhận tin; "
               "chọn Đã giao nếu tin đã tới. Ghi mã đối chiếu ngắn, không ghi nội dung giao hàng.")
    return (f"<h2>Đối soát gửi Telegram</h2><p>{warning}</p>"
            "<table><thead><tr><th>Đơn</th><th>Khách</th><th>Trạng thái</th><th>Kết quả</th></tr></thead>"
            f"<tbody>{''.join(items)}</tbody></table>")


def restock_review_section(shop, csrf):
    sources = (
        ("mock", "restock_inbox", "restock_events", "Kho giả lập"),
        ("canboso", "supplier_restock_inbox", "supplier_restock_events", "CanBoSo"),
    )
    pending, history = [], []
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        for source, inbox, events, label in sources:
            if inbox not in tables or events not in tables:
                continue
            pending.extend((source, label, row) for row in db.execute(
                f"SELECT i.owner,i.event,i.send_state,e.product,e.name,e.occurred_at "
                f"FROM {inbox} i JOIN {events} e ON e.id=i.event "
                "WHERE i.send_state='NEEDS_REVIEW' ORDER BY i.event DESC,i.owner LIMIT 25"
            ).fetchall())
            review_table = f"{inbox.removesuffix('_inbox')}_delivery_reviews"
            if review_table in tables:
                history.extend((label, row) for row in db.execute(
                    f"SELECT owner,event,decision,evidence,actor,reviewed_at FROM {review_table} "
                    "ORDER BY id DESC LIMIT 25"
                ).fetchall())
    if not pending and not history:
        return ""
    items = []
    for source, label, row in pending:
        items.append(
            f"<tr><td>{label}</td><td>{row['owner']}</td><td>{row['event']}</td>"
            f"<td>{row['product']} · {escape(row['name'][:120])}</td>"
            f"<td>{escape(row['occurred_at'])}</td><td><form method='post' action='/restock-review'>"
            f"<input type='hidden' name='csrf' value='{escape(csrf, quote=True)}'>"
            f"<input type='hidden' name='source' value='{source}'>"
            f"<input type='hidden' name='owner' value='{row['owner']}'>"
            f"<input type='hidden' name='event' value='{row['event']}'>"
            "<label>نتيجة <select name='action'><option value='confirm-sent'>Đã gửi</option>"
            "<option value='retry'>Đã xác minh chưa gửi, thử lại</option></select></label>"
            "<label>Ghi chú <input name='evidence' maxlength='200' required></label>"
            "<button>Lưu đối soát</button></form></td></tr>"
        )
    recent = "".join(
        f"<tr><td>{label}</td><td>{row['owner']}</td><td>{row['event']}</td>"
        f"<td>{escape(row['decision'])}</td><td>{escape(row['evidence'])}</td>"
        f"<td>{row['actor']} · {escape(row['reviewed_at'])}</td></tr>"
        for label, row in history[:25]
    )
    warning = ("Thông báo SENDING quá 60 giây được chuyển sang NEEDS_REVIEW và không tự gửi lại. "
               "Dừng worker, xác minh Telegram; chỉ chọn thử lại khi đã xác nhận người nhận chưa nhận tin.")
    review_table = (
        "<table><thead><tr><th>Nguồn</th><th>Khách</th><th>Mã sự kiện</th><th>Sản phẩm</th>"
        "<th>Thời gian</th><th>Đối soát</th></tr></thead><tbody>" + "".join(items) + "</tbody></table>"
        if items else "<p>Không có thông báo cần đối soát.</p>"
    )
    history_table = (
        "<h3>Lịch sử đối soát nhập kho</h3><table><thead><tr><th>Nguồn</th><th>Khách</th>"
        "<th>Mã sự kiện</th><th>Quyết định</th><th>Ghi chú</th><th>Quản trị · thời gian</th>"
        "</tr></thead><tbody>" + recent + "</tbody></table>"
        if recent else ""
    )
    return f"<h2>Đối soát thông báo nhập kho</h2><p>{warning}</p>{review_table}{history_table}"


def operations(shop, mode, *, csrf="", delivery_review_enabled=False):
    with closing(shop.connect()) as db:
        db.execute("BEGIN")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        customers = db.execute("""
            WITH recent AS (
                SELECT id,joined_at FROM customers ORDER BY joined_at DESC,id DESC LIMIT 50
            )
            SELECT c.id,c.joined_at,COUNT(o.id),
                   (SELECT COUNT(*) FROM tickets t WHERE t.owner=c.id AND t.status='OPEN')
            FROM recent c LEFT JOIN orders o ON o.owner=c.id
            GROUP BY c.id,c.joined_at ORDER BY c.joined_at DESC,c.id DESC
        """)
        sections = [report_table("50 khách đăng ký gần nhất", ("Mã khách", "Ngày đăng ký (UTC)",
                                 "Đơn đã tạo", "Yêu cầu đang mở"), customers, "Chưa có khách đăng ký.")]
        if "reseller_keys" in tables:
            keys = db.execute("""
                SELECT id,substr(label,1,120),CASE revoked WHEN 0 THEN 'Đang hoạt động' ELSE 'Đã thu hồi' END
                FROM reseller_keys ORDER BY id DESC LIMIT 50
            """)
            sections.append(report_table("50 khóa đại lý cấp gần nhất", ("ID khóa", "Đại lý", "Trạng thái"),
                                         keys, "Chưa cấp khóa đại lý."))
        if {"canboso_products", "canboso_snapshot"} <= tables:
            snapshot = db.execute("""
                SELECT datetime(fetched_at,'unixepoch'),fetched_at,
                       (SELECT COUNT(*) FROM canboso_products WHERE active=1)
                FROM canboso_snapshot WHERE singleton=1
            """).fetchone()
            rows = []
            if snapshot:
                age = time() - snapshot[1]
                rows.append((snapshot[0], f"{int(age):,}" if age >= 0 else "Thời điểm ở tương lai", snapshot[2]))
            sections.append(report_table("Lần đồng bộ danh mục CanBoSo", ("Mốc dữ liệu (UTC)",
                                         "Tuổi dữ liệu (giây)", "Sản phẩm đang hiện"), rows,
                                         "Chưa đồng bộ danh mục."))
        stages = (
            ("supplier_jobs", "Mua từ nhà cung cấp", "PURCHASING"),
            ("stars_jobs", "Giao qua Telegram", "SENDING"),
            ("stars_refunds", "Hoàn Stars", "REQUESTING"),
        )
        queries, parameters = [], []
        for table, label, pending in stages:
            if table in tables:
                queries.append(f"SELECT o.rowid AS placed, j.order_id AS code, ? AS stage, j.state AS state "
                               f"FROM {table} j JOIN orders o ON o.id=j.order_id WHERE j.state IN ('NEEDS_REVIEW',?)")
                parameters.extend((label, pending))
        if queries:
            jobs = db.execute("SELECT code,stage,state FROM (" + " UNION ALL ".join(queries) +
                              ") ORDER BY (state='NEEDS_REVIEW') DESC, placed, stage LIMIT 50", parameters)
            sections.append(report_table("Tác vụ cần đối soát hoặc đang xử lý (tối đa 50)",
                                         ("Mã đơn BWD", "Công đoạn", "Trạng thái"), jobs,
                                         "Không có tác vụ cần đối soát hoặc đang xử lý."))
        sections.append(gross_contribution_section(db, tables))
        sections.append(audit_sections(db, tables))
    sections.append(delivery_review_section(shop, csrf, enabled=delivery_review_enabled))
    sections.append(restock_review_section(shop, csrf))
    if mode == "MOCK":
        sections.append(mock_delivery_review_section(shop, csrf))
    if "supplier_jobs" in tables:
        sections.append("<p>Đơn nhà cung cấp cần đối soát chỉ được tra cứu theo mã đã biết; "
                        "endpoint hiện có không trả dữ liệu giao nên dashboard không tự hoàn tất đơn.</p>")
    return admin_page("Vận hành", f'<p>Chế độ {escape(mode)}</p>' + "".join(sections))


def mock_delivery_review_section(shop, csrf):
    with closing(shop.connect()) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "mock_delivery_reviews" not in tables:
            return ""
        rows = db.execute(
            "SELECT r.order_id,r.reason,o.owner,p.name,o.qty FROM mock_delivery_reviews r "
            "JOIN orders o ON o.id=r.order_id JOIN products p ON p.id=o.product "
            "ORDER BY r.created_at,r.order_id LIMIT 50"
        ).fetchall()
    if not rows:
        return "<h2>Đối soát giao MOCK</h2><p>Không có đơn cần đối soát.</p>"
    items = []
    for row in rows:
        action = ""
        if shop.internal_inventory is not None:
            action = f"""<form method="post" action="/mock-delivery-review">
<input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="order" value="{escape(row['order_id'])}">
<label>Ghi chú <input name="evidence" maxlength="200" required></label><button>Thử lại sau khi xử lý kho</button></form>"""
        else:
            action = "Cần cấu hình INTERNAL_INVENTORY_KEY để xử lý."
        items.append(
            f"<tr><td>{escape(row['order_id'])}</td><td>{row['owner']}</td><td>{escape(row['name'])}</td>"
            f"<td>{row['qty']}</td><td>{escape(row['reason'])}</td><td>{action}</td></tr>"
        )
    return ("<h2>Đối soát giao MOCK</h2><p>Đơn lỗi được giữ khỏi hàng đợi tự động. Thử lại chỉ bỏ cách ly sau khi "
            "khóa đúng và đủ mã khả dụng đã được xác minh.</p><table><thead><tr><th>Đơn</th><th>Khách</th>"
            "<th>Sản phẩm</th><th>Số lượng</th><th>Lý do</th><th>Thao tác</th></tr></thead><tbody>"
            + "".join(items) + "</tbody></table>")


def admin_page(title, contents):
    navigation = "".join(
        f'<a href="{url}"' + (' aria-current="page"' if title == heading else '') + f'>{label}</a>'
        for url, heading, label in (("/", "Quản trị", "Tổng quan"), ("/operations", "Vận hành", "Vận hành"),
                                   ("/resellers", "Đại lý", "API đại lý"),
                                   ("/customers", "Khách hàng", "Khách hàng"),
                                   ("/internal-inventory", "Kho mã", "Kho mã nội bộ"),
                                   ("/orders", "Đơn hàng", "Đơn hàng"),
                                   ("/payments", "Thanh toán", "Thanh toán"),
                                   ("/settings", "Cài đặt", "Cài đặt"))
    )
    return f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BWD · {title}</title>
<style>
body{{background:#101522;color:#edf0f7;font:16px system-ui;margin:0;padding:24px}}
.layout{{max-width:1300px;margin:auto;display:grid;grid-template-columns:10rem minmax(0,1fr);gap:24px}}
main{{min-width:0}} section{{display:flex;gap:12px;flex-wrap:wrap}}
section div{{background:#1d2941;border-radius:12px;padding:18px;flex:1;min-width:150px}}
b{{font-size:1.5rem}} table{{width:100%;border-collapse:collapse}}
td,th{{text-align:left;padding:10px;border-bottom:1px solid #44516b;overflow-wrap:anywhere}}
nav{{align-self:start;position:sticky;top:24px;display:grid;gap:4px}}
nav a{{color:#a9cdff;padding:8px}} nav [aria-current]{{background:#1d2941;color:#fff;border-radius:6px}}
.chart-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:16px;margin:20px 0}}
.chart-panel{{margin:0;padding:16px;background:#171f31;border:1px solid #34415a;border-radius:12px;min-width:0}}
.chart-panel figcaption{{font-weight:700;margin-bottom:12px}}
.bar-chart{{list-style:none;margin:0;padding:0;display:grid;gap:10px}}
.bar-chart li{{display:grid;grid-template-columns:minmax(90px,1fr) minmax(50px,1.6fr) auto;gap:8px;align-items:center}}
.bar-track{{height:10px;background:#2a354a;border-radius:8px;overflow:hidden}}
.bar-fill{{display:block;height:100%;background:#78a9ff;border-radius:8px}}
@media(max-width:700px){{.layout{{display:block}}nav{{position:static;display:flex}}body{{padding:12px}}}}
@media(max-width:480px){{.bar-chart li{{grid-template-columns:minmax(70px,1fr) minmax(40px,1fr)}}.bar-chart li strong{{grid-column:1/-1}}}}
button{{padding:8px;background:#a9cdff;color:#101522;border:0;border-radius:6px}}
</style><div class="layout"><nav aria-label="Quản trị">{navigation}
<a href="/language?lang=en">English</a><a href="/language?lang=vi">Tiếng Việt</a></nav>
<main><h1>BWD Auto Shop · {title}</h1>{contents}</main></div></html>"""


def internal_inventory_page(shop, csrf):
    if shop.internal_inventory is None:
        return admin_page("Kho mã", "<p>Kho mã nội bộ chưa bật. Cấu hình INTERNAL_INVENTORY_KEY 32-byte hex rồi khởi động lại.</p>")
    with closing(shop.connect()) as db:
        products = db.execute("SELECT id,name,stock FROM products ORDER BY id").fetchall()
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        mapped = {}
        if "internal_inventory_products" in tables:
            mapped = {row["product"]: row["available"] for row in db.execute(
                "SELECT m.product,COUNT(i.id) AS available FROM internal_inventory_products m "
                "LEFT JOIN internal_inventory_items i ON i.product=m.product AND i.state='AVAILABLE' "
                "GROUP BY m.product")}
    options = "".join(
        f'<option value="{row["id"]}">{escape(row["name"][:100])} · #{row["id"]} · tồn {row["stock"]}</option>'
        for row in products if row["id"] in mapped or row["stock"] == 0
    )
    rows = "".join(
        f'<tr><td>#{row["id"]} · {escape(row["name"])}</td><td>{mapped[row["id"]]}</td></tr>'
        for row in products if row["id"] in mapped
    ) or "<tr><td colspan='2'>Chưa gán sản phẩm nào vào kho mã.</td></tr>"
    return admin_page("Kho mã", internal_inventory_contents(shop, csrf, options, rows))


def internal_inventory_contents(shop, csrf, options=None, rows=None):
    if options is None:
        with closing(shop.connect()) as db:
            products = db.execute("SELECT id,name,stock FROM products ORDER BY id").fetchall()
            mapped = {row["product"]: row["available"] for row in db.execute(
                "SELECT m.product,COUNT(i.id) AS available FROM internal_inventory_products m "
                "LEFT JOIN internal_inventory_items i ON i.product=m.product AND i.state='AVAILABLE' "
                "GROUP BY m.product")}
        options = "".join(
            f'<option value="{row["id"]}">{escape(row["name"][:100])} · #{row["id"]} · tồn {row["stock"]}</option>'
            for row in products if row["id"] in mapped or row["stock"] == 0
        )
        rows = "".join(
            f'<tr><td>#{row["id"]} · {escape(row["name"])}</td><td>{mapped[row["id"]]}</td></tr>'
            for row in products if row["id"] in mapped
        ) or "<tr><td colspan='2'>Chưa gán sản phẩm nào vào kho mã.</td></tr>"
    items = shop.internal_inventory.admin_items()
    item_rows = "".join(
        f'<tr><td>#{row["product"]} · {escape(row["name"])}</td><td>{row["id"]}</td>'
        f'<td>{row["batch_id"] or "—"}</td><td>{escape(row["state"])}</td>'
        f'<td>{escape(row["expires_at"] or "Không hết hạn")}</td></tr>' for row in items
    ) or "<tr><td colspan='5'>Chưa có mã trong kho.</td></tr>"
    return f"""<p>Chỉ dành cho catalog MOCK. Mã được mã hóa trong SQLite; trang không đọc lại hoặc hiển thị mã đã nhập.</p>
<h2>Gán sản phẩm</h2><form method="post" action="/internal-inventory/enable">
<input type="hidden" name="csrf" value="{csrf}"><label>Sản phẩm <select name="product">{options}</select></label>
<button>Gán vào kho mã</button></form>
<h2>Nhập mã</h2><form method="post" action="/internal-inventory/import" enctype="multipart/form-data">
<input type="hidden" name="csrf" value="{csrf}"><label>Sản phẩm <select name="product">{options}</select></label>
<label>Tệp TXT, CSV hoặc XLSX <input type="file" name="file" accept=".txt,.csv,.xlsx"></label>
<label>Hết hạn (ISO-8601 kèm múi giờ) <input name="expires_at" maxlength="40" placeholder="2026-12-31T23:59:59+07:00"></label>
<label>Hoặc nhập mỗi mã một dòng <textarea name="codes" maxlength="200000" rows="10"></textarea></label>
<button>Nhập mã đã mã hóa</button></form>
<h2>Tồn kho mã khả dụng</h2><table><thead><tr><th>Sản phẩm</th><th>Số mã</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Lô và trạng thái</h2><p>Hiển thị ID nội bộ, không hiển thị giá trị mã. Tối đa 500 dòng gần nhất.</p>
<table><thead><tr><th>Sản phẩm</th><th>ID mã</th><th>Lô</th><th>Trạng thái</th><th>Hết hạn</th></tr></thead><tbody>{item_rows}</tbody></table>
<h2>Thu hồi mã khả dụng</h2><form method="post" action="/internal-inventory/expire">
<input type="hidden" name="csrf" value="{csrf}"><label>Sản phẩm <select name="product">{options}</select></label>
<label>ID mã, phân tách bằng dấu phẩy <input name="item_ids" maxlength="2000" required></label>
<label>Lý do <input name="reason" maxlength="200" required></label><button>Thu hồi khỏi tồn kho</button></form>"""


def dashboard(shop, csrf, *, mock_products=False, mode="MOCK", inventory_query="", inventory_page=1,
              category_query="", category_page=1):
    category_manager = ProductCategories(shop)
    with closing(shop.connect()) as db:
        db.execute("BEGIN")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        stats = [
            ("Khách hàng", db.execute("SELECT COUNT(*) FROM customers").fetchone()[0]),
            ("Đơn hàng", db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]),
        ]
        if mock_products:
            stats.append(("Tồn kho giả lập", db.execute("SELECT COALESCE(SUM(stock),0) FROM products").fetchone()[0]))
        order_rows = order_overview(db, tables)
        charts = dashboard_charts(db, tables, mode)
        payments = payment_section(db, tables)
        notifications = notification_section(db, tables, csrf)
        rules = db.execute(
            "SELECT scope, target, basis_points FROM pricing_rules ORDER BY scope,target LIMIT 50"
        ).fetchall()
    category_options = category_manager.categories()
    category_names = {str(row["id"]): row["name"] for row in category_options}
    prices = "".join(
        f"<li>{escape(r['scope'])} · "
        f"{escape(r['target'])}"
        f"{(' · ' + escape(category_names.get(r['target'], 'nhóm không còn tồn tại')) if r['scope'] == 'category' else '')}"
        f" · {r['basis_points']} điểm cơ bản</li>"
        for r in rules
    )
    category_price_choices = "".join(
        f'<option value="{row["id"]}">{escape(row["name"])} · #{row["id"]}</option>'
        for row in category_options
    )
    cards = "".join(f"<div><b>{value:,}</b><br>{label}</div>" for label, value in stats)
    rows = []
    care = CustomerCare(shop)
    tickets = ticket_rows(shop)
    threads = care.messages_for_tickets([row["id"] for row in tickets])
    for row in tickets:
        ident = row["id"]
        kind = "Bảo hành" if row["order_id"] else "Hỗ trợ"
        action = ""
        thread_state = threads.get(ident, {"messages": [], "total": 0})
        thread_messages = thread_state["messages"]
        thread = []
        if thread_state["total"] > len(thread_messages):
            thread.append(
                f"<p>Hiển thị {len(thread_messages)} phản hồi mới nhất; "
                f"còn {thread_state['total'] - len(thread_messages)} phản hồi cũ hơn.</p>"
            )
        for message in thread_messages:
            sender = "Quản trị" if message["sender"] == "ADMIN" else "Khách"
            body = escape(message["body"]).replace("\n", "<br>")
            thread.append(
                f"<p><strong>{sender} · {escape(message['created_at'])}</strong><br>{body}</p>"
            )
        if row["status"] == "OPEN":
            action = (
                f'<form method="post" action="/tickets/close">'
                f'<input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
                f'<button name="id" value="{ident}">Đóng yêu cầu</button></form>'
                f'<form method="post" action="/tickets/reply">'
                f'<input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
                f'<input type="hidden" name="id" value="{ident}">'
                f'<label>Phản hồi <textarea name="message" maxlength="500" required></textarea></label>'
                f'<button>Gửi phản hồi</button></form>'
            )
        if row["order_id"]:
            states = ("OPEN", "IN_REVIEW", "WAITING_CUSTOMER", "WAITING_SUPPLIER", "APPROVED",
                      "REJECTED", "REPLACEMENT_PENDING", "REFUND_PENDING", "RESOLVED", "CLOSED")
            choices = "".join(
                f'<option value="{state}"{" selected" if state == row["warranty_status"] else ""}>{state}</option>'
                for state in states
            )
            action += (
                f'<form method="post" action="/warranty/state"><input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
                f'<input type="hidden" name="id" value="{ident}"><label>Trạng thái <select name="state">{choices}</select></label>'
                f'<label>Lý do <input name="reason" maxlength="300" required></label><button>Cập nhật bảo hành</button></form>'
                f'<form method="post" action="/warranty/assign"><input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
                f'<input type="hidden" name="id" value="{ident}"><label>Admin ID <input name="admin_id" type="number" min="1" required></label>'
                f'<label>Ghi chú <input name="reason" maxlength="200" required></label><button>Gán phụ trách</button></form>'
                f'<form method="post" action="/warranty/expiry"><input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
                f'<input type="hidden" name="id" value="{ident}"><label>Hạn ISO-8601 hoặc để trống <input name="expires_at" maxlength="40" value="{escape(row["expires_at"] or "", quote=True)}"></label>'
                f'<label>Chính sách/nguồn xác minh <input name="reason" maxlength="200" required></label><button>Lưu eligibility</button></form>'
            )
            if shop.warranty_attachments is not None:
                attachments = shop.warranty_attachments.list_for_owner(row["owner"], ident)
                listed = " · ".join(
                    f'<a href="/warranty-attachments/{item["id"]}?evidence=Warranty+review">'
                    f'{escape(item["filename"])} · {item["size"]:,} B</a>' for item in attachments
                ) or "Chưa có tệp bằng chứng."
                action += (
                    f"<p>Bằng chứng mã hóa: {listed}</p>"
                    '<form method="post" action="/warranty/attachment" enctype="multipart/form-data">'
                    f'<input type="hidden" name="csrf" value="{escape(csrf, quote=True)}">'
                    f'<input type="hidden" name="ticket" value="{ident}">'
                    '<label>Tệp ảnh/PDF <input type="file" name="file" accept="image/jpeg,image/png,image/webp,application/pdf" required></label>'
                    '<label>Lý do/ghi chú <input name="evidence" maxlength="200" required></label>'
                    '<button>Lưu bằng chứng mã hóa</button></form>'
                )
        rows.append(
            f"<tr><td>{ident}</td><td>{kind}</td><td>{escape(row['body'])}</td>"
            f"<td>{escape(row['warranty_status'] or row['status'])} · {escape(row['eligibility'] or '—')} · "
            f"{escape(row['expires_at'] or 'no expiry')} · admin {row['assigned_admin'] or '—'}</td>"
            f"<td>{''.join(thread)}</td><td>{action}</td></tr>"
        )
    return admin_page("Quản trị", f"""<section>{cards}</section>
{charts}
{payments}
{notifications}
{supplier_health_section(shop, mode)}
{reseller_section(shop, csrf)}
<h2>Đơn hàng gần đây</h2>
<table><thead><tr><th>Mã đơn</th><th>Sản phẩm</th><th>Số lượng</th><th>Giá trị</th>
<th>Trạng thái</th></tr></thead><tbody>{order_rows}</tbody></table>
{inventory_section(shop, csrf, mode=mode, editable=mock_products,
                   query=inventory_query, page=inventory_page)}
{category_section(shop, csrf, mode, category_manager,
                   query=category_query, page=category_page)}
{product_details_section(shop, csrf, mode)}
<h2>Quy tắc giá</h2>
<form method="post" action="/pricing">
<input type="hidden" name="csrf" value="{csrf}">
<label>Phạm vi <select name="scope"><option value="shop">Toàn shop</option>
<option value="kind">Loại hàng</option><option value="category">Nhóm BWD</option><option value="sku">SKU</option></select></label>
<label>Mục <input name="target" value="*" maxlength="128" required></label>
<label>Nhóm BWD (chỉ dùng khi phạm vi là nhóm) <select name="category_id">
<option value="">Chọn nhóm</option>{category_price_choices}</select></label>
<label>Điểm cơ bản <input name="points" type="number" min="0" max="100000" value="1300" required></label>
<button>Lưu quy tắc</button></form><ul>{prices}</ul>
<h2>Yêu cầu mới nhất</h2><table><thead><tr><th>Mã</th><th>Loại</th><th>Nội dung</th>
<th>Trạng thái</th><th>Trao đổi</th><th>Thao tác</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
""")


def handler_for(shop, password, *, mode="MOCK"):
    if not password:
        raise ValueError("Cần cấu hình ADMIN_PASSWORD.")
    care = CustomerCare(shop)
    TelegramAdmin(shop, (), mock=mode == "MOCK")  # Creates the shared admin action log.
    products = ProductAdmin(shop) if mode == "MOCK" else None
    product_details = ProductDetails(shop)
    resellers = Resellers(shop)
    key_name = {"STARS_TEST": "STARS_TEST_DELIVERY_KEY",
                "LIVE_PURCHASE": "LIVE_DELIVERY_KEY"}.get(mode)
    try:
        delivery_key = bytes.fromhex(os.getenv(key_name, "")) if key_name else None
    except ValueError:
        delivery_key = None
    if delivery_key is not None and len(delivery_key) != 32:
        delivery_key = None
    if products is not None:
        Restock(shop)
    categories = ProductCategories(shop)
    expected = b"Basic " + base64.b64encode(("admin:" + password).encode())
    csrf = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body="", headers=(), content_type="text/html; charset=utf-8"):
            if isinstance(body, str) and content_type.startswith("text/html"):
                cookie = SimpleCookie()
                try:
                    cookie.load(self.headers.get("Cookie", ""))
                except Exception:
                    cookie = SimpleCookie()
                if cookie.get("bwd_admin_lang") and cookie["bwd_admin_lang"].value == "en":
                    body = translate_admin_html(body)
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
            )
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def authorized(self):
            if hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected):
                return True
            self.respond(401, "Cần đăng nhập.", (("WWW-Authenticate", 'Basic realm="BWD"'),))
            return False

        def do_GET(self):
            if self.authorized():
                parsed = urlsplit(self.path)
                query = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=10)
                if parsed.path == "/language":
                    locale = query.get("lang", [""])[0]
                    if locale not in ("vi", "en"):
                        self.respond(400)
                        return
                    self.respond(303, "", (("Location", "/"),
                                             ("Set-Cookie", f"bwd_admin_lang={locale}; Path=/; HttpOnly; SameSite=Strict; Max-Age=31536000")))
                elif parsed.path == "/":
                    inventory_query = query.get("inventory_q", [""])[0]
                    inventory_page = query.get("inventory_page", ["1"])[0]
                    category_query = query.get("category_q", [""])[0]
                    category_page = query.get("category_page", ["1"])[0]
                    if (len(inventory_query) > 80 or len(category_query) > 80
                            or not inventory_page.isascii() or not inventory_page.isdigit()
                            or len(inventory_page) > 10 or not category_page.isascii()
                            or not category_page.isdigit() or len(category_page) > 10):
                        self.respond(400)
                        return
                    self.respond(200, dashboard(
                        shop, csrf, mock_products=products is not None, mode=mode,
                        inventory_query=inventory_query, inventory_page=int(inventory_page),
                        category_query=category_query, category_page=int(category_page),
                    ))
                elif parsed.path == "/operations":
                    self.respond(200, operations(shop, mode, csrf=csrf,
                                                 delivery_review_enabled=delivery_key is not None))
                elif parsed.path == "/resellers":
                    self.respond(200, admin_page("Đại lý", reseller_section(shop, csrf)))
                elif parsed.path == "/internal-inventory":
                    if mode != "MOCK":
                        self.respond(403)
                        return
                    self.respond(200, internal_inventory_page(shop, csrf))
                elif parsed.path == "/settings":
                    self.respond(200, settings_section(mode))
                elif parsed.path == "/customers":
                    page = query.get("page", ["1"])[0]
                    owner = query.get("owner", [""])[0]
                    if (not page.isascii() or not page.isdigit() or len(page) > 10
                            or len(owner) > 19):
                        self.respond(400)
                        return
                    self.respond(200, customers_page(shop, int(page), owner or None))
                elif parsed.path.startswith("/customers/"):
                    owner = parsed.path.removeprefix("/customers/")
                    if not owner.isascii() or not owner.isdigit() or len(owner) > 19:
                        self.respond(400)
                        return
                    self.respond(200, customer_detail_page(shop, owner))
                elif parsed.path == "/orders/export":
                    format_name = query.get("format", ["xlsx"])[0]
                    try:
                        filters = export_filters(
                            date_from=query.get("date_from", [""])[0],
                            date_to=query.get("date_to", [""])[0],
                            status=query.get("status", [""])[0],
                            product_id=query.get("product_id", [""])[0],
                        )
                        data = export_admin_orders(shop, filters=filters, format_name=format_name)
                    except ValueError as error:
                        self.respond(400, admin_page("Đơn hàng", f"<p>{escape(str(error))}</p>"))
                        return
                    is_xlsx = format_name == "xlsx"
                    filename = "bwd-orders.xlsx" if is_xlsx else "bwd-orders.csv"
                    mime_type = ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                                 if is_xlsx else "text/csv; charset=utf-8")
                    self.respond(200, data, (("Content-Disposition", f'attachment; filename="{filename}"'),),
                                 content_type=mime_type)
                elif parsed.path.startswith("/orders/"):
                    order_id = unquote(parsed.path.removeprefix("/orders/"))
                    self.respond(200, order_detail_page(shop, order_id))
                elif parsed.path == "/orders":
                    page = query.get("page", ["1"])[0]
                    if not page.isascii() or not page.isdigit() or len(page) > 10:
                        self.respond(400)
                        return
                    try:
                        filters = export_filters(
                            date_from=query.get("date_from", [""])[0],
                            date_to=query.get("date_to", [""])[0],
                            status=query.get("status", [""])[0],
                            product_id=query.get("product_id", [""])[0],
                        )
                    except ValueError as error:
                        self.respond(400, admin_page("Đơn hàng", f"<p>{escape(str(error))}</p>"))
                        return
                    self.respond(200, orders_page(shop, int(page), filters=filters))
                elif parsed.path == "/payments":
                    page = query.get("page", ["1"])[0]
                    if not page.isascii() or not page.isdigit() or len(page) > 10:
                        self.respond(400)
                        return
                    payment_filters = {key: query.get(key, [""])[0]
                                       for key in ("date_from", "date_to", "owner", "search", "status")}
                    try:
                        html = payments_page(shop, int(page), filters=payment_filters, csrf=csrf)
                    except ValueError as error:
                        self.respond(400, admin_page("Thanh toán", f"<p>{escape(str(error))}</p>"))
                        return
                    self.respond(200, html)
                elif parsed.path.startswith("/warranty-attachments/"):
                    if shop.warranty_attachments is None:
                        self.respond(404)
                        return
                    raw_id = parsed.path.removeprefix("/warranty-attachments/")
                    evidence = query.get("evidence", [""])[0]
                    if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 19:
                        self.respond(404)
                        return
                    try:
                        attachment = shop.warranty_attachments.read_admin(
                            int(raw_id), actor=0, evidence=evidence,
                        )
                    except ValueError:
                        self.respond(404)
                        return
                    filename = quote(attachment["filename"])
                    self.respond(200, attachment["data"], (
                        ("Content-Disposition", f"attachment; filename*=UTF-8''{filename}"),
                        ("X-Content-Type-Options", "nosniff"),
                    ), content_type=attachment["mime_type"])
                else:
                    self.respond(404)

        def do_POST(self):
            if not self.authorized():
                return
            reseller_paths = ("/resellers/issue", "/resellers/revoke", "/resellers/rotate",
                              "/reseller-profiles/approve", "/reseller-profiles/suspend")
            action_paths = ("/delivery-review", "/restock-review", "/mock-delivery-review",
                            "/warranty/state", "/warranty/assign", "/warranty/expiry",
                            "/warranty/notification-review")
            inventory_paths = ("/internal-inventory/enable", "/internal-inventory/import",
                               "/internal-inventory/expire")
            if self.path not in ("/tickets/close", "/tickets/reply", "/pricing", "/products", "/product-details",
                                 "/financial-events/expense", "/warranty/attachment",
                                 "/categories/create", "/categories/rename", "/categories/delete",
                                 "/categories/assign",
                                 *reseller_paths, *action_paths, *inventory_paths):
                self.respond(404)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                size_limit = (2_500_000 if self.path == "/internal-inventory/import" else
                              5_500_000 if self.path == "/warranty/attachment" else 8192)
                if not 0 < size <= size_limit:
                    raise ValueError
                body = self.rfile.read(size)
                content_type = self.headers.get("Content-Type", "")
                upload = None
                if content_type.lower().startswith("multipart/form-data"):
                    if self.path not in ("/internal-inventory/import", "/warranty/attachment"):
                        raise ValueError
                    form, upload = parse_inventory_upload(content_type, body)
                else:
                    form = parse_qs(body.decode(), keep_blank_values=True, max_num_fields=12)
                token, = form["csrf"]
            except (KeyError, ValueError):
                self.respond(400)
                return
            if not hmac.compare_digest(token.encode(), csrf.encode()):
                self.respond(403)
                return
            try:
                if self.path in inventory_paths:
                    if mode != "MOCK" or shop.internal_inventory is None:
                        self.respond(403)
                        return
                    raw_product, = form["product"]
                    if not raw_product.isascii() or not raw_product.isdigit() or len(raw_product) > 19:
                        raise ValueError
                    product = int(raw_product)
                    if not 0 < product < 2**63:
                        raise ValueError
                    if self.path.endswith("/enable"):
                        shop.internal_inventory.enable(product)
                        record_admin_change(shop, "enable_internal_inventory", product)
                        message = "Đã gán sản phẩm vào kho mã."
                    elif self.path.endswith("/expire"):
                        raw_ids, = form["item_ids"]
                        item_ids = [int(value) for value in raw_ids.split(",") if value]
                        reason, = form["reason"]
                        changed = shop.internal_inventory.expire_items(product, item_ids, reason)
                        record_admin_change(shop, "expire_internal_inventory", product,
                                            f"{changed} mã: {reason.strip()[:160]}")
                        message = f"Đã thu hồi {changed} mã đang khả dụng."
                    else:
                        expires_at, = form.get("expires_at", [""])
                        if upload and upload[2]:
                            filename, _mime_type, data = upload
                            extension = filename.rsplit(".", 1)[-1].casefold() if "." in filename else ""
                            if extension == "csv":
                                count = shop.internal_inventory.import_csv(product, data, expires_at=expires_at)
                            elif extension == "xlsx":
                                count = shop.internal_inventory.import_xlsx(product, data, expires_at=expires_at)
                            elif extension == "txt":
                                count = shop.internal_inventory.add(
                                    product, data.decode("utf-8-sig"), source="TXT", expires_at=expires_at,
                                )
                            else:
                                raise ValueError("Chỉ chấp nhận tệp TXT, CSV hoặc XLSX.")
                        else:
                            codes, = form["codes"]
                            count = shop.internal_inventory.add(
                                product, codes, source="TEXT", expires_at=expires_at,
                            )
                        record_admin_change(shop, "import_internal_inventory", product, str(count))
                        message = f"Đã nhập {count} mã; nội dung mã không được ghi vào audit."
                    self.respond(200, admin_page("Kho mã", f"<p>{escape(message)}</p>" +
                                                 internal_inventory_contents(shop, csrf)))
                    return
                elif self.path == "/warranty/attachment":
                    if shop.warranty_attachments is None or upload is None:
                        self.respond(403)
                        return
                    raw_ticket, = form["ticket"]
                    evidence, = form["evidence"]
                    filename, mime_type, data = upload
                    if (not raw_ticket.isascii() or not raw_ticket.isdigit() or len(raw_ticket) > 19
                            or not 0 < int(raw_ticket) < 2**63
                            or not 1 <= len(evidence.strip()) <= 200 or not data):
                        raise ValueError("Tệp hoặc thông tin hồ sơ không hợp lệ.")
                    ticket_id = int(raw_ticket)
                    with closing(shop.connect()) as db:
                        ticket = db.execute(
                            "SELECT owner FROM warranty_cases WHERE ticket_id=?", (ticket_id,),
                        ).fetchone()
                    if ticket is None:
                        raise ValueError("Không tìm thấy hồ sơ bảo hành.")
                    attachment_id = shop.warranty_attachments.add(
                        ticket["owner"], ticket_id, filename, mime_type, data, actor=0,
                    )
                    record_admin_change(shop, "add_warranty_attachment", ticket_id,
                                        f"attachment {attachment_id}: {evidence.strip()[:120]}")
                    self.respond(200, dashboard(
                        shop, csrf, mock_products=products is not None, mode=mode,
                    ))
                    return
                elif self.path == "/warranty/state":
                    raw_id, = form["id"]
                    state, = form["state"]
                    reason, = form["reason"]
                    if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 19:
                        raise ValueError
                    ticket_id = int(raw_id)
                    result = care.transition_warranty(ticket_id, state, 0, reason)
                    record_admin_change(shop, "warranty_status", ticket_id, result)
                elif self.path == "/warranty/assign":
                    raw_id, = form["id"]
                    raw_admin, = form["admin_id"]
                    reason, = form["reason"]
                    if (not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 19
                            or not raw_admin.isascii() or not raw_admin.isdigit() or len(raw_admin) > 19):
                        raise ValueError
                    ticket_id, admin_id = int(raw_id), int(raw_admin)
                    care.assign_warranty(ticket_id, admin_id, 0, reason)
                    record_admin_change(shop, "warranty_assignment", ticket_id, str(admin_id))
                elif self.path == "/warranty/expiry":
                    raw_id, = form["id"]
                    expires_at, = form["expires_at"]
                    reason, = form["reason"]
                    if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 19:
                        raise ValueError
                    ticket_id = int(raw_id)
                    eligibility = care.set_warranty_expiry(ticket_id, expires_at or None, 0, reason)
                    record_admin_change(shop, "warranty_eligibility", ticket_id, eligibility)
                elif self.path == "/warranty/notification-review":
                    raw_id, = form["id"]
                    decision, = form["decision"]
                    evidence, = form["evidence"]
                    if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 19:
                        raise ValueError
                    notification_id = int(raw_id)
                    if not 0 < notification_id < 2**63:
                        raise ValueError
                    try:
                        result = care.review_warranty_notification(notification_id, decision, evidence, 0)
                    except ValueError:
                        self.respond(409)
                        return
                    record_admin_change(shop, "warranty_notification_review", notification_id,
                                        f"{decision}:{result}")
                elif self.path == "/financial-events/expense":
                    request_id, = form["request_id"]
                    order_id, = form["order_id"]
                    raw_amount, = form["amount"]
                    currency, = form["currency"]
                    reference, = form.get("reference", [""])
                    evidence, = form["evidence"]
                    if (not 16 <= len(request_id) <= 100
                            or any(not (character.isascii() and (character.isalnum() or character in "_-"))
                                   for character in request_id)
                            or not 1 <= len(order_id) <= 128
                            or not raw_amount.isascii() or not raw_amount.isdigit() or len(raw_amount) > 13
                            or not 1 <= int(raw_amount) <= 1_000_000_000_000
                            or currency not in ("VND", "USD") or len(reference) > 200
                            or not 1 <= len(evidence.strip()) <= 500):
                        raise ValueError("Thông tin chi phí hoặc bằng chứng không hợp lệ.")
                    with closing(shop.connect()) as db:
                        if db.execute("SELECT 1 FROM orders WHERE id=?", (order_id,)).fetchone() is None:
                            raise ValueError("Không tìm thấy đơn BWD được tham chiếu.")
                    values = shop.financial_ledger.event_values(
                        idempotency_key="admin-expense:" + request_id,
                        event_type="SUPPLIER_EXPENSE", amount=-int(raw_amount), currency=currency,
                        source="ADMIN_WEB", order_id=order_id, reference=reference.strip() or None,
                        actor=0, evidence=evidence.strip(),
                    )
                    with closing(shop.connect()) as db, db:
                        db.execute("BEGIN IMMEDIATE")
                        shop.financial_ledger.record_in(db, values)
                    record_admin_change(shop, "supplier_expense", order_id,
                                        f"{currency} {-int(raw_amount)} · {evidence.strip()[:120]}")
                    self.respond(200, payments_page(shop, csrf=csrf))
                    return
                elif self.path == "/resellers/issue":
                    label, = form["label"]
                    label = label.strip()
                    if not 1 <= len(label) <= 120 or any(ord(character) < 32 for character in label):
                        raise ValueError
                    key_id, token = resellers.issue(label)
                    record_reseller_action(shop, "issue_reseller_key", key_id)
                    self.respond(200, admin_page("Đại lý", reseller_section(shop, csrf, revealed=token)))
                    return
                elif self.path in ("/reseller-profiles/approve", "/reseller-profiles/suspend"):
                    raw_owner, = form["owner"]
                    if not raw_owner.isascii() or not raw_owner.isdigit() or len(raw_owner) > 19:
                        raise ValueError
                    profile_owner = int(raw_owner)
                    if not 0 < profile_owner < 2**63:
                        raise ValueError
                    if self.path.endswith("/approve"):
                        changed = resellers.approve(profile_owner, 0)
                        action = "approve_reseller_profile"
                    else:
                        changed = resellers.suspend(profile_owner, 0)
                        action = "suspend_reseller_profile"
                    if not changed:
                        self.respond(409)
                        return
                    record_admin_change(shop, action, profile_owner)
                    self.respond(200, admin_page("Đại lý", reseller_section(shop, csrf)))
                    return
                elif self.path in ("/resellers/revoke", "/resellers/rotate"):
                    raw_id, = form["id"]
                    if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 18:
                        raise ValueError
                    key_id = int(raw_id)
                    if not 0 < key_id < 2**63:
                        raise ValueError
                    if self.path == "/resellers/revoke":
                        changed = resellers.revoke(key_id)
                        action = "revoke_reseller_key"
                        token = None
                    else:
                        token = resellers.rotate(key_id)
                        changed = token is not None
                        action = "rotate_reseller_key"
                    if not changed:
                        self.respond(404)
                        return
                    record_reseller_action(shop, action, key_id)
                    self.respond(200, admin_page("Đại lý", reseller_section(shop, csrf, revealed=token)))
                    return
                elif self.path == "/mock-delivery-review":
                    if mode != "MOCK" or shop.internal_inventory is None:
                        self.respond(403)
                        return
                    order, = form["order"]
                    evidence, = form["evidence"]
                    if not evidence.strip() or len(evidence) > 200:
                        raise ValueError
                    try:
                        changed = shop.retry_mock_delivery(order, evidence)
                    except ValueError:
                        self.respond(409)
                        return
                    if not changed:
                        self.respond(409)
                        return
                    self.respond(200, admin_page(
                        "Vận hành", f"<p>Đơn {escape(order)} đã được đưa lại vào hàng đợi MOCK.</p>"
                        + mock_delivery_review_section(shop, csrf)
                    ))
                    return
                elif self.path == "/delivery-review":
                    if delivery_key is None or mode not in ("STARS_TEST", "LIVE_PURCHASE"):
                        self.respond(403)
                        return
                    order, = form["order"]
                    action, = form["action"]
                    evidence, = form["evidence"]
                    if (not order or len(order) > 128 or action not in ("confirm-sent", "retry")
                            or not evidence.strip() or len(evidence) > 200):
                        raise ValueError
                    with closing(shop.connect()) as db:
                        current = db.execute(
                            "SELECT state FROM stars_jobs WHERE order_id=?", (order,)
                        ).fetchone()
                    if current is None or current[0] != "NEEDS_REVIEW":
                        self.respond(409)
                        return
                    from stars import Stars

                    result = Stars(shop, delivery_key).review_delivery(order, action, evidence)
                    self.respond(200, admin_page(
                        "Vận hành", f"<p>Đối soát đã lưu: {escape(order)} · {escape(result)}.</p>"
                        + delivery_review_section(shop, csrf, enabled=True)
                    ))
                    return
                elif self.path == "/restock-review":
                    source, = form["source"]
                    raw_owner, = form["owner"]
                    raw_event, = form["event"]
                    action, = form["action"]
                    evidence, = form["evidence"]
                    if (source not in ("mock", "canboso")
                            or any(not value.isascii() or not value.isdigit() or len(value) > 19
                                   for value in (raw_owner, raw_event))
                            or not 0 < int(raw_owner) < 2**63 or not 0 < int(raw_event) < 2**63
                            or action not in ("confirm-sent", "retry")
                            or not 1 <= len(evidence.strip()) <= 200):
                        raise ValueError
                    if source == "mock":
                        notifier = Restock(shop)
                    else:
                        from supplier_restock import SupplierRestock

                        notifier = SupplierRestock(shop, checkout=False)
                    try:
                        result = notifier.review_delivery(
                            int(raw_owner), int(raw_event), action, evidence, actor=0,
                        )
                    except ValueError:
                        self.respond(409)
                        return
                    self.respond(200, admin_page(
                        "Vận hành", f"<p>Đối soát thông báo đã lưu: {escape(result)}.</p>"
                        + restock_review_section(shop, csrf)
                    ))
                    return
                elif self.path == "/categories/create":
                    name, = form["name"]
                    category_id = categories.create(name)
                    record_admin_change(shop, "create_product_category", category_id, name.strip())
                elif self.path == "/categories/rename":
                    raw_id, = form["id"]
                    name, = form["name"]
                    if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 19:
                        raise ValueError
                    category_id = int(raw_id)
                    if not 0 < category_id < 2**63:
                        raise ValueError
                    if not categories.rename(category_id, name):
                        self.respond(404)
                        return
                    record_admin_change(shop, "rename_product_category", category_id, name.strip())
                elif self.path == "/categories/delete":
                    raw_id, = form["id"]
                    if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 19:
                        raise ValueError
                    category_id = int(raw_id)
                    if not 0 < category_id < 2**63:
                        raise ValueError
                    if not categories.delete(category_id):
                        self.respond(404)
                        return
                    record_admin_change(shop, "delete_product_category", category_id)
                elif self.path == "/categories/assign":
                    catalog, = form["catalog"]
                    expected_catalog = "CANBOSO" if mode in ("LIVE_READ_ONLY", "LIVE_PURCHASE") else "MOCK"
                    if catalog != expected_catalog:
                        self.respond(403)
                        return
                    product_key, = form["product_key"]
                    category_id, = form["category_id"]
                    if catalog == "MOCK":
                        if not product_key.isascii() or not product_key.isdigit() or len(product_key) > 19:
                            raise ValueError
                        with closing(shop.connect()) as db:
                            exists = db.execute(
                                "SELECT 1 FROM products WHERE id=?", (int(product_key),)
                            ).fetchone() is not None
                    else:
                        with closing(shop.connect()) as db:
                            tables = {row[0] for row in db.execute(
                                "SELECT name FROM sqlite_master WHERE type='table'")}
                            exists = ("canboso_products" in tables and db.execute(
                                "SELECT 1 FROM canboso_products WHERE sku=? AND active=1", (product_key,)
                            ).fetchone() is not None)
                    if not exists:
                        self.respond(404)
                        return
                    if category_id:
                        if (not category_id.isascii() or not category_id.isdigit()
                                or len(category_id) > 19):
                            raise ValueError
                        numeric_category = int(category_id)
                        if not 0 < numeric_category < 2**63:
                            raise ValueError
                        categories.assign(catalog, product_key, numeric_category)
                        record_admin_change(shop, "assign_product_category",
                                            f"{catalog}:{product_key}", category_id)
                    else:
                        categories.unassign(catalog, product_key)
                        record_admin_change(shop, "unassign_product_category", f"{catalog}:{product_key}")
                elif self.path == "/product-details":
                    catalog, = form["catalog"]
                    expected_catalog = ("CANBOSO" if mode in ("LIVE_READ_ONLY", "LIVE_PURCHASE")
                                        else "MOCK")
                    if catalog != expected_catalog:
                        self.respond(403)
                        return
                    product_key, = form["product_key"]
                    if catalog == "MOCK":
                        if not product_key.isascii() or not product_key.isdigit():
                            raise ValueError
                        exists = any(str(item["id"]) == product_key for item in shop.catalog())
                    else:
                        with closing(shop.connect()) as db:
                            tables = {row[0] for row in db.execute(
                                "SELECT name FROM sqlite_master WHERE type='table'")}
                            exists = ("canboso_products" in tables and db.execute(
                                "SELECT 1 FROM canboso_products WHERE sku=? AND active=1",
                                (product_key,),
                            ).fetchone() is not None)
                    if not exists:
                        self.respond(404)
                        return
                    description, = form["description"]
                    duration, = form["duration"]
                    warranty_policy, = form["warranty_policy"]
                    product_details.set(catalog, product_key, description, duration, warranty_policy)
                elif self.path == "/products":
                    if products is None:
                        self.respond(403)
                        return
                    identifier, = form["id"]
                    name, = form["name"]
                    cost, = form["cost"]
                    stock, = form["stock"]
                    if products.save(int(identifier), name, int(cost), int(stock)) is None:
                        self.respond(404)
                        return
                elif self.path == "/pricing":
                    scope, = form["scope"]
                    points, = form["points"]
                    if scope == "category":
                        raw_category, = form["category_id"]
                        if (not raw_category.isascii() or not raw_category.isdigit()
                                or len(raw_category) > 19):
                            raise ValueError
                        category_id = int(raw_category)
                        if not 0 < category_id < 2**63:
                            raise ValueError
                        exists = categories.exists(category_id)
                        if not exists:
                            raise ValueError("Nhóm sản phẩm không tồn tại.")
                        target = str(category_id)
                    else:
                        target, = form["target"]
                    shop.pricing.set_rule(0, scope, target, int(points))
                    if scope == "category":
                        # A concurrent category deletion removes its rule too. If it
                        # committed immediately before set_rule, discard this orphan.
                        missing_category = False
                        with closing(shop.connect()) as db, db:
                            exists = db.execute(
                                "SELECT 1 FROM product_categories WHERE id=?", (category_id,)
                            ).fetchone() is not None
                            if not exists:
                                db.execute(
                                    "DELETE FROM pricing_rules WHERE scope='category' AND target=?",
                                    (target,),
                                )
                                missing_category = True
                        if missing_category:
                            raise ValueError("Nhóm sản phẩm không tồn tại.")
                elif self.path == "/tickets/reply":
                    identifier, = form["id"]
                    message, = form["message"]
                    if (not identifier.isascii() or not identifier.isdigit() or len(identifier) > 19
                            or not 0 < int(identifier) < 2**63):
                        raise ValueError
                    message = CustomerCare.validate_message(message)
                    result = CustomerCare(shop).append_admin_message(int(identifier), message, 0)
                    if result is None:
                        self.respond(404)
                        return
                    if result is False:
                        self.respond(409)
                        return
                else:
                    identifier, = form["id"]
                    ticket_id = int(identifier)
                    if not 0 < ticket_id < 2**63:
                        raise ValueError
                    if not close_ticket(shop, ticket_id):
                        self.respond(404)
                        return
            except (KeyError, ValueError):
                self.respond(400)
                return
            self.respond(303, headers=(("Location", "/"),))

    return Handler


def main():
    password = os.getenv("ADMIN_PASSWORD")
    if not password:
        raise SystemExit("Cần cấu hình ADMIN_PASSWORD.")
    mode = os.getenv("SHOP_MODE", "MOCK")
    databases = {"MOCK": ("SHOP_DB", "shop.sqlite"), "LIVE_READ_ONLY": ("SHOP_DB", "shop.sqlite"),
                 "STARS_TEST": ("STARS_TEST_DB", "stars-test.sqlite"),
                 "LIVE_PURCHASE": ("LIVE_SHOP_DB", "shop-live.sqlite")}
    if mode not in databases:
        raise SystemExit("SHOP_MODE chưa được hỗ trợ.")
    shop = Shop(os.getenv(*databases[mode]))
    attachment_key = os.getenv("WARRANTY_ATTACHMENT_KEY")
    if attachment_key:
        try:
            shop.configure_warranty_attachments(bytes.fromhex(attachment_key))
        except ValueError:
            raise SystemExit("WARRANTY_ATTACHMENT_KEY cần là 64 ký tự hex.") from None
    inventory_key = os.getenv("INTERNAL_INVENTORY_KEY")
    if mode == "MOCK" and inventory_key:
        try:
            shop.configure_internal_inventory(bytes.fromhex(inventory_key))
        except ValueError:
            raise SystemExit("INTERNAL_INVENTORY_KEY cần là 64 ký tự hex.") from None
    handler = handler_for(shop, password, mode=mode)
    with ThreadingHTTPServer(("127.0.0.1", 8765), handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
