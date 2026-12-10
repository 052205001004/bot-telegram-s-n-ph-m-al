"""Loopback-only administration for the local BWD database."""
import base64
import hmac
import os
import secrets
from contextlib import closing
from datetime import datetime, timedelta, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import time
from urllib.parse import parse_qs

from care import CustomerCare
from shop import Shop
from product_admin import ProductAdmin
from product_details import ProductDetails
from restock import Restock
from reseller import Resellers
from telegram_admin import TelegramAdmin


def ticket_rows(shop):
    with closing(shop.connect()) as db:
        return db.execute(
            "SELECT id, order_id, body, status FROM tickets ORDER BY id DESC LIMIT 100"
        ).fetchall()


def close_ticket(shop, ticket_id):
    with closing(shop.connect()) as db, db:
        return bool(db.execute(
            "UPDATE tickets SET status='CLOSED' WHERE id=?", (ticket_id,)
        ).rowcount)


def order_overview(db, tables):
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
        " ORDER BY o.rowid DESC LIMIT 50"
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
            f"<tr><td>{escape(row['id'])}</td><td>{escape(row['name'])}</td>"
            f"<td>{row['qty']}</td><td>{amount}</td><td>{escape(status)}</td></tr>"
        )
    return "".join(result)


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


def notification_section(db, tables):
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
        return ""
    return ("<h2>Hàng đợi thông báo nhập kho</h2><table><thead><tr><th>Nguồn</th><th>Chờ gửi</th>"
            "<th>Đang gửi</th><th>Đã gửi</th><th>Cần đối soát</th></tr></thead><tbody>" +
            "".join(rows) + "</tbody></table>")


def inventory_section(shop, csrf):
    products = shop.catalog()[:50]
    rows = "".join(
        f"<li>#{p['id']} · {escape(p['name'])} · tồn {p['stock']} · "
        f"vốn {p['cost']:,} đ · bán {shop.mock_price(p):,} đ</li>"
        for p in products
    )
    return f"""<h2>Sản phẩm giả lập</h2><ul>{rows}</ul>
<form method="post" action="/products">
<input type="hidden" name="csrf" value="{csrf}">
<label>ID (0 để tạo mới) <input name="id" type="number" min="0" value="0" required></label>
<label>Tên <input name="name" maxlength="120" required></label>
<label>Giá vốn <input name="cost" type="number" min="0" required></label>
<label>Tồn kho <input name="stock" type="number" min="0" required></label>
<button>Lưu sản phẩm</button></form>"""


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
            "SELECT id,label,revoked,uses FROM reseller_keys ORDER BY id DESC LIMIT 50"
        ).fetchall() if "reseller_keys" in tables else []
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
            f"<td>{status}</td><td>{row['uses']}</td><td>{actions}</td></tr>"
        )
    key_notice = (
        '<p role="status">Khóa mới chỉ hiển thị trong lần này. Hãy lưu ở nơi an toàn: '
        f"<code>{escape(revealed)}</code></p>" if revealed else ""
    )
    return f"""<h2>Quản lý khóa API đại lý</h2>
{key_notice}
<p>Khóa chỉ hiện một lần khi tạo hoặc xoay. Bảng không hiển thị token hay hash.</p>
<form method="post" action="/resellers/issue">
<input type="hidden" name="csrf" value="{csrf}">
<label>Tên đại lý <input name="label" maxlength="120" required></label>
<button>Cấp khóa</button></form>
<table><thead><tr><th>ID</th><th>Đại lý</th><th>Trạng thái</th><th>Lượt trong phút hiện tại</th>
<th>Thao tác</th></tr></thead><tbody>{''.join(items)}</tbody></table>"""


def record_reseller_action(shop, action, key_id):
    with closing(shop.connect()) as db, db:
        db.execute("""
            INSERT INTO admin_actions(actor,action,target,value) VALUES (0,?,?,NULL)
        """, (action, key_id))


def report_table(title, columns, rows, empty):
    headers = "".join(f'<th scope="col">{escape(column)}</th>' for column in columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>"
        for row in rows
    )
    if not body:
        return f"<h2>{escape(title)}</h2><p>{escape(empty)}</p>"
    return f"<h2>{escape(title)}</h2><table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table>"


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
    if "supplier_jobs" in tables:
        sections.append("<p>Đơn nhà cung cấp cần đối soát chỉ được tra cứu theo mã đã biết; "
                        "endpoint hiện có không trả dữ liệu giao nên dashboard không tự hoàn tất đơn.</p>")
    return admin_page("Vận hành", f'<p>Chế độ {escape(mode)}</p>' + "".join(sections))


