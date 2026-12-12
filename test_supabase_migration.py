"""Source contract checks for the optional Supabase storefront sandbox.

These checks intentionally do not claim PostgreSQL/runtime validation. No local
Postgres instance is configured in this repository environment.
"""

from pathlib import Path
import re
import unittest


SQL_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211000100_web_store_mock_sandbox.sql"
SQL = SQL_PATH.read_text(encoding="utf-8-sig").lower()
GRANTS_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211000200_limit_staging_service_role.sql"
GRANTS_SQL = GRANTS_PATH.read_text(encoding="utf-8-sig").lower()
TELEGRAM_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211000300_telegram_webhook_mock.sql"
TELEGRAM_SQL = TELEGRAM_PATH.read_text(encoding="utf-8-sig").lower()
TELEGRAM_COMMAND_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211000600_telegram_command_replies.sql"
TELEGRAM_COMMAND_SQL = TELEGRAM_COMMAND_PATH.read_text(encoding="utf-8-sig").lower()
TELEGRAM_MENU_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211000700_telegram_menu_search.sql"
TELEGRAM_MENU_SQL = TELEGRAM_MENU_PATH.read_text(encoding="utf-8-sig").lower()
TELEGRAM_IDENTITY_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211000800_private_telegram_identity.sql"
TELEGRAM_IDENTITY_SQL = TELEGRAM_IDENTITY_PATH.read_text(encoding="utf-8-sig").lower()
TELEGRAM_ADMIN_HELP_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211000900_telegram_admin_help.sql"
TELEGRAM_ADMIN_HELP_SQL = TELEGRAM_ADMIN_HELP_PATH.read_text(encoding="utf-8-sig").lower()
TELEGRAM_LANGUAGE_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261211001000_telegram_language_preferences.sql"
TELEGRAM_LANGUAGE_SQL = TELEGRAM_LANGUAGE_PATH.read_text(encoding="utf-8-sig").lower()
ADMIN_CORE_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261212000100_admin_dashboard_core.sql"
ADMIN_CORE_SQL = ADMIN_CORE_PATH.read_text(encoding="utf-8-sig").lower()
TELEGRAM_PROMO_PATH = Path(__file__).parent / "supabase" / "migrations" / "20261212031000_telegram_promotional_price_consistency.sql"
TELEGRAM_PROMO_SQL = TELEGRAM_PROMO_PATH.read_text(encoding="utf-8-sig").lower()


