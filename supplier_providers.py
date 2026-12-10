"""Concrete local and CanBoSo adapters for the supplier registry.

CanBoSo's published API has no terminal operation fence, so this adapter never
turns a negative order lookup into a failover-safe failure. The mock adapter is
durable and deterministic in the local SQLite database. The internal inventory
adapter allocates through the existing encrypted inventory transaction.
"""
from contextlib import closing
from hashlib import sha256
from threading import RLock
from time import time

from schema import migrate
from supplier_registry import SupplierOffer, SupplierOutcome


class CanBoSoSupplierProvider:
    """CanBoSo account adapter using the existing catalog and purchase contracts.

    `snapshot` must be a CatalogSnapshot and `purchase` a CanBoSoPurchase. A
    delivery sink is mandatory: completed account credentials must be persisted
    through the application's protected delivery path before success is reported.
    """

    provider_id = "canboso"
    max_call_seconds = 15

    def __init__(self, snapshot, purchase, delivery_sink, *, clock=time, max_catalog_age=60):
        if not callable(delivery_sink):
            raise ValueError("CanBoSo provider requires a protected delivery sink.")
        if type(max_catalog_age) not in (int, float) or not 1 <= max_catalog_age <= 3600:
            raise ValueError("Invalid catalog freshness limit.")
        self.snapshot = snapshot
        self.purchase_adapter = purchase
        self.delivery_sink = delivery_sink
        self.clock = clock
        self.max_catalog_age = max_catalog_age

    def health(self):
        status = self.snapshot.health.snapshot(self.clock(), max_age=self.max_catalog_age)["status"]
        return "HEALTHY" if status == "FRESH" else "STALE"

    def offers(self):
        fetched_at, products = self.snapshot.read()
        now = self.clock()
        if fetched_at is None or not 0 <= now - fetched_at < self.max_catalog_age:
            return []
        if self.health() != "HEALTHY":
            return []
        return [
            SupplierOffer(
                self.provider_id, row["sku"], row["kind"] or "unknown", "VND",
                row["cost"], row["stock"], frozenset({"purchase", "account"}),
            )
            for row in products
            if row["kind"] == "account" and row["stock"] is not None and row["stock"] > 0
        ]

    def purchase(self, sku, quantity, operation_id, timeout):
        if (not isinstance(sku, str) or not sku or type(quantity) is not int or not 1 <= quantity <= 99
                or not isinstance(operation_id, str) or not operation_id
                or timeout != self.max_call_seconds):
            raise ValueError("Invalid CanBoSo supplier request.")
        if self.health() != "HEALTHY" or not any(offer.sku == sku for offer in self.offers()):
            return SupplierOutcome(self.provider_id, "UNKNOWN",
                                   evidence="CanBoSo SKU is absent from the fresh account catalog.")
        result = self.purchase_adapter.buy(sku, quantity, operation_id)
        if result.state != "COMPLETED":
            return SupplierOutcome(self.provider_id, "UNKNOWN", result.order_code,
                                   "CanBoSo reports a pending purchase; reconcile manually.")
        if len(result.accounts) != quantity:
            return SupplierOutcome(self.provider_id, "UNKNOWN", result.order_code,
                                   "CanBoSo delivery quantity does not match the order.")
        # Do not put credentials into registry rows, logs, exception strings, or outcome evidence.
        try:
            self.delivery_sink(operation_id, result.accounts)
        except Exception:
            return SupplierOutcome(self.provider_id, "UNKNOWN", result.order_code,
                                   "Supplier completed; protected delivery persistence needs review.")
        return SupplierOutcome(self.provider_id, "COMPLETED", result.order_code,
                               "CanBoSo purchase and protected delivery persistence completed.")

    def reconcile(self, operation_id, timeout):
        # Buyer API lookup requires a supplier orderCode. The client operation ID
        # is not an orderCode, and the API offers no cancellation/fencing contract.
        return SupplierOutcome(
            self.provider_id, "UNKNOWN", evidence="CanBoSo does not publish terminal idempotency reconciliation.",
        )


