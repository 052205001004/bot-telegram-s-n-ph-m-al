"""Customer-facing payment history for the current shop database."""
from contextlib import closing


def wallet_reply(shop, owner, args, mode):
    if args not in (["Ví"], ["/wallet"], ["/transactions"]):
        return None
    with closing(shop.connect()) as db:
        if mode in ("LIVE_PURCHASE", "STARS_TEST"):
            rows = db.execute("""
                SELECT o.id, i.amount, i.paid_at, r.state AS refund_state
                FROM stars_invoices i JOIN orders o ON o.id=i.order_id
                LEFT JOIN stars_refunds r ON r.order_id=o.id
                WHERE o.owner=? AND i.charge_id IS NOT NULL
                ORDER BY i.rowid DESC LIMIT 10
            """, (owner,)).fetchall()
            status = {
                None: "Đã thanh toán", "REQUESTING": "Đang hoàn tiền",
                "REFUNDED": "Đã hoàn tiền", "NEEDS_REVIEW": "Chờ đối soát hoàn tiền",
            }
            lines = [
                f"{r['id']} · {r['amount']} XTR · {status[r['refund_state']]}"
                + (f" · {r['paid_at']} UTC" if r["paid_at"] else "") for r in rows
            ]
            heading = "Ví BWD · Giao dịch Stars"
            note = "Telegram quản lý số dư Stars. BWD không giữ số dư nạp."
        elif mode == "MOCK":
            rows = db.execute("""
                SELECT o.id, m.amount, m.confirmed_at
                FROM mock_payments m JOIN orders o ON o.id=m.order_id
                WHERE o.owner=? ORDER BY m.rowid DESC LIMIT 10
            """, (owner,)).fetchall()
            lines = [
                f"{r['id']} · {r['amount']:,} đ · {r['confirmed_at']} UTC" for r in rows
            ]
            heading = "Ví BWD · Giao dịch giả lập"
            note = "Giá trị giả lập không phải số dư có thể chi tiêu."
        else:
            lines = []
            heading = "Ví BWD · Chế độ chỉ xem"
            note = "Thanh toán sản phẩm số sử dụng Telegram Stars khi mở bán."
    return "\n".join([heading, note, "", *(lines or ["Chưa có giao dịch."])])
