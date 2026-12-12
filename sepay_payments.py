"""Isolated SePay bank-transfer verification primitives for a future web channel.

This module does not create a public endpoint, a QR image, a Telegram invoice,
or a supplier purchase. Callers must expose it only from a separately approved
non-Telegram checkout and enqueue fulfillment after the verified state commits.
"""
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import re
import sqlite3
from secrets import token_bytes

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from schema import migrate

MAX_WEBHOOK_BYTES = 64 * 1024
MAX_CLOCK_DRIFT_SECONDS = 300
VN_TZ = timezone(timedelta(hours=7))
_PAYMENT_REFERENCE = re.compile(r"[A-Z0-9]{3,30}\Z")


@dataclass(frozen=True)
class SePayConfig:
    enabled: bool = False
    mode: str = "MOCK"
    bank_code: str = ""
    account_number: str = field(default="", repr=False)
    virtual_account: str = field(default="", repr=False)
    account_name: str = field(default="", repr=False)
    webhook_secret: str = field(default="", repr=False)
    event_encryption_key: bytes = field(default=b"", repr=False)

    @classmethod
    def from_environment(cls):
        import os

        enabled = os.getenv("SEPAY_ENABLED", "0").strip() == "1"
        key_hex = os.getenv("SEPAY_EVENT_ENCRYPTION_KEY", "").strip()
        try:
            encryption_key = bytes.fromhex(key_hex) if key_hex else b""
        except ValueError as error:
            raise ValueError("SEPAY_EVENT_ENCRYPTION_KEY must be 64 hex characters.") from error
        config = cls(
            enabled=enabled,
            mode=os.getenv("SEPAY_MODE", "MOCK").strip().upper(),
            bank_code=os.getenv("SEPAY_BANK_CODE", "").strip(),
            account_number=os.getenv("SEPAY_ACCOUNT_NUMBER", "").strip(),
            virtual_account=os.getenv("SEPAY_VIRTUAL_ACCOUNT", "").strip(),
            account_name=os.getenv("SEPAY_ACCOUNT_NAME", "").strip(),
            webhook_secret=os.getenv("SEPAY_WEBHOOK_SECRET", ""),
            event_encryption_key=encryption_key,
        )
        if enabled:
            config.validate()
        return config

    def validate(self):
        if (not self.enabled or self.mode not in {"MOCK", "SANDBOX"}
                or self.bank_code.upper() != "OCB" or not self.account_number.isdigit()
                or not re.fullmatch(r"SBSEPAY[A-Z0-9]{12}", self.virtual_account)
                or not self.account_name or not self.webhook_secret
                or len(self.event_encryption_key) != 32):
            raise ValueError("SePay mock/sandbox is disabled or its OCB configuration is incomplete.")

    def safe_status(self):
        return {
            "enabled": self.enabled,
            "mode": self.mode,
            "bank_code": self.bank_code,
            "account_last4": self.account_number[-4:] if self.account_number else None,
            "virtual_account_last4": self.virtual_account[-4:] if self.virtual_account else None,
            "configured": bool(
                self.virtual_account and self.account_name and self.webhook_secret
                and len(self.event_encryption_key) == 32
            ),
        }


@dataclass(frozen=True)
class WebhookResult:
    http_status: int
    success: bool
    outcome: str


class InvalidWebhook(ValueError):
    """Authentication or payload error safe to return without request details."""


