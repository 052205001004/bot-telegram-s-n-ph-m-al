"""CanBoSo Telegram buyer catalog. Only the documented GET is exposed."""
import json
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, build_opener


class CatalogError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse_catalog(data):
    try:
        if data["success"] is not True or data["walletCurrency"] != "VND":
            raise ValueError
        if not isinstance(data["products"], list):
            raise ValueError
        products = []
        seen = set()
        for item in data["products"]:
            ident, name = item["productId"], item["name"]
            cost, stock = item["price"]["amount"], item["availability"].get("available")
            if (not isinstance(ident, str) or not ident or ident in seen
                    or not isinstance(name, str) or not name.strip()
                    or item["price"]["currency"] != "VND"
                    or type(cost) not in (int, Decimal) or not 0 <= cost <= 10**12
                    or cost != int(cost)
                    or (stock is not None and (type(stock) is not int or stock < 0))):
                raise ValueError
            seen.add(ident)
            products.append((name.strip(), int(cost), stock))
        return products
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError):
        raise CatalogError("Danh mục nhà cung cấp không đúng định dạng VND.") from None


def fetch_catalog(key):
    url = "https://canboso.com/api/v2/telegram-buyer/products?" + urlencode({"key": key})
    try:
        with build_opener(NoRedirect()).open(url, timeout=10) as response:
            return parse_catalog(json.load(response, parse_float=Decimal))
    except HTTPError as error:
        raise CatalogError(f"CanBoSo trả về HTTP {error.code}.") from None
    except (URLError, TimeoutError, ValueError):
        raise CatalogError("Không đọc được danh mục CanBoSo.") from None


def render_catalog(products, price, page=1, query=""):
    filtered = [item for item in products if query.casefold() in item[0].casefold()]
    pages = max(1, (len(filtered) + 7) // 8)
    if not 1 <= page <= pages:
        return f"Chọn trang từ 1 đến {pages}."
    lines = [f"Danh mục BWD · Trang {page}/{pages}"]
    for name, cost, stock in filtered[(page - 1) * 8:page * 8]:
        stock_text = "Chưa rõ" if stock is None else str(stock)
        lines.append(f"{name[:160]} · {price(cost):,} đ · Tồn kho {stock_text}")
    if not filtered:
        lines.append("Không tìm thấy sản phẩm.")
    lines.append("Dùng /catalog <trang> hoặc /search <tên>. Danh mục chỉ xem.")
    return "\n".join(lines)
