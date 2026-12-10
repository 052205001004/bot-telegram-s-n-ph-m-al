"""Persistent, credential-safe health state for supplier refreshes."""
from contextlib import closing
from math import isfinite
import re

from schema import migrate


_SCHEMA = ((
    """CREATE TABLE supplier_refresh_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        attempted_at REAL NOT NULL,
        outcome TEXT NOT NULL CHECK(outcome IN ('SUCCESS', 'FAILED')),
        error_type TEXT,
        CHECK((outcome = 'SUCCESS' AND error_type IS NULL) OR
              (outcome = 'FAILED' AND error_type IS NOT NULL))
    )""",
), (
    """CREATE TABLE supplier_refresh_state (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        last_attempt_at REAL NOT NULL,
        last_outcome TEXT NOT NULL CHECK(last_outcome IN ('SUCCESS','FAILED')),
        last_error_type TEXT,
        last_success_at REAL,
        CHECK((last_outcome='SUCCESS' AND last_error_type IS NULL) OR
              (last_outcome='FAILED' AND last_error_type IS NOT NULL))
    )""",
    """INSERT INTO supplier_refresh_state
        (singleton,last_attempt_at,last_outcome,last_error_type,last_success_at)
        SELECT 1,
            (SELECT attempted_at FROM supplier_refresh_attempts ORDER BY attempted_at DESC,id DESC LIMIT 1),
            (SELECT outcome FROM supplier_refresh_attempts ORDER BY attempted_at DESC,id DESC LIMIT 1),
            (SELECT error_type FROM supplier_refresh_attempts ORDER BY attempted_at DESC,id DESC LIMIT 1),
            (SELECT MAX(attempted_at) FROM supplier_refresh_attempts WHERE outcome='SUCCESS')
        WHERE EXISTS (SELECT 1 FROM supplier_refresh_attempts)""",
),)


class SupplierHealth:
    """Track refresh attempts for a ``Shop`` database.

    Only the exception class name is persisted for a failed attempt. In
    particular, exception messages and tracebacks are never inspected.
    Timestamps are Unix seconds, matching the catalog snapshot table.
    """

    def __init__(self, shop):
        self.shop = shop
        migrate(shop.path, "supplier_health", _SCHEMA)

    @staticmethod
    def _timestamp(value, field):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{field} must be a finite Unix timestamp")
        value = float(value)
        if not isfinite(value):
            raise ValueError(f"{field} must be a finite Unix timestamp")
        return value

    @staticmethod
    def _error_type(error):
        # Accept an exception instance (the normal call site) or an exception
        # class, but never stringify either value.
        error_class = error if isinstance(error, type) and issubclass(error, BaseException) else type(error)
        name = error_class.__name__
        if not isinstance(name, str) or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", name) is None:
            return "Exception"
        return name

    def record_success(self, attempted_at):
        """Record a successful supplier refresh at Unix timestamp ``attempted_at``."""
        attempted_at = self._timestamp(attempted_at, "attempted_at")
        with closing(self.shop.connect()) as db, db:
            db.execute(
                """INSERT INTO supplier_refresh_state
                    (singleton,last_attempt_at,last_outcome,last_error_type,last_success_at)
                    VALUES (1,?,'SUCCESS',NULL,?)
                    ON CONFLICT(singleton) DO UPDATE SET
                        last_success_at=MAX(COALESCE(supplier_refresh_state.last_success_at,
                                                     excluded.last_success_at),
                                            excluded.last_success_at),
                        last_attempt_at=CASE WHEN excluded.last_attempt_at>=supplier_refresh_state.last_attempt_at
                                             THEN excluded.last_attempt_at ELSE supplier_refresh_state.last_attempt_at END,
                        last_outcome=CASE WHEN excluded.last_attempt_at>=supplier_refresh_state.last_attempt_at
                                          THEN excluded.last_outcome ELSE supplier_refresh_state.last_outcome END,
                        last_error_type=CASE WHEN excluded.last_attempt_at>=supplier_refresh_state.last_attempt_at
                                             THEN excluded.last_error_type ELSE supplier_refresh_state.last_error_type END""",
                (attempted_at, attempted_at),
            )

    def record_failure(self, attempted_at, error):
        """Record a failed refresh, retaining only its exception class name."""
        attempted_at = self._timestamp(attempted_at, "attempted_at")
        error_type = self._error_type(error)
        with closing(self.shop.connect()) as db, db:
            db.execute(
                """INSERT INTO supplier_refresh_state
                    (singleton,last_attempt_at,last_outcome,last_error_type,last_success_at)
                    VALUES (1,?,'FAILED',?,NULL)
                    ON CONFLICT(singleton) DO UPDATE SET
                        last_attempt_at=CASE WHEN excluded.last_attempt_at>=supplier_refresh_state.last_attempt_at
                                             THEN excluded.last_attempt_at ELSE supplier_refresh_state.last_attempt_at END,
                        last_outcome=CASE WHEN excluded.last_attempt_at>=supplier_refresh_state.last_attempt_at
                                          THEN excluded.last_outcome ELSE supplier_refresh_state.last_outcome END,
                        last_error_type=CASE WHEN excluded.last_attempt_at>=supplier_refresh_state.last_attempt_at
                                             THEN excluded.last_error_type ELSE supplier_refresh_state.last_error_type END""",
                (attempted_at, error_type),
            )

    def snapshot(self, now, max_age=60):
        """Return deterministic health data using Unix seconds and an age limit."""
        now = self._timestamp(now, "now")
        max_age = self._timestamp(max_age, "max_age")
        if max_age <= 0:
            raise ValueError("max_age must be greater than zero")

        with closing(self.shop.connect()) as db:
            state = db.execute(
                "SELECT last_attempt_at,last_outcome,last_error_type,last_success_at "
                "FROM supplier_refresh_state WHERE singleton=1"
            ).fetchone()

        if state is None:
            status = "UNKNOWN"
        elif state["last_outcome"] == "FAILED":
            status = "REFRESH_FAILED"
        elif state["last_success_at"] is None:
            # Defensive fallback for inconsistent or manually edited databases.
            status = "UNKNOWN"
        else:
            age = now - state["last_success_at"]
            status = "FRESH" if 0 <= age < max_age else "STALE"

        return {
            "status": status,
            "last_attempt_at": state["last_attempt_at"] if state else None,
            "last_success_at": state["last_success_at"] if state else None,
            "error_type": state["last_error_type"] if state and state["last_outcome"] == "FAILED" else None,
        }