class MockSupplierProvider:
    """Durable local provider with transactional stock and idempotent operations."""

    provider_id = "mock"
    max_call_seconds = 5

    def __init__(self, shop, offers, *, provider_id="mock", enabled=True):
        if not isinstance(provider_id, str) or not provider_id or len(provider_id) > 64:
            raise ValueError("Invalid mock provider ID.")
        self.shop = shop
        self.provider_id = provider_id
        self.enabled = enabled is True
        self._lock = RLock()
        self._offers = {}
        for offer in offers:
            if (not isinstance(offer, SupplierOffer) or offer.provider != provider_id
                    or offer.currency not in ("VND", "USD") or type(offer.unit_price) is not int
                    or offer.unit_price <= 0 or (offer.available is not None
                    and (type(offer.available) is not int or offer.available < 0))):
                raise ValueError("Invalid mock supplier offer.")
            if offer.sku in self._offers:
                raise ValueError("Duplicate mock supplier SKU.")
            self._offers[offer.sku] = offer
        migrate(shop.path, f"mock_supplier_{provider_id}", ((
            """CREATE TABLE mock_supplier_stock (
                provider TEXT NOT NULL, sku TEXT NOT NULL, available INTEGER,
                PRIMARY KEY(provider,sku))""",
            """CREATE TABLE mock_supplier_operations (
                provider TEXT NOT NULL, operation_id TEXT NOT NULL, sku TEXT NOT NULL,
                quantity INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('COMPLETED','FAILED_DEFINITIVE')),
                reference TEXT NOT NULL, evidence TEXT NOT NULL,
                PRIMARY KEY(provider,operation_id))""",
        ),))
        with closing(shop.connect()) as db, db:
            for offer in self._offers.values():
                db.execute("INSERT OR IGNORE INTO mock_supplier_stock(provider,sku,available) VALUES (?,?,?)",
                           (provider_id, offer.sku, offer.available))

    def health(self):
        return "HEALTHY" if self.enabled else "DISABLED"

    def offers(self):
        if not self.enabled:
            return []
        with closing(self.shop.connect()) as db:
            rows = {row["sku"]: row["available"] for row in db.execute(
                "SELECT sku,available FROM mock_supplier_stock WHERE provider=?", (self.provider_id,))}
        return [SupplierOffer(
            offer.provider, offer.sku, offer.product_type, offer.currency, offer.unit_price,
            rows.get(offer.sku), offer.capabilities,
        ) for offer in self._offers.values()]

    @staticmethod
    def _reference(operation_id):
        return "mock-" + sha256(operation_id.encode("utf-8")).hexdigest()[:24]

    def purchase(self, sku, quantity, operation_id, timeout):
        if (not self.enabled or sku not in self._offers or type(quantity) is not int or not 1 <= quantity <= 99
                or not isinstance(operation_id, str) or not operation_id or len(operation_id) > 200
                or timeout != self.max_call_seconds):
            raise ValueError("Invalid mock supplier request.")
        reference = self._reference(operation_id)
        with self._lock, closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT sku,quantity,state,reference,evidence FROM mock_supplier_operations "
                             "WHERE provider=? AND operation_id=?", (self.provider_id, operation_id)).fetchone()
            if old:
                if old["sku"] != sku or old["quantity"] != quantity:
                    return SupplierOutcome(self.provider_id, "UNKNOWN", old["reference"],
                                           "Operation ID was reused with different request data.")
                return SupplierOutcome(self.provider_id, old["state"], old["reference"], old["evidence"],
                                       terminal=old["state"] == "FAILED_DEFINITIVE")
            stock = db.execute("SELECT available FROM mock_supplier_stock WHERE provider=? AND sku=?",
                               (self.provider_id, sku)).fetchone()
            if stock is None:
                return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="Mock SKU is not configured.")
            if stock["available"] is not None and stock["available"] < quantity:
                evidence = "Local stock check rejected the operation before allocation."
                db.execute("INSERT INTO mock_supplier_operations VALUES (?,?,?,?,?,?,?)",
                           (self.provider_id, operation_id, sku, quantity, "FAILED_DEFINITIVE", reference, evidence))
                return SupplierOutcome(self.provider_id, "FAILED_DEFINITIVE", reference, evidence, terminal=True)
            if stock["available"] is not None:
                db.execute("UPDATE mock_supplier_stock SET available=available-? WHERE provider=? AND sku=?",
                           (quantity, self.provider_id, sku))
            evidence = "Local mock allocation committed atomically."
            db.execute("INSERT INTO mock_supplier_operations VALUES (?,?,?,?,?,?,?)",
                       (self.provider_id, operation_id, sku, quantity, "COMPLETED", reference, evidence))
            return SupplierOutcome(self.provider_id, "COMPLETED", reference, evidence)

    def reconcile(self, operation_id, timeout):
        if not isinstance(operation_id, str) or not operation_id or timeout != self.max_call_seconds:
            raise ValueError("Invalid mock reconciliation request.")
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT state,reference,evidence FROM mock_supplier_operations "
                             "WHERE provider=? AND operation_id=?", (self.provider_id, operation_id)).fetchone()
        if row is None:
            return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="No terminal mock operation record exists.")
        return SupplierOutcome(self.provider_id, row["state"], row["reference"], row["evidence"],
                               terminal=row["state"] == "FAILED_DEFINITIVE")