class SePayPayments:
    """Store payment intents and authenticated transfer events, without side effects."""

    def __init__(self, path, config):
        self.path = path
        self.config = config
        if not isinstance(config, SePayConfig):
            raise TypeError("SePayConfig is required.")
        if config.enabled:
            config.validate()
            self._cipher = AESGCM(config.event_encryption_key)
        else:
            self._cipher = None
        migrate(path, "sepay_payments", ((
            """CREATE TABLE sepay_payment_intents (
                payment_reference TEXT PRIMARY KEY CHECK(length(payment_reference) BETWEEN 3 AND 30),
                expected_amount INTEGER NOT NULL CHECK(expected_amount > 0),
                expires_at INTEGER NOT NULL,
                state TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK(state IN ('PENDING','PAID','EXPIRED','NEEDS_REVIEW')),
                transaction_id INTEGER UNIQUE,
                paid_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE sepay_webhook_events (
                transaction_id INTEGER PRIMARY KEY CHECK(transaction_id > 0),
                payment_reference TEXT,
                amount INTEGER NOT NULL CHECK(amount > 0),
                account_last4 TEXT,
                transfer_type TEXT NOT NULL,
                bank_reference TEXT,
                payload_sha256 TEXT NOT NULL,
                encrypted_payload BLOB NOT NULL,
                outcome TEXT NOT NULL CHECK(outcome IN
                    ('VERIFIED','UNMATCHED','AMOUNT_MISMATCH','ACCOUNT_MISMATCH','VA_MISMATCH',
                     'BANK_MISMATCH','DIRECTION_MISMATCH','TIME_INVALID','EXPIRED','ALREADY_PAID')),
                success INTEGER NOT NULL CHECK(success IN (0,1)),
                received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX sepay_events_reference_idx ON sepay_webhook_events(payment_reference,transaction_id)",
        ),))

    def create_intent(self, payment_reference, expected_amount, expires_at):
        """Create an external-channel intent; no Telegram order or Stars rows are written."""
        self._require_enabled()
        reference = self._validate_reference(payment_reference)
        if type(expected_amount) is not int or expected_amount <= 0:
            raise ValueError("Expected VND amount must be a positive integer.")
        if type(expires_at) is not int or expires_at <= 0:
            raise ValueError("Payment expiry must be a positive Unix timestamp.")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO sepay_payment_intents(payment_reference,expected_amount,expires_at) "
                "VALUES (?,?,?) ON CONFLICT(payment_reference) DO NOTHING",
                (reference, expected_amount, expires_at),
            )
            saved = db.execute(
                "SELECT expected_amount,expires_at FROM sepay_payment_intents WHERE payment_reference=?",
                (reference,),
            ).fetchone()
            if saved["expected_amount"] != expected_amount or saved["expires_at"] != expires_at:
                raise ValueError("Payment reference is already bound to different checkout terms.")
        return reference

    def expire_pending(self, now=None):
        """Expire pending intents; late incoming transfers will remain review-only."""
        self._require_enabled()
        now = int(datetime.now(timezone.utc).timestamp()) if now is None else now
        if type(now) is not int:
            raise ValueError("Expiry time must be an integer timestamp.")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute(
                "UPDATE sepay_payment_intents SET state='EXPIRED' "
                "WHERE state='PENDING' AND expires_at < ?", (now,),
            )
            return cursor.rowcount

    def verify_signature(self, raw_body, timestamp, signature, now=None):
        self._require_enabled()
        if not isinstance(raw_body, bytes) or not raw_body or len(raw_body) > MAX_WEBHOOK_BYTES:
            raise InvalidWebhook("Invalid webhook body.")
        if not isinstance(timestamp, str) or not timestamp.isdigit():
            raise InvalidWebhook("Invalid webhook timestamp.")
        signed_at = int(timestamp)
        now = int(datetime.now(timezone.utc).timestamp()) if now is None else now
        if type(now) is not int or abs(now - signed_at) > MAX_CLOCK_DRIFT_SECONDS:
            raise InvalidWebhook("Expired webhook request.")
        if not isinstance(signature, str) or not signature.startswith("sha256="):
            raise InvalidWebhook("Invalid webhook signature.")
        message = timestamp.encode("ascii") + b"." + raw_body
        expected = "sha256=" + hmac.new(
            self.config.webhook_secret.encode("utf-8"), message, hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise InvalidWebhook("Invalid webhook signature.")

    def receive_webhook(self, raw_body, timestamp, signature, now=None):
        """Authenticate and atomically match an incoming event using exact amount.

        The SePay verdict is returned only after event and order state commit. A
        duplicate event returns its original verdict. This method deliberately
        does not enqueue supplier purchases or deliver goods.
        """
        effective_now = int(datetime.now(timezone.utc).timestamp()) if now is None else now
        self.verify_signature(raw_body, timestamp, signature, now=effective_now)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
            normalized = self._normalize_payload(payload)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as error:
            raise InvalidWebhook("Invalid webhook payload.") from error

        transaction_id = normalized["transaction_id"]
        reference = normalized["payment_reference"]
        amount = normalized["amount"]
        transfer_type = normalized["transfer_type"]
        account_number = normalized["account_number"]
        sub_account = normalized["sub_account"]
        gateway = normalized["gateway"]
        bank_reference = normalized["bank_reference"]
        tx_time = normalized["transaction_time"]
        digest = hashlib.sha256(raw_body).hexdigest()
        encrypted = self._encrypt(transaction_id, raw_body)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT success,outcome,payload_sha256 FROM sepay_webhook_events WHERE transaction_id=?",
                (transaction_id,),
            ).fetchone()
            if previous:
                if not hmac.compare_digest(previous["payload_sha256"], digest):
                    return WebhookResult(409, False, "CONFLICTING_DUPLICATE")
                return WebhookResult(200, bool(previous["success"]), previous["outcome"])

            outcome, success = "UNMATCHED", False
            intent = None
            if reference:
                intent = db.execute(
                    "SELECT payment_reference,expected_amount,expires_at,state,transaction_id "
                    "FROM sepay_payment_intents WHERE payment_reference=? COLLATE NOCASE",
                    (reference,),
                ).fetchone()
            if intent is None:
                outcome = "UNMATCHED"
            elif not hmac.compare_digest(account_number, self.config.account_number):
                outcome = "ACCOUNT_MISMATCH"
            elif not hmac.compare_digest(sub_account, self.config.virtual_account):
                outcome = "VA_MISMATCH"
            elif gateway.strip().casefold() != "ocb":
                outcome = "BANK_MISMATCH"
            elif transfer_type != "in":
                outcome = "DIRECTION_MISMATCH"
            elif tx_time > effective_now + MAX_CLOCK_DRIFT_SECONDS:
                outcome = "TIME_INVALID"
            elif amount != intent["expected_amount"]:
                outcome = "AMOUNT_MISMATCH"
            elif intent["state"] == "PAID":
                outcome = "ALREADY_PAID"
            elif intent["state"] != "PENDING" or tx_time > intent["expires_at"]:
                outcome = "EXPIRED"
            else:
                changed = db.execute(
                    "UPDATE sepay_payment_intents SET state='PAID',transaction_id=?, "
                    "paid_at=CURRENT_TIMESTAMP WHERE payment_reference=? AND state='PENDING' "
                    "AND expected_amount=? AND expires_at>=?",
                    (transaction_id, intent["payment_reference"], amount, tx_time),
                ).rowcount
                if changed == 1:
                    outcome, success = "VERIFIED", True
                else:
                    outcome = "ALREADY_PAID"

            db.execute(
                """INSERT INTO sepay_webhook_events
                   (transaction_id,payment_reference,amount,account_last4,transfer_type,
                    bank_reference,payload_sha256,encrypted_payload,outcome,success)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (transaction_id, reference, amount,
                 account_number[-4:] if account_number else None, transfer_type,
                 bank_reference, digest, encrypted, outcome, int(success)),
            )
            return WebhookResult(200, success, outcome)

    def intent(self, payment_reference):
        self._require_enabled()
        reference = self._validate_reference(payment_reference)
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT payment_reference,expected_amount,expires_at,state,transaction_id,paid_at "
                "FROM sepay_payment_intents WHERE payment_reference=?", (reference,),
            ).fetchone()
        return dict(row) if row else None

    def _require_enabled(self):
        if not self.config.enabled:
            raise RuntimeError("SePay is disabled.")
        self.config.validate()

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @staticmethod
    def _validate_reference(reference):
        if not isinstance(reference, str):
            raise ValueError("Invalid payment reference.")
        reference = reference.strip().upper()
        if not _PAYMENT_REFERENCE.fullmatch(reference):
            raise ValueError("Payment reference must contain 3-30 letters or digits.")
        return reference

    @staticmethod
    def _transaction_timestamp(value):
        if not isinstance(value, str):
            raise ValueError("Invalid transaction time.")
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=VN_TZ)
        except ValueError as error:
            raise ValueError("Invalid transaction time.") from error
        return int(parsed.astimezone(timezone.utc).timestamp())

    @classmethod
    def _normalize_payload(cls, payload):
        if not isinstance(payload, dict):
            raise ValueError("Invalid event object.")
        transaction_id = payload.get("id")
        amount = payload.get("transferAmount")
        if type(transaction_id) is not int or transaction_id <= 0:
            raise ValueError("Invalid transaction id.")
        if type(amount) is not int or amount <= 0:
            raise ValueError("Invalid transfer amount.")
        account = payload.get("accountNumber")
        if not isinstance(account, str) or not account.isdigit() or len(account) > 40:
            raise ValueError("Invalid receiving account.")
        sub_account = payload.get("subAccount")
        if sub_account is None:
            sub_account = ""
        if not isinstance(sub_account, str) or len(sub_account) > 40:
            raise ValueError("Invalid virtual account.")
        gateway = payload.get("gateway")
        if not isinstance(gateway, str) or len(gateway) > 80:
            raise ValueError("Invalid bank name.")
        transfer_type = payload.get("transferType")
        if transfer_type not in ("in", "out"):
            raise ValueError("Invalid transfer direction.")
        code = payload.get("code")
        reference = None
        if isinstance(code, str) and code:
            candidate = code.strip().upper()
            if _PAYMENT_REFERENCE.fullmatch(candidate):
                reference = candidate
        bank_reference = payload.get("referenceCode")
        if bank_reference is not None and (not isinstance(bank_reference, str) or len(bank_reference) > 200):
            bank_reference = None
        return {
            "transaction_id": transaction_id,
            "payment_reference": reference,
            "amount": amount,
            "account_number": account,
            "sub_account": sub_account,
            "gateway": gateway,
            "transfer_type": transfer_type,
            "bank_reference": bank_reference,
            "transaction_time": cls._transaction_timestamp(payload.get("transactionDate")),
        }

    def _encrypt(self, transaction_id, raw_body):
        nonce = token_bytes(12)
        return nonce + self._cipher.encrypt(nonce, raw_body, str(transaction_id).encode())
