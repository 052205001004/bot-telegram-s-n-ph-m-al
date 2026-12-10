"""Stars refund ledger. The caller supplies the authorized Telegram transport."""
from contextlib import closing

from schema import migrate


class Refunds:
    def __init__(self, stars):
        self.stars = stars
        self.shop = stars.shop

    def request(self, order, reason, call):
        reason = reason.strip()
        if not reason or len(reason) > 200:
            raise ValueError("Lý do hoàn tiền cần từ 1 đến 200 ký tự.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT state FROM stars_refunds WHERE order_id=?", (order,)
            ).fetchone()
            if old is not None:
                return old["state"]
            row = db.execute(
                "SELECT i.charge_id,i.amount,o.owner,j.state AS delivery,s.state AS supplier "
                "FROM stars_invoices i JOIN orders o ON o.id=i.order_id "
                "JOIN stars_jobs j ON j.order_id=i.order_id "
                "LEFT JOIN supplier_jobs s ON s.order_id=i.order_id WHERE i.order_id=?",
                (order,),
            ).fetchone()
            if (row is None or not row["charge_id"] or row["delivery"] != "QUEUED"
                    or row["supplier"] not in (None, "WAITING_PAYMENT")):
                raise ValueError("Chỉ hoàn tự động đơn đã trả tiền và chưa bắt đầu mua hoặc giao.")
            db.execute(
                "INSERT INTO stars_refunds(order_id, state, reason) VALUES (?, 'REQUESTING', ?)",
                (order, reason),
            )

        try:
            confirmed = call(
                "refundStarPayment", user_id=row["owner"],
                telegram_payment_charge_id=row["charge_id"],
            ) is True
        except OSError:
            confirmed = False

        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "UPDATE stars_refunds SET state=? WHERE order_id=? AND state='REQUESTING'",
                ("REFUNDED" if confirmed else "NEEDS_REVIEW", order),
            )
            if confirmed:
                self.shop.financial_ledger.record_in(db, self.shop.financial_ledger.event_values(
                    idempotency_key=f"stars-refund:{order}", event_type="REFUND",
                    amount=-row["amount"], currency="XTR", source="TELEGRAM_STARS_REFUND",
                    order_id=order, reference=row["charge_id"],
                ))
            return db.execute(
                "SELECT state FROM stars_refunds WHERE order_id=?", (order,)
            ).fetchone()[0]

    def reconcile_event(self, owner, event):
        charge = event.get("telegram_payment_charge_id")
        if not isinstance(charge, str) or not charge:
            raise ValueError("Thiếu mã hoàn tiền Stars.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            invoice = self.stars.lookup(db, owner, event)
            if invoice is None or invoice["charge_id"] != charge:
                raise ValueError("Sự kiện hoàn tiền không khớp đơn.")
            order = invoice["order_id"]
            db.execute(
                "INSERT INTO stars_refunds(order_id, state, reason) "
                "VALUES (?, 'REFUNDED', 'Telegram refunded_payment') "
                "ON CONFLICT(order_id) DO UPDATE SET state='REFUNDED'", (order,),
            )
            self.shop.financial_ledger.record_in(db, self.shop.financial_ledger.event_values(
                idempotency_key=f"stars-refund:{order}", event_type="REFUND",
                amount=-invoice["amount"], currency="XTR", source="TELEGRAM_STARS_REFUND",
                order_id=order, reference=charge,
            ))
            db.execute("UPDATE stars_jobs SET body=NULL WHERE order_id=? AND state='READY'", (order,))
            return order
