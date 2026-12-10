"""Validated owner support contact settings and localized customer panel data.

The owner Telegram ID is configuration for authorization/notifications only.
This module never creates a bot client or reads bot credentials.
"""

from contextlib import closing
import os
import re

from schema import migrate
from brand import BRAND_NAME, SUPPORT_USERNAME


_USERNAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{4,31}$")
_VI = {
    "title": f"🎧 {BRAND_NAME} · HỖ TRỢ KHÁCH HÀNG",
    "intro": "Nếu sản phẩm gặp lỗi hoặc bạn cần hỗ trợ, vui lòng liên hệ trực tiếp quản trị viên.",
    "contact": "💬 Liên hệ Admin",
    "orders": "📋 Đơn hàng của tôi",
    "warranty": "🛡 Yêu cầu bảo hành",
    "back": "🔙 Quay lại",
    "details": "📋 Vui lòng cung cấp:\n• Mã đơn hàng\n• Tên sản phẩm\n• Nội dung lỗi\n• Hình ảnh minh chứng nếu có",
    "not_configured": "Telegram hỗ trợ chưa được cấu hình.",
}
_EN = {
    "title": f"🎧 {BRAND_NAME} · CUSTOMER SUPPORT",
    "intro": "If a product has an issue or you need help, contact the administrator directly. Open a ticket with /support <description>.",
    "contact": "💬 Contact Admin",
    "orders": "📋 My Orders",
    "warranty": "🛡 Warranty Request",
    "back": "🔙 Back",
    "details": "📋 Please include:\n• Order ID\n• Product name\n• Description of the issue\n• Evidence image, if available",
    "not_configured": "Support Telegram is not configured yet.",
}


