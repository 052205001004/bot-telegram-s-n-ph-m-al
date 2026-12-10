"""Quote immutable supplier SKU and Stars price before creating a checkout."""
from contextlib import closing
import json
import re
from time import time
from uuid import uuid4

from schema import migrate
from pricing import Pricing
from supplier_balance import SupplierBalanceBook
from supplier import automatic_purchase_supported


_EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s.]{1,190}(?:\.[^@\s.]{1,63})+")


def validate_purchase_inputs(sku, kind, requirements_json, quantity, purchase_inputs):
    """Validate only the documented Buyer API email/duration inputs."""
    if kind == "account":
        if purchase_inputs:
            raise ValueError("Sản phẩm này không nhận thông tin slot.")
        return None
    if kind == "upgrade_account":
        if not automatic_purchase_supported(kind, "[]", requirements_json) or quantity != 1:
            raise ValueError("Nâng cấp tài khoản chỉ hỗ trợ một email mỗi đơn.")
        if not isinstance(purchase_inputs, dict) or set(purchase_inputs) != {"customer_email"}:
            raise ValueError("Cần đúng một email cho đơn nâng cấp tài khoản.")
        email = purchase_inputs.get("customer_email")
        if (not isinstance(email, str) or len(email) > 254 or not _EMAIL.fullmatch(email)
                or email.rsplit("@", 1)[-1].startswith("-")
                or email.rsplit("@", 1)[-1].endswith("-")):
            raise ValueError("Email nâng cấp không hợp lệ.")
        return {"customer_email": email}
    if kind != "slot" or not automatic_purchase_supported(kind, "[]", requirements_json):
        raise ValueError("Sản phẩm này chưa hỗ trợ mua tự động.")
    if quantity != 1:
        raise ValueError("Sản phẩm slot chỉ cho phép mua số lượng 1.")
    if not isinstance(purchase_inputs, dict):
        raise ValueError("Cần email nhận lời mời của sản phẩm slot.")
    special = sku == "slot_chatgpt_business"
    expected = {"customer_email", "slot_months"} if special else {"customer_email"}
    if set(purchase_inputs) != expected:
        raise ValueError("Thông tin email hoặc thời hạn slot không hợp lệ.")
    email = purchase_inputs.get("customer_email")
    if (not isinstance(email, str) or len(email) > 254 or not _EMAIL.fullmatch(email)
            or email.rsplit("@", 1)[-1].startswith("-")
            or email.rsplit("@", 1)[-1].endswith("-")):
        raise ValueError("Email nhận lời mời không hợp lệ.")
    requirements = json.loads(requirements_json)
    if requirements.get("customerEmail") is not True:
        raise ValueError("Danh mục slot không yêu cầu email theo contract.")
    if special:
        months = purchase_inputs.get("slot_months")
        allowed = requirements.get("allowedMonths")
        if (requirements.get("slotMonths") is not True or type(months) is not int
                or not isinstance(allowed, list) or months not in allowed):
            raise ValueError("Thời hạn slot không nằm trong danh sách nhà cung cấp cho phép.")
        return {"customer_email": email, "slot_months": months}
    if requirements.get("slotMonths") is True:
        raise ValueError("Sản phẩm slot danh mục không nhận thời hạn slot tùy chỉnh.")
    return {"customer_email": email}


