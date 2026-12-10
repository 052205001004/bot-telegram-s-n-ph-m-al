"""Customer-facing payment history for the current shop database."""
from contextlib import closing

from bot_locale import PAYMENT_STATES, tr


def wallet_reply(shop, owner, args, mode, *, locale="vi"):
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
                None: tr(locale, *PAYMENT_STATES["QUEUED"]),
                **{state: tr(locale, *PAYMENT_STATES[f"REFUND_{state}"])
                   for state in ("REQUESTING", "REFUNDED", "NEEDS_REVIEW")},
            }
            lines = [
                f"{r['id']} · {r['amount']} XTR · {status[r['refund_state']]}"
                + (f" · {r['paid_at']} UTC" if r["paid_at"] else "") for r in rows
            ]
            heading = tr(locale, "Ví BWD · Giao dịch Stars", "BWD wallet · Stars transactions")
            note = tr(locale, "Telegram quản lý số dư Stars. BWD không giữ số dư nạp.",
                      "Telegram manages your Stars balance.")
        elif mode == "MOCK":
            rows = db.execute("""
                SELECT o.id, m.amount, m.confirmed_at
                FROM mock_payments m JOIN orders o ON o.id=m.order_id
                WHERE o.owner=? ORDER BY m.rowid DESC LIMIT 10
            """, (owner,)).fetchall()
            currency = tr(locale, "đ", "VND")
            lines = [
                f"{r['id']} · {r['amount']:,} {currency} · {r['confirmed_at']} UTC" for r in rows
            ]
            heading = tr(locale, "Ví BWD · Giao dịch giả lập", "BWD wallet · Simulated transactions")
            note = tr(locale, "Giá trị giả lập không phải số dư có thể chi tiêu.",
                      "Test transactions use simulated amounts.")
        else:
            lines = []
            heading = tr(locale, "Ví BWD · Chế độ chỉ xem", "BWD wallet · Read-only mode")
            note = tr(locale, "Thanh toán sản phẩm số sử dụng Telegram Stars khi mở bán.",
                      "Digital products use Telegram Stars when purchasing opens.")
    return "\n".join([heading, note, "", *(lines or [tr(locale, "Chưa có giao dịch.", "No transactions yet.")])])