class SupportContact:
    """Resolve environment defaults and persist an audited username override."""

    def __init__(self, shop, environ=None):
        self.shop = shop
        self.environ = os.environ if environ is None else environ
        self._default_username = self._validate_username(
            self.environ.get("SUPPORT_USERNAME", SUPPORT_USERNAME) or "", allow_empty=True
        )
        self._owner_id = self._parse_owner_id(self.environ.get("OWNER_TELEGRAM_ID", ""))
        display_name = self.environ.get("SUPPORT_DISPLAY_NAME", f"{BRAND_NAME} Support")
        self._display_name = self._validate_display_name(display_name)
        migrate(shop.path, "support_contact", ((
            """CREATE TABLE support_contact_settings (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                username TEXT NOT NULL,
                updated_by INTEGER NOT NULL CHECK(updated_by >= 0),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ), (
            """CREATE TABLE support_contact_audit (
                id INTEGER PRIMARY KEY,
                actor INTEGER NOT NULL CHECK(actor >= 0),
                previous_username TEXT,
                new_username TEXT,
                operation TEXT NOT NULL CHECK(operation IN ('SET','RESET')),
                changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TRIGGER support_contact_audit_no_update BEFORE UPDATE ON support_contact_audit
               BEGIN SELECT RAISE(ABORT,'support contact audit is append-only'); END""",
            """CREATE TRIGGER support_contact_audit_no_delete BEFORE DELETE ON support_contact_audit
               BEGIN SELECT RAISE(ABORT,'support contact audit is append-only'); END""",
        )))

    @staticmethod
    def _validate_username(username, *, allow_empty=False):
        if not isinstance(username, str):
            raise ValueError("Telegram username must be text.")
        username = username.strip()
        if username.startswith("@"):
            username = username[1:]
        if not username and allow_empty:
            return ""
        if not _USERNAME.fullmatch(username):
            raise ValueError("Telegram username must be 5–32 letters, digits, or underscores and start with a letter.")
        return username

    @staticmethod
    def _parse_owner_id(value):
        if value is None or value == "":
            return None
        if type(value) is int:
            parsed = value
        elif isinstance(value, str) and value.isdecimal():
            parsed = int(value)
        else:
            raise ValueError("OWNER_TELEGRAM_ID must be a positive Telegram user ID.")
        if parsed <= 0 or parsed >= 2**63:
            raise ValueError("OWNER_TELEGRAM_ID must be a positive Telegram user ID.")
        return parsed

    @staticmethod
    def _validate_display_name(value):
        if not isinstance(value, str):
            raise ValueError("SUPPORT_DISPLAY_NAME must be text.")
        value = value.strip()
        if not 1 <= len(value) <= 100 or any(ord(char) < 32 for char in value):
            raise ValueError("SUPPORT_DISPLAY_NAME must contain 1–100 printable characters.")
        return value

    @property
    def owner_id(self):
        """Configured owner ID for callers' allowlist checks/notifications."""
        return self._owner_id

    @property
    def display_name(self):
        return self._display_name

    def username(self):
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT username FROM support_contact_settings WHERE singleton=1"
            ).fetchone()
        return row["username"] if row is not None else self._default_username

    def get(self):
        username = self.username()
        return {
            "username": username,
            "username_display": f"@{username}" if username else "",
            "url": f"https://t.me/{username}" if username else None,
            "display_name": self._display_name,
            "owner_telegram_id": self._owner_id,
        }

    def set_username(self, username, actor=None, *, actor_id=None, actor_is_admin=False):
        """Persist an admin-approved username and its immutable audit event."""
        if not actor_is_admin:
            raise PermissionError("Administrator access is required.")
        if actor_id is None:
            actor_id = actor
        if type(actor_id) is not int or not 0 <= actor_id < 2**63:
            raise ValueError("A valid Telegram administrator ID is required.")
        username = self._validate_username(username)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT username FROM support_contact_settings WHERE singleton=1"
            ).fetchone()
            previous_username = previous["username"] if previous else self._default_username or None
            db.execute("""INSERT INTO support_contact_settings(singleton,username,updated_by)
                          VALUES (1,?,?) ON CONFLICT(singleton) DO UPDATE SET
                          username=excluded.username,updated_by=excluded.updated_by,
                          updated_at=CURRENT_TIMESTAMP""", (username, actor_id))
            db.execute("""INSERT INTO support_contact_audit
                          (actor,previous_username,new_username,operation) VALUES (?,?,?,'SET')""",
                       (actor_id, previous_username, username))
        return self.get()

    def reset_username(self, *, actor_id, actor_is_admin=False):
        """Remove the persisted override and return to SUPPORT_USERNAME."""
        if not actor_is_admin:
            raise PermissionError("Administrator access is required.")
        if type(actor_id) is not int or not 0 <= actor_id < 2**63:
            raise ValueError("A valid Telegram administrator ID is required.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT username FROM support_contact_settings WHERE singleton=1"
            ).fetchone()
            previous_username = previous["username"] if previous else None
            db.execute("DELETE FROM support_contact_settings WHERE singleton=1")
            db.execute("""INSERT INTO support_contact_audit
                          (actor,previous_username,new_username,operation) VALUES (?,?,NULL,'RESET')""",
                       (actor_id, previous_username))
        return self.get()

    def customer_panel(self, locale="vi", *, orders_callback="my_orders",
                       warranty_callback="warranty", back_callback="main_menu",
                       back_callback_data=None):
        """Return safe text and Telegram inline-keyboard rows for the caller."""
        if back_callback_data is not None:
            back_callback = back_callback_data
        language = _EN if isinstance(locale, str) and locale.casefold().startswith("en") else _VI
        contact = self.get()
        lines = [language["title"], "", language["intro"]]
        if contact["username_display"]:
            lines.append(f"\n👤 {self._display_name}: {contact['username_display']}")
        else:
            lines.append(f"\n{language['not_configured']}")
        lines.extend(("", language["details"]))
        rows = []
        if contact["url"]:
            rows.append([{"text": language["contact"], "url": contact["url"]}])
        rows.append([
            {"text": language["orders"], "callback_data": orders_callback},
            {"text": language["warranty"], "callback_data": warranty_callback},
        ])
        rows.append([{"text": language["back"], "callback_data": back_callback}])
        return "\n".join(lines), rows

    def audit_history(self, limit=100):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Audit limit must be between 1 and 1000.")
        with closing(self.shop.connect()) as db:
            return db.execute(
                "SELECT id,actor,previous_username,new_username,operation,changed_at "
                "FROM support_contact_audit ORDER BY id DESC LIMIT ?", (limit,),
            ).fetchall()
