"""Customer language preferences and Telegram menu captions."""

from contextlib import closing

from schema import migrate
from brand import BRAND_NAME


MENU_ROWS = (
    (("/catalog", "Danh mục", "Catalog"), ("/orders", "Đơn của tôi", "My orders")),
    (("/support", "Hỗ trợ", "Support"), ("/warranty", "Bảo hành", "Warranty")),
    (("/account", "Tài khoản", "Account"), ("/wallet", "Ví", "Wallet")),
    (("/cart", "Giỏ hàng", "Cart"), ("/api", "API", "API")),
    (("/language", "Ngôn ngữ", "Language"),),
)
NOTIFICATIONS = ("/notifications", "Thông báo", "Notifications")
LABEL_COMMANDS = {
    label: command
    for row in (*MENU_ROWS, (NOTIFICATIONS,))
    for command, vietnamese, english in row
    for label in (vietnamese, english)
}
LABEL_COMMANDS.update({"Menu chính": "/start", "Main menu": "/start"})
LANGUAGE_CHOICES = {"Tiếng Việt": "vi", "English": "en"}


def tr(locale, vi, en):
    return en if locale == "en" else vi


class CustomerLanguages:
    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "customer_languages", ((
            """CREATE TABLE customer_languages (
                owner INTEGER PRIMARY KEY,
                locale TEXT NOT NULL CHECK(locale IN ('vi','en'))
            )""",
        ),))

    def get(self, owner):
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT locale FROM customer_languages WHERE owner=?", (owner,)
            ).fetchone()
        return row[0] if row else "vi"

    def set(self, owner, locale):
        with closing(self.shop.connect()) as db, db:
            db.execute("""
                INSERT INTO customer_languages(owner,locale) VALUES (?,?)
                ON CONFLICT(owner) DO UPDATE SET locale=excluded.locale
            """, (owner, locale))


def command_args(text):
    if not isinstance(text, str):
        return []
    message = " ".join(text.split())
    return LABEL_COMMANDS.get(message, message).split()


def keyboard(rows):
    return {
        "keyboard": [[{"text": label} for label in row] for row in rows],
        "resize_keyboard": True,
    }


def main_keyboard(locale, *, notifications=False):
    rows = (*MENU_ROWS[:-1], (*MENU_ROWS[-1], NOTIFICATIONS)) if notifications else MENU_ROWS
    return keyboard([[tr(locale, vi, en) for _, vi, en in row] for row in rows])


def language_reply(languages, owner, args, locale, *, notifications=False):
    if args == ["/language"]:
        return (
            tr(locale, "Chọn ngôn ngữ.", "Choose a language."),
            keyboard((tuple(LANGUAGE_CHOICES), (tr(locale, "Menu chính", "Main menu"),))),
        )
    choice = LANGUAGE_CHOICES.get(" ".join(args))
    if args and (args[0] == "/language" or choice is not None):
        if len(args) == 2 and args[0] == "/language" and args[1] in ("vi", "en"):
            choice = args[1]
        if choice is None:
            return (
                tr(locale, "Dùng /language vi hoặc /language en.", "Use /language vi or /language en."),
                main_keyboard(locale, notifications=notifications),
            )
        languages.set(owner, choice)
        return (
            tr(choice, "Đã chọn Tiếng Việt.", "English selected."),
            main_keyboard(choice, notifications=notifications),
        )
    return None


PAYMENT_STATES = {
    "WAITING_PAYMENT": ("Chờ thanh toán", "Awaiting payment"),
    "QUEUED": ("Đã thanh toán", "Paid"),
    "READY": ("Chờ gửi", "Ready to send"),
    "SENDING": ("Đang gửi", "Sending"),
    "SENT": ("Đã gửi", "Sent"),
    "NEEDS_REVIEW": ("Chờ đối soát", "Awaiting review"),
    "REFUND_REQUESTING": ("Đang hoàn tiền", "Refund in progress"),
    "REFUND_REFUNDED": ("Đã hoàn tiền", "Refunded"),
    "REFUND_NEEDS_REVIEW": ("Chờ đối soát hoàn tiền", "Refund awaiting review"),
}


