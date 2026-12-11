"""Read-only local PostgreSQL adapter for the MOCK storefront admin view."""
from __future__ import annotations

import ipaddress
import os


_TABLES = (
    "public.web_store_orders",
    "public.web_store_financial_ledger",
    "public.web_store_fulfillment_jobs",
    "public.web_store_review_events",
)
_READ_COLUMNS = {
    "public.web_store_orders": ("id", "state", "amount_vnd"),
    "public.web_store_financial_ledger": ("order_id", "entry_type", "amount_vnd"),
    "public.web_store_fulfillment_jobs": ("order_id", "state", "mode"),
    "public.web_store_review_events": ("order_id",),
}


def _local_dsn(connection_string: str) -> bool:
    try:
        from psycopg.conninfo import conninfo_to_dict

        values = conninfo_to_dict(connection_string)
    except Exception as exc:
        raise ValueError("Invalid local PostgreSQL connection string") from exc
    if values.get("service") or values.get("servicefile"):
        return False
    hosts = [part.strip().lower() for part in (values.get("host") or "").split(",") if part.strip()]
    addresses = [part.strip() for part in (values.get("hostaddr") or "").split(",") if part.strip()]
    for host in hosts:
        if host.startswith("/"):
            continue  # PostgreSQL Unix-domain socket path.
        try:
            if not ipaddress.ip_address(host).is_loopback:
                return False
        except ValueError:
            return False
    for address in addresses:
        try:
            if not ipaddress.ip_address(address).is_loopback:
                return False
        except ValueError:
            return False
    return True


class PostgresMockStorefrontReader:
    """Fetch only the order/ledger/job/review fields needed for reconciliation.

    The caller must provision an RLS-protected, column-grant-only role. This
    adapter rejects privileged roles and any table-level or write privileges.
    """

    def __init__(self, connection_string: str):
        if not connection_string or not _local_dsn(connection_string):
            raise ValueError("Only a direct local PostgreSQL connection is allowed")
        self._connection_string = connection_string

    @classmethod
    def from_environment(cls):
        connection_string = os.getenv("WEB_STORE_LOCAL_ADMIN_DSN", "").strip()
        return cls(connection_string) if connection_string else None

    def _validate_role(self, connection):
        columns = connection.execute(
            """select r.rolsuper, r.rolbypassrls,
                      c.relname, c.relrowsecurity,
                      has_table_privilege(current_user, c.oid, 'SELECT'),
                      has_table_privilege(current_user, c.oid, 'INSERT'),
                      has_table_privilege(current_user, c.oid, 'UPDATE'),
                      has_table_privilege(current_user, c.oid, 'DELETE'),
                      has_table_privilege(current_user, c.oid, 'TRUNCATE'),
                      has_table_privilege(current_user, c.oid, 'REFERENCES'),
                      has_table_privilege(current_user, c.oid, 'TRIGGER'),
                      has_any_column_privilege(current_user, c.oid, 'INSERT'),
                      has_any_column_privilege(current_user, c.oid, 'UPDATE'),
                      has_any_column_privilege(current_user, c.oid, 'REFERENCES'),
                      has_any_column_privilege(current_user, c.oid, 'SELECT'),
                      r.rolcanlogin,
                      exists(select 1 from pg_roles elevated
                             where (elevated.rolsuper or elevated.rolbypassrls)
                               and pg_has_role(current_user,elevated.oid,'MEMBER'))
                 from pg_roles r
                 join pg_class c on c.relname = any(%s)
                 join pg_namespace n on n.oid=c.relnamespace and n.nspname='public'
                where r.rolname=current_user
                order by c.relname""",
            ([table.rsplit(".", 1)[1] for table in _TABLES],),
        ).fetchall()
        by_table = {row[2]: row for row in columns}
        if len(by_table) != len(_TABLES):
            raise PermissionError("Required storefront tables are unavailable")
        role_flags = (columns[0][0], columns[0][1]) if columns else (True, True)
        if role_flags != (False, False) or columns[0][15] is not True or columns[0][16] is not False:
            raise PermissionError("Admin reader role is privileged")
        can_execute_writer = connection.execute(
            """select exists(
                   select 1 from pg_proc p join pg_namespace n on n.oid=p.pronamespace
                    where n.nspname='public'
                      and p.proname = any(%s)
                      and has_function_privilege(current_user,p.oid,'EXECUTE'))""",
            (["create_web_store_order", "confirm_sepay_payment", "process_web_store_fulfillment",
              "expire_web_store_orders", "web_store_payment_replay"],),
        ).fetchone()[0]
        if can_execute_writer:
            raise PermissionError("Admin reader role can execute a storefront writer function")
        for table in _TABLES:
            row = by_table[table.rsplit(".", 1)[1]]
            # SELECT is allowed only through the exact column grants checked below.
            if not row[3] or row[4] or any(row[5:14]):
                raise PermissionError("Admin reader role has broad access")
            actual_columns = {item[0] for item in connection.execute(
                "select column_name from information_schema.columns "
                "where table_schema='public' and table_name=%s", (table.rsplit(".", 1)[1],),
            ).fetchall()}
            if not set(_READ_COLUMNS[table]).issubset(actual_columns):
                raise PermissionError("Required storefront columns are unavailable")
            for column in actual_columns:
                allowed = column in _READ_COLUMNS[table]
                has_select = connection.execute(
                    "select has_column_privilege(current_user, %s, %s, 'SELECT')",
                    (table, column),
                ).fetchone()[0]
                if has_select != allowed:
                    raise PermissionError("Admin reader role column grants are not least-privilege")

    def __call__(self):
        import psycopg

        with psycopg.connect(self._connection_string, connect_timeout=3) as connection:
            connection.execute("set transaction read only")
            connection.execute("set local statement_timeout = '2000ms'")
            self._validate_role(connection)
            orders = connection.execute(
                "select id::text, state, amount_vnd from public.web_store_orders "
                "order by id desc limit 500"
            ).fetchall()
            ledger = connection.execute(
                "select order_id::text, entry_type, sum(amount_vnd)::bigint, count(*)::integer "
                "from public.web_store_financial_ledger where order_id is not null "
                "group by order_id, entry_type"
            ).fetchall()
            jobs = connection.execute(
                "select order_id::text, state, mode from public.web_store_fulfillment_jobs limit 500"
            ).fetchall()
            reviews = connection.execute(
                "select order_id::text from public.web_store_review_events "
                "where order_id is not null limit 500"
            ).fetchall()
            return {
                "orders": [{"id": row[0], "state": row[1], "amount_vnd": row[2]} for row in orders],
                "ledger": [{"order_id": row[0], "entry_type": row[1], "amount_vnd": row[2],
                            "entry_count": row[3]} for row in ledger],
                "jobs": [{"order_id": row[0], "state": row[1], "mode": row[2]} for row in jobs],
                "reviews": [{"order_id": row[0]} for row in reviews],
            }
