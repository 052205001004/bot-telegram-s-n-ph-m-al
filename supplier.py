"""CanBoSo Telegram buyer catalog. Only the documented GET is exposed."""
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, build_opener


from bot_locale import tr


class CatalogError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class SupplierProduct:
    sku: str
    name: str
    cost: int
    stock: int | None
    kind: str | None
    promotions_json: str = "[]"
    purchase_requirements_json: str = "{}"

    @property
    def automatic_purchase_supported(self):
        return automatic_purchase_supported(
            self.kind, self.promotions_json, self.purchase_requirements_json,
        )


def automatic_purchase_supported(kind, promotions_json, purchase_requirements_json):
    if promotions_json != "[]":
        return False
    if kind == "account":
        return purchase_requirements_json == "{}"
    if kind == "upgrade_account":
        try:
            requirements = json.loads(purchase_requirements_json)
        except (TypeError, ValueError):
            return False
        # The public Buyer API contract documents customer_email as the
        # single-account substitute for customer_accounts. Keep this narrow.
        return isinstance(requirements, dict) and requirements == {"customerAccounts": True}
    if kind != "slot":
        return False
    try:
        requirements = json.loads(purchase_requirements_json)
    except (TypeError, ValueError):
        return False
    if not isinstance(requirements, dict) or requirements.get("customerEmail") is not True:
        return False
    allowed = requirements.keys() <= {"customerEmail", "slotMonths", "quantityFixed", "allowedMonths"}
    if not allowed:
        return False
    fixed_quantity = requirements.get("quantityFixed", 1)
    if type(fixed_quantity) is not int or fixed_quantity != 1:
        return False
    has_months = requirements.get("slotMonths", False)
    months = requirements.get("allowedMonths", [])
    return (type(has_months) is bool and isinstance(months, list)
            and all(type(month) is int and month > 0 for month in months)
            and (bool(months) if has_months else not months))


@dataclass(frozen=True)
class SupplierBalance:
    currency: str
    amount: Decimal
    updated_at: datetime | None


def _metadata_json(value):
    def normalize(item):
        if isinstance(item, Decimal):
            if not item.is_finite():
                raise ValueError
            return str(item)
        if isinstance(item, list):
            return [normalize(child) for child in item]
        if isinstance(item, dict):
            return {key: normalize(child) for key, child in item.items()}
        return item

    return json.dumps(
        normalize(value), sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    )


def parse_balance(data):
    """Validate the documented CanBoSo Buyer API 2.3.0 balance response."""
    try:
        if (not isinstance(data, dict)
                or set(data) != {"success", "lang", "currency", "balance", "updatedAt"}
                or data.get("success") is not True
                or data.get("currency") not in ("VND", "USD")):
            raise ValueError
        amount = data["balance"]
        if type(amount) not in (int, Decimal):
            raise ValueError
        amount = Decimal(amount)
        if not amount.is_finite() or amount < 0:
            raise ValueError
        updated = data["updatedAt"]
        if updated is not None:
            if not isinstance(updated, str):
                raise ValueError
            updated = datetime.fromisoformat(updated.replace("Z", "+00:00"))
            if updated.tzinfo is None:
                raise ValueError
        if not isinstance(data["lang"], str):
            raise ValueError
        return SupplierBalance(data["currency"], amount, updated)
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError):
        raise CatalogError("Số dư CanBoSo không đúng định dạng.") from None


def fetch_balance(key, *, opener=None):
    """Read the supplier wallet balance; never include the key in errors/logs."""
    if not isinstance(key, str) or not key or len(key) > 512:
        raise ValueError("Thiếu khóa nhà cung cấp.")
    from urllib.parse import urlencode
    url = "https://canboso.com/api/v2/telegram-buyer/balance?" + urlencode({"key": key})
    try:
        with (opener or build_opener(NoRedirect())).open(url, timeout=10) as response:
            raw = response.read(131073)
            if len(raw) > 131072:
                raise ValueError
            data = json.loads(raw, parse_float=Decimal)
        return parse_balance(data)
    except HTTPError as error:
        raise CatalogError(f"CanBoSo balance trả về HTTP {error.code}.") from None
    except (URLError, OSError, TimeoutError, ValueError):
        raise CatalogError("Không đọc được số dư CanBoSo.") from None


