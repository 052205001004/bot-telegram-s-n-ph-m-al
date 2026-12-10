"""Parse customer catalog navigation shared across catalog sources."""

TYPE_LABELS = {
    "account": "Tài khoản",
    "slot": "Gói theo slot",
    "upgrade_account": "Nâng cấp tài khoản",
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
    if args[0] == "/category" and len(args) in (2, 3):
        if args[1] not in TYPE_LABELS:
            raise ValueError("Nhóm sản phẩm không tồn tại. Xem /categories.")
        return int(args[2]) if len(args) == 3 else 1, "", args[1]
    raise ValueError("Dùng /catalog <trang>, /search <tên> hoặc /category <nhóm> <trang>.")


def category_help():
    return "Nhóm sản phẩm\n" + "\n".join(
        f"{label} · /category {kind}" for kind, label in TYPE_LABELS.items()
    )