def admin_page(title, contents):
    navigation = "".join(
        f'<a href="{url}"' + (' aria-current="page"' if title == heading else '') + f'>{label}</a>'
        for url, heading, label in (("/", "Quản trị", "Tổng quan"), ("/operations", "Vận hành", "Vận hành"),
                                   ("/resellers", "Đại lý", "API đại lý"))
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
</style><div class="layout"><nav aria-label="Quản trị">{navigation}</nav>
<main><h1>BWD Auto Shop · {title}</h1>{contents}</main></div></html>"""


def dashboard(shop, csrf, *, mock_products=False, mode="MOCK"):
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
        notifications = notification_section(db, tables)
        rules = db.execute(
            "SELECT scope, target, basis_points FROM pricing_rules ORDER BY scope,target LIMIT 50"
        ).fetchall()
    prices = "".join(
        f"<li>{escape(r['scope'])} · {escape(r['target'])} · {r['basis_points']} điểm cơ bản</li>"
        for r in rules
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
        rows.append(
            f"<tr><td>{ident}</td><td>{kind}</td><td>{escape(row['body'])}</td>"
            f"<td>{row['status']}</td><td>{''.join(thread)}</td><td>{action}</td></tr>"
        )
    return admin_page("Quản trị", f"""<section>{cards}</section>
{charts}
{payments}
{notifications}
{reseller_section(shop, csrf)}
<h2>Đơn hàng gần đây</h2>
<table><thead><tr><th>Mã đơn</th><th>Sản phẩm</th><th>Số lượng</th><th>Giá trị</th>
<th>Trạng thái</th></tr></thead><tbody>{order_rows}</tbody></table>
{inventory_section(shop, csrf) if mock_products else ""}
{product_details_section(shop, csrf, mode)}
<h2>Quy tắc giá</h2>
<form method="post" action="/pricing">
<input type="hidden" name="csrf" value="{csrf}">
<label>Phạm vi <select name="scope"><option value="shop">Toàn shop</option>
<option value="kind">Loại hàng</option><option value="sku">SKU</option></select></label>
<label>Mục <input name="target" value="*" maxlength="128" required></label>
<label>Điểm cơ bản <input name="points" type="number" min="0" max="100000" value="1300" required></label>
<button>Lưu quy tắc</button></form><ul>{prices}</ul>
<h2>Yêu cầu mới nhất</h2><table><thead><tr><th>Mã</th><th>Loại</th><th>Nội dung</th>
<th>Trạng thái</th><th>Trao đổi</th><th>Thao tác</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
""")


def handler_for(shop, password, *, mode="MOCK"):
    if not password:
        raise ValueError("Cần cấu hình ADMIN_PASSWORD.")
    CustomerCare(shop)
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
    expected = b"Basic " + base64.b64encode(("admin:" + password).encode())
    csrf = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body="", headers=()):
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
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
                if self.path == "/":
                    self.respond(200, dashboard(shop, csrf, mock_products=products is not None, mode=mode))
                elif self.path == "/operations":
                    self.respond(200, operations(shop, mode, csrf=csrf,
                                                 delivery_review_enabled=delivery_key is not None))
                elif self.path == "/resellers":
                    self.respond(200, admin_page("Đại lý", reseller_section(shop, csrf)))
                else:
                    self.respond(404)

        def do_POST(self):
            if not self.authorized():
                return
            reseller_paths = ("/resellers/issue", "/resellers/revoke", "/resellers/rotate")
            action_paths = ("/delivery-review", "/restock-review")
            if self.path not in ("/tickets/close", "/tickets/reply", "/pricing", "/products", "/product-details",
                                 *reseller_paths, *action_paths):
                self.respond(404)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8192:
                    raise ValueError
                form = parse_qs(self.rfile.read(size).decode(), keep_blank_values=True, max_num_fields=6)
                token, = form["csrf"]
            except (KeyError, ValueError):
                self.respond(400)
                return
            if not hmac.compare_digest(token.encode(), csrf.encode()):
                self.respond(403)
                return
            try:
                if self.path == "/resellers/issue":
                    label, = form["label"]
                    label = label.strip()
                    if not 1 <= len(label) <= 120 or any(ord(character) < 32 for character in label):
                        raise ValueError
                    key_id, token = resellers.issue(label)
                    record_reseller_action(shop, "issue_reseller_key", key_id)
                    self.respond(200, admin_page("Đại lý", reseller_section(shop, csrf, revealed=token)))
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
                    target, = form["target"]
                    points, = form["points"]
                    shop.pricing.set_rule(0, scope, target, int(points))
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
    handler = handler_for(shop, password, mode=mode)
    with ThreadingHTTPServer(("127.0.0.1", 8765), handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
