"""Opt-in Telegram checkout with a fresh CanBoSo catalog."""
from time import time

from bot_locale import tr
from fulfillment import Fulfillment
from purchase import PurchaseNeedsReview
from refunds import Refunds
from stars import Stars
from stars_sandbox import StarsSandbox
from supplier_checkout import SupplierCheckout


class LiveCommerce(StarsSandbox):
    supports_purchase_inputs = True

    def __init__(self, shop, catalog, fetch, buy, key, vnd_per_star, clock=time, admin_ids=(), terms=None,
                 lookup=None):
        self.shop = shop
        self.stars = Stars(shop, key)
        self.fulfillment = Fulfillment(self.stars)
        self.refunds = Refunds(self.stars)
        self.admin_ids = frozenset(admin_ids)
        self.catalog = catalog
        self.fetch = fetch
        self.buy = buy
        self.clock = clock
        self.terms = terms
        self.lookup = lookup
        self._last_slot_reconcile_order = None
        self.checkout = SupplierCheckout(
            shop, catalog, self.stars, self.fulfillment, vnd_per_star, clock, terms=terms,
        )

    def create_invoice(self, owner, product, quantity, *, idempotency_key=None, purchase_inputs=None):
        if self.terms is not None:
            self.terms.require_accepted(owner)
        if idempotency_key is not None:
            existing = self.checkout.resume_intent(
                owner, product, quantity, idempotency_key, purchase_inputs,
            )
            if existing is not None:
                return existing
        fetched, _ = self.catalog.read()
        if fetched is None or not 0 <= self.clock() - fetched < 15:
            raise ValueError("Danh mục đang cập nhật. Hãy thử lại sau.")
        return self.checkout.quote(owner, product, quantity, idempotency_key=idempotency_key,
                                   purchase_inputs=purchase_inputs)

    def refresh(self):
        return self.catalog.refresh(self.fetch, clock=self.clock)

    def payment_update(self, update, call):
        query = update.get("pre_checkout_query")
        if query is None:
            return super().payment_update(update, call)
        fresh, _ = self.catalog.read()
        now = self.clock()
        catalog_valid = fresh is not None and 0 <= now - fresh < 15
        terms_accepted = (self.terms is None or self.terms.accepted(query["from"]["id"]))
        accepted = catalog_valid and terms_accepted
        accepted = accepted and self.checkout.precheckout(query["from"]["id"], query)
        answer = {"pre_checkout_query_id": query["id"], "ok": accepted}
        if not accepted:
            locale = self.shop.languages.get(query["from"]["id"])
            if not terms_accepted:
                answer["error_message"] = tr(
                    locale,
                    "Bạn cần đọc và chấp thuận Terms hiện tại trước khi thanh toán.",
                    "Read and accept the current Terms before paying.",
                )
            else:
                answer["error_message"] = tr(
                    locale,
                    "Danh mục đã thay đổi hoặc hết hạn. Hãy tạo lại hóa đơn.",
                    "The catalog changed or expired. Create a new invoice.",
                )
        call("answerPreCheckoutQuery", **answer)
        return True

    def work(self, call):
        self.fulfillment.process_one(
            self.buy, balance_book=self.checkout.balance,
            purchase_guard=self.checkout.purchase_guard,
        )
        now = self.clock()
        candidates = self.fulfillment.pending_slot_reconciliation_orders() if self.lookup else []
        if candidates and self.fulfillment.claim_slot_reconciliation(now):
            if self._last_slot_reconcile_order in candidates:
                index = (candidates.index(self._last_slot_reconcile_order) + 1) % len(candidates)
                order = candidates[index]
            else:
                order = candidates[0]
            # The published orders endpoint recommends a 12 second quiet period
            # after rate limiting; this cadence also stays below its 30/min quota.
            self._last_slot_reconcile_order = order
            try:
                self.fulfillment.reconcile(order, self.lookup)
            except PurchaseNeedsReview as error:
                self.fulfillment.defer_slot_reconciliation(now, error.retry_after)
            except ValueError:
                pass
        return self.stars.deliver_one(call)
