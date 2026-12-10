"""Inline catalog, product, and checkout buttons for private Telegram chats."""
from contextlib import closing
from hashlib import sha256
import json

from bot_locale import customer_error, customer_invoice, tr
from schema import migrate
from supplier import CatalogError

STALE_CHECKOUT_SECONDS = 60


def cart_fingerprint(items, cart=None):
    snapshot = [(product, quantity,
                 cart.product(product).price if cart is not None and cart.product(product) else None)
                for product, quantity in items]
    body = json.dumps(snapshot, separators=(",", ":"), ensure_ascii=True).encode()
    return sha256(body).hexdigest()[:32]


def catalog_keyboard(products, page, query="", *, locale="vi"):
    """Build product buttons for the same eight matching rows shown as text."""
    filtered = [row for row in products if query.casefold() in row["name"].casefold()]
    pages = max(1, (len(filtered) + 7) // 8)
    if type(page) is not int or not 1 <= page <= pages:
        return None
    rows = filtered[(page - 1) * 8:page * 8]
    if not rows:
        return None
    return {
        "inline_keyboard": [[{
            "text": f"#{item['id']} · {item['name'][:42]}",
            "callback_data": f"shop:product:{item['id']}",
        }] for item in rows]
    }


def product_screen(cart, owner, product, *, checkout, mode, locale="vi"):
    item = cart.product(product)
    if item is None:
        return tr(locale, "Không tìm thấy sản phẩm.", "Product not found."), None
    try:
        quantity = cart.quantity(owner, product)
    except ValueError:
        quantity = 1
    stored_quantity = quantity
    can_buy = checkout and item.checkout and item.stock is not None and item.stock > 0
    quantity_limit = min(99, item.stock or 0, 10 if mode == "STARS_TEST" else 99) if can_buy else 1
    quantity = min(quantity, quantity_limit) if can_buy else quantity
    if can_buy and quantity != stored_quantity:
        cart.set(owner, product, quantity)
    stock = item.stock if item.stock is not None else tr(locale, "chưa rõ", "unknown")
    currency = tr(locale, "đ", "VND")
    text = (
        f"#{product} · {item.name[:160]}\n"
        + tr(locale, f"Giá tham khảo {item.price:,} {currency} · Tồn {stock}",
             f"Estimated price {item.price:,} {currency} · Stock {stock}")
        + "\n"
        + tr(locale, f"Số lượng: {quantity} · Tạm tính: {item.price * quantity:,} {currency}",
             f"Quantity: {quantity} · Estimated total: {item.price * quantity:,} {currency}")
    )
    if item.description:
        text += "\n" + tr(locale, f"Mô tả: {item.description}", f"Description: {item.description}")
    if item.duration:
        text += "\n" + tr(locale, f"Thời hạn: {item.duration}", f"Duration: {item.duration}")
    if item.warranty_policy:
        text += "\n" + tr(locale, f"Bảo hành: {item.warranty_policy}",
                         f"Warranty: {item.warranty_policy}")
    if not checkout:
        return text + "\n" + tr(locale, "Danh mục chỉ xem.", "This catalog is read-only."), None
    if not item.checkout:
        if item.checkout_command:
            return (text + "\n" + tr(locale, f"Mua slot bằng {item.checkout_command}.",
                                     f"Order this slot with {item.checkout_command}."), None)
        return text + "\n" + tr(locale, "Sản phẩm chưa hỗ trợ mua tự động.",
                                  "This product does not support automatic purchase."), None
    if item.stock is None or item.stock < 1:
        return text + "\n" + tr(locale, "Sản phẩm hiện hết hàng.", "This product is currently out of stock."), None
    buttons = []
    adjust = []
    if quantity > 1:
        adjust.append({
            "text": tr(locale, "− Bớt", "− Less"),
            "callback_data": f"shop:quantity:{product}:{quantity - 1}",
        })
    if quantity < quantity_limit:
        adjust.append({
            "text": tr(locale, "+ Thêm", "+ More"),
            "callback_data": f"shop:quantity:{product}:{quantity + 1}",
        })
    if adjust:
        buttons.append(adjust)
    buttons.append([{
        "text": tr(locale, "🛒 Thêm vào giỏ", "🛒 Add to cart"),
        "callback_data": f"shop:add:{product}:{quantity}",
    }])
    buttons.append([{
        "text": tr(locale, "Mua ngay", "Buy now"),
        "callback_data": f"shop:buy:{product}:{quantity}",
        "style": "primary",
    }])
    return text, {"inline_keyboard": buttons}


def cart_screen(cart, owner, *, checkout, mode, locale="vi"):
    """Render the customer's own cart and per-item controls for a private chat."""
    text = cart.reply(owner, ["/cart"], checkout=checkout, locale=locale)
    items = cart.items(owner)
    if not items or not checkout:
        return text, None

    currency = tr(locale, "đ", "VND")
    keyboard = []
    notes = []
    for product, quantity in items:
        item = cart.product(product)
        if item is None:
            keyboard.append([{
                "text": tr(locale, f"#{product} · Xóa khỏi giỏ", f"#{product} · Remove from cart"),
                "callback_data": f"shop:cartremove:{product}",
            }])
            continue

        can_buy = item.checkout and item.stock is not None and item.stock >= quantity
        quantity_limit = min(99, item.stock or 0, 10 if mode == "STARS_TEST" else 99)
        if not item.checkout:
            notes.append(tr(locale, f"#{product}: chưa hỗ trợ mua tự động.",
                            f"#{product}: automatic purchase is unavailable."))
        elif item.stock is None:
            notes.append(tr(locale, f"#{product}: chưa có thông tin tồn kho.",
                            f"#{product}: stock is unavailable."))
        elif item.stock < 1:
            notes.append(tr(locale, f"#{product}: hiện hết hàng.", f"#{product}: currently out of stock."))
        elif quantity > quantity_limit:
            can_buy = False
            notes.append(tr(
                locale,
                f"#{product}: giảm số lượng còn tối đa {quantity_limit} để đặt hàng.",
                f"#{product}: reduce quantity to {quantity_limit} or less to order.",
            ))

        controls = []
        if quantity > 1:
            controls.append({
                "text": tr(locale, f"− #{product}", f"− #{product}"),
                "callback_data": f"shop:cartqty:{product}:down",
            })
        if (item.checkout and item.stock is not None
                and quantity < min(99, item.stock, 10 if mode == "STARS_TEST" else 99)):
            controls.append({
                "text": tr(locale, f"+ #{product}", f"+ #{product}"),
                "callback_data": f"shop:cartqty:{product}:up",
            })
        controls.append({
            "text": tr(locale, f"Xóa #{product}", f"Remove #{product}"),
            "callback_data": f"shop:cartremove:{product}",
        })
        keyboard.append(controls)
        if can_buy:
            keyboard.append([{
                "text": tr(locale, f"Mua #{product} · {item.price * quantity:,} {currency}",
                           f"Buy #{product} · {item.price * quantity:,} {currency}"),
                "callback_data": f"shop:cartbuy:{product}:{quantity}",
                "style": "primary",
            }])

    if notes:
        text += "\n" + "\n".join(notes)
    if len(items) >= 2 and not notes and all(
            (view := cart.product(product)) is not None and view.checkout
            and view.stock is not None and view.stock >= quantity
            and (mode != "STARS_TEST" or quantity <= 10)
            for product, quantity in items):
        total = sum(cart.product(product).price * quantity for product, quantity in items)
        keyboard.append([{
            "text": tr(locale, f"Mua tất cả · {total:,} {currency}",
                       f"Checkout all · {total:,} {currency}"),
            "callback_data": f"shop:cartgroup:{cart_fingerprint(items, cart)}",
            "style": "primary",
        }])
    text += "\n" + tr(locale, "Dùng các nút để cập nhật từng sản phẩm.",
                       "Use the buttons to update each item.")
    return text, {"inline_keyboard": keyboard} if keyboard else None


class TelegramUI:
    def __init__(self, shop, cart):
        self.shop = shop
        self.cart = cart
        migrate(shop.path, "telegram_ui", ((
            """CREATE TABLE ui_checkout_intents (
                owner INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                product INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(owner, message_id, product)
            )""",
        ), (
            "ALTER TABLE ui_checkout_intents ADD COLUMN state TEXT NOT NULL DEFAULT 'PROCESSING' "
            "CHECK(state IN ('PROCESSING','CREATED','FAILED'))",
            "ALTER TABLE ui_checkout_intents ADD COLUMN response TEXT",
            "ALTER TABLE ui_checkout_intents ADD COLUMN invoice TEXT",
        ), (
            "ALTER TABLE ui_checkout_intents ADD COLUMN processing_at TEXT",
            "UPDATE ui_checkout_intents SET state='FAILED',response='Yêu cầu cũ bị gián đoạn; mở lại sản phẩm để kiểm tra đơn hàng.' "
            "WHERE state='PROCESSING'",
        ), (
            """CREATE TABLE ui_checkout_requests (
                owner INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                product INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 99),
                state TEXT NOT NULL CHECK(state IN ('PROCESSING','CREATED','FAILED')),
                response TEXT,
                invoice TEXT,
                processing_at TEXT,
                PRIMARY KEY(owner,message_id,product,quantity)
            )""",
        )))

    def claim_checkout(self, owner, message_id, product, quantity):
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            legacy = db.execute(
                "SELECT state,response,invoice,processing_at FROM ui_checkout_intents "
                "WHERE owner=? AND message_id=? AND product=?",
                (owner, message_id, product),
            ).fetchone()
            if legacy is not None:
                return False, legacy
            result = db.execute(
                "INSERT OR IGNORE INTO ui_checkout_requests "
                "(owner,message_id,product,quantity,state,processing_at) "
                "VALUES (?,?,?,?,'PROCESSING',CURRENT_TIMESTAMP)",
                (owner, message_id, product, quantity),
            )
            previous = db.execute(
                "SELECT state,response,invoice,processing_at FROM ui_checkout_requests "
                "WHERE owner=? AND message_id=? AND product=? AND quantity=?",
                (owner, message_id, product, quantity),
            ).fetchone()
            if result.rowcount == 1:
                return True, previous
            if previous["state"] == "PROCESSING":
                recovered = db.execute(
                    "UPDATE ui_checkout_requests SET processing_at=CURRENT_TIMESTAMP "
                    "WHERE owner=? AND message_id=? AND product=? AND quantity=? AND state='PROCESSING' "
                    "AND (processing_at IS NULL OR processing_at<=datetime('now',?))",
                    (owner, message_id, product, quantity, f"-{STALE_CHECKOUT_SECONDS} seconds"),
                )
                if recovered.rowcount == 1:
                    previous = db.execute(
                        "SELECT state,response,invoice,processing_at FROM ui_checkout_requests "
                        "WHERE owner=? AND message_id=? AND product=? AND quantity=?",
                        (owner, message_id, product, quantity),
                    ).fetchone()
                    return True, previous
            return False, previous

    def finish_checkout(self, owner, message_id, product, quantity, state, *, response=None, invoice=None):
        if state not in ("CREATED", "FAILED"):
            raise ValueError("Invalid checkout intent state.")
        with closing(self.shop.connect()) as db, db:
            return db.execute(
                "UPDATE ui_checkout_requests SET state=?,response=?,invoice=?,processing_at=NULL "
                "WHERE owner=? AND message_id=? AND product=? AND quantity=? AND state='PROCESSING'",
                (state, response, invoice, owner, message_id, product, quantity),
            ).rowcount == 1

    def handle_callback(self, query, sandbox, mode, call):
        query_id = query.get("id")
        if not isinstance(query_id, str) or not query_id:
            return True
        message = query.get("message") or {}
        chat = message.get("chat") or {}
        sender = query.get("from") or {}
        owner = sender.get("id")
        data = query.get("data", "")
        parts = data.split(":") if isinstance(data, str) else []
        action = parts[1] if len(parts) > 1 and parts[0] == "shop" else ""
        locale = self.shop.languages.get(owner) if type(owner) is int and owner > 0 else "vi"
        valid_shape = (
            action == "product" and len(parts) == 3
            or action in ("quantity", "add") and len(parts) == 4
            or action in ("buy", "cartbuy") and len(parts) in (3, 4)
            or action == "cartremove" and len(parts) == 3
            or action == "cartqty" and len(parts) == 4
            or action == "cartgroup" and len(parts) == 3
        )
        callback_text = None
        if chat.get("type") != "private" or type(owner) is not int or chat.get("id") != owner:
            callback_text = tr(locale, "Nút này chỉ dùng được trong chat riêng.",
                               "This button is available in your private chat.")
        elif not valid_shape:
            callback_text = tr(self.shop.languages.get(owner), "Nút này không hợp lệ hoặc đã hết hạn.",
                               "This button is invalid or expired.")
        call("answerCallbackQuery", callback_query_id=query_id, **(
            {"text": callback_text} if callback_text else {}
        ))
        if callback_text:
            return True

        if action == "cartgroup":
            self.checkout_group_callback(query, owner, sandbox, mode, call, parts[2])
            return True

        product_text = parts[2]
        if not product_text.isascii() or not product_text.isdigit() or len(product_text) > 19:
            call("sendMessage", chat_id=owner,
                 text=tr(locale, "Mã sản phẩm không hợp lệ.", "Invalid product ID."))
            return True
        product = int(product_text)
        if not 0 < product < 2**63:
            call("sendMessage", chat_id=owner,
                 text=tr(locale, "Mã sản phẩm không hợp lệ.", "Invalid product ID."))
            return True

        if action == "product":
            text, keyboard = product_screen(
                self.cart, owner, product, checkout=mode != "LIVE_READ_ONLY", mode=mode, locale=locale
            )
            call("sendMessage", chat_id=owner, text=text, **({"reply_markup": keyboard} if keyboard else {}))
            return True

        if action in ("quantity", "add", "cartqty", "cartremove", "cartgroup") and mode == "LIVE_READ_ONLY":
            call("sendMessage", chat_id=owner,
                 text=tr(locale, "Danh mục đang ở chế độ chỉ xem.", "This catalog is read-only."))
            return True

        if action == "quantity":
            quantity = self.parse_quantity(parts[3], locale, call, owner)
            if quantity is None:
                return True
            message_id = message.get("message_id")
            if type(message_id) is not int or message_id < 1:
                call("sendMessage", chat_id=owner,
                     text=tr(locale, "Màn hình cũ đã hết hạn. Mở lại sản phẩm.",
                             "This screen expired. Open the product again."))
                return True
            try:
                self.cart.set(owner, product, quantity)
                text, keyboard = product_screen(
                    self.cart, owner, product, checkout=mode != "LIVE_READ_ONLY", mode=mode, locale=locale
                )
                call("editMessageText", chat_id=owner, message_id=message_id, text=text,
                     **({"reply_markup": keyboard} if keyboard else {}))
            except ValueError as error:
                call("sendMessage", chat_id=owner, text=customer_error(error, locale))
            return True

        if action == "add":
            quantity = self.parse_quantity(parts[3], locale, call, owner)
            if quantity is None:
                return True
            try:
                self.cart.set(owner, product, quantity)
                call("sendMessage", chat_id=owner, text=tr(
                    locale, "Đã thêm vào giỏ. Xác nhận bằng /confirm_cart <mã>.",
                    f"Added to cart. Confirm with /confirm_cart {product}.",
                ))
            except ValueError as error:
                call("sendMessage", chat_id=owner, text=customer_error(error, locale))
            return True

        if action in ("cartqty", "cartremove"):
            message_id = message.get("message_id")
            if type(message_id) is not int or message_id < 1:
                call("sendMessage", chat_id=owner,
                     text=tr(locale, "Màn hình giỏ hàng đã hết hạn. Mở lại /cart.",
                             "This cart screen expired. Open /cart again."))
                return True
            try:
                current = self.cart.quantity(owner, product)
                if action == "cartremove":
                    self.cart.set(owner, product, 0)
                else:
                    direction = parts[3]
                    if direction not in ("up", "down"):
                        raise ValueError("Mã hoặc số lượng không hợp lệ.")
                    quantity = current + (1 if direction == "up" else -1)
                    if quantity < 1 or quantity > 99:
                        raise ValueError("Số lượng phải từ 1 đến 99.")
                    if direction == "up" and mode == "STARS_TEST" and quantity > 10:
                        call("sendMessage", chat_id=owner,
                             text=tr(locale, "Số lượng Stars tối đa là 10.",
                                     "Stars test quantity is capped at 10."))
                        return True
                    self.cart.set(owner, product, quantity, enforce_stock=direction == "up")
                text, keyboard = cart_screen(
                    self.cart, owner, checkout=True, mode=mode, locale=locale
                )
                call("editMessageText", chat_id=owner, message_id=message_id, text=text,
                     reply_markup=keyboard or {"inline_keyboard": []})
            except ValueError as error:
                call("sendMessage", chat_id=owner, text=self.callback_error(error, locale))
            return True

        if action == "cartbuy":
            quantity = self.callback_quantity(parts, locale, call, owner)
            if quantity is not False:
                self.checkout_callback(query, owner, product, sandbox, mode, call,
                                      require_cart=True, displayed_quantity=quantity)
            return True

        if action == "buy":
            quantity = self.callback_quantity(parts, locale, call, owner)
            if quantity is not False:
                self.checkout_callback(query, owner, product, sandbox, mode, call,
                                      require_cart=False, displayed_quantity=quantity)
            return True
        return True

    def checkout_callback(self, query, owner, product, sandbox, mode, call, *, require_cart,
                          displayed_quantity):
        locale = self.shop.languages.get(owner)
        if mode == "LIVE_READ_ONLY":
            call("sendMessage", chat_id=owner, text=tr(locale, "Giao dịch đang khóa.", "Purchases are disabled."))
            return
        message_id = (query.get("message") or {}).get("message_id")
        if type(message_id) is not int or message_id < 1:
            prompt = (tr(locale, "Màn hình giỏ hàng đã hết hạn. Mở lại /cart.",
                         "This cart screen expired. Open /cart again.") if require_cart else
                      tr(locale, "Không thể xác nhận nút cũ. Mở lại sản phẩm.",
                         "This old button cannot be confirmed. Open the product again."))
            call("sendMessage", chat_id=owner, text=prompt)
            return
        if displayed_quantity is None:
            call("sendMessage", chat_id=owner, text=tr(
                locale, "Màn hình mua đã cũ. Mở lại sản phẩm hoặc /cart để xác nhận số lượng.",
                "This purchase screen is outdated. Reopen the product or /cart to confirm quantity.",
            ))
            return

        claimed, previous = self.claim_checkout(owner, message_id, product, displayed_quantity)
        if not claimed:
            if previous["invoice"]:
                call("sendInvoice", **customer_invoice(json.loads(previous["invoice"]), locale))
            elif previous["response"]:
                call("sendMessage", chat_id=owner, text=previous["response"])
            else:
                call("sendMessage", chat_id=owner, text=tr(
                    locale, "Yêu cầu đang được xử lý. Kiểm tra /orders trước khi gửi lại.",
                    "This request is still processing. Check /orders before retrying.",
                ))
            return

        try:
            intent_key = f"telegram-ui:{owner}:{message_id}:{product}:{displayed_quantity}"
            quantity = displayed_quantity
            if mode == "STARS_TEST" and quantity > 10:
                raise ValueError("Số lượng phải từ 1 đến 10.")
            if sandbox:
                invoice = sandbox.create_invoice(
                    owner, product, quantity, idempotency_key=intent_key,
                )
                self.finish_checkout(owner, message_id, product, quantity, "CREATED",
                                     invoice=json.dumps(invoice, ensure_ascii=False))
                call("sendInvoice", **customer_invoice(invoice, locale))
            else:
                from shop import mock_reply

                answer = mock_reply(
                    self.shop, owner, ["/buy", str(product), str(quantity)], mode, locale,
                    idempotency_key=intent_key,
                )
                self.finish_checkout(owner, message_id, product, quantity, "CREATED", response=answer)
                call("sendMessage", chat_id=owner, text=answer)
        except (ValueError, CatalogError) as error:
            answer = self.callback_error(error, locale)
            self.finish_checkout(owner, message_id, product, quantity, "FAILED", response=answer)
            call("sendMessage", chat_id=owner, text=answer)

    def checkout_group_callback(self, query, owner, sandbox, mode, call, snapshot):
        locale = self.shop.languages.get(owner)
        if mode == "LIVE_READ_ONLY":
            call("sendMessage", chat_id=owner,
                 text=tr(locale, "Giao dịch đang khóa.", "Purchases are disabled."))
            return
        message_id = (query.get("message") or {}).get("message_id")
        items = self.cart.items(owner)
        if (type(message_id) is not int or message_id < 1 or len(items) < 2
                or not isinstance(snapshot, str) or len(snapshot) != 32
                or any(char not in "0123456789abcdef" for char in snapshot)
                or cart_fingerprint(items, self.cart) != snapshot):
            call("sendMessage", chat_id=owner, text=tr(
                locale, "Giỏ hàng đã thay đổi hoặc nút đã hết hạn. Mở lại /cart.",
                "The cart changed or this button expired. Open /cart again.",
            ))
            return
        if mode == "STARS_TEST" and any(quantity > 10 for _, quantity in items):
            call("sendMessage", chat_id=owner,
                 text=tr(locale, "Số lượng Stars tối đa là 10 cho mỗi sản phẩm.",
                         "Stars test quantity is capped at 10 per product."))
            return
        intent = f"telegram-cart-group:{owner}:{message_id}:{snapshot}"
        try:
            expected_prices = {product: self.cart.product(product).price for product, _ in items}
            group_id, total = self.shop.checkout_group(
                owner, items, idempotency_key=intent, expected_prices=expected_prices,
            )
            order_ids = self.shop.group_order_ids(owner, group_id)
            if sandbox:
                rows = sandbox.stars.group_orders(owner, group_id)
                if len(rows) != len(items):
                    raise ValueError("Không thể khôi phục nhóm hóa đơn.")
                for row in rows:
                    if row["charge_id"] is None:
                        sandbox.stars.invoice(owner, row["order_id"], row["qty"] * sandbox.unit_stars)
                        sandbox.fulfillment.bind(owner, row["order_id"], "sandbox-product")
                invoice = sandbox.stars.next_group_invoice(owner, group_id)
                if invoice is None:
                    call("sendMessage", chat_id=owner, text=tr(
                        locale, f"Nhóm đơn {group_id} đã thanh toán đủ.",
                        f"Order group {group_id} is already fully paid.",
                    ))
                else:
                    call("sendInvoice", **customer_invoice(invoice, locale))
            else:
                currency = tr(locale, "đ", "VND")
                answer = tr(
                    locale,
                    f"Nhóm đơn {group_id} · {len(order_ids)} sản phẩm · Tổng {total:,} {currency}\n"
                    f"Xác nhận thanh toán giả lập bằng /pay_group {group_id}",
                    f"Order group {group_id} · {len(order_ids)} items · Total {total:,} {currency}\n"
                    f"Confirm simulated payment with /pay_group {group_id}",
                )
                call("sendMessage", chat_id=owner, text=answer)
        except (ValueError, CatalogError) as error:
            call("sendMessage", chat_id=owner, text=self.callback_error(error, locale))

    @staticmethod
    def callback_quantity(parts, locale, call, owner):
        if len(parts) == 3:
            return None
        quantity = TelegramUI.parse_quantity(parts[3], locale, call, owner)
        return quantity if quantity is not None else False

    @staticmethod
    def callback_error(error, locale):
        if str(error) == "Số lượng phải từ 1 đến 10.":
            return tr(locale, "Số lượng Stars tối đa là 10.", "Stars test quantity is capped at 10.")
        return customer_error(error, locale)

    @staticmethod
    def parse_quantity(text, locale, call, owner):
        if not isinstance(text, str) or not text.isascii() or not text.isdigit() or len(text) > 2:
            call("sendMessage", chat_id=owner,
                 text=tr(locale, "Số lượng không hợp lệ.", "Invalid quantity."))
            return None
        quantity = int(text)
        if not 1 <= quantity <= 99:
            call("sendMessage", chat_id=owner,
                 text=tr(locale, "Số lượng phải từ 1 đến 99.", "Quantity must be between 1 and 99."))
            return None
        return quantity