class SupabaseMigrationContractTests(unittest.TestCase):
    def test_telegram_promotional_prices_apply_to_every_customer_price_surface(self):
        for signature in (
            "accept_telegram_store_screen_core(bigint,bigint,text,text,integer,text)",
            "accept_telegram_cart_quantity(bigint,bigint,text,uuid,integer)",
            "accept_telegram_cart_action_core(bigint,bigint,text,text,uuid)",
            "telegram_queue_product_query(bigint,bigint,text,text,text)",
            "telegram_order_action(bigint,bigint,bigint,text,text,uuid,text,text,text,text)",
        ):
            self.assertIn(signature, TELEGRAM_PROMO_SQL)
        self.assertIn("coalesce(p.promo_price_vnd,p.price_vnd)", TELEGRAM_PROMO_SQL)
        self.assertIn("coalesce(w.promo_price_vnd,w.price_vnd)", TELEGRAM_PROMO_SQL)
        self.assertIn("coalesce(promo_price_vnd,price_vnd)", TELEGRAM_PROMO_SQL)
        self.assertIn("execute definition", TELEGRAM_PROMO_SQL)
        self.assertNotIn("grant", TELEGRAM_PROMO_SQL)

    def test_admin_core_is_owner_rpc_only_and_mock_safe(self):
        self.assertIn("alter table public.web_store_categories enable row level security", ADMIN_CORE_SQL)
        self.assertIn("revoke all on public.web_store_categories from public, anon, authenticated, service_role", ADMIN_CORE_SQL)
        self.assertIn("revoke all on public.web_store_admin_mutations from public, anon, authenticated, service_role", ADMIN_CORE_SQL)
        self.assertIn("admin_dashboard_snapshot()", ADMIN_CORE_SQL)
        self.assertIn("admin_save_product(uuid,bigint,jsonb)", ADMIN_CORE_SQL)
        self.assertIn("admin_set_product_state(uuid,bigint,uuid,text)", ADMIN_CORE_SQL)
        self.assertIn("grant execute on function", ADMIN_CORE_SQL)
        self.assertIn("to service_role", ADMIN_CORE_SQL)
        self.assertIn("'supplier_unverified'", ADMIN_CORE_SQL)
        self.assertIn("'mock_supplier_cost'", ADMIN_CORE_SQL)
        self.assertNotIn("grant select", ADMIN_CORE_SQL)

    def test_telegram_webhook_is_private_minimal_and_replay_safe(self):
        self.assertRegex(TELEGRAM_SQL, r"create table public\.telegram_update_receipts\s*\(\s*update_id bigint primary key")
        self.assertRegex(TELEGRAM_SQL, r"create table public\.telegram_outbox\s*\(\s*update_id bigint primary key references public\.telegram_update_receipts")
        self.assertIn("on conflict (update_id) do nothing", TELEGRAM_SQL)
        self.assertIn("if not found then", TELEGRAM_SQL)
        self.assertIn("'duplicate'", TELEGRAM_SQL)
        self.assertIn("for update skip locked", TELEGRAM_SQL)
        self.assertIn("status = 'review'", TELEGRAM_SQL)
        self.assertIn("chat_id = null", TELEGRAM_SQL)
        self.assertIn("locale = null", TELEGRAM_SQL)
        self.assertNotRegex(TELEGRAM_SQL, r"\b(raw_update|message_text|user_id|username)\b")

    def test_telegram_data_has_no_browser_or_direct_service_role_access(self):
        self.assertIn("alter table public.telegram_update_receipts enable row level security", TELEGRAM_SQL)
        self.assertIn("alter table public.telegram_outbox enable row level security", TELEGRAM_SQL)
        self.assertIn("from public, anon, authenticated, service_role", TELEGRAM_SQL)
        self.assertIn("revoke all on function public.accept_telegram_start", TELEGRAM_SQL)
        self.assertIn("grant execute on function public.accept_telegram_start", TELEGRAM_SQL)
        self.assertIn("to service_role", TELEGRAM_SQL)
        self.assertNotRegex(TELEGRAM_SQL, r"grant\s+(?:select|insert|update|delete|all).*telegram_(?:update_receipts|outbox)")

    def test_telegram_command_replies_are_static_deduplicated_and_service_only(self):
        self.assertRegex(TELEGRAM_COMMAND_SQL, r"create function public\.accept_telegram_command\(\s*p_update_id bigint,\s*p_chat_id bigint,\s*p_locale text,\s*p_command text\s*\)")
        self.assertIn("p_command not in ('admin', 'language')", TELEGRAM_COMMAND_SQL)
        self.assertIn("on conflict (update_id) do nothing", TELEGRAM_COMMAND_SQL)
        self.assertIn("'duplicate'", TELEGRAM_COMMAND_SQL)
        self.assertIn("'queued'", TELEGRAM_COMMAND_SQL)
        self.assertIn("insert into public.telegram_outbox(update_id, chat_id, locale, message_text)", TELEGRAM_COMMAND_SQL)
        self.assertIn("revoke all on function public.accept_telegram_command", TELEGRAM_COMMAND_SQL)
        self.assertIn("to service_role", TELEGRAM_COMMAND_SQL)

    def test_telegram_admin_help_only_lists_owner_allowlisted_commands(self):
        self.assertIn("/admin_product_add", TELEGRAM_ADMIN_HELP_SQL)
        self.assertIn("/admin_product_state", TELEGRAM_ADMIN_HELP_SQL)
        self.assertIn("supplier_api", TELEGRAM_ADMIN_HELP_SQL)
        self.assertIn("revoke all on function public.accept_telegram_command", TELEGRAM_ADMIN_HELP_SQL)
        self.assertIn("to service_role", TELEGRAM_ADMIN_HELP_SQL)

    def test_telegram_language_preferences_are_private_bounded_and_service_only(self):
        self.assertRegex(TELEGRAM_LANGUAGE_SQL, r"create table if not exists public\.telegram_user_preferences\s*\(\s*chat_id bigint primary key check \(chat_id > 0\)")
        self.assertIn("locale text not null check (locale in ('vi', 'en'))", TELEGRAM_LANGUAGE_SQL)
        self.assertIn("interval '180 days'", TELEGRAM_LANGUAGE_SQL)
        self.assertIn("alter table public.telegram_user_preferences enable row level security", TELEGRAM_LANGUAGE_SQL)
        self.assertRegex(TELEGRAM_LANGUAGE_SQL, r"revoke all on table public\.telegram_user_preferences from public, anon, authenticated, service_role")
        self.assertIn("create or replace function public.resolve_telegram_locale", TELEGRAM_LANGUAGE_SQL)
        self.assertIn("create or replace function public.accept_telegram_language_preference", TELEGRAM_LANGUAGE_SQL)
        self.assertIn("on conflict (update_id) do nothing", TELEGRAM_LANGUAGE_SQL)
        self.assertIn("revoke all on function public.accept_telegram_language_preference", TELEGRAM_LANGUAGE_SQL)
        self.assertIn("grant execute on function public.accept_telegram_language_preference", TELEGRAM_LANGUAGE_SQL)
        self.assertIn("to service_role", TELEGRAM_LANGUAGE_SQL)
        table_definition = TELEGRAM_LANGUAGE_SQL.split("create index", 1)[0]
        self.assertNotRegex(table_definition, r"\b(username|message_text|raw_update|email)\b")

    def test_telegram_language_rollback_keeps_preference_rows_protected(self):
        rollback = (Path(__file__).parent / "supabase" / "rollback" / "20261211001000_telegram_language_preferences.sql").read_text(encoding="utf-8-sig").lower()
        self.assertIn("drop function if exists public.resolve_telegram_locale", rollback)
        self.assertIn("drop function if exists public.accept_telegram_language_preference", rollback)
        self.assertNotRegex(rollback, r"drop table|truncate|delete from public\.telegram_user_preferences")

    def test_telegram_menu_search_and_product_details_are_private_mock_only_and_deduplicated(self):
        self.assertIn("p_command not in ('admin', 'language', 'menu')", TELEGRAM_MENU_SQL)
        self.assertRegex(TELEGRAM_MENU_SQL, r"create function public\.accept_telegram_product_query\(\s*p_update_id bigint,\s*p_chat_id bigint,\s*p_locale text,\s*p_action text,\s*p_query text\s*\)")
        self.assertIn("p_action not in ('search', 'product')", TELEGRAM_MENU_SQL)
        self.assertIn("length(query_value) > 80", TELEGRAM_MENU_SQL)
        self.assertIn("p.active and p.show_telegram and p.source_mode = 'mock'", TELEGRAM_MENU_SQL)
        self.assertIn("p.source_type <> 'supplier_api' or p.source_product_key is not null", TELEGRAM_MENU_SQL)
        self.assertIn("on conflict (update_id) do nothing", TELEGRAM_MENU_SQL)
        self.assertIn("'duplicate'", TELEGRAM_MENU_SQL)
        self.assertIn("p.price_vnd::text", TELEGRAM_MENU_SQL)
        self.assertNotIn("p.cost_vnd", TELEGRAM_MENU_SQL)
        self.assertIn("revoke all on function public.accept_telegram_product_query", TELEGRAM_MENU_SQL)
        self.assertIn("to service_role", TELEGRAM_MENU_SQL)
        self.assertNotRegex(TELEGRAM_MENU_SQL, r"grant\s+(?:select|insert|update|delete|all).*telegram_(?:update_receipts|outbox)")
        self.assertNotRegex(TELEGRAM_COMMAND_SQL, r"\b(raw_update|username|password|otp|cookie|token)\b")

    def test_private_telegram_identity_is_self_only_deduplicated_and_redacted(self):
        self.assertIn("p_chat_id <> p_actor_telegram_id", TELEGRAM_IDENTITY_SQL)
        self.assertIn("insert into public.telegram_update_receipts", TELEGRAM_IDENTITY_SQL)
        self.assertIn("redact_after_delivery", TELEGRAM_IDENTITY_SQL)
        self.assertIn("[redacted after delivery]", TELEGRAM_IDENTITY_SQL)
        self.assertIn("create or replace function public.finish_telegram_outbox", TELEGRAM_IDENTITY_SQL)
        self.assertIn("create or replace function public.review_stale_telegram_outbox", TELEGRAM_IDENTITY_SQL)
        self.assertIn("revoke all on function public.accept_telegram_identity", TELEGRAM_IDENTITY_SQL)
        self.assertIn("to service_role", TELEGRAM_IDENTITY_SQL)

    def test_service_role_followup_is_read_limited_and_keeps_rpc_workflow(self):
        self.assertIn("revoke all privileges on table", GRANTS_SQL)
        self.assertIn("revoke all privileges on sequence", GRANTS_SQL)
        self.assertRegex(GRANTS_SQL, r"grant select \(mode, checkout_enabled, payment_code_prefix\)\s+on public\.web_store_settings to service_role")
        self.assertRegex(GRANTS_SQL, r"grant select \(id, sku, title, price_vnd, stock_on_hand, stock_reserved, active, source_mode\)\s+on public\.web_store_products to service_role")
        self.assertIn("grant execute on function public.create_web_store_order", GRANTS_SQL)
        self.assertIn("public.confirm_sepay_payment", GRANTS_SQL)
        self.assertNotRegex(GRANTS_SQL, r"grant\s+(?:select|insert|update|delete|all).*web_store_orders")

    def test_isolated_mock_tables_exist(self):
        for table in (
            "web_store_products", "web_store_orders", "web_store_order_items",
            "web_store_payment_intents", "web_store_payment_events",
            "web_store_financial_ledger", "web_store_mock_inventory",
            "web_store_fulfillment_jobs", "web_store_review_events",
        ):
            with self.subTest(table=table):
                self.assertRegex(SQL, rf"create table public\.{table}\s*\(")

    def test_checkout_is_off_and_live_modes_are_forbidden(self):
        self.assertRegex(SQL, r"checkout_enabled boolean not null default false")
        self.assertRegex(SQL, r"mode text not null default 'mock' check\(mode='mock'\)")
        self.assertRegex(SQL, r"source_mode text not null default 'mock' check\(source_mode='mock'\)")
        self.assertIn("payment_code_prefix is null", SQL)
        self.assertIn("s.payment_code_prefix is null", SQL)
        self.assertNotRegex(SQL, r"check\s*\([^)]*mode\s+in\s*\([^)]*live")

    def test_required_rpc_signatures_and_create_return_shape(self):
        self.assertRegex(SQL, r"create function public\.create_web_store_order\(p_lines jsonb,p_locale text,p_idempotency_key text,p_access_token text,p_terms_version text,p_terms_accepted boolean\)\s*returns jsonb")
        self.assertIn("accepted_terms_version text not null", SQL)
        self.assertIn("terms_accepted_at timestamptz not null", SQL)
        self.assertIn("p_terms_accepted is distinct from true", SQL)
        self.assertIn("p_terms_version", SQL)
        self.assertIn("p_terms_version is distinct from old_order.accepted_terms_version", SQL)
        self.assertIn("order by (value->>'product_id')::uuid", SQL)
        self.assertIn("'access_token',p_access_token", SQL)
        self.assertIn("'payment',jsonb_build_object('reference',ref,'amount_vnd',total,'expires_at',expiry)", SQL)
        self.assertIn("'already_created'", SQL)
        self.assertIn("exception when unique_violation then", SQL)
        self.assertIn("p_locale is null or p_locale not in('vi','en')", SQL)
        self.assertIn("p_lines is null", SQL)
        self.assertIn("p_idempotency_key is null", SQL)
        self.assertRegex(
            SQL,
            r"create function public\.confirm_sepay_payment\(p_transaction_id bigint,p_reference text,p_amount bigint,p_gateway text,p_account_last4 text,p_sub_account_hash text,p_account_matches boolean,p_sub_account_matches boolean,p_transfer_type text,p_transaction_at timestamptz,p_payload_sha256 text,p_encrypted_payload bytea,p_bank_reference text\)\s*returns jsonb",
        )
        self.assertRegex(SQL, r"create function public\.get_web_store_order\(p_order_id uuid,p_access_token text\) returns jsonb")
        self.assertRegex(SQL, r"create function public\.process_web_store_fulfillment\(\) returns jsonb")

    def test_payment_confirmation_is_atomic_and_idempotent(self):
        self.assertIn("transaction_id bigint not null unique", SQL)
        self.assertIn("where reference=p_reference for update", SQL)
        self.assertIn("p_amount<>i.amount_vnd", SQL)
        self.assertIn("p_transaction_at>i.expires_at", SQL)
        self.assertIn("p_transaction_at<i.created_at then why:='transaction_before_intent'", SQL)
        self.assertNotIn("now()>i.expires_at", SQL)
        self.assertIn("expired_stock_unavailable", SQL)
        self.assertIn("stock_reserved=greatest(0,p.stock_reserved-q.qty)", SQL)
        self.assertIn("upper(coalesce(p_gateway,''))<>'ocb'", SQL)
        self.assertIn("lower(coalesce(p_transfer_type,''))<>'in'", SQL)
        self.assertIn("'sepay:'||p_transaction_id::text", SQL)
        self.assertIn("on conflict(order_id) do nothing", SQL)
        self.assertIn("exception when unique_violation then return public.web_store_payment_replay", SQL)
        self.assertIn("jsonb_build_object('success',v_outcome='confirmed'", SQL)
        self.assertIn("e.outcome='confirmed'", SQL)
        self.assertIn("'duplicate_confirmed'", SQL)
        self.assertIn("'transaction_id_payload_conflict'", SQL)
        self.assertIn("received_payload_sha256", SQL)

    def test_nullable_reference_wrong_account_and_wrong_va_are_reviewed(self):
        event_table = SQL.split("create table public.web_store_payment_events", 1)[1].split(");", 1)[0]
        self.assertRegex(event_table, r"reference text,")
        self.assertIn("encrypted_payload bytea not null", event_table)
        self.assertIn("account_last4 text", event_table)
        self.assertIn("sub_account_hash text", event_table)
        self.assertNotRegex(event_table, r"\b(account_number|sub_account)\s+text\b")
        self.assertNotIn("p_account_number", SQL)
        self.assertNotIn("p_sub_account text", SQL)
        self.assertIn("p_account_matches is distinct from true", SQL)
        self.assertIn("p_sub_account_matches is distinct from true", SQL)
        self.assertIn("why:='wrong_account'", SQL)
        self.assertIn("why:='wrong_virtual_account'", SQL)
        self.assertIn("why:='missing_reference'", SQL)
        self.assertLess(SQL.index("insert into public.web_store_payment_events(transaction_id"), SQL.index("why:='missing_reference'"))

    def test_client_token_is_retry_stable_but_only_hash_is_stored(self):
        order_table = SQL.split("create table public.web_store_orders", 1)[1].split(");", 1)[0]
        self.assertIn("access_token_hash text not null", order_table)
        self.assertNotRegex(order_table, r"\baccess_token\s+text\b")
        self.assertIn("p_access_token text", SQL)
        self.assertIn("digest(p_access_token,'sha256')", SQL)
        self.assertIn("old_order.access_token_hash<>token_hash", SQL)
        self.assertIn("'idempotency_conflict'", SQL)
        self.assertIn("'terms_required'", SQL)
        self.assertIn("'payment',(select jsonb_build_object('reference',pi.reference,'status',pi.status", SQL)

    def test_ledger_is_append_only_and_fulfillment_mock_only(self):
        self.assertIn("before update or delete on public.web_store_financial_ledger", SQL)
        self.assertIn("raise exception 'web_store_financial_ledger is append-only'", SQL)
        self.assertIn("delivery_payload text not null check(delivery_payload like 'mock:%')", SQL)
        self.assertIn("mode text not null default 'mock' check(mode='mock')", SQL)
        self.assertIn("for update of f skip locked", SQL)
        self.assertIn("where f.state='pending'", SQL)
        self.assertIn("where id=j.id", SQL)
        self.assertIn("lock products and preflight all mock stock", SQL)
        self.assertIn("'v10-mock-159k','v10 test product (mock only)'", SQL)
        self.assertIn("180000,159000,1,0,true,'mock'", SQL)
        self.assertIn("'mock:v10-test-only',159000,'available'", SQL)
        inventory_table = SQL.split("create table public.web_store_mock_inventory", 1)[1].split(");", 1)[0]
        self.assertIn("created_at timestamptz not null default now()", inventory_table)
        self.assertIn("order by created_at for update skip locked limit 1", SQL)

    def test_rls_no_public_table_or_rpc_access(self):
        rls_tables = re.findall(r"alter table public\.(web_store_[a-z_]+) enable row level security", SQL)
        self.assertGreaterEqual(len(set(rls_tables)), 9)
        self.assertIn("from public,anon,authenticated", SQL)
        self.assertIn("to service_role", SQL)
        self.assertIn("on sequence public.web_store_financial_ledger_id_seq to service_role", SQL)
        self.assertNotIn("on all sequences in schema public", SQL)
        self.assertIn("revoke all on function public.confirm_sepay_payment", SQL)
        self.assertIn("public.web_store_payment_replay(bigint,text) from public,anon,authenticated", SQL)
        self.assertIn("grant execute on function public.confirm_sepay_payment", SQL)
        self.assertNotRegex(SQL, r"grant execute on function public\.web_store_payment_replay")
        self.assertNotRegex(SQL, r"create policy\s+.*web_store")


if __name__ == "__main__":
    unittest.main()
