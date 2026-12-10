"""CanBoSo buyer purchase adapter for standard account products."""
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from supplier import NoRedirect


class PurchaseNeedsReview(Exception):
    """The request has no safely actionable result."""


@dataclass(frozen=True)
class PurchaseResult:
    order_code: str
    state: str
    accounts: tuple = field(default=(), repr=False)
    charged_amount: Decimal | None = None
    charged_currency: str | None = None
    balance_after: Decimal | None = None


def _payment(data):
    payment = data.get("payment")
    if payment is None:
        return None, None, None
    if not isinstance(payment, dict):
        raise ValueError
    amount, currency = payment["amount"], payment["currency"]
    balance = payment.get("balance")
    parsed_amount = Decimal(amount) if type(amount) in (int, Decimal) else None
    parsed_balance = Decimal(balance) if type(balance) in (int, Decimal) else None
    if (parsed_amount is None or not parsed_amount.is_finite() or parsed_amount < 0
            or currency not in ("VND", "USD")
            or (balance is not None and (parsed_balance is None
                                         or not parsed_balance.is_finite()
                                         or parsed_balance < 0))):
        raise ValueError
    return parsed_amount, currency, parsed_balance


def parse_purchase(data, product_id, quantity):
    try:
        order = data["order"]
        code = order["orderCode"]
        if (data["success"] is not True or not isinstance(code, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", code)
                or order["productType"] != "account"
                or order.get("productId", product_id) != product_id
                or type(order["quantity"]) is not int or order["quantity"] != quantity):
            raise ValueError
        charged_amount, charged_currency, balance_after = _payment(data)
        if order["status"] == "paid":
            return PurchaseResult(code, "PENDING", (), charged_amount, charged_currency, balance_after)
        if order["status"] != "completed":
            raise ValueError
        accounts = data["delivery"]["accounts"]
        final = order["finalQuantity"]
        if not isinstance(accounts, list) or type(final) is not int or final < quantity:
            raise ValueError
        if len(accounts) != final:
            raise ValueError
        credentials = []
        for account in accounts:
            user, password = account["user"], account["password"]
            if not isinstance(user, str) or not user or not isinstance(password, str) or not password:
                raise ValueError
            credentials.append((user, password))
        return PurchaseResult(code, "COMPLETED", tuple(credentials), charged_amount,
                              charged_currency, balance_after)
    except (KeyError, TypeError, ValueError, AttributeError):
        raise PurchaseNeedsReview("Không xác minh được kết quả mua CanBoSo.") from None


class CanBoSoPurchase:
    def __init__(self, key, *, enabled=False, opener=None):
        self._key = key
        self._enabled = enabled is True
        self._opener = opener or build_opener(NoRedirect())

    def buy(self, product_id, quantity, operation_id):
        if not self._enabled:
            raise PermissionError("CanBoSo purchase đang khóa.")
        if not self._key:
            raise ValueError("Thiếu khóa nhà cung cấp.")
        if (not isinstance(product_id, str) or not product_id.strip()
                or len(product_id) > 128 or product_id == "slot_chatgpt_business"
                or type(quantity) is not int or not 1 <= quantity <= 99
                or not isinstance(operation_id, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", operation_id)):
            raise ValueError("Thông số mua hàng không hợp lệ.")
        request = Request(
            "https://canboso.com/api/v2/telegram-buyer/purchase",
            data=json.dumps({"key": self._key, "product_id": product_id, "quantity": quantity}).encode(),
            headers={"Content-Type": "application/json", "Idempotency-Key": operation_id},
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=15) as reply:
                raw = reply.read(1_048_577)
                if len(raw) > 1_048_576:
                    raise ValueError
                data = json.loads(raw, parse_float=Decimal)
        except HTTPError as error:
            raise PurchaseNeedsReview(f"CanBoSo HTTP {error.code}. Cần đối soát.") from None
        except (URLError, OSError, ValueError):
            raise PurchaseNeedsReview("Chưa xác định kết quả mua CanBoSo. Cần đối soát.") from None
        return parse_purchase(data, product_id, quantity)

@dataclass(frozen=True)
class OrderObservation:
    code: str
    status: str
    quantity: int


def lookup_order(key, code, *, opener=None):
    """Read the supplier's exact order record without exposing delivery data."""
    from urllib.parse import urlencode

    if not key or not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", code):
        raise ValueError("Thiếu khóa hoặc mã đơn CanBoSo không hợp lệ.")
    url = "https://canboso.com/api/v2/telegram-buyer/orders?" + urlencode({"orderCode": code})
    request = Request(url, headers={"x-buyer-key": key}, method="GET")
    try:
        with (opener or build_opener(NoRedirect())).open(request, timeout=10) as reply:
            raw = reply.read(131073)
            if len(raw) > 131072:
                raise ValueError
            data = json.loads(raw)
        items = data["orders"]
        if data["success"] is not True or not isinstance(items, list) or len(items) != 1:
            raise ValueError
        item = items[0]
        status, quantity, found = item["status"], item["quantity"], item["orderCode"]
        if (not isinstance(found, str) or found.casefold() != code.casefold()
                or not isinstance(status, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", status)
                or type(quantity) is not int or quantity < 1):
            raise ValueError
        return OrderObservation(found, status, quantity)
    except HTTPError as error:
        raise PurchaseNeedsReview(f"Không xác minh được đơn CanBoSo (HTTP {error.code}).") from None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise PurchaseNeedsReview("Không xác minh được đơn CanBoSo.") from None
