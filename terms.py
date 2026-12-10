"""Owner-authored Terms and versioned customer acceptance records."""

from contextlib import closing
import hashlib

from schema import migrate


MAX_TERMS_CHARACTERS = 3500
TERMS_VERSION_HEX_LENGTH = 24
_MAX_TELEGRAM_ID = 2**63


class Terms:
    """Persist owner-provided Terms; this module never supplies legal copy."""

    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "terms", ((
            """CREATE TABLE terms_document (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                body TEXT NOT NULL,
                version TEXT NOT NULL CHECK(length(version)=24),
                updated_by INTEGER NOT NULL CHECK(updated_by >= 0),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE terms_acceptances (
                telegram_user_id INTEGER NOT NULL CHECK(telegram_user_id > 0),
                version TEXT NOT NULL CHECK(length(version)=24),
                accepted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(telegram_user_id,version)
            )""",
            """CREATE TABLE terms_audit (
                id INTEGER PRIMARY KEY,
                actor INTEGER NOT NULL CHECK(actor >= 0),
                previous_version TEXT,
                new_version TEXT NOT NULL CHECK(length(new_version)=24),
                changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TRIGGER terms_audit_no_update BEFORE UPDATE ON terms_audit
               BEGIN SELECT RAISE(ABORT,'terms audit is append-only'); END""",
            """CREATE TRIGGER terms_audit_no_delete BEFORE DELETE ON terms_audit
               BEGIN SELECT RAISE(ABORT,'terms audit is append-only'); END""",
        ), (
            """CREATE TABLE terms_versions (
                version TEXT PRIMARY KEY CHECK(length(version)=24),
                body TEXT NOT NULL,
                created_by INTEGER NOT NULL CHECK(created_by >= 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """INSERT OR IGNORE INTO terms_versions(version,body,created_by)
               SELECT version,body,updated_by FROM terms_document""",
            """CREATE TRIGGER terms_versions_no_update BEFORE UPDATE ON terms_versions
               BEGIN SELECT RAISE(ABORT,'terms versions are immutable'); END""",
            """CREATE TRIGGER terms_versions_no_delete BEFORE DELETE ON terms_versions
               BEGIN SELECT RAISE(ABORT,'terms versions are immutable'); END""",
        )))

    @staticmethod
    def _validate_telegram_id(value, *, label="Telegram user ID", allow_zero=False):
        minimum = 0 if allow_zero else 1
        if type(value) is not int or not minimum <= value < _MAX_TELEGRAM_ID:
            raise ValueError(f"A valid {label} is required.")
        return value

    @staticmethod
    def _normalize_body(body):
        if not isinstance(body, str):
            raise ValueError("Terms must be owner-provided text.")
        body = body.strip()
        if not body:
            raise ValueError("Terms are not configured.")
        if len(body) > MAX_TERMS_CHARACTERS:
            raise ValueError(f"Terms must be at most {MAX_TERMS_CHARACTERS} characters.")
        if any(ord(char) < 32 and char not in "\n\t" for char in body):
            raise ValueError("Terms may contain printable text, tabs and line breaks only.")
        return body

    @staticmethod
    def version_for(body):
        """Return a stable, callback-safe prefix of the content SHA-256."""
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:TERMS_VERSION_HEX_LENGTH]

    def current(self):
        """Return current document metadata or an unconfigured empty record."""
        with closing(self.shop.connect()) as db:
            row = db.execute(
                "SELECT body,version,updated_by,updated_at FROM terms_document WHERE singleton=1"
            ).fetchone()
        if row is None:
            return None
        return dict(row)

    def set_text(self, body, actor_id, actor_is_admin=False):
        """Set owner-authored Terms; identical content is idempotent."""
        if actor_is_admin is not True:
            raise PermissionError("Administrator access is required.")
        actor_id = self._validate_telegram_id(
            actor_id, label="administrator actor ID", allow_zero=True,
        )
        body = self._normalize_body(body)
        version = self.version_for(body)
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT version FROM terms_document WHERE singleton=1"
            ).fetchone()
            if previous is not None and previous["version"] == version:
                return self._read_document(db)
            previous_version = previous["version"] if previous else None
            db.execute("INSERT OR IGNORE INTO terms_versions(version,body,created_by) VALUES (?,?,?)",
                       (version, body, actor_id))
            db.execute("""INSERT INTO terms_document(singleton,body,version,updated_by)
                          VALUES (1,?,?,?) ON CONFLICT(singleton) DO UPDATE SET
                          body=excluded.body,version=excluded.version,
                          updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP""",
                       (body, version, actor_id))
            db.execute("""INSERT INTO terms_audit(actor,previous_version,new_version)
                          VALUES (?,?,?)""", (actor_id, previous_version, version))
            return self._read_document(db)

    @staticmethod
    def _read_document(db):
        row = db.execute(
            "SELECT body,version,updated_by,updated_at FROM terms_document WHERE singleton=1"
        ).fetchone()
        return dict(row) if row else {"body": None, "version": None,
                                     "updated_by": None, "updated_at": None}

    def has_accepted(self, telegram_user_id):
        telegram_user_id = self._validate_telegram_id(telegram_user_id)
        with closing(self.shop.connect()) as db:
            current = db.execute(
                "SELECT version FROM terms_document WHERE singleton=1"
            ).fetchone()
            if current is None:
                return False
            return db.execute("""SELECT 1 FROM terms_acceptances
                WHERE telegram_user_id=? AND version=?""",
                              (telegram_user_id, current["version"])).fetchone() is not None

    def accept(self, telegram_user_id, version):
        """Record acceptance of exactly the currently configured Terms version.

        The operation is idempotent for a user/version pair. `version`
        lets a callback reject a stale keyboard after the owner edits the Terms.
        """
        telegram_user_id = self._validate_telegram_id(telegram_user_id)
        if not isinstance(version, str) or len(version) != TERMS_VERSION_HEX_LENGTH:
            raise ValueError("Terms version is invalid.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute(
                "SELECT version FROM terms_document WHERE singleton=1"
            ).fetchone()
            if current is None:
                return False
            current_version = current["version"]
            if version != current_version:
                return False
            db.execute("""INSERT INTO terms_acceptances(telegram_user_id,version)
                          VALUES (?,?) ON CONFLICT(telegram_user_id,version) DO NOTHING""",
                       (telegram_user_id, current_version))
        return True

    def accepted(self, telegram_user_id):
        return self.has_accepted(telegram_user_id)

    def version(self, version):
        """Return immutable owner-authored text for an accepted version."""
        if not isinstance(version, str) or len(version) != TERMS_VERSION_HEX_LENGTH:
            return None
        with closing(self.shop.connect()) as db:
            row = db.execute("SELECT version,body,created_by,created_at FROM terms_versions WHERE version=?",
                             (version,)).fetchone()
        return dict(row) if row else None

    def require_accepted(self, telegram_user_id):
        if self.current() is None:
            raise ValueError("Terms are not configured.")
        if not self.accepted(telegram_user_id):
            raise ValueError("Read and accept the current Terms before purchasing.")

    def audit_history(self, *, limit=50):
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("Audit limit must be between 1 and 200.")
        with closing(self.shop.connect()) as db:
            return db.execute("""SELECT id,actor,previous_version,new_version,changed_at
                FROM terms_audit ORDER BY id DESC LIMIT ?""", (limit,)).fetchall()
