"""CanBoSo buyer purchase adapter for account and documented slot products."""
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from supplier import NoRedirect


class PurchaseNeedsReview(Exception):
    """The request has no safely actionable result."""

    def __init__(self, message, *, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


@dataclass(frozen=True)
class PurchaseResult:
    order_code: str
    state: str
    accounts: tuple = field(default=(), repr=False)
    charged_amount: Decimal | None = None
    charged_currency: str | None = None
    balance_after: Decimal | None = None
    fulfillment_status: str | None = None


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


def _purchase_inputs(product_id, quantity, purchase_inputs, product_type):
    """Validate buyer identifiers without accepting account credentials or secrets."""
    if product_type not in ("account", "slot", "upgrade_account"):
        raise ValueError("Loại sản phẩm CanBoSo không được hỗ trợ.")
    if purchase_inputs is None:
        if product_type != "account" or product_id == "slot_chatgpt_business":
            raise ValueError("Sản phẩm slot cần thông tin người mua.")
        return None
    if product_type == "upgrade_account":
        if (type(quantity) is not int or quantity != 1
                or not isinstance(purchase_inputs, dict)
                or set(purchase_inputs) != {"customer_email"}):
            raise ValueError("Nâng cấp tài khoản chỉ nhận một email cho số lượng 1.")
        email = purchase_inputs.get("customer_email")
        if (not isinstance(email, str) or len(email.strip()) > 254
                or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip())):
            raise ValueError("Email nâng cấp không hợp lệ.")
        return {"customer_email": email.strip()}
    if product_type != "slot":
        raise ValueError("Chỉ slot hoặc nâng cấp được nhận email người mua.")
    if not isinstance(purchase_inputs, dict) or set(purchase_inputs) - {"customer_email", "slot_months"}:
        raise ValueError("Thông tin mua slot không hợp lệ.")
    email = purchase_inputs.get("customer_email")
    if (not isinstance(email, str) or not email.strip() or len(email.strip()) > 254
            or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip())):
        raise ValueError("Email mua slot không hợp lệ.")
    months = purchase_inputs.get("slot_months")
    if product_id == "slot_chatgpt_business":
        if type(quantity) is not int or quantity != 1 or type(months) is not int or not 1 <= months <= 120:
            raise ValueError("ChatGPT Business Slot requires quantity 1 and a valid duration.")
    elif months is not None or type(quantity) is not int or quantity != 1:
        raise ValueError("Catalog slot requires quantity 1 and does not accept slot_months.")
    return {"customer_email": email.strip(), **({"slot_months": months} if months is not None else {})}


def parse_purchase(data, product_id, quantity, purchase_inputs=None, product_type="account"):
    try:
        is_slot = product_type == "slot"
        is_upgrade = product_type == "upgrade_account"
        order = data["order"]
        code = order["orderCode"]
        if (data["success"] is not True or not isinstance(code, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", code)
                or order["productType"] != ("slot" if is_slot else "upgrade_account" if is_upgrade else "account")
                or order["productId"] != product_id
                or type(order["quantity"]) is not int or order["quantity"] != quantity):
            raise ValueError
        if is_slot:
            reported_email = order.get("customerEmail")
            expected_email = purchase_inputs["customer_email"]
            if (not isinstance(reported_email, str)
                    or reported_email.strip().casefold() != expected_email.casefold()):
                raise ValueError
            if product_id == "slot_chatgpt_business":
                if (type(order.get("slotMonths")) is not int
                        or order["slotMonths"] != purchase_inputs.get("slot_months")):
                    raise ValueError
            elif order.get("slotMonths") is not None:
                raise ValueError
        charged_amount, charged_currency, balance_after = _payment(data)
        if is_slot and (charged_amount is None or charged_currency is None or balance_after is None):
            raise ValueError
        if order["status"] == "paid":
            if is_slot and order.get("fulfillmentStatus") != "waiting_seller":
                raise ValueError
            return PurchaseResult(code, "PENDING", (), charged_amount, charged_currency,
                                  balance_after, order.get("fulfillmentStatus"))
        if order["status"] != "completed":
            raise ValueError
        if is_slot:
            if (order.get("fulfillmentStatus") != "invited"
                    or type(order.get("finalQuantity")) is not int
                    or order["finalQuantity"] != 1
                    or data.get("delivery", {}).get("accounts")):
                raise ValueError
            return PurchaseResult(code, "COMPLETED", (), charged_amount, charged_currency,
                                  balance_after, "invited")
        if is_upgrade:
            if (type(order.get("finalQuantity")) is not int
                    or order["finalQuantity"] != 1
                    or data.get("delivery", {}).get("accounts")):
                raise ValueError
            if order["status"] == "paid":
                if charged_amount is None or charged_currency is None:
                    raise ValueError
                return PurchaseResult(code, "PENDING", (), charged_amount, charged_currency,
                                      balance_after, "processing")
            if order["status"] != "completed" or charged_amount is None or charged_currency is None:
                raise ValueError
            return PurchaseResult(code, "COMPLETED", (), charged_amount, charged_currency,
                                  balance_after, "upgraded")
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

    def buy(self, product_id, quantity, operation_id, *, purchase_inputs=None,
            product_type="account"):
        if not self._enabled:
            raise PermissionError("CanBoSo purchase đang khóa.")
        if not self._key:
            raise ValueError("Thiếu khóa nhà cung cấp.")
        if (not isinstance(product_id, str) or not product_id.strip()
                or len(product_id) > 128
                or type(quantity) is not int or not 1 <= quantity <= 99
                or not isinstance(operation_id, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", operation_id)):
            raise ValueError("Thông số mua hàng không hợp lệ.")
        try:
            inputs = _purchase_inputs(product_id, quantity, purchase_inputs, product_type)
        except ValueError as error:
            raise ValueError(str(error)) from None
        body = {"key": self._key, "product_id": product_id, "quantity": quantity}
        if inputs is not None:
            body.update(inputs)
        request = Request(
            "https://canboso.com/api/v2/telegram-buyer/purchase",
            data=json.dumps(body).encode(),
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
        return parse_purchase(data, product_id, quantity, inputs, product_type)

@dataclass(frozen=True)
class OrderObservation:
    code: str
    status: str
    quantity: int
    delivered_at: str | None = None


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
        delivered_at = item["deliveredAt"]
        if (not isinstance(found, str) or found.casefold() != code.casefold()
                or not isinstance(status, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", status)
                or type(quantity) is not int or quantity < 1
                or (delivered_at is not None and not isinstance(delivered_at, str))):
            raise ValueError
        if delivered_at is not None:
            parsed_delivery_time = datetime.fromisoformat(delivered_at.replace("Z", "+00:00"))
            if parsed_delivery_time.utcoffset() is None:
                raise ValueError
        return OrderObservation(found, status, quantity, delivered_at)
    except HTTPError as error:
        retry_after = None
        if error.code == 429:
            try:
                raw_retry_after = error.headers.get("Retry-After")
                parsed_retry_after = int(raw_retry_after)
                if parsed_retry_after > 0:
                    retry_after = parsed_retry_after
            except (AttributeError, TypeError, ValueError):
                retry_after = 12
        raise PurchaseNeedsReview(
            f"Không xác minh được đơn CanBoSo (HTTP {error.code}).", retry_after=retry_after,
        ) from None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise PurchaseNeedsReview("Không xác minh được đơn CanBoSo.") from None
