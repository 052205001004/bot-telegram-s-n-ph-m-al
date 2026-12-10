"""Parse customer catalog navigation shared across catalog sources."""

import json

from bot_locale import tr


def _bwd_category_id(value):
    if not isinstance(value, str) or not value.casefold().startswith("bwd-"):
        return None
    digits = value[4:]
    if (not digits.isascii() or not digits.isdigit() or len(digits) > 19
            or digits.startswith("0") or not 0 < int(digits) < 2**63):
        raise ValueError("Nhóm sản phẩm không tồn tại. Xem /categories.")
    return int(digits)


TYPE_LABELS = {
    "account": ("Tài khoản", "Accounts"),
    "slot": ("Gói theo slot", "Slots"),
    "upgrade_account": ("Nâng cấp tài khoản", "Account upgrades"),
}


def catalog_request(args):
    if args == ["Danh", "mục"] or args == ["/catalog"]:
        return 1, "", None
    if not args or args[0] not in ("/catalog", "/search", "/category"):
        return None
    if args[0] == "/search" and len(args) >= 2:
        return 1, " ".join(args[1:]), None
    if args[0] == "/catalog" and len(args) == 2:
        return int(args[1]), "", None
    if args[0] == "/category" and len(args) >= 2:
        category_id = _bwd_category_id(args[1])
        if category_id is not None:
            if len(args) == 2:
                return 1, "", f"bwd-{category_id}"
            page = args[2]
            if (not page.isascii() or not page.isdigit() or len(page) > 19
                    or page.startswith("0") or not 0 < int(page) < 2**63):
                raise ValueError("Trang danh mục không hợp lệ.")
            return int(page), " ".join(args[3:]), f"bwd-{category_id}"
        if len(args) not in (2, 3):
            raise ValueError("Dùng /category <nhóm> <trang>.")
        if args[1] not in TYPE_LABELS:
            raise ValueError("Nhóm sản phẩm không tồn tại. Xem /categories.")
        return int(args[2]) if len(args) == 3 else 1, "", args[1]
    raise ValueError("Dùng /catalog <trang>, /search <tên> hoặc /category <nhóm> <trang>.")


def category_help(locale="vi", categories=()):
    lines = [
        f"{tr(locale, *labels)} · /category {kind}" for kind, labels in TYPE_LABELS.items()
    ]
    for category in categories:
        lines.append(tr(
            locale,
            f"{category['name']} · /category bwd-{category['id']} · {category['product_count']} sản phẩm",
            f"{category['name']} · /category bwd-{category['id']} · {category['product_count']} products",
        ))
    return tr(locale, "Nhóm sản phẩm", "Product categories") + "\n" + "\n".join(lines)


def render_category_page(category, items, page, pages, *, checkout, locale="vi"):
    if type(page) is not int or type(pages) is not int or page < 1 or pages < 0:
        raise ValueError("Trang danh mục không hợp lệ.")
    if pages == 0:
        return f"{category['name']}\n" + tr(
            locale,
            "Hiện chưa có sản phẩm trong nhóm này.",
            "No products are currently available in this category.",
        )
    if page > pages:
        return tr(locale, f"Chọn trang từ 1 đến {pages}.", f"Choose a page from 1 to {pages}.")
    lines = [tr(
        locale,
        f"{category['name']} · Trang {page}/{pages}",
        f"{category['name']} · Page {page}/{pages}",
    )]
    stock_label = tr(locale, "Tồn kho", "Stock")
    unknown = tr(locale, "Chưa rõ", "Unknown")
    currency = tr(locale, "đ", "VND")
    for item in items:
        stock = unknown if item["stock"] is None else str(item["stock"])
        support_text = (f" · {tr(locale, 'Chưa hỗ trợ mua tự động', 'Automatic checkout unavailable')}"
                        if not item.get("automatic_purchase_supported", True) else "")
        slot_text = ""
        if item.get("kind") == "slot":
            try:
                months = json.loads(item.get("purchase_requirements_json", "{}" )).get("allowedMonths", [])
            except (TypeError, ValueError, AttributeError):
                months = []
            if months:
                slot_text = " · " + tr(locale, "Tháng: ", "Months: ") + ", ".join(map(str, months))
        lines.append(f"#{item['id']} · {item['name'][:160]} · {item['price']:,} {currency} · {stock_label} {stock}{slot_text}{support_text}")
    if not items:
        lines.append(tr(locale, "Không tìm thấy sản phẩm.", "No products found."))
    if checkout:
        lines.append(tr(
            locale,
            "Xem /product <mã>; account: /buy <mã> <số lượng>; slot: /buy <mã> 1 <email> [tháng].",
            "Use /product <ID>; accounts: /buy <ID> <quantity>; slots: /buy <ID> 1 <email> [months].",
        ))
    else:
        lines.append(tr(locale, "Danh mục chỉ xem.", "This catalog is read-only."))
    return "\n".join(lines)


def category_keyboard(items):
    if not items:
        return None
    return {
        "inline_keyboard": [[{
            "text": f"#{item['id']} · {item['name'][:42]}",
            "callback_data": f"shop:product:{item['id']}",
        }] for item in items]
    }