ERRORS_EN = {
    "Số lượng phải từ 1 đến 99.": "Quantity must be between 1 and 99.",
    "Sản phẩm không đủ hàng.": "Insufficient stock.",
    "Sản phẩm đã hết hàng.": "The product is out of stock.",
    "Không tìm thấy đơn hàng.": "Order not found.",
    "Trang lịch sử không hợp lệ.": "Invalid history page.",
    "Trang danh mục không hợp lệ.": "Invalid category page.",
    "Dùng /category <nhóm> <trang>.": "Use /category <category> <page>.",
    "Mô tả cần có từ 1 đến 500 ký tự.": "Enter a description of 1 to 500 characters.",
    "Không tìm thấy đơn đã giao của bạn.": "Your delivered order could not be found.",
    "Email không hợp lệ.": "Enter a valid email address.",
    "Mã hoặc số lượng không hợp lệ.": "Invalid product ID or quantity.",
    "Sản phẩm chưa đủ hàng.": "Insufficient stock.",
    "Giỏ hàng có tối đa 10 sản phẩm.": "The cart can hold up to 10 products.",
    "Mã sản phẩm không hợp lệ.": "Invalid product ID.",
    "Sản phẩm không có trong giỏ của bạn.": "This product is not in your cart.",
    "Không tìm thấy sản phẩm.": "Product not found.",
    "Không có lịch sử thanh toán trong chế độ chỉ xem.": "Payment history is unavailable in read-only mode.",
    "Có thể xuất lịch sử khi bạn có ít nhất 11 đơn. Xem đơn hiện có bằng /orders.": (
        "Export is available once you have at least 11 orders. Use /orders to view your orders."
    ),
    "Lịch sử vượt giới hạn 10.000 đơn. Dùng /orders để xem theo trang.": (
        "History exceeds 10,000 orders. Use /orders to view one page at a time."
    ),
    "Dùng /orders_export [csv|xlsx].": "Use /orders_export [csv|xlsx].",
    "Dùng /orders_export [csv|xlsx] [from=YYYY-MM-DD] [to=YYYY-MM-DD] [status=STATUS] [product=ID].": (
        "Use /orders_export [csv|xlsx] [from=YYYY-MM-DD] [to=YYYY-MM-DD] [status=STATUS] [product=ID]."
    ),
    "Ngày cần theo định dạng YYYY-MM-DD.": "Dates must use YYYY-MM-DD.",
    "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.": "The start date must be on or before the end date.",
    "Trạng thái lọc không hợp lệ.": "Invalid status filter.",
    "Mã sản phẩm lọc không hợp lệ.": "Invalid product filter.",
    "Nhóm sản phẩm không tồn tại. Xem /categories.": "Product category not found. See /categories.",
    "Dùng /catalog <trang>, /search <tên> hoặc /category <nhóm> <trang>.": (
        "Use /catalog <page>, /search <name> or /category <category> <page>."
    ),
    "Danh mục đang cập nhật.": "The catalog is updating.",
    "Danh mục đang cập nhật. Hãy thử lại sau.": "The catalog is updating. Try again later.",
    "Danh mục đã cũ. Hãy tải lại trước khi đặt hàng.": "The catalog is out of date. Refresh it before ordering.",
    "Sản phẩm không đủ hàng hoặc chưa hỗ trợ mua tự động.": (
        "This product has insufficient stock or does not support automatic purchase."
    ),
    "Chọn sản phẩm mẫu số 1 và số lượng từ 1 đến 10.": "Choose test product 1 and a quantity from 1 to 10.",
    "Giá Stars không hợp lệ.": "Invalid Stars amount.",
    "Đơn hàng không thể tạo hóa đơn.": "This order cannot be invoiced.",
    "Hóa đơn đã đổi trạng thái hoặc giá.": "The invoice status or price has changed.",
    "Dùng /orders <trang>.": "Use /orders <page>.",
    "Dùng /buy <mã> <số lượng> để tạo hóa đơn Stars.": "Use /buy <product ID> <quantity> to create a Stars invoice.",
}


def customer_error(error, locale):
    message = str(error)
    if locale == "en":
        if message.startswith(("invalid literal for int()", "Exceeds the limit")):
            return "Enter a valid number."
        return ERRORS_EN.get(message, "The request could not be completed.")
    return message


def customer_invoice(invoice, locale):
    invoice = dict(invoice, title=BRAND_NAME)
    if locale == "en":
        invoice = dict(
            invoice, description="Digital product",
            prices=[dict(price, label="Order") for price in invoice["prices"]],
        )
    return invoice
