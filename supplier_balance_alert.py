"""Durable owner-only alerts for confirmed supplier low-balance episodes."""
from contextlib import closing
from decimal import Decimal

from schema import migrate


class SupplierBalanceAlert:
    def __init__(self, shop, balance, owner_id):
        if type(owner_id) is not int or owner_id <= 0:
            raise ValueError("A positive owner Telegram ID is required.")
        self.shop = shop
        self.balance = balance
        self.owner_id = owner_id
        migrate(shop.path, "supplier_balance_alert", ((
            """CREATE TABLE supplier_balance_alert_episodes (
                id INTEGER PRIMARY KEY,
                owner_id INTEGER NOT NULL,
                amount TEXT NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('VND','USD')),
                threshold TEXT NOT NULL,
                source TEXT NOT NULL,
                observed_at REAL NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('SENDING','SENT','UNCERTAIN','RECOVERED')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                finished_at TEXT
            )""",
            "CREATE INDEX supplier_balance_alert_active_idx ON supplier_balance_alert_episodes(state,id)",
        ),))

    def deliver_one(self, send):
        """Send at most one alert per low episode; never retry an ambiguous send."""
        with closing(self.shop.connect()) as db:
            threshold = db.execute("SELECT amount,currency FROM supplier_balance_threshold "
                                   "WHERE singleton=1").fetchone()
        if threshold is None:
            return False
        assessment = self.balance.assess(0, threshold["currency"])
        if assessment.status == "UNKNOWN" or assessment.low is None:
            return False

        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            active = db.execute("SELECT id,state FROM supplier_balance_alert_episodes "
                                "WHERE owner_id=? AND currency=? "
                                "AND state IN ('SENDING','SENT','UNCERTAIN') ORDER BY id DESC LIMIT 1",
                                (self.owner_id, threshold["currency"])).fetchone()
            if not assessment.low:
                if active is not None:
                    db.execute("UPDATE supplier_balance_alert_episodes SET state='RECOVERED', "
                               "finished_at=CURRENT_TIMESTAMP WHERE owner_id=? AND currency=? "
                               "AND state IN ('SENDING','SENT','UNCERTAIN')",
                               (self.owner_id, threshold["currency"]))
                return False
            if active is not None:
                if active["state"] == "SENDING":
                    # A previous process may have sent before crashing. Treat as ambiguous.
                    db.execute("UPDATE supplier_balance_alert_episodes SET state='UNCERTAIN', "
                               "finished_at=CURRENT_TIMESTAMP WHERE id=?", (active["id"],))
                return False
            cursor = db.execute("""INSERT INTO supplier_balance_alert_episodes
                (owner_id,amount,currency,threshold,source,observed_at,state)
                VALUES (?,?,?,?,?,?,'SENDING')""",
                                (self.owner_id, str(assessment.amount), assessment.currency,
                                 str(Decimal(threshold["amount"])), assessment.source,
                                 self.balance.clock()))
            episode_id = cursor.lastrowid

        text = ("⚠️ Supplier balance is at or below your configured low-balance threshold.\n"
                f"Observed balance: {assessment.amount} {assessment.currency}\n"
                f"Threshold: {threshold['amount']} {threshold['currency']}\n"
                f"Balance source: {assessment.source}. The link between the configured key and "
                "the HitMeow wallet has not been verified.")
        try:
            send("sendMessage", chat_id=self.owner_id, text=text)
        except Exception:
            with closing(self.shop.connect()) as db, db:
                db.execute("UPDATE supplier_balance_alert_episodes SET state='UNCERTAIN', "
                           "finished_at=CURRENT_TIMESTAMP WHERE id=? AND state='SENDING'",
                           (episode_id,))
            raise
        with closing(self.shop.connect()) as db, db:
            db.execute("UPDATE supplier_balance_alert_episodes SET state='SENT', "
                       "finished_at=CURRENT_TIMESTAMP WHERE id=? AND state='SENDING'",
                       (episode_id,))
        return True
