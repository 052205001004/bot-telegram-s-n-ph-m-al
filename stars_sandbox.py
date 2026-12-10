"""Telegram Stars checkout in the isolated Telegram test environment."""
from bot_locale import PAYMENT_STATES, command_args, customer_error, customer_invoice, tr
from order_export import history_footer
from purchase import PurchaseResult
from fulfillment import Fulfillment
from stars import Stars
from refunds import Refunds


class StarsSandbox:
    def __init__(self, shop, delivery_key, unit_stars, admin_ids=()):
        if type(unit_stars) is not int or not 1 <= unit_stars <= 100:
            raise ValueError("Giá thử nghiệm phải từ 1 đến 100 Stars.")
        self.shop = shop
        self.stars = Stars(shop, delivery_key)
        self.fulfillment = Fulfillment(self.stars)
        self.unit_stars = unit_stars
        self.refunds = Refunds(self.stars)
        self.admin_ids = frozenset(admin_ids)

    def handle(self, update, call):
        if self.payment_update(update, call):
            return True
        message = update.get("message", {})
        refund = message.get("refunded_payment")
        if refund is not None:
            chat = message.get("chat", {})
            if chat.get("type") != "private" or type(chat.get("id")) is not int:
                raise ValueError("Sự kiện hoàn tiền không thuộc chat riêng.")
            self.refunds.reconcile_event(chat["id"], refund)
            return True
        args = command_args(message.get("text"))
        if not args or args[0] not in ("/buy", "/pay", "/orders", "/refund"):
            return False
        chat = message.get("chat", {})
        if chat.get("type") != "private" or chat.get("id") != message.get("from", {}).get("id"):
            return True
        owner = chat["id"]
        if args[0] == "/refund":
            answer = "Bạn không có quyền hoàn tiền."
            if owner in self.admin_ids:
                if len(args) < 3:
                    answer = "Dùng /refund <mã đơn> <lý do>."
                else:
                    try:
                        answer = self.refunds.request(args[1], " ".join(args[2:]), call)
                    except ValueError as error:
                        answer = str(error)
            call("sendMessage", chat_id=owner, text=answer)
            return True
        locale = self.stars.shop.languages.get(owner)
        if args[0] == "/orders":
            try:
                if len(args) > 2:
                    raise ValueError("Dùng /orders <trang>.")
                page = int(args[1]) if len(args) == 2 else 1
                orders = self.stars.history(owner, page)
                lines = [
                    f"{row['order_id']} · {row['amount']} XTR · {tr(locale, *PAYMENT_STATES[row['state']])}"
                    for row in orders
                ]
                answer = "\n".join(lines) or tr(
                    locale, "Không có đơn Stars ở trang này.", "There are no Stars orders on this page.",
                )
                answer += "\n" + history_footer(
                    self.stars.shop, owner, page, locale, stars=True, has_orders=bool(orders),
                )
            except ValueError as error:
                answer = customer_error(error, locale)
            call("sendMessage", chat_id=owner, text=answer)
            return True
        try:
            if args[0] == "/pay" or len(args) != 3:
                raise ValueError("Dùng /buy <mã> <số lượng> để tạo hóa đơn Stars.")
            product, quantity = map(int, args[1:])
            invoice = self.create_invoice(owner, product, quantity)
        except ValueError as error:
            call("sendMessage", chat_id=owner, text=customer_error(error, locale))
        else:
            call("sendInvoice", **customer_invoice(invoice, locale))
        return True

    def payment_update(self, update, call):
        return self.stars.handle_update(update, call)

    def create_invoice(self, owner, product, quantity, *, idempotency_key=None):
        if product != 1 or not 1 <= quantity <= 10:
            raise ValueError("Chọn sản phẩm mẫu số 1 và số lượng từ 1 đến 10.")
        order, _ = self.shop.checkout(
            owner, product, quantity, idempotency_key=idempotency_key,
        )
        invoice = self.stars.invoice_existing(owner, order)
        if invoice is None:
            invoice = self.stars.invoice(owner, order, quantity * self.unit_stars)
        self.fulfillment.bind(owner, order, "sandbox-product")
        return invoice

    def work(self, call):
        self.fulfillment.process_one(self.mock_purchase)
        return self.stars.deliver_one(call)

    @staticmethod
    def mock_purchase(sku, quantity, operation_id):
        if sku != "sandbox-product":
            raise ValueError("Không hỗ trợ SKU ngoài sandbox.")
        accounts = tuple(
            (f"demo-{operation_id[:10]}-{number}", "Mã thử nghiệm")
            for number in range(1, quantity + 1)
        )
        return PurchaseResult("sandbox-" + operation_id, "COMPLETED", accounts)
