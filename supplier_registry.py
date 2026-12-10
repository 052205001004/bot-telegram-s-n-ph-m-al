"""Capability-aware supplier selection with durable no-blind-failover guards.

The registry is an integration boundary. Providers must expose only capabilities
backed by their contract; a configured provider is not proof of live operation.
"""
from contextlib import closing
from dataclasses import dataclass
from queue import Empty, Queue
from threading import Event, Lock, Thread
from typing import Protocol, runtime_checkable

from schema import migrate


@dataclass(frozen=True)
class SupplierOffer:
    provider: str
    sku: str
    product_type: str
    currency: str
    unit_price: int
    available: int | None
    capabilities: frozenset[str]


@dataclass(frozen=True)
class SupplierOutcome:
    """Provider result; terminal=True asserts this operation cannot be accepted later."""
    provider: str
    state: str
    reference: str | None = None
    evidence: str | None = None
    terminal: bool = False


@runtime_checkable
class SupplierProvider(Protocol):
    """Provider contract. `operation_id` must be stable/idempotent for the order.

    A reconciliation marked terminal must be authoritative: the provider has closed
    or fenced that operation ID so a delayed request cannot create a purchase later.
    Providers without this guarantee must return UNKNOWN and cannot enable failover.
    """
    provider_id: str
    max_call_seconds: int

    def offers(self) -> list[SupplierOffer]: ...
    def health(self) -> str: ...
    def purchase(self, sku: str, quantity: int, operation_id: str, timeout: int): ...
    def reconcile(self, operation_id: str, timeout: int) -> SupplierOutcome: ...


