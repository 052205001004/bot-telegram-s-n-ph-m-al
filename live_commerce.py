"""Opt-in Telegram checkout with a fresh CanBoSo catalog."""
from time import time

from fulfillment import Fulfillment
from refunds import Refunds
from stars import Stars
from stars_sandbox import StarsSandbox
from supplier_checkout import SupplierCheckout


class LiveCommerce(StarsSandbox):
    def __init__(self, shop, catalog, fetch, buy, key, vnd_per_star, clock=time, admin_ids=()):
        self.stars = Stars(shop, key)
        self.fulfillment = Fulfillment(self.stars)
        self.refunds = Refunds(self.stars)
        self.admin_ids = frozenset(admin_ids)
        self.catalog = catalog
        self.fetch = fetch
        self.buy = buy
        self.clock = clock
        self.checkout = SupplierCheckout(
            shop, catalog, self.stars, self.fulfillment, vnd_per_star, clock
        )

    def create_invoice(self, owner, product, quantity):
        fetched, _ = self.catalog.read()
        if fetched is None or not 0 <= self.clock() - fetched < 15:
            raise ValueError("Danh mục đang cập nhật. Hãy thử lại sau.")
        return self.checkout.quote(owner, product, quantity)

    def refresh(self):
        started = self.clock()
        self.catalog.store(self.fetch(), started)

    def payment_update(self, update, call):
        query = update.get("pre_checkout_query")
        if query is None:
            return super().payment_update(update, call)
        fresh, _ = self.catalog.read()
        now = self.clock()
        accepted = fresh is not None and 0 <= now - fresh < 15
        accepted = accepted and self.checkout.precheckout(query["from"]["id"], query)
        answer = {"pre_checkout_query_id": query["id"], "ok": accepted}
        if not accepted:
            answer["error_message"] = "Danh mục đã thay đổi hoặc hết hạn. Hãy tạo lại hóa đơn."
        call("answerPreCheckoutQuery", **answer)
        return True

    def work(self, call):
        self.fulfillment.process_one(self.buy)
        return self.stars.deliver_one(call)