class InternalInventorySupplierProvider:
    """Use encrypted internal stock as a registry provider for an existing paid order.

    `operation_id` must resolve to the BWD order ID by default. Allocation and
    encrypted delivery persistence share one SQLite write transaction.
    """

    provider_id = "internal_inventory"
    max_call_seconds = 5

    def __init__(self, shop, inventory, product_skus, *, order_resolver=None):
        if inventory is None or not callable(getattr(inventory, "reserve", None)):
            raise ValueError("A configured encrypted inventory is required.")
        self.shop = shop
        self.inventory = inventory
        self.product_skus = {sku: product for sku, product in dict(product_skus).items()}
        if (not self.product_skus or any(not isinstance(sku, str) or not sku or type(product) is not int
                                         or product <= 0 for sku, product in self.product_skus.items())):
            raise ValueError("Invalid internal inventory SKU mapping.")
        self.order_resolver = order_resolver or (lambda operation_id: operation_id)

    def health(self):
        try:
            for product in self.product_skus.values():
                with closing(self.shop.connect()) as db:
                    if db.execute("SELECT 1 FROM internal_inventory_products WHERE product=?",
                                  (product,)).fetchone() is None:
                        return "STALE"
            return "HEALTHY"
        except Exception:
            return "STALE"

    def offers(self):
        if self.health() != "HEALTHY":
            return []
        offers = []
        for sku, product_id in self.product_skus.items():
            summary = self.inventory.summary(product_id)
            if summary is None:
                continue
            with closing(self.shop.connect()) as db:
                product = db.execute("SELECT cost FROM products WHERE id=?", (product_id,)).fetchone()
            if product is None:
                continue
            offers.append(SupplierOffer(
                self.provider_id, sku, "digital_license", "VND", self.shop.mock_price(
                    {"id": product_id, "cost": product["cost"]}), summary["available"],
                frozenset({"purchase", "digital_delivery", "license"}),
            ))
        return offers

    def purchase(self, sku, quantity, operation_id, timeout):
        if sku not in self.product_skus or type(quantity) is not int or not 1 <= quantity <= 99:
            raise ValueError("Invalid internal inventory purchase request.")
        if not isinstance(operation_id, str) or not operation_id or timeout != self.max_call_seconds:
            raise ValueError("Invalid internal inventory operation ID or timeout.")
        order_id = self.order_resolver(operation_id)
        product_id = self.product_skus[sku]
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            order = db.execute("SELECT product,qty,delivery FROM orders WHERE id=?", (order_id,)).fetchone()
            if (order is None or order["product"] != product_id or order["qty"] != quantity):
                return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="BWD order mapping needs review.")
            paid = db.execute("SELECT 1 FROM mock_payments WHERE order_id=?", (order_id,)).fetchone()
            if not paid and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                       "AND name='stars_invoices'").fetchone():
                paid = db.execute("SELECT 1 FROM stars_invoices WHERE order_id=? AND charge_id IS NOT NULL",
                                  (order_id,)).fetchone()
            if not paid:
                return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="Order is not payment-confirmed.")
            try:
                if not self.inventory.reserve(db, order_id, product_id, quantity):
                    return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="SKU is not internally mapped.")
                self.inventory.allocate(db, order_id, product_id, quantity)
            except ValueError:
                return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="Encrypted inventory allocation needs review.")
        return SupplierOutcome(self.provider_id, "COMPLETED", order_id,
                               "Encrypted inventory allocation committed for paid BWD order.")

    def reconcile(self, operation_id, timeout):
        if not isinstance(operation_id, str) or not operation_id or timeout != self.max_call_seconds:
            raise ValueError("Invalid internal inventory reconciliation request.")
        order_id = self.order_resolver(operation_id)
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT 1 FROM internal_inventory_deliveries WHERE order_id=?", (order_id,)).fetchone()
        if row:
            return SupplierOutcome(self.provider_id, "COMPLETED", order_id,
                                   "Encrypted inventory allocation committed for paid BWD order.")
        return SupplierOutcome(self.provider_id, "UNKNOWN", evidence="No persisted delivery; do not fail over automatically.")