class SupplierRegistry:
    STATES = {"PLANNED", "SUBMITTED", "UNKNOWN", "COMPLETED", "FAILED_DEFINITIVE"}

    def __init__(self, shop, providers=()):
        self.shop = shop
        self.providers = {}
        self._active_calls = set()
        self._active_calls_lock = Lock()
        migrate(shop.path, "supplier_registry", ((
            """CREATE TABLE supplier_provider_config(
                provider TEXT PRIMARY KEY, priority INTEGER NOT NULL,
                enabled INTEGER NOT NULL CHECK(enabled IN (0,1)))""",
            """CREATE TABLE supplier_sku_mappings(
                provider TEXT NOT NULL, bwd_sku TEXT NOT NULL, supplier_sku TEXT NOT NULL,
                PRIMARY KEY(provider,bwd_sku), UNIQUE(provider,supplier_sku))""",
            """CREATE TABLE supplier_transactions(
                order_id TEXT NOT NULL, attempt INTEGER NOT NULL, provider TEXT NOT NULL, supplier_sku TEXT NOT NULL,
                operation_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL CHECK(state IN
                ('PLANNED','SUBMITTED','UNKNOWN','COMPLETED','FAILED_DEFINITIVE')),
                supplier_reference TEXT, changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(order_id,attempt))""",
        ), (
            """CREATE TABLE supplier_transaction_reviews(
                id INTEGER PRIMARY KEY, order_id TEXT NOT NULL, attempt INTEGER NOT NULL, actor INTEGER,
                source TEXT NOT NULL CHECK(source IN ('PROVIDER_RESPONSE','OPERATOR_REVIEW','STALE_LEASE')),
                evidence TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(order_id,attempt) REFERENCES supplier_transactions(order_id,attempt))""",
            "ALTER TABLE supplier_transactions ADD COLUMN lease_until TEXT",
        )))
        for provider, priority in providers:
            self.register(provider, priority=priority)

    def register(self, provider, *, priority=100, enabled=True):
        if not isinstance(provider, SupplierProvider) or not provider.provider_id:
            raise ValueError("Provider must implement offers, health, purchase, and reconcile.")
        if type(priority) is not int or not -100000 <= priority <= 100000:
            raise ValueError("Invalid provider priority.")
        self.providers[provider.provider_id] = provider
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO supplier_provider_config(provider,priority,enabled) VALUES (?,?,?) "
                       "ON CONFLICT(provider) DO UPDATE SET priority=excluded.priority,enabled=excluded.enabled",
                       (provider.provider_id, priority, int(bool(enabled))))

    def map_sku(self, provider, bwd_sku, supplier_sku):
        values = (provider, bwd_sku, supplier_sku)
        if any(not isinstance(value, str) or not value or len(value) > 200 for value in values):
            raise ValueError("Invalid supplier SKU mapping.")
        if provider not in self.providers:
            raise ValueError("Unknown supplier provider.")
        with closing(self.shop.connect()) as db, db:
            db.execute("INSERT INTO supplier_sku_mappings VALUES (?,?,?) "
                       "ON CONFLICT(provider,bwd_sku) DO UPDATE SET supplier_sku=excluded.supplier_sku", values)

    def offers(self, bwd_sku, quantity=1, *, currency="VND", capability="purchase"):
        if not isinstance(bwd_sku, str) or not bwd_sku or type(quantity) is not int or quantity < 1:
            raise ValueError("Invalid SKU or quantity.")
        with closing(self.shop.connect()) as db:
            config = {row["provider"]: row for row in db.execute(
                "SELECT provider,priority,enabled FROM supplier_provider_config WHERE enabled=1")}
            mappings = {row["provider"]: row["supplier_sku"] for row in db.execute(
                "SELECT provider,supplier_sku FROM supplier_sku_mappings WHERE bwd_sku=?", (bwd_sku,))}
        found = []
        for name, provider in self.providers.items():
            if name not in config or name not in mappings:
                continue
            try:
                if provider.health() != "HEALTHY":
                    continue
                offers = provider.offers()
                if not isinstance(offers, (list, tuple)):
                    continue
            except Exception:
                continue
            for offer in offers:
                if (isinstance(offer, SupplierOffer)
                        and offer.provider == name and offer.sku == mappings[name]
                        and offer.currency == currency
                        and isinstance(offer.capabilities, (set, frozenset))
                        and capability in offer.capabilities
                        and type(offer.unit_price) is int and offer.unit_price > 0
                        and (offer.available is None or
                             (type(offer.available) is int and offer.available >= quantity))):
                    found.append((config[name]["priority"], offer.unit_price, name, offer))
        return [entry[3] for entry in sorted(found, key=lambda item: (item[0], item[1], item[2]))]

    def select(self, bwd_sku, quantity=1, **kwargs):
        candidates = self.offers(bwd_sku, quantity, **kwargs)
        if not candidates:
            raise LookupError("No healthy mapped supplier has the required capability and stock.")
        return candidates[0]

    def plan(self, order_id, offer, operation_id):
        if (not isinstance(offer, SupplierOffer) or type(order_id) is not str or not order_id
                or type(operation_id) is not str or not operation_id
                or offer.provider not in self.providers):
            raise ValueError("Invalid supplier transaction plan.")
        with closing(self.shop.connect()) as db, db:
            latest = db.execute("SELECT attempt,state FROM supplier_transactions WHERE order_id=? "
                                "ORDER BY attempt DESC LIMIT 1", (order_id,)).fetchone()
            if latest and latest["state"] != "FAILED_DEFINITIVE":
                raise ValueError("Failover is unsafe until the previous result is definitive failure.")
            attempt = latest["attempt"] + 1 if latest else 1
            db.execute("INSERT INTO supplier_transactions(order_id,attempt,provider,supplier_sku,operation_id,state) "
                       "VALUES (?,?,?,?,?,'PLANNED')", (order_id, attempt, offer.provider, offer.sku, operation_id))

    def mark_submitted(self, order_id):
        with closing(self.shop.connect()) as db, db:
            row = db.execute("SELECT attempt,state,provider FROM supplier_transactions WHERE order_id=? "
                             "ORDER BY attempt DESC LIMIT 1", (order_id,)).fetchone()
            if row is None or row["state"] != "PLANNED":
                raise ValueError("Supplier transaction is missing or already submitted.")
            provider = self.providers.get(row["provider"])
            timeout = getattr(provider, "max_call_seconds", None)
            if type(timeout) is not int or not 1 <= timeout <= 600:
                raise ValueError("Supplier adapter must declare a bounded call timeout.")
            from datetime import datetime, timedelta, timezone
            lease = (datetime.now(timezone.utc) + timedelta(seconds=timeout)).isoformat(timespec="seconds")
            db.execute("UPDATE supplier_transactions SET state='SUBMITTED',lease_until=?,"
                       "changed_at=CURRENT_TIMESTAMP WHERE order_id=? AND attempt=? AND state='PLANNED'",
                       (lease, order_id, row["attempt"]))
            return row["attempt"], timeout

    def _record_outcome(self, order_id, attempt, state, supplier_reference=None):
        if state not in ("COMPLETED", "UNKNOWN"):
            raise ValueError("Provider outcome is not allowed through this transition.")
        with closing(self.shop.connect()) as db, db:
            changed = db.execute("UPDATE supplier_transactions SET state=?,supplier_reference=?,lease_until=NULL,"
                                 "changed_at=CURRENT_TIMESTAMP WHERE order_id=? AND attempt=? AND state='SUBMITTED'",
                                 (state, supplier_reference, order_id, attempt)).rowcount
            if changed != 1:
                raise ValueError("Supplier attempt is no longer submitted; reconcile its recorded state.")

    def _record_provider_failure(self, order_id, attempt, result):
        evidence = result.evidence.strip() if isinstance(result.evidence, str) else ""
        if not evidence or len(evidence) > 500 or result.terminal is not True:
            self._record_outcome(order_id, attempt, "UNKNOWN", result.reference)
            return
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute("UPDATE supplier_transactions SET state='FAILED_DEFINITIVE',supplier_reference=?,"
                                 "lease_until=NULL,changed_at=CURRENT_TIMESTAMP WHERE order_id=? AND attempt=? "
                                 "AND state='SUBMITTED'",
                                 (result.reference, order_id, attempt)).rowcount
            if changed != 1:
                raise ValueError("Supplier attempt is no longer submitted; reconcile its recorded state.")
            db.execute("INSERT INTO supplier_transaction_reviews(order_id,attempt,source,evidence) "
                       "VALUES (?,?,'PROVIDER_RESPONSE',?)", (order_id, attempt, evidence))

    def _provider_call(self, order_id, attempt, provider, sku, quantity, operation_id, timeout, active_key):
        outcomes = Queue(maxsize=1)
        finished = Event()

        def call_provider():
            try:
                result = provider.purchase(sku, quantity, operation_id, timeout)
                if not isinstance(result, SupplierOutcome) or result.provider != provider.provider_id:
                    self._record_outcome(order_id, attempt, "UNKNOWN")
                elif result.state == "FAILED_DEFINITIVE":
                    self._record_provider_failure(order_id, attempt, result)
                elif result.state in ("COMPLETED", "UNKNOWN"):
                    self._record_outcome(order_id, attempt, result.state, result.reference)
                else:
                    self._record_outcome(order_id, attempt, "UNKNOWN", result.reference)
                outcomes.put(("result", result))
            except Exception as error:
                try:
                    self._record_outcome(order_id, attempt, "UNKNOWN")
                except ValueError:
                    pass
                outcomes.put(("error", error))
            finally:
                finished.set()
                with self._active_calls_lock:
                    self._active_calls.discard(active_key)

        def extend_lease():
            interval = max(0.05, min(timeout / 3, 5))
            while not finished.wait(interval):
                from datetime import datetime, timedelta, timezone
                lease = (datetime.now(timezone.utc) + timedelta(seconds=timeout)).isoformat(timespec="seconds")
                try:
                    with closing(self.shop.connect()) as db, db:
                        db.execute("UPDATE supplier_transactions SET lease_until=? WHERE order_id=? AND attempt=? "
                                   "AND state='SUBMITTED'", (lease, order_id, attempt))
                except Exception:
                    # Retry until the provider call finishes; dropping the heartbeat could
                    # make an active transaction appear safe to fail over.
                    continue

        heartbeat = Thread(target=extend_lease, name="supplier-call-lease", daemon=True)
        worker = Thread(target=call_provider, name="supplier-provider-call", daemon=True)
        heartbeat.start()
        worker.start()
        try:
            kind, value = outcomes.get(timeout=timeout)
        except Empty:
            raise TimeoutError("Supplier call exceeded its bound; its active lease blocks failover.") from None
        finally:
            if finished.is_set():
                heartbeat.join(timeout=0.2)
        if kind == "error":
            raise value
        return value

    def quarantine_expired_leases(self):
        """Turn only expired in-flight leases into UNKNOWN; this never enables failover."""
        with self._active_calls_lock:
            active_calls = set(self._active_calls)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT order_id,attempt FROM supplier_transactions WHERE state='SUBMITTED' "
                              "AND lease_until IS NOT NULL AND julianday(lease_until)<=julianday('now')").fetchall()
            for row in rows:
                if (row["order_id"], row["attempt"]) in active_calls:
                    continue
                changed = db.execute("UPDATE supplier_transactions SET state='UNKNOWN',lease_until=NULL,"
                                     "changed_at=CURRENT_TIMESTAMP WHERE order_id=? AND attempt=? AND state='SUBMITTED'",
                                     (row["order_id"], row["attempt"])).rowcount
                if changed:
                    db.execute("INSERT INTO supplier_transaction_reviews(order_id,attempt,source,evidence) "
                               "VALUES (?,?,'STALE_LEASE','Call lease elapsed; provider result remains unknown.')",
                               (row["order_id"], row["attempt"]))
            return len(rows)

    def review_failure(self, order_id, evidence, actor):
        if (not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 500
                or type(actor) is not int):
            raise ValueError("A bounded evidence note and operator actor are required.")
        self.quarantine_expired_leases()
        with self._active_calls_lock:
            if any(active_order == order_id for active_order, _ in self._active_calls):
                raise ValueError("The original provider call is still active; failover remains blocked.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT attempt,state,provider,operation_id FROM supplier_transactions WHERE order_id=? "
                             "ORDER BY attempt DESC LIMIT 1", (order_id,)).fetchone()
            if row and row["state"] == "SUBMITTED":
                raise ValueError("Wait for the provider call lease to end and reconcile its unknown result.")
            if row is None or row["state"] != "UNKNOWN":
                raise ValueError("Only an unknown provider outcome can be reviewed.")
            attempt, provider_id, operation_id = row["attempt"], row["provider"], row["operation_id"]
        # Operator notes alone cannot prove that a delayed remote purchase did not
        # complete. Require the same supplier to authoritatively reconcile the stable
        # operation ID before permitting a fallback purchase.
        provider = self.providers.get(provider_id)
        if provider is None:
            raise LookupError("The original supplier is unavailable; its outcome cannot be reconciled.")
        timeout = provider.max_call_seconds
        outcomes = Queue(maxsize=1)
        def reconcile():
            try:
                outcomes.put(("result", provider.reconcile(operation_id, timeout)))
            except Exception as error:
                outcomes.put(("error", error))
        Thread(target=reconcile, name="supplier-reconciliation", daemon=True).start()
        try:
            kind, result = outcomes.get(timeout=timeout)
        except Empty:
            raise TimeoutError("Supplier reconciliation timed out; failover remains blocked.") from None
        if kind == "error":
            raise ValueError("Supplier reconciliation failed; failover remains blocked.") from result
        if (not isinstance(result, SupplierOutcome) or result.provider != provider_id
                or result.state not in ("COMPLETED", "FAILED_DEFINITIVE")
                or not isinstance(result.evidence, str) or not result.evidence.strip()
                or len(result.evidence.strip()) > 500
                or (result.state == "FAILED_DEFINITIVE" and result.terminal is not True)):
            raise ValueError("Supplier did not provide a terminal reconciliation; failover remains blocked.")
        state = result.state
        with self._active_calls_lock:
            if (order_id, attempt) in self._active_calls:
                raise ValueError("The original provider call resumed during reconciliation; failover remains blocked.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute("UPDATE supplier_transactions SET state=?,supplier_reference=?,"
                                 "changed_at=CURRENT_TIMESTAMP WHERE order_id=? AND attempt=? AND state='UNKNOWN'",
                                 (state, result.reference, order_id, attempt)).rowcount
            if changed != 1:
                raise ValueError("Supplier attempt changed during reconciliation; review its recorded state.")
            db.execute("INSERT INTO supplier_transaction_reviews(order_id,attempt,actor,source,evidence) "
                       "VALUES (?,?,?,'PROVIDER_RESPONSE',?)",
                       (order_id, attempt, actor,
                        f"operator: {evidence.strip()} | supplier reconciliation: {result.evidence.strip()}"[:500]))
        if state == "COMPLETED":
            raise ValueError("Supplier reconciliation found a completed purchase; failover is blocked.")
        return attempt

    def failover_allowed(self, order_id):
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT state FROM supplier_transactions WHERE order_id=? "
                             "ORDER BY attempt DESC LIMIT 1", (order_id,)).fetchone()
        return row is not None and row[0] == "FAILED_DEFINITIVE"

    def execute(self, order_id, quantity):
        """Execute a planned provider attempt; every ambiguous exception is quarantined."""
        if type(quantity) is not int or not 1 <= quantity <= 99:
            raise ValueError("Invalid supplier quantity.")
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT attempt,provider,supplier_sku,operation_id,state "
                             "FROM supplier_transactions WHERE order_id=? ORDER BY attempt DESC LIMIT 1",
                             (order_id,)).fetchone()
        if row is None or row["state"] != "PLANNED":
            raise ValueError("No unsubmitted supplier transaction is planned.")
        provider = self.providers.get(row["provider"])
        if provider is None:
            raise LookupError("Planned supplier provider is not configured.")
        with self._active_calls_lock:
            attempt, timeout = self.mark_submitted(order_id)
            key = (order_id, attempt)
            self._active_calls.add(key)
        return self._provider_call(order_id, attempt, provider, row["supplier_sku"], quantity,
                                   row["operation_id"], timeout, key)