def parse_products(data):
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
            promotions = item["promotions"]
            requirements = item["purchaseRequirements"]
            if (not isinstance(ident, str) or not ident or ident in seen
                    or not isinstance(name, str) or not name.strip()
                    or item["price"]["currency"] != "VND"
                    or type(cost) not in (int, Decimal) or not 0 <= cost <= 10**12
                    or cost != int(cost)
                    or (stock is not None and (type(stock) is not int or stock < 0))
                    or not isinstance(promotions, list)
                    or not isinstance(requirements, dict)):
                raise ValueError
            seen.add(ident)
            kind = item.get("productType")
            if kind is not None and kind not in ("account", "slot", "upgrade_account"):
                raise ValueError
            promotions_json = _metadata_json(promotions)
            requirements_json = _metadata_json(requirements)
            if len(promotions_json) > 8192 or len(requirements_json) > 8192:
                raise ValueError
            products.append(SupplierProduct(
                ident, name.strip(), int(cost), stock, kind, promotions_json, requirements_json,
            ))
        return products
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError):
        raise CatalogError("Danh mục nhà cung cấp không đúng định dạng VND.") from None


def parse_catalog(data):
    return [(p.name, p.cost, p.stock) for p in parse_products(data)]


def fetch_products(key):
    url = "https://canboso.com/api/v2/telegram-buyer/products?" + urlencode({"key": key})
    try:
        with build_opener(NoRedirect()).open(url, timeout=10) as response:
            return parse_products(json.load(response, parse_float=Decimal))
    except HTTPError as error:
        raise CatalogError(f"CanBoSo trả về HTTP {error.code}.") from None
    except (URLError, TimeoutError, ValueError):
        raise CatalogError("Không đọc được danh mục CanBoSo.") from None


def fetch_catalog(key):
    return [(p.name, p.cost, p.stock) for p in fetch_products(key)]


def render_catalog(products, price, page=1, query="", *, locale="vi", action=None):
    filtered = [item for item in products if query.casefold() in item[0].casefold()]
    pages = max(1, (len(filtered) + 7) // 8)
    if not 1 <= page <= pages:
        return tr(locale, f"Chọn trang từ 1 đến {pages}.", f"Choose a page from 1 to {pages}.")
    from brand import BRAND_NAME
    lines = [tr(locale, f"{BRAND_NAME} · Danh mục · Trang {page}/{pages}",
                f"{BRAND_NAME} · Catalog · Page {page}/{pages}")]
    currency = tr(locale, "đ", "VND")
    stock_label = tr(locale, "Tồn kho", "Stock")
    unsupported = tr(locale, "Chưa hỗ trợ mua tự động", "Automatic checkout unavailable")
    for item in filtered[(page - 1) * 8:page * 8]:
        name, cost, stock = item[:3]
        stock_text = tr(locale, "Chưa rõ", "Unknown") if stock is None else str(stock)
        support_text = f" · {unsupported}" if len(item) > 3 and not item[3] else ""
        slot_text = ""
        if len(item) > 5 and item[4] == "slot":
            try:
                months = json.loads(item[5]).get("allowedMonths", [])
            except (TypeError, ValueError, AttributeError):
                months = []
            if months:
                slot_text = " · " + tr(locale, "Tháng: ", "Months: ") + ", ".join(map(str, months))
        lines.append(f"{name[:160]} · {price(cost):,} {currency} · {stock_label} {stock_text}{slot_text}{support_text}")
    if not filtered:
        lines.append(tr(locale, "Không tìm thấy sản phẩm.", "No products found."))
    navigation = tr(locale, "Dùng /catalog <trang> hoặc /search <tên>.", "Use /catalog <page> or /search <name>.")
    action = action or tr(locale, "Danh mục chỉ xem.", "This catalog is read-only.")
    lines.append(f"{navigation} {action}")
    return "\n".join(lines)