class SupplierCheckout:
    def __init__(self, shop, catalog, stars, fulfillment, vnd_per_star, clock=time, terms=None):
        if type(vnd_per_star) is not int or vnd_per_star <= 0:
            raise ValueError("Cần tỷ lệ VND/Stars dương.")
        self.shop = shop
        self.catalog = catalog
        self.stars = stars
        self.fulfillment = fulfillment
        self.vnd_per_star = vnd_per_star
        self.clock = clock
        self.terms = terms
        self.pricing = Pricing(shop)
        self.balance = SupplierBalanceBook(shop, clock=clock)
        migrate(shop.path, "supplier_checkout", ((
            """CREATE TABLE supplier_quotes (
                order_id TEXT PRIMARY KEY REFERENCES orders(id),
                catalog_id INTEGER NOT NULL REFERENCES canboso_products(id),
                cost INTEGER NOT NULL,
                expires REAL NOT NULL
            )""",
            """CREATE TABLE supplier_product_links (
                catalog_id INTEGER PRIMARY KEY REFERENCES canboso_products(id),
                product_id INTEGER NOT NULL UNIQUE REFERENCES products(id)
            )""",
        ), (
            "ALTER TABLE supplier_quotes ADD COLUMN kind TEXT",
            "ALTER TABLE supplier_quotes ADD COLUMN promotions_json TEXT",
            "ALTER TABLE supplier_quotes ADD COLUMN purchase_requirements_json TEXT",
        )))

    def purchase_guard(self, job):
        """Revalidate the paid quote against the latest supplier snapshot before purchase."""
        now = self.clock()
        with closing(self.shop.connect()) as db:
            row = db.execute("""
                SELECT q.cost AS quoted_cost,q.expires,o.total,o.qty,c.cost,c.stock,c.kind,c.active,
                       q.kind AS quoted_kind,q.promotions_json AS quoted_promotions,
                       q.purchase_requirements_json AS quoted_requirements,
                       c.promotions_json,c.purchase_requirements_json,s.fetched_at,a.category_id
                       ,j.purchase_inputs
                FROM supplier_quotes q JOIN orders o ON o.id=q.order_id
                JOIN supplier_jobs j ON j.order_id=q.order_id
                JOIN canboso_products c ON c.id=q.catalog_id AND c.sku=j.sku
                LEFT JOIN canboso_snapshot s ON s.singleton=1
                LEFT JOIN product_category_assignments a
                  ON a.catalog='CANBOSO' AND a.product_key=c.sku
                WHERE q.order_id=? AND j.sku=?
            """, (job["order_id"], job["sku"])).fetchone()
        try:
            purchase_inputs = (json.loads(self.fulfillment.stars.open(
                job["order_id"], job["purchase_inputs"],
            )) if job["purchase_inputs"] is not None else None)
            if row is not None:
                validate_purchase_inputs(job["sku"], row["kind"],
                                         row["purchase_requirements_json"], job["qty"],
                                         purchase_inputs)
        except (ValueError, TypeError, KeyError):
            return False
        if (row is None or row["expires"] is None or now >= row["expires"]
                or row["fetched_at"] is None or not 0 <= now - row["fetched_at"] < 60
                or not row["active"]
                or row["kind"] != row["quoted_kind"]
                or row["promotions_json"] != row["quoted_promotions"]
                or row["purchase_requirements_json"] != row["quoted_requirements"]
                or not automatic_purchase_supported(
                    row["kind"], row["promotions_json"], row["purchase_requirements_json"],
                )
                or type(row["stock"]) is not int or row["stock"] < job["qty"]
                or row["cost"] != row["quoted_cost"]
                or row["quoted_cost"] != job["quoted_cost"]):
            return False
        current_total = self.pricing.resolve(
            row["cost"], job["sku"], row["kind"], category_id=row["category_id"],
        ) * job["qty"]
        return current_total == row["total"]

    def _intent(self, db, owner, idempotency_key):
        return db.execute(
            "SELECT i.order_id,i.product,i.qty,o.total,q.catalog_id,q.cost AS quoted_cost,"
            "c.sku,c.cost,c.stock,c.active,c.kind,c.promotions_json,"
            "c.purchase_requirements_json,"
            "q.kind AS quoted_kind,q.promotions_json AS quoted_promotions,"
            "q.purchase_requirements_json AS quoted_requirements,"
            "j.sku AS bound_sku,j.purchase_inputs,si.amount AS invoice_amount,q.expires,cs.fetched_at,"
            "a.category_id "
            "FROM checkout_intents i "
            "JOIN orders o ON o.id=i.order_id "
            "LEFT JOIN supplier_quotes q ON q.order_id=o.id "
            "LEFT JOIN canboso_products c ON c.id=q.catalog_id "
            "LEFT JOIN product_category_assignments a "
            "ON a.catalog='CANBOSO' AND a.product_key=c.sku "
            "LEFT JOIN canboso_snapshot cs ON cs.singleton=1 "
            "LEFT JOIN supplier_jobs j ON j.order_id=o.id "
            "LEFT JOIN stars_invoices si ON si.order_id=o.id "
            "WHERE i.owner=? AND i.intent_key=?",
            (owner, idempotency_key),
        ).fetchone()

    def resume_intent(self, owner, catalog_id, quantity, idempotency_key, purchase_inputs=None):
        if self.terms is not None:
            self.terms.require_accepted(owner)
        if idempotency_key is None:
            return None
        if (not isinstance(idempotency_key, str) or not idempotency_key.strip()
                or len(idempotency_key) > 200 or any(ord(character) < 32 for character in idempotency_key)):
            raise ValueError("Khóa yêu cầu không hợp lệ.")
        with closing(self.shop.connect()) as db:
            row = self._intent(db, owner, idempotency_key)
        if row is None:
            return None
        if (row["catalog_id"] != catalog_id or row["qty"] != quantity or not row["sku"]):
            raise ValueError("Khóa yêu cầu đã dùng cho đơn hàng khác.")
        now = self.clock()
        if (row["expires"] is None or now >= row["expires"] or row["fetched_at"] is None
                or not 0 <= now - row["fetched_at"] < 60):
            raise ValueError("Báo giá đã hết hạn. Hãy mở lại danh mục để tạo hóa đơn mới.")
        try:
            saved_inputs = (json.loads(self.stars.open(row["order_id"], row["purchase_inputs"]))
                            if row["purchase_inputs"] is not None else None)
            normalized_inputs = validate_purchase_inputs(
                row["sku"], row["kind"], row["purchase_requirements_json"], quantity,
                purchase_inputs,
            )
        except (TypeError, ValueError, KeyError):
            raise ValueError("Thông tin mua hàng trong khóa yêu cầu không khớp.") from None
        if row["bound_sku"] is not None and saved_inputs != normalized_inputs:
            raise ValueError("Khóa yêu cầu đã dùng với thông tin mua hàng khác.")
        current_total = (self.pricing.resolve(
                             row["cost"], row["sku"], row["kind"],
                             category_id=row["category_id"],
                         )
                         * quantity) if row["cost"] is not None else None
        if (not row["active"] or row["kind"] != row["quoted_kind"]
                or row["promotions_json"] != row["quoted_promotions"]
                or row["purchase_requirements_json"] != row["quoted_requirements"]
                or not automatic_purchase_supported(
                    row["kind"], row["promotions_json"],
                    row["purchase_requirements_json"],
                )
                or row["stock"] is None
                or row["stock"] < quantity or row["cost"] != row["quoted_cost"]
                or current_total != row["total"]):
            raise ValueError("Danh mục hoặc giá đã thay đổi. Hãy mở lại danh mục để tạo hóa đơn mới.")
        amount = row["invoice_amount"]
        if amount is None:
            amount = (row["total"] + self.vnd_per_star - 1) // self.vnd_per_star
        invoice = self.stars.invoice(owner, row["order_id"], amount)
        self.fulfillment.bind(owner, row["order_id"], row["bound_sku"] or row["sku"],
                              normalized_inputs)
        return invoice

    def quote(self, owner, catalog_id, quantity, *, idempotency_key=None, purchase_inputs=None):
        if self.terms is not None:
            self.terms.require_accepted(owner)
        if type(quantity) is not int or not 1 <= quantity <= 99:
            raise ValueError("Số lượng phải từ 1 đến 99.")
        fetched, products = self.catalog.read()
        now = self.clock()
        selected = next((p for p in products if p["id"] == catalog_id), None)
        if fetched is None or not 0 <= now - fetched < 60:
            raise ValueError("Danh mục đã cũ. Hãy tải lại trước khi đặt hàng.")
        if (selected is None or not automatic_purchase_supported(
                    selected["kind"], selected["promotions_json"],
                    selected["purchase_requirements_json"],
                )
                or selected["stock"] is None or selected["stock"] < quantity):
            raise ValueError("Sản phẩm không đủ hàng hoặc chưa hỗ trợ mua tự động. "
                             "Danh mục hoặc giá đã thay đổi.")
        normalized_inputs = validate_purchase_inputs(
            selected["sku"], selected["kind"], selected["purchase_requirements_json"],
            quantity, purchase_inputs,
        )
        existing_invoice = self.resume_intent(
            owner, catalog_id, quantity, idempotency_key, normalized_inputs,
        )
        if existing_invoice is not None:
            return existing_invoice
        balance = self.balance.assess(selected["cost"] * quantity, "VND")
        if balance.status != "SUFFICIENT":
            message = ("Số dư nhà cung cấp đã xác nhận không đủ để đặt hàng."
                       if balance.status == "INSUFFICIENT" else
                       "Chưa có số dư nhà cung cấp mới để xác minh checkout.")
            raise ValueError(message)
        order = uuid4().hex
        existing = None
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if idempotency_key is not None:
                existing = self._intent(db, owner, idempotency_key)
                if existing is not None and (
                        existing["catalog_id"] != catalog_id or existing["qty"] != quantity
                        or not existing["sku"]):
                    raise ValueError("Khóa yêu cầu đã dùng cho đơn hàng khác.")
                if existing is not None:
                    order = existing["order_id"]
                    saved_inputs = (json.loads(self.stars.open(
                        order, existing["purchase_inputs"],
                    )) if existing["purchase_inputs"] is not None else None)
                    if saved_inputs != normalized_inputs:
                        raise ValueError("Khóa yêu cầu đã dùng với thông tin mua hàng khác.")
                    total = existing["total"]
                    amount = existing["invoice_amount"]
                    if amount is None:
                        amount = (total + self.vnd_per_star - 1) // self.vnd_per_star
            if existing is None:
                category = db.execute(
                    "SELECT category_id FROM product_category_assignments "
                    "WHERE catalog='CANBOSO' AND product_key=?", (selected["sku"],),
                ).fetchone()
                total = self.pricing.resolve(
                    selected["cost"], selected["sku"], selected["kind"], db,
                    category_id=category["category_id"] if category else None,
                ) * quantity
                amount = (total + self.vnd_per_star - 1) // self.vnd_per_star
                link = db.execute(
                    "SELECT product_id FROM supplier_product_links WHERE catalog_id=?", (catalog_id,)
                ).fetchone()
                if link:
                    product = link["product_id"]
                    db.execute("UPDATE products SET name=?,cost=?,stock=? WHERE id=?",
                               (selected["name"], selected["cost"], selected["stock"], product))
                else:
                    product = db.execute(
                        "INSERT INTO products(name,cost,stock) VALUES (?,?,?)",
                        (selected["name"], selected["cost"], selected["stock"]),
                    ).lastrowid
                    db.execute("INSERT INTO supplier_product_links VALUES (?,?)", (catalog_id, product))
                db.execute("INSERT INTO orders(id,owner,product,qty,total,delivery,created_at) "
                           "VALUES (?,?,?,?,?,NULL,CURRENT_TIMESTAMP)",
                           (order, owner, product, quantity, total))
                db.execute("""INSERT INTO supplier_quotes
                    (order_id,catalog_id,cost,expires,kind,promotions_json,purchase_requirements_json)
                    VALUES (?,?,?,?,?,?,?)""",
                           (order, catalog_id, selected["cost"], now + 300,
                            selected["kind"], selected["promotions_json"],
                            selected["purchase_requirements_json"]))
                if idempotency_key is not None:
                    db.execute(
                        "INSERT INTO checkout_intents(owner,intent_key,product,qty,order_id) "
                        "VALUES (?,?,?,?,?)", (owner, idempotency_key, product, quantity, order),
                    )
        invoice = self.stars.invoice(owner, order, amount)
        self.fulfillment.bind(
            owner, order,
            (existing["bound_sku"] or existing["sku"])
            if existing is not None else selected["sku"],
            normalized_inputs,
        )
        return invoice

    def precheckout(self, owner, query):
        now = self.clock()
        terms_field = (", EXISTS(SELECT 1 FROM terms_document td JOIN terms_acceptances ta "
                       "ON ta.version=td.version WHERE td.singleton=1 "
                       "AND ta.telegram_user_id=o.owner) AS terms_accepted"
                       if self.terms is not None else "")
        with closing(self.shop.connect()) as db:
            match = db.execute("""
                SELECT i.order_id,q.cost AS quoted_cost, q.expires, p.cost, p.stock, p.active, p.kind,
                       q.kind AS quoted_kind,q.promotions_json AS quoted_promotions,
                       q.purchase_requirements_json AS quoted_requirements,
                       p.promotions_json, p.purchase_requirements_json,j.purchase_inputs,
                       o.qty, o.total, p.sku, c.fetched_at, a.category_id""" + terms_field + """
                FROM stars_invoices i JOIN orders o ON o.id=i.order_id
                JOIN supplier_quotes q ON q.order_id=o.id
                JOIN supplier_jobs j ON j.order_id=o.id
                JOIN canboso_products p ON p.id=q.catalog_id AND p.sku=j.sku
                LEFT JOIN product_category_assignments a
                  ON a.catalog='CANBOSO' AND a.product_key=p.sku
                CROSS JOIN canboso_snapshot c
                WHERE i.payload=? AND o.owner=?
            """, (query.get("invoice_payload"), owner)).fetchone()
            expected = (self.pricing.resolve(
                            match["cost"], match["sku"], match["kind"], db,
                            category_id=match["category_id"],
                        )
                        * match["qty"]) if match else None
        if self.terms is not None and (match is None or not match["terms_accepted"]):
            return False
        try:
            saved_inputs = (json.loads(self.stars.open(
                match["order_id"], match["purchase_inputs"],
            )) if match is not None and match["purchase_inputs"] is not None else None)
            if match is not None:
                validate_purchase_inputs(match["sku"], match["kind"],
                                         match["purchase_requirements_json"], match["qty"],
                                         saved_inputs)
        except (TypeError, ValueError, KeyError):
            return False
        if (match is None or now >= match["expires"] or not 0 <= now - match["fetched_at"] < 60
                or not match["active"]
                or match["kind"] != match["quoted_kind"]
                or match["promotions_json"] != match["quoted_promotions"]
                or match["purchase_requirements_json"] != match["quoted_requirements"]
                or not automatic_purchase_supported(
                    match["kind"], match["promotions_json"],
                    match["purchase_requirements_json"],
                )
                or match["stock"] is None or match["stock"] < match["qty"]
                or match["cost"] != match["quoted_cost"] or match["total"] != expected):
            return False
        if self.balance.assess(match["quoted_cost"] * match["qty"], "VND").status != "SUFFICIENT":
            return False
        return self.stars.precheckout(owner, query)
