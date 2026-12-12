import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { File } from "node:buffer";
import os from "node:os";
import { resolve } from "node:path";
import test from "node:test";
import worker, { __test } from "../src/index.mjs";
import { sealInventoryPayload } from "../src/inventory.mjs";

const image = process.env.POSTGRES_TEST_IMAGE || "postgres:16-alpine";
const container = `lhb-worker-pg-${process.pid}-${Date.now().toString(36)}`;
const root = resolve(process.cwd(), "../..");
const migration = resolve(root, "supabase/migrations/20261211000100_web_store_mock_sandbox.sql");
const grantsMigration = resolve(root, "supabase/migrations/20261211000200_limit_staging_service_role.sql");
const telegramMigration = resolve(root, "supabase/migrations/20261211000300_telegram_webhook_mock.sql");
const hybridMigration = resolve(root, "supabase/migrations/20261211000400_hybrid_catalog_mock.sql");
const productLifecycleMigration = resolve(root, "supabase/migrations/20261211000500_hybrid_product_lifecycle.sql");
const telegramCommandMigration = resolve(root, "supabase/migrations/20261211000600_telegram_command_replies.sql");
const telegramMenuMigration = resolve(root, "supabase/migrations/20261211000700_telegram_menu_search.sql");
const telegramIdentityMigration = resolve(root, "supabase/migrations/20261211000800_private_telegram_identity.sql");
const telegramAdminHelpMigration = resolve(root, "supabase/migrations/20261211000900_telegram_admin_help.sql");
const telegramAdminHelpRollback = resolve(root, "supabase/rollback/20261211000900_telegram_admin_help.sql");
const telegramLanguageMigration = resolve(root, "supabase/migrations/20261211001000_telegram_language_preferences.sql");
const adminCoreMigration = resolve(root, "supabase/migrations/20261212000100_admin_dashboard_core.sql");
const adminManualServicesMigration = resolve(root, "supabase/migrations/20261212000200_admin_manual_services.sql");
const adminAuditMigration = resolve(root, "supabase/migrations/20261212000300_admin_product_audit_read.sql");
const telegramInlineMenuMigration = resolve(root, "supabase/migrations/20261212000400_telegram_inline_store_menu.sql");
const adminLedgerMigration = resolve(root, "supabase/migrations/20261212000600_admin_financial_ledger_read.sql");
const telegramMockCartMigration = resolve(root, "supabase/migrations/20261212000500_telegram_mock_cart.sql");
const telegramCustomerUiMigration = resolve(root, "supabase/migrations/20261212000700_telegram_customer_store_navigation.sql");
const telegramCustomerOrdersMigration = resolve(root, "supabase/migrations/20261212000800_telegram_customer_orders.sql");
const hybridProductManagementMigration = resolve(root, "supabase/migrations/20261212000900_hybrid_product_management_v2.sql");
const telegramPromoPriceMigration = resolve(root, "supabase/migrations/20261212031000_telegram_promotional_price_consistency.sql");
const telegramCustomerAccountMigration = resolve(root, "supabase/migrations/20261212032000_telegram_customer_account.sql");
const telegramOrderReplayMigration = resolve(root, "supabase/migrations/20261212033000_telegram_order_replay_identity.sql");
const telegramSupportMigration = resolve(root, "supabase/migrations/20261212034000_telegram_order_support_requests.sql");
const telegramStarsMigration = resolve(root, "supabase/migrations/20261212035000_telegram_stars_payment_engine.sql");
const sepayReconciliationMigration = resolve(root, "supabase/migrations/20261212036000_sepay_manual_reconciliation.sql");
const paymentLockSafetyMigration = resolve(root, "supabase/migrations/20261212037000_payment_lock_and_reconciliation_safety.sql");
const v12HybridSupplierFulfillmentMigration = resolve(root, "supabase/migrations/20261212133820_v12_hybrid_supplier_fulfillment_engine.sql");
const ownerManualServiceMigration = resolve(root, "supabase/migrations/20261212004000_owner_manual_service_management.sql");
const telegramAdminCenterMigration = resolve(root, "supabase/migrations/20261212030000_telegram_admin_control_center.sql");
const telegramLanguageRollback = resolve(root, "supabase/rollback/20261211001000_telegram_language_preferences.sql");
const dbOrigin = "https://postgres-adapter.test.invalid";
const dbKey = "local-integration-fixture-only";
const adapterErrors = [];
const webhookSecret = "local-webhook-fixture-only";
const ocAccount = "1234567890";
const virtualAccount = "SBSEPAYX9KA2B7MN4QR";
const serviceEnv = {
  PAYMENT_MODE: "SANDBOX",
  SUPPLIER_MODE: "MOCK",
  CHECKOUT_ENABLED: "1",
  SUPABASE_URL: dbOrigin,
  SUPABASE_SERVICE_ROLE_KEY: dbKey,
  SEPAY_WEBHOOK_SECRET: webhookSecret,
  WEBHOOK_EVENT_ENCRYPTION_KEY: "2".repeat(64),
  OCB_ACCOUNT_NUMBER: ocAccount,
  OCB_VIRTUAL_ACCOUNT: virtualAccount,
  SEPAY_PAYMENT_REFERENCE_PREFIX: "TST",
  STORE_TERMS_VERSION: "local-integration-v1",
  STORE_TERMS_URL: "https://shop.example.invalid/terms",
  VIETQR_BANK_BIN: "970448",
  VIETQR_ACCOUNT_NUMBER: ocAccount,
  VIETQR_ACCOUNT_NAME: "LOCAL MOCK TEST",
};

function docker(args, input) {
  return execFileSync("docker", args, {
    input,
    encoding: "utf8",
    stdio: input === undefined ? ["ignore", "pipe", "pipe"] : ["pipe", "pipe", "pipe"],
    maxBuffer: 8 * 1024 * 1024,
    windowsHide: true,
  }).trim();
}

function psqlAsync(sql) {
  return new Promise((resolvePromise, rejectPromise) => {
    const child = spawn("docker", [
      "exec", "-i", container, "psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
      "-U", "postgres", "-d", "postgres",
    ], { windowsHide: true, stdio: ["pipe", "pipe", "pipe"] });
    let stdout = "", stderr = "";
    child.stdout.setEncoding("utf8").on("data", chunk => { stdout += chunk; });
    child.stderr.setEncoding("utf8").on("data", chunk => { stderr += chunk; });
    child.on("error", rejectPromise);
    child.on("close", code => code === 0 ? resolvePromise(stdout.trim())
      : rejectPromise(new Error(`asynchronous local PostgreSQL query failed (${code}): ${stderr.slice(-2000)}`)));
    child.stdin.end(sql);
  });
}

function psql(sql, variables = {}) {
  const variableArgs = Object.entries(variables).flatMap(([key, value]) => [
    "-v", `${key}=${value !== null && typeof value === "object" ? JSON.stringify(value) : String(value)}`,
  ]);
  return docker([
    "exec", "-i", container, "psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
    "-U", "postgres", "-d", "postgres", ...variableArgs,
  ], sql);
}

function psqlIn(database, sql) {
  return docker([
    "exec", "-i", container, "psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
    "-U", "postgres", "-d", database,
  ], sql);
}

function sqlLiteral(variable) {
  return `:'${variable}'`;
}

function rpc(name, params) {
  let sql;
  switch (name) {
    case "create_web_store_order":
      sql = `select public.create_web_store_order(${sqlLiteral("p_lines")}::jsonb,${sqlLiteral("p_locale")},${sqlLiteral("p_idempotency_key")},${sqlLiteral("p_access_token")},${sqlLiteral("p_terms_version")},${sqlLiteral("p_terms_accepted")}::boolean)::text`;
      break;
    case "confirm_sepay_payment":
      sql = `select public.confirm_sepay_payment(${sqlLiteral("p_transaction_id")}::bigint,${sqlLiteral("p_reference")},${sqlLiteral("p_amount")}::bigint,${sqlLiteral("p_gateway")},${sqlLiteral("p_account_last4")},${sqlLiteral("p_sub_account_hash")},${sqlLiteral("p_account_matches")}::boolean,${sqlLiteral("p_sub_account_matches")}::boolean,${sqlLiteral("p_transfer_type")},${sqlLiteral("p_transaction_at")}::timestamptz,${sqlLiteral("p_payload_sha256")},decode(substr(${sqlLiteral("p_encrypted_payload")},3),'hex'),${sqlLiteral("p_bank_reference")})::text`;
      break;
    case "get_web_store_order":
      sql = `select public.get_web_store_order(${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_access_token")}::text)::text`;
      break;
    case "process_web_store_fulfillment":
      sql = "select public.process_web_store_fulfillment()::text";
      break;
    case "expire_local_inventory": sql = "select public.expire_local_inventory()::text"; break;
    case "claim_web_store_customer_delivery":
      sql = "select coalesce(public.claim_web_store_customer_delivery(),'null'::jsonb)::text";
      break;
    case "finish_web_store_customer_delivery":
      sql = `select public.finish_web_store_customer_delivery(${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_sent")}::boolean)::text`;
      break;
    case "finish_web_store_customer_delivery_v2":
      sql = `select public.finish_web_store_customer_delivery_v2(${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_outcome")},nullif(${sqlLiteral("p_error_code")},'null'),nullif(${sqlLiteral("p_retry_after_seconds")},'null')::integer)::text`;
      break;
    case "cancel_web_store_order":
      sql = `select public.cancel_web_store_order(${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_access_token")}::text)::text`;
      break;
    case "expire_web_store_orders":
      sql = "select public.expire_web_store_orders()::text";
      break;
    case "expire_telegram_mock_orders":
      sql = "select public.expire_telegram_mock_orders()::text";
      break;
    case "accept_telegram_start":
      sql = `select public.accept_telegram_start(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")})::text`;
      break;
    case "accept_telegram_command":
      sql = `select public.accept_telegram_command(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_command")})::text`;
      break;
    case "accept_telegram_language_preference":
      sql = `select public.accept_telegram_language_preference(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_fallback_locale")},${sqlLiteral("p_selection")})::text`;
      break;
    case "resolve_telegram_locale":
      sql = `select public.resolve_telegram_locale(${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_fallback_locale")})::text`;
      break;
    case "accept_telegram_identity":
      sql = `select public.accept_telegram_identity(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_locale")})::text`;
      break;
    case "accept_telegram_product_query":
      sql = `select public.accept_telegram_product_query(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_action")},${sqlLiteral("p_query")})::text`;
      break;
    case "accept_telegram_callback":
      sql = `select public.accept_telegram_callback(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_action")},nullif(${sqlLiteral("p_product_id")},'null')::uuid,nullif(${sqlLiteral("p_category_key")},'null'))::text`;
      break;
    case "accept_telegram_cart_action":
      sql = `select public.accept_telegram_cart_action(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_action")},nullif(${sqlLiteral("p_product_id")},'null')::uuid)::text`;
      break;
    case "accept_telegram_store_screen":
      sql = `select public.accept_telegram_store_screen(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_screen")},${sqlLiteral("p_page")}::integer,nullif(${sqlLiteral("p_category_key")},'null'))::text`;
      break;
    case "accept_telegram_cart_quantity":
      sql = `select public.accept_telegram_cart_quantity(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},nullif(${sqlLiteral("p_product_id")},'null')::uuid,${sqlLiteral("p_quantity")}::integer)::text`;
      break;
    case "telegram_order_action":
      sql = `select public.telegram_order_action(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_telegram_user_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_action")},nullif(${sqlLiteral("p_order_id")},'null')::uuid,nullif(${sqlLiteral("p_coupon")},'null'),nullif(${sqlLiteral("p_username")},'null'),nullif(${sqlLiteral("p_first_name")},'null'),nullif(${sqlLiteral("p_last_name")},'null'))::text`;
      break;
    case "accept_telegram_order_support_request":
      sql = `select public.accept_telegram_order_support_request(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_kind")})::text`;
      break;
    case "accept_telegram_search_text":
      sql = `select public.accept_telegram_search_text(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_query")})::text`;
      break;
    case "accept_telegram_catalog":
      sql = `select public.accept_telegram_catalog(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")})::text`;
      break;
    case "create_hybrid_product":
      sql = `select public.create_hybrid_product(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_product")}::jsonb)::text`;
      break;
    case "set_hybrid_product_state":
      sql = `select public.set_hybrid_product_state(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_product_id")}::uuid,${sqlLiteral("p_state")})::text`;
      break;
    case "admin_dashboard_snapshot": sql = "select public.admin_dashboard_snapshot()::text"; break;
    case "admin_list_hybrid_products": sql = "select public.admin_list_hybrid_products()::text"; break;
    case "admin_list_inventory_batches": sql = "select public.admin_list_inventory_batches()::text"; break;
    case "admin_list_inventory_units": sql = "select public.admin_list_inventory_units()::text"; break;
    case "admin_list_inventory_movements": sql = "select public.admin_list_inventory_movements()::text"; break;
    case "admin_list_fulfillment_jobs": sql = "select public.admin_list_fulfillment_jobs()::text"; break;
    case "admin_preview_local_inventory_import":
      sql = `select public.admin_preview_local_inventory_import(${sqlLiteral("p_product_id")}::uuid,${sqlLiteral("p_fingerprints")}::jsonb)::text`;
      break;
    case "admin_import_inventory_batch":
      sql = `select public.admin_import_inventory_batch(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_product_id")}::uuid,${sqlLiteral("p_unit_cost_vnd")}::bigint,nullif(${sqlLiteral("p_expires_at")},'null')::timestamptz,${sqlLiteral("p_items")}::jsonb)::text`;
      break;
    case "admin_quarantine_inventory_unit":
      sql = `select public.admin_quarantine_inventory_unit(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_unit_id")}::uuid,${sqlLiteral("p_quarantine")}::boolean)::text`;
      break;
    case "admin_record_supplier_sync":
      sql = `select public.admin_record_supplier_sync(${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_mode")},${sqlLiteral("p_status")},${sqlLiteral("p_received")}::integer,${sqlLiteral("p_created")}::integer,${sqlLiteral("p_updated")}::integer,${sqlLiteral("p_retired")}::integer,nullif(${sqlLiteral("p_error_code")},'null'))::text`;
      break;
    case "admin_list_supplier_sync_runs": sql = "select public.admin_list_supplier_sync_runs()::text"; break;
    case "admin_sync_supplier_catalog":
      sql = `select public.admin_sync_supplier_catalog(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_products")}::jsonb)::text`;
      break;
    case "admin_list_categories": sql = "select public.admin_list_categories()::text"; break;
    case "admin_list_orders": sql = "select public.admin_list_orders()::text"; break;
    case "admin_list_product_audit": sql = "select public.admin_list_product_audit()::text"; break;
    case "admin_list_financial_ledger": sql = "select public.admin_list_financial_ledger()::text"; break;
    case "admin_save_category":
      sql = `select public.admin_save_category(${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_category")}::jsonb)::text`;
      break;
    case "admin_save_product":
      sql = `select public.admin_save_product(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_product")}::jsonb)::text`;
      break;
    case "admin_set_product_state":
      sql = `select public.admin_set_product_state(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_product_id")}::uuid,${sqlLiteral("p_state")})::text`;
      break;
    case "admin_list_manual_service_jobs": sql = "select public.admin_list_manual_service_jobs()::text"; break;
    case "admin_set_manual_service_state":
      sql = `select public.admin_set_manual_service_state(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_state")})::text`;
      break;
    case "admin_set_manual_service_state_v2":
      sql = `select public.admin_set_manual_service_state_v2(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_state")},${sqlLiteral("p_note")})::text`;
      break;
    case "accept_telegram_admin_action":
      sql = `select public.accept_telegram_admin_action(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_action")},nullif(${sqlLiteral("p_target_id")},'null')::uuid,nullif(${sqlLiteral("p_value")},'null'),${sqlLiteral("p_page")}::integer)::text`;
      break;
    case "claim_web_store_customer_service_notification": sql = "select coalesce(public.claim_web_store_customer_service_notification(),'null'::jsonb)::text"; break;
    case "finish_web_store_customer_service_notification":
      sql = `select public.finish_web_store_customer_service_notification(${sqlLiteral("p_id")}::uuid,${sqlLiteral("p_sent")}::boolean)::text`;
      break;
    case "claim_telegram_outbox":
      sql = "select coalesce(public.claim_telegram_outbox(),'null'::jsonb)::text";
      break;
    case "finish_telegram_outbox":
      sql = `select public.finish_telegram_outbox(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_sent")}::boolean)::text`;
      break;
    case "prepare_telegram_stars_invoice":
      sql = `select public.prepare_telegram_stars_invoice(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_order_id")}::uuid)::text`;
      break;
    case "finish_telegram_stars_invoice":
      sql = `select public.finish_telegram_stars_invoice(${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_sent")}::boolean)::text`;
      break;
    case "validate_telegram_stars_precheckout":
      sql = `select public.validate_telegram_stars_precheckout(${sqlLiteral("p_customer_telegram_id")}::bigint,${sqlLiteral("p_query_id")},${sqlLiteral("p_invoice_payload")},${sqlLiteral("p_currency")},${sqlLiteral("p_amount")}::bigint)::text`;
      break;
    case "record_telegram_stars_successful_payment":
      sql = `select public.record_telegram_stars_successful_payment(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_customer_telegram_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_invoice_payload")},${sqlLiteral("p_charge_id")},${sqlLiteral("p_currency")},${sqlLiteral("p_amount")}::bigint,${sqlLiteral("p_message_at")}::timestamptz,${sqlLiteral("p_payload_sha256")})::text`;
      break;
    case "telegram_stars_payment_history":
      sql = `select public.telegram_stars_payment_history(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")})::text`;
      break;
    case "telegram_stars_request_refund":
      sql = `select public.telegram_stars_request_refund(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")},${sqlLiteral("p_payment_id")}::uuid,${sqlLiteral("p_reason")})::text`;
      break;
    case "admin_list_telegram_stars_prices": sql = "select public.admin_list_telegram_stars_prices()::text"; break;
    case "admin_set_telegram_stars_price":
      sql = `select public.admin_set_telegram_stars_price(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_product_id")}::uuid,nullif(${sqlLiteral("p_amount_stars")},'null')::bigint)::text`;
      break;
    case "admin_list_telegram_stars_refunds": sql = "select public.admin_list_telegram_stars_refunds()::text"; break;
    case "admin_review_telegram_stars_refund":
      sql = `select public.admin_review_telegram_stars_refund(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_request_id")}::uuid,${sqlLiteral("p_decision")},${sqlLiteral("p_note")})::text`;
      break;
    case "admin_reconcile_telegram_stars_refund":
      sql = `select public.admin_reconcile_telegram_stars_refund(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_request_id")}::uuid,${sqlLiteral("p_decision")},${sqlLiteral("p_note")})::text`;
      break;
    case "claim_telegram_stars_refund":
      sql = `select public.claim_telegram_stars_refund(${sqlLiteral("p_request_id")}::uuid)::text`;
      break;
    case "finish_telegram_stars_refund":
      sql = `select public.finish_telegram_stars_refund(${sqlLiteral("p_request_id")}::uuid,${sqlLiteral("p_refunded")}::boolean)::text`;
      break;
    case "telegram_stars_owner_notification_claim":
      sql = `select coalesce(public.telegram_stars_owner_notification_claim(${sqlLiteral("p_owner_chat_id")}::bigint),'null'::jsonb)::text`;
      break;
    case "telegram_stars_owner_notification_finish":
      sql = `select public.telegram_stars_owner_notification_finish(${sqlLiteral("p_id")}::uuid,${sqlLiteral("p_sent")}::boolean)::text`;
      break;
    case "admin_list_sepay_reconciliation": sql = "select public.admin_list_sepay_reconciliation()::text"; break;
    case "admin_reconcile_sepay_payment":
      sql = `select public.admin_reconcile_sepay_payment(${sqlLiteral("p_request_key")}::uuid,${sqlLiteral("p_actor_telegram_id")}::bigint,${sqlLiteral("p_transaction_id")}::bigint,${sqlLiteral("p_order_id")}::uuid,${sqlLiteral("p_note")})::text`;
      break;
    case "review_stale_telegram_outbox":
      sql = "select public.review_stale_telegram_outbox()::text";
      break;
    case "claim_web_store_owner_notification":
      sql = `select coalesce(public.claim_web_store_owner_notification(${sqlLiteral("p_owner_chat_id")}::bigint),'null'::jsonb)::text`;
      break;
    case "finish_web_store_owner_notification":
      sql = `select public.finish_web_store_owner_notification(${sqlLiteral("p_id")}::uuid,${sqlLiteral("p_sent")}::boolean)::text`;
      break;
    default:
      throw new Error(`Unimplemented local RPC: ${name}`);
  }
  const output = psql(sql, params);
  try { return JSON.parse(output); }
  catch (error) {
    const safeContext = name === "admin_set_manual_service_state_v2"
      ? ` state=${String(params.p_state)} order=${String(params.p_order_id)} request=${String(params.p_request_key)}` : "";
    throw new Error(`RPC ${name} returned invalid JSON (${output.length} output bytes)${safeContext}: ${error.message}`);
  }
}

function dbFetch(input, options = {}) {
  const url = new URL(input instanceof Request ? input.url : String(input));
  if (url.origin !== dbOrigin) {
    adapterErrors.push(`adapter_origin_rejected=${url.origin}`);
    throw new Error("Integration adapter blocks non-local network requests");
  }
  const headers = new Headers(options.headers || (input instanceof Request ? input.headers : undefined));
  if (headers.get("apikey") !== dbKey || headers.get("authorization") !== `Bearer ${dbKey}`) {
    adapterErrors.push(`adapter_auth_rejected=${JSON.stringify({ api_key_match: headers.get("apikey") === dbKey, authorization_match: headers.get("authorization") === `Bearer ${dbKey}` })}`);
    return Promise.resolve(new Response("unauthorized local adapter credential", { status: 401 }));
  }
  if (options.method !== "POST" && input instanceof Request && input.method !== "GET") {
    return Promise.resolve(new Response("unsupported adapter method", { status: 405 }));
  }
  try {
    if (url.pathname === "/rest/v1/web_store_settings" && (options.method || "GET") === "GET") {
      const row = psql("select row_to_json(s)::text from (select mode,checkout_enabled,payment_code_prefix from public.web_store_settings where singleton) s");
      return Promise.resolve(new Response(`[${row}]`, { status: 200, headers: { "content-type": "application/json" } }));
    }
    if (url.pathname === "/rest/v1/web_store_products" && (options.method || "GET") === "GET") {
      const rows = psql("select coalesce(json_agg(row_to_json(p)),'[]'::json)::text from (select id,sku,title,title_en,description,description_en,price_vnd,promo_price_vnd,stock_on_hand,stock_reserved,active,source_mode,source_type,category_key,image_url,processing_window,duration_label,warranty_policy,quantity_limit,customer_fields,show_website,show_telegram,sort_order,featured from public.web_store_products where active and source_mode='MOCK' and show_website order by featured desc,sort_order,sku) p");
      return Promise.resolve(new Response(rows, { status: 200, headers: { "content-type": "application/json" } }));
    }
    const match = /^\/rest\/v1\/rpc\/([a-z0-9_]+)$/.exec(url.pathname);
    if (!match || options.method !== "POST") {
      adapterErrors.push(`adapter_rpc_not_found=${JSON.stringify({ path: url.pathname, method: options.method || null })}`);
      return Promise.resolve(new Response("not found", { status: 404 }));
    }
    const params = JSON.parse(String(options.body || "{}"));
    const result = rpc(match[1], params);
    if (match[1] === "admin_set_manual_service_state_v2") adapterErrors.push(`manual_service_rpc_result=${JSON.stringify(result)}`);
    return Promise.resolve(new Response(JSON.stringify(result), {
      status: 200,
      headers: { "content-type": "application/json" },
    }));
  } catch (error) {
    adapterErrors.push(String(error.message || error));
    return Promise.resolve(new Response(JSON.stringify({ adapter_error: String(error.message || error) }), {
      status: 500,
      headers: { "content-type": "application/json" },
    }));
  }
}

async function hmac(timestamp, body) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(webhookSecret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const prefix = new TextEncoder().encode(`${timestamp}.`);
  const message = new Uint8Array(prefix.length + body.length);
  message.set(prefix);
  message.set(body, prefix.length);
  const digest = new Uint8Array(await crypto.subtle.sign("HMAC", key, message));
  return `sha256=${Array.from(digest, (byte) => byte.toString(16).padStart(2, "0")).join("")}`;
}

function vietnamTime(date) {
  return new Date(date.getTime() + 7 * 60 * 60 * 1000).toISOString().slice(0, 19).replace("T", " ");
}

function percentile(values, fraction) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.ceil(fraction * sorted.length) - 1)];
}

async function measureLocal(name, count, task) {
  for (let i = 0; i < 5; i += 1) await task();
  const samples = [];
  for (let i = 0; i < count; i += 1) {
    const start = performance.now();
    await task();
    samples.push(performance.now() - start);
  }
  const mean = samples.reduce((sum, value) => sum + value, 0) / samples.length;
  return { name, n: samples.length, mean_ms: +mean.toFixed(3), median_ms: +percentile(samples, 0.5).toFixed(3),
    p95_ms: +percentile(samples, 0.95).toFixed(3), max_ms: +Math.max(...samples).toFixed(3) };
}

test("Worker checkout → signed fake webhook → PostgreSQL ledger → one-time mock delivery", { timeout: 480_000 }, async (t) => {
  const originalFetch = globalThis.fetch;
  let imageWasPresent = false;
  try {
    try { docker(["image", "inspect", image, "--format", "{{.Id}}"]); imageWasPresent = true; } catch { /* pull below */ }
    if (!imageWasPresent) docker(["pull", image]);
    docker(["run", "-d", "--rm", "--name", container, "-p", "127.0.0.1::5432", "-e", "POSTGRES_USER=postgres", "-e", "POSTGRES_PASSWORD=local-only", image]);
    const deadline = Date.now() + 60_000;
    let stableReadyChecks = 0;
    let ready = false;
    while (Date.now() < deadline) {
      try {
        docker(["exec", container, "pg_isready", "-U", "postgres", "-d", "postgres"]);
        const probe = docker(["exec", container, "psql", "-X", "-qAt", "-U", "postgres", "-d", "postgres", "-c", "select 1"]);
        stableReadyChecks = probe === "1" ? stableReadyChecks + 1 : 0;
        if (stableReadyChecks >= 3) { ready = true; break; }
      } catch { stableReadyChecks = 0; }
      await new Promise((resolveWait) => setTimeout(resolveWait, 1_000));
    }
    assert.equal(ready, true, "temporary PostgreSQL becomes ready");

    psql("create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls; create schema extensions;");
    docker(["cp", migration, `${container}:/tmp/migration.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/migration.sql"]);
    docker(["cp", grantsMigration, `${container}:/tmp/grants.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/grants.sql"]);
    docker(["cp", telegramMigration, `${container}:/tmp/telegram.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram.sql"]);
    docker(["cp", hybridMigration, `${container}:/tmp/hybrid.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/hybrid.sql"]);
    docker(["cp", productLifecycleMigration, `${container}:/tmp/product-lifecycle.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/product-lifecycle.sql"]);
    docker(["cp", telegramCommandMigration, `${container}:/tmp/telegram-command-replies.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-command-replies.sql"]);
    docker(["cp", telegramMenuMigration, `${container}:/tmp/telegram-menu-search.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-menu-search.sql"]);
    docker(["cp", telegramIdentityMigration, `${container}:/tmp/private-telegram-identity.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/private-telegram-identity.sql"]);
    docker(["cp", telegramAdminHelpMigration, `${container}:/tmp/telegram-admin-help.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-admin-help.sql"]);
    docker(["cp", telegramLanguageMigration, `${container}:/tmp/telegram-language-preferences.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-language-preferences.sql"]);
    docker(["cp", adminCoreMigration, `${container}:/tmp/admin-dashboard-core.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/admin-dashboard-core.sql"]);
    docker(["cp", adminManualServicesMigration, `${container}:/tmp/admin-manual-services.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/admin-manual-services.sql"]);
    docker(["cp", adminAuditMigration, `${container}:/tmp/admin-product-audit.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/admin-product-audit.sql"]);
    docker(["cp", adminLedgerMigration, `${container}:/tmp/admin-financial-ledger-read.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/admin-financial-ledger-read.sql"]);
    docker(["cp", telegramInlineMenuMigration, `${container}:/tmp/telegram-inline-store-menu.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-inline-store-menu.sql"]);
    docker(["cp", telegramMockCartMigration, `${container}:/tmp/telegram-mock-cart.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-mock-cart.sql"]);
    docker(["cp", telegramCustomerUiMigration, `${container}:/tmp/telegram-customer-ui.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-customer-ui.sql"]);
    docker(["cp", telegramCustomerOrdersMigration, `${container}:/tmp/telegram-customer-orders.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-customer-orders.sql"]);
    docker(["cp", hybridProductManagementMigration, `${container}:/tmp/hybrid-product-management.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/hybrid-product-management.sql"]);
    docker(["cp", telegramPromoPriceMigration, `${container}:/tmp/telegram-promotional-price-consistency.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-promotional-price-consistency.sql"]);
    docker(["cp", telegramCustomerAccountMigration, `${container}:/tmp/telegram-customer-account.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-customer-account.sql"]);
    docker(["cp", ownerManualServiceMigration, `${container}:/tmp/owner-manual-service-management.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/owner-manual-service-management.sql"]);
    docker(["cp", telegramAdminCenterMigration, `${container}:/tmp/telegram-admin-control-center.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-admin-control-center.sql"]);
    docker(["cp", telegramOrderReplayMigration, `${container}:/tmp/telegram-order-replay.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-order-replay.sql"]);
    docker(["cp", telegramSupportMigration, `${container}:/tmp/telegram-order-support.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-order-support.sql"]);
    docker(["cp", telegramStarsMigration, `${container}:/tmp/telegram-stars-payment-engine.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-stars-payment-engine.sql"]);
    docker(["cp", sepayReconciliationMigration, `${container}:/tmp/sepay-manual-reconciliation.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/sepay-manual-reconciliation.sql"]);
    docker(["cp", paymentLockSafetyMigration, `${container}:/tmp/payment-lock-safety.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/payment-lock-safety.sql"]);
    docker(["cp", v12HybridSupplierFulfillmentMigration, `${container}:/tmp/v12-hybrid-supplier-fulfillment.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/v12-hybrid-supplier-fulfillment.sql"]);
    assert.equal(psql(`select case when
      has_function_privilege('service_role','public.admin_list_product_audit()','execute')
      and not has_function_privilege('anon','public.admin_list_product_audit()','execute')
      and not has_function_privilege('authenticated','public.admin_list_product_audit()','execute')
      and has_function_privilege('service_role','public.admin_list_financial_ledger()','execute')
      and not has_function_privilege('anon','public.admin_list_financial_ledger()','execute')
      and not has_function_privilege('authenticated','public.admin_list_financial_ledger()','execute')
      then 'ok' else 'bad' end`), "ok", "audit RPC is only executable by the Worker service role");
    assert.equal(psql(`select case when
      has_column_privilege('service_role','public.web_store_products','sku','select')
      and has_column_privilege('service_role','public.web_store_products','price_vnd','select')
      and not has_column_privilege('service_role','public.web_store_products','cost_vnd','select')
      and has_column_privilege('service_role','public.web_store_settings','mode','select')
      and not has_column_privilege('service_role','public.web_store_settings','singleton','select')
      and not has_table_privilege('service_role','public.web_store_products','insert')
      and not has_table_privilege('service_role','public.web_store_orders','select')
      and has_function_privilege('service_role','public.create_web_store_order(jsonb,text,text,text,text,boolean)','execute')
      then 'ok' else 'bad' end`), "ok", "service_role has only required read columns and RPC execution, no direct table writes or order reads");
    psql(`create role storefront_admin_reader login nosuperuser nobypassrls password 'local-reader-fixture-only';
      grant connect on database postgres to storefront_admin_reader;
      grant usage on schema public to storefront_admin_reader;
      alter role storefront_admin_reader set default_transaction_read_only=on;
      grant select(id,state,amount_vnd) on public.web_store_orders to storefront_admin_reader;
      grant select(order_id,entry_type,amount_vnd) on public.web_store_financial_ledger to storefront_admin_reader;
      grant select(order_id,state,mode) on public.web_store_fulfillment_jobs to storefront_admin_reader;
      grant select(order_id) on public.web_store_review_events to storefront_admin_reader;
      create policy storefront_admin_reader_orders on public.web_store_orders for select to storefront_admin_reader using (true);
      create policy storefront_admin_reader_ledger on public.web_store_financial_ledger for select to storefront_admin_reader using (true);
      create policy storefront_admin_reader_jobs on public.web_store_fulfillment_jobs for select to storefront_admin_reader using (true);
      create policy storefront_admin_reader_reviews on public.web_store_review_events for select to storefront_admin_reader using (true);`);
    assert.equal(psql("select case when checkout_enabled=false and mode='MOCK' then 'ok' else 'bad' end from public.web_store_settings where singleton"), "ok");
    assert.equal(psql(`select case when
      has_function_privilege('service_role','public.accept_telegram_start(bigint,bigint,text)','execute')
      and has_function_privilege('service_role','public.claim_telegram_outbox()','execute')
      and has_function_privilege('service_role','public.create_hybrid_product(bigint,bigint,bigint,jsonb)','execute')
      and has_function_privilege('service_role','public.accept_telegram_catalog(bigint,bigint,text)','execute')
      and has_function_privilege('service_role','public.accept_telegram_command(bigint,bigint,text,text)','execute')
      and has_function_privilege('service_role','public.accept_telegram_product_query(bigint,bigint,text,text,text)','execute')
      and has_function_privilege('service_role','public.resolve_telegram_locale(bigint,text)','execute')
      and has_function_privilege('service_role','public.accept_telegram_language_preference(bigint,bigint,text,text)','execute')
      and not has_function_privilege('anon','public.accept_telegram_start(bigint,bigint,text)','execute')
      and not has_function_privilege('anon','public.accept_telegram_command(bigint,bigint,text,text)','execute')
      and not has_function_privilege('anon','public.accept_telegram_product_query(bigint,bigint,text,text,text)','execute')
      and not has_function_privilege('anon','public.resolve_telegram_locale(bigint,text)','execute')
      and not has_function_privilege('authenticated','public.accept_telegram_language_preference(bigint,bigint,text,text)','execute')
      and not has_function_privilege('anon','public.create_hybrid_product(bigint,bigint,bigint,jsonb)','execute')
      and not has_function_privilege('authenticated','public.claim_telegram_outbox()','execute')
      and not has_table_privilege('service_role','public.telegram_outbox','select')
      and not has_table_privilege('service_role','public.telegram_user_preferences','select')
      and (select relrowsecurity from pg_class where oid='public.telegram_user_preferences'::regclass)
      then 'ok' else 'bad' end`), "ok", "Telegram data is only reachable through service_role RPCs, without direct table access");

    const fixtureId = psql("select id::text from public.web_store_products where sku='V10-MOCK-159K'");
    assert.match(fixtureId, /^[0-9a-f-]{36}$/i, "migration seeded the deterministic mock fixture");
    psql("update public.web_store_settings set checkout_enabled=true,payment_code_prefix='TST' where singleton");
    const env = { ...serviceEnv };
    globalThis.fetch = dbFetch;

    const config = await worker.fetch(new Request("https://shop.example.invalid/api/config"), env);
    assert.equal((await config.json()).checkout_enabled, true, "Worker reads sandbox-only local DB settings");
    const catalog = await worker.fetch(new Request("https://shop.example.invalid/api/products"), env);
    const catalogBody = await catalog.json();
    assert.equal(catalog.status, 200);
    assert.equal(catalogBody.products[0].id, fixtureId);
    assert.equal(catalogBody.products[0].price_vnd, 180000);

    const accessToken = "a".repeat(64);
    const checkout = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST",
      headers: { "content-type": "application/json", "idempotency-key": "local-e2e-order-0001" },
      body: JSON.stringify({
        locale: "en",
        lines: [{ product_id: fixtureId, quantity: 1 }],
        access_token: accessToken,
        terms_version: env.STORE_TERMS_VERSION,
        terms_accepted: true,
      }),
    }), env);
    const order = await checkout.json();
    assert.equal(checkout.status, 201, JSON.stringify({ order, adapterErrors }));
    assert.equal(order.state, "pending_payment");
    assert.equal(order.payment.amount_vnd, 180000);
    assert.match(order.payment.reference, /^TST[A-F0-9]{16}$/);
    assert.match(order.payment.qr_payload, /^data:image\/png;base64,/);
    assert.equal(psql(`select count(*)::text from public.web_store_orders where id='${order.id}'::uuid and state='pending_payment'`), "1");
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${order.id}'::uuid`), "0", "checkout does not create payment or supplier ledger entries");

    await new Promise((resolveWait) => setTimeout(resolveWait, 1500));
    const event = {
      id: 910000003,
      gateway: "OCB",
      transactionDate: vietnamTime(new Date(Date.now() + 1000)),
      accountNumber: ocAccount,
      subAccount: virtualAccount,
      code: order.payment.reference,
      transferType: "in",
      transferAmount: 180000,
      referenceCode: "FAKE-LOCAL-E2E",
    };
    const raw = new TextEncoder().encode(JSON.stringify(event));
    const timestamp = String(Math.floor(Date.now() / 1000));
    const signedHeaders = {
      "x-sepay-timestamp": timestamp,
      "x-sepay-signature": await hmac(timestamp, raw),
      "content-type": "application/json",
    };
    const webhookRequest = () => new Request("https://shop.example.invalid/webhooks/sepay", {
      method: "POST", headers: signedHeaders, body: raw.slice(),
    });
    const paymentResponse = await worker.fetch(webhookRequest(), env);
    assert.equal(paymentResponse.status, 200, JSON.stringify(adapterErrors));
    assert.deepEqual(await paymentResponse.json(), { success: true }, JSON.stringify(adapterErrors));

    const duplicateResponse = await worker.fetch(webhookRequest(), env);
    assert.equal(duplicateResponse.status, 200, JSON.stringify(adapterErrors));
    assert.deepEqual(await duplicateResponse.json(), { success: true }, JSON.stringify(adapterErrors));

    // Exercise amount mismatches, late money, conflicting provider-id replays,
    // and a second payment through the same Worker→PostgreSQL RPC boundary.
    psql("update public.web_store_products set stock_on_hand=20 where id='" + fixtureId + "'");
    async function createPaymentOrder(idempotencyKey) {
      const response = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
        method: "POST",
        headers: { "content-type": "application/json", "idempotency-key": idempotencyKey },
        body: JSON.stringify({ locale: "en", lines: [{ product_id: fixtureId, quantity: 1 }], access_token: accessToken,
          terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
      }), env);
      assert.equal(response.status, 201);
      return response.json();
    }
    async function sendFakeSePayEvent(fakeEvent) {
      const eventBody = new TextEncoder().encode(JSON.stringify(fakeEvent));
      const sentAt = String(Math.floor(Date.now() / 1000));
      return worker.fetch(new Request("https://shop.example.invalid/webhooks/sepay", {
        method: "POST", headers: { "x-sepay-timestamp": sentAt, "x-sepay-signature": await hmac(sentAt, eventBody) }, body: eventBody,
      }), env);
    }
    const underpaidOrder = await createPaymentOrder("local-e2e-underpay-001");
    for (const [id, amount] of [[910000010, underpaidOrder.payment.amount_vnd - 1], [910000011, underpaidOrder.payment.amount_vnd + 1]]) {
      const response = await sendFakeSePayEvent({ id, gateway: "OCB", transactionDate: vietnamTime(new Date(Date.now() + 1000)),
        accountNumber: ocAccount, subAccount: virtualAccount, code: underpaidOrder.payment.reference,
        transferType: "in", transferAmount: amount, referenceCode: `FAKE-LOCAL-${id}` });
      assert.equal(response.status, 200, "under/overpayment is durably reviewed and acknowledged to SePay");
      assert.deepEqual(await response.json(), { success: true });
    }
    assert.equal(psql(`select state from public.web_store_orders where id='${underpaidOrder.id}'::uuid`), "pending_payment");
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${underpaidOrder.id}'::uuid`), "0", "wrong amounts do not post payment or fulfillment ledger entries");
    assert.equal(psql(`select count(*)::text from public.web_store_review_events where reason='amount_mismatch'`), "2");

    const lateOrder = await createPaymentOrder("local-e2e-late-payment-001");
    psql(`update public.web_store_payment_intents set created_at=now()-interval '1 hour', expires_at=now()-interval '10 seconds' where order_id='${lateOrder.id}'::uuid`);
    assert.equal(psql(`select (expires_at<now())::text from public.web_store_payment_intents where order_id='${lateOrder.id}'::uuid`), "true", "late-payment fixture is already expired before delivery");
    const lateResponse = await sendFakeSePayEvent({ id: 910000012, gateway: "OCB", transactionDate: vietnamTime(new Date()),
      accountNumber: ocAccount, subAccount: virtualAccount, code: lateOrder.payment.reference,
      transferType: "in", transferAmount: lateOrder.payment.amount_vnd, referenceCode: "FAKE-LOCAL-LATE" });
    assert.equal(lateResponse.status, 200);
    assert.equal(psql(`select state from public.web_store_orders where id='${lateOrder.id}'::uuid`), "expired", psql(`select json_build_object('intent',(select status from public.web_store_payment_intents where order_id='${lateOrder.id}'::uuid),'event',(select json_build_object('outcome',outcome,'reason',reason,'transaction_at',transaction_at) from public.web_store_payment_events where transaction_id=910000012))::text`));
    assert.equal(psql(`select status from public.web_store_payment_intents where order_id='${lateOrder.id}'::uuid`), "expired");
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${lateOrder.id}'::uuid`), "0", "late payment remains review-only");

    const changedReplay = await sendFakeSePayEvent({ ...event, transferAmount: event.transferAmount - 1 });
    assert.equal(changedReplay.status, 200, "changed duplicate is durably quarantined");
    assert.equal(psql("select count(*)::text from public.web_store_review_events where reason='transaction_id_payload_conflict'"), "1");
    const secondPayment = await sendFakeSePayEvent({ ...event, id: 910000013, referenceCode: "FAKE-LOCAL-SECOND" });
    assert.equal(secondPayment.status, 200);
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${order.id}'::uuid and entry_type='customer_payment'`), "1", "a second transfer never records a second sale");
    assert.equal(psql(`select count(*)::text from public.web_store_fulfillment_jobs where order_id='${order.id}'::uuid`), "1", "a second transfer never creates a second fulfillment job");
    psql("update public.web_store_products set stock_on_hand=2,stock_reserved=2 where id='" + fixtureId + "'");

    const telegramSecret = "local-telegram-secret-fixture-only";
    const telegramEnv = { ...env, TELEGRAM_WEBHOOK_SECRET: telegramSecret, TELEGRAM_BOT_TOKEN: "local-mock-telegram-token-only", TELEGRAM_ADMIN_IDS: "88001" };
    const telegramUpdate = {
      update_id: 77001,
      message: { chat: { id: 88001, type: "private" }, from: { id: 88001, language_code: "vi" }, text: "/start" },
    };
    const telegramRequest = () => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST",
      headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify(telegramUpdate),
    });
    const telegramAccepted = await worker.fetch(telegramRequest(), telegramEnv);
    assert.deepEqual(await telegramAccepted.json(), { ok: true, status: "queued" });
    const telegramReplay = await worker.fetch(telegramRequest(), telegramEnv);
    assert.deepEqual(await telegramReplay.json(), { ok: true, status: "duplicate" });
    assert.equal(psql("select count(*)::text from public.telegram_update_receipts where update_id=77001"), "1");
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id=77001"), "1");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77001"), /Mọi ứng dụng Premium/);
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77001"), /shop:featured[\s\S]*shop:cart/);

    const adminRequest = (updateId, text = "/admin") => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify({ update_id: updateId, message: { chat: { id: 88001, type: "private" }, from: { id: 88001, language_code: "vi" }, text } }),
    });
    assert.deepEqual(await (await worker.fetch(adminRequest(77016), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(adminRequest(77016), telegramEnv)).json(), { ok: true, status: "duplicate" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77016"), /LHBAppPremiumAI Shop · Admin/);
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77016"), /admin:overview[\s\S]*admin:products[\s\S]*admin:services/);
    assert.equal(psql("select case when has_function_privilege('service_role','public.accept_telegram_admin_action(bigint,bigint,bigint,text,text,uuid,text,integer)','execute') and not has_function_privilege('anon','public.accept_telegram_admin_action(bigint,bigint,bigint,text,text,uuid,text,integer)','execute') and not has_function_privilege('authenticated','public.accept_telegram_admin_action(bigint,bigint,bigint,text,text,uuid,text,integer)','execute') then 'ok' else 'bad' end"), "ok");
    psql("update public.telegram_outbox set status='sent',chat_id=null,locale=null where update_id=77016");
    const adminCallbackRequest = (updateId, actorId = 88001) => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify({ update_id: updateId, callback_query: { id: `admin-${updateId}`, from: { id: actorId }, data: "admin:products", message: { message_id: updateId, chat: { id: actorId, type: "private" } } } }),
    });
    assert.deepEqual(await (await worker.fetch(adminCallbackRequest(77017), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77017"), /admin:product:/);
    assert.deepEqual(await (await worker.fetch(adminCallbackRequest(77018, 88002), telegramEnv)).json(), { ok: true, status: "forbidden" });
    assert.equal(psql("select count(*)::text from public.telegram_update_receipts where update_id=77018"), "0", "forged non-owner callback has no database side effect");
    psql("update public.telegram_outbox set status='sent',chat_id=null,locale=null where update_id=77017");

    const catalogUpdate = {
      update_id: 77003,
      message: { chat: { id: 88001, type: "private" }, from: { id: 88001, language_code: "vi" }, text: "/products" },
    };
    const catalogRequest = () => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST",
      headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify(catalogUpdate),
    });
    const catalogAccepted = await worker.fetch(catalogRequest(), telegramEnv);
    assert.deepEqual(await catalogAccepted.json(), { ok: true, status: "queued" });
    const catalogReplay = await worker.fetch(catalogRequest(), telegramEnv);
    assert.deepEqual(await catalogReplay.json(), { ok: true, status: "duplicate" });
    assert.equal(psql("select count(*)::text from public.telegram_update_receipts where update_id=77003"), "1");
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id=77003"), "1");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77003"), /V10 Test Product[\s\S]*Hết hàng[\s\S]*180000 VND/);

    psql(`insert into public.web_store_products(sku,title,title_en,price_vnd,stock_on_hand,stock_reserved,active,source_mode,source_type,category_key,show_telegram,featured,sort_order)
      select 'TG-PAGE-'||n,'Trang thử nghiệm '||n,'Pagination fixture '||n,1000+n,8,0,true,'MOCK','LOCAL_INVENTORY','test-category',true,(n<=2),n
      from generate_series(1,7) n`);
    const pageCallback = (updateId, data) => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify({ update_id: updateId, callback_query: {
        id: `page-${updateId}`, from: { id: 88001, language_code: "vi" }, data,
        message: { message_id: updateId, chat: { id: 88001, type: "private" } },
      } }),
    });
    assert.deepEqual(await (await worker.fetch(pageCallback(77037, "shop:products"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77037"), /shop:page:products:2/);
    assert.deepEqual(await (await worker.fetch(pageCallback(77038, "shop:page:products:2"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77038"), /2\/2[\s\S]*Trang thử nghiệm/);
    assert.deepEqual(await (await worker.fetch(pageCallback(77039, "shop:featured"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77039"), /Sản phẩm nổi bật[\s\S]*Trang thử nghiệm/);
    assert.deepEqual(await (await worker.fetch(pageCallback(77040, "shop:category:test-category:2"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77040"), /Danh mục:[\s\S]*Trang thử nghiệm/);
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77040"), /shop:c:test-category:1/);

    for (const [updateId, text, locale, expected] of [
      [77004, "/admin", "vi", "Chọn nghiệp vụ đã kết nối"],
      [77005, "/language", "vi", "Chọn ngôn ngữ cửa hàng"],
      [77006, "/menu", "vi", "Chọn mục bạn cần"],
      [77007, "/search V10", "vi", "V10 Test Product"],
      [77008, "/product V10-MOCK-159K", "vi", "180000 VND"],
      [77009, "/menu", "en", "Chọn mục bạn cần"],
    ]) {
      const update = { update_id: updateId, message: { chat: { id: 88001, type: "private" }, from: { id: 88001, language_code: locale }, text } };
      const request = () => new Request("https://shop.example.invalid/webhooks/telegram", {
        method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret }, body: JSON.stringify(update),
      });
      assert.deepEqual(await (await worker.fetch(request(), telegramEnv)).json(), { ok: true, status: "queued" }, JSON.stringify(adapterErrors));
      assert.deepEqual(await (await worker.fetch(request(), telegramEnv)).json(), { ok: true, status: "duplicate" });
      const responseText = psql(`select message_text from public.telegram_outbox where update_id=${updateId}`);
      assert.match(responseText, new RegExp(expected));
      if (updateId >= 77007) assert.doesNotMatch(responseText, /159000|cost/i, "customer catalog responses omit supplier cost data");
      assert.equal(psql(`select count(*)::text from public.telegram_update_receipts where update_id=${updateId}`), "1");
    }

    const languageEnv = { ...telegramEnv, TELEGRAM_LANGUAGE_PREFERENCES_ENABLED: "1" };
    const preferenceUpdate = (updateId, text) => ({
      update_id: updateId,
      message: { chat: { id: 88001, type: "private" }, from: { id: 88001, language_code: "vi" }, text },
    });
    const preferenceRequest = (updateId, text) => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify(preferenceUpdate(updateId, text)),
    });
    assert.deepEqual(await (await worker.fetch(preferenceRequest(77011, "/language en"), languageEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(preferenceRequest(77011, "/language en"), languageEnv)).json(), { ok: true, status: "duplicate" });
    assert.equal(psql("select locale from public.telegram_user_preferences where chat_id=88001"), "en");
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id=77011"), "1", "replay does not enqueue a duplicate preference reply");
    assert.deepEqual(await rpc("resolve_telegram_locale", { p_chat_id: 88001, p_fallback_locale: "vi" }), { locale: "en" });
    assert.deepEqual(await (await worker.fetch(preferenceRequest(77012, "/menu"), languageEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77012"), /All Your Premium/);
    assert.equal(psql("select locale from public.telegram_outbox where update_id=77012"), "en", "stored language overrides Telegram language_code");
    assert.deepEqual(await (await worker.fetch(preferenceRequest(77013, "/language off"), languageEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select count(*)::text from public.telegram_user_preferences where chat_id=88001"), "0", "off removes the saved choice");
    psql("insert into public.telegram_user_preferences(chat_id,locale,updated_at,expires_at) values (88002,'en',now()-interval '181 days',now()-interval '1 day')");
    assert.deepEqual(await rpc("resolve_telegram_locale", { p_chat_id: 88002, p_fallback_locale: "vi" }), { locale: "vi" });
    assert.equal(psql("select count(*)::text from public.telegram_user_preferences where chat_id=88002"), "0", "expired choice is removed on lookup");
    psql("delete from public.telegram_outbox where update_id in (77011,77012,77013); delete from public.telegram_update_receipts where update_id in (77011,77012,77013);");
    docker(["cp", telegramLanguageRollback, `${container}:/tmp/telegram-language-preferences-rollback.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-language-preferences-rollback.sql"]);
    assert.equal(psql("select case when to_regprocedure('public.accept_telegram_language_preference(bigint,bigint,text,text)') is null and (select relrowsecurity from pg_class where oid='public.telegram_user_preferences'::regclass) then 'ok' else 'bad' end"), "ok", "rollback removes the API but retains the RLS-protected table");
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-language-preferences.sql"]);
    assert.equal(psql("select has_function_privilege('service_role','public.accept_telegram_language_preference(bigint,bigint,text,text)','execute')::text"), "true", "migration reapplies after safe rollback");

    docker(["cp", telegramAdminHelpRollback, `${container}:/tmp/telegram-admin-help-rollback.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-admin-help-rollback.sql"]);
    assert.equal(psql(`select (pg_get_functiondef('public.accept_telegram_command(bigint,bigint,text,text)'::regprocedure) like '%Admin tools are not enabled yet%')::text`), "true", "prepared rollback restores the prior static admin reply");
    docker(["cp", telegramAdminHelpMigration, `${container}:/tmp/telegram-admin-help.sql`]);
    docker(["exec", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-f", "/tmp/telegram-admin-help.sql"]);
    assert.equal(psql(`select (pg_get_functiondef('public.accept_telegram_command(bigint,bigint,text,text)'::regprocedure) like '%Admin commands require the verified owner allowlist%')::text`), "true", "migration reapplies cleanly after rollback");

    assert.equal(psql(`select case when
      has_function_privilege('service_role','public.accept_telegram_callback(bigint,bigint,text,text,uuid,text)','execute')
      and has_function_privilege('service_role','public.accept_telegram_cart_action(bigint,bigint,text,text,uuid)','execute')
      and has_function_privilege('service_role','public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text)','execute')
      and has_function_privilege('service_role','public.accept_telegram_cart_quantity(bigint,bigint,text,uuid,integer)','execute')
      and has_function_privilege('service_role','public.accept_telegram_search_text(bigint,bigint,text,text)','execute')
      and not has_function_privilege('anon','public.accept_telegram_callback(bigint,bigint,text,text,uuid,text)','execute')
      and not has_function_privilege('anon','public.accept_telegram_cart_action(bigint,bigint,text,text,uuid)','execute')
      and not has_function_privilege('anon','public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text)','execute')
      and not has_function_privilege('authenticated','public.accept_telegram_cart_quantity(bigint,bigint,text,uuid,integer)','execute')
      and not has_function_privilege('authenticated','public.accept_telegram_search_text(bigint,bigint,text,text)','execute')
      and not has_table_privilege('service_role','public.telegram_pending_actions','select')
      and not has_table_privilege('service_role','public.telegram_mock_cart_items','select')
      and (select relrowsecurity from pg_class where oid='public.telegram_mock_cart_items'::regclass)
      then 'ok' else 'bad' end`), "ok", "inline menus and pending search are limited to service RPCs");

    assert.equal(psql("select public.accept_telegram_cart_action(77901,88001,null,'view',null)->>'status'"), "invalid_update", "cart RPC rejects a null locale");
    assert.equal(psql("select public.accept_telegram_cart_action(77902,88001,'vi',null,null)->>'status'"), "invalid_update", "cart RPC rejects a null action");
    assert.equal(psql("select public.telegram_queue_product_query(77903,88001,null,'search','test')->>'status'"), "invalid_update", "product query RPC rejects a null locale");
    assert.equal(psql("select count(*)::text from public.telegram_update_receipts where update_id between 77901 and 77903"), "0", "invalid Telegram RPC arguments are not recorded as accepted updates");

    const inlineProductId = psql("select id::text from public.web_store_products where sku='V10-MOCK-159K'");
    const inlineUpdate = (updateId, data, chatId = 88001) => ({
      update_id: updateId,
      callback_query: { id: `callback-${updateId}`, from: { id: chatId, language_code: "vi" }, data,
        message: { message_id: updateId, chat: { id: chatId, type: "private" } } },
    });
    const callbackRequest = (update) => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret }, body: JSON.stringify(update),
    });
    const customerCommandRequest = (updateId, text, chatId = 88001) => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify({ update_id: updateId, message: { chat: { id: chatId, type: "private" },
        from: { id: chatId, username: "fixture_customer", first_name: "Fixture", last_name: "Customer", language_code: "vi" }, text } }),
    });
    const productsUpdate = inlineUpdate(77020, "shop:products");
    assert.deepEqual(await (await worker.fetch(callbackRequest(productsUpdate), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(callbackRequest(productsUpdate), telegramEnv)).json(), { ok: true, status: "duplicate" });
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id=77020"), "1", "callback replay does not enqueue twice");
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77020"), new RegExp(inlineProductId));

    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77021, `shop:product:${inlineProductId}`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77021"), /V10 Test Product[\s\S]*180000 VND[\s\S]*Hết hàng/);
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77021"), /shop:cart:add:/, "product detail offers an add-to-cart callback");
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77021"), /Quay lại sản phẩm/);
    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77022, "shop:search")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77022"), /shop:home/);
    assert.equal(psql("select action from public.telegram_pending_actions where chat_id=88001"), "search");
    const searchText = { update_id: 77023, message: { chat: { id: 88001, type: "private" }, from: { id: 88001, language_code: "vi" }, text: "V10 Test" } };
    const searchTextRequest = () => callbackRequest(searchText);
    assert.deepEqual(await (await worker.fetch(searchTextRequest(), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(searchTextRequest(), telegramEnv)).json(), { ok: true, status: "not_pending" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77023"), /V10 Test Product/);
    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77043, "shop:search")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select action from public.telegram_pending_actions where chat_id=88001"), "search");
    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77044, "shop:products")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select count(*)::text from public.telegram_pending_actions where chat_id=88001"), "0", "leaving search cancels its pending text capture");

    const languageCallbackResult = await (await worker.fetch(callbackRequest(inlineUpdate(77024, "shop:language:en")), telegramEnv)).json();
    assert.deepEqual(languageCallbackResult, { ok: true, status: "queued" }, JSON.stringify(adapterErrors));
    assert.equal(psql("select locale from public.telegram_user_preferences where chat_id=88001"), "en");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77024"), /Language changed to English/);
    assert.equal(psql("select locale from public.telegram_outbox where update_id=77024"), "en");
    psql("update public.telegram_user_preferences set locale='vi' where chat_id=88001");

    psql("update public.web_store_products set category_key='test-category',promo_price_vnd=170000 where sku='V10-MOCK-159K'; insert into public.web_store_categories(category_key,title_vi,title_en) values ('test-category','Danh mục thử nghiệm','Test category') on conflict(category_key) do nothing");
    const fixtureCategory = psql("select category_key from public.web_store_products where sku='V10-MOCK-159K'");
    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77045, "shop:products")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text||reply_markup::text from public.telegram_outbox where update_id=77045"), /170000/,
      "Telegram product lists use the active promotional selling price");
    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77046, `shop:product:${inlineProductId}`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77046"), /170000 VND/,
      "Telegram product detail uses the active promotional selling price");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77047, "/search V10 Test"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text||reply_markup::text from public.telegram_outbox where update_id=77047"), /170000/,
      "Telegram search results use the active promotional selling price");
    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77025, "shop:categories")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77025"), new RegExp(`shop:category:${fixtureCategory}`));
    const categoryCallback = inlineUpdate(77026, `shop:category:${fixtureCategory}`);
    assert.deepEqual(await (await worker.fetch(callbackRequest(categoryCallback), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(callbackRequest(categoryCallback), telegramEnv)).json(), { ok: true, status: "duplicate" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77026"), /V10 Test Product/);
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id=77026"), "1", "category callback replay does not enqueue twice");

    const orderCountBeforeCart = psql("select count(*)::text from public.web_store_orders");
    psql("update public.web_store_products set stock_on_hand=5,stock_reserved=0 where id='" + inlineProductId + "'");
    const cartCallback = (updateId, action, chatId = 88001) => inlineUpdate(updateId, action, chatId);
    const cartAdd = cartCallback(77027, `shop:cart:add:${inlineProductId}`);
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartAdd), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartAdd), telegramEnv)).json(), { ok: true, status: "duplicate" });
    assert.equal(psql("select quantity::text from public.telegram_mock_cart_items where chat_id=88001 and product_id='" + inlineProductId + "'"), "1", "callback replay cannot add twice");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77027"), /V10 Test Product .*×1[\s\S]*170000 VND[\s\S]*thanh toán đang tắt/i,
      "Telegram cart totals use the active promotional price");
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77027"), /shop:cart:remove:/);
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77041, `shop:cart:qty:${inlineProductId}:3`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77041, `shop:cart:qty:${inlineProductId}:3`)), telegramEnv)).json(), { ok: true, status: "duplicate" });
    assert.equal(psql("select quantity::text from public.telegram_mock_cart_items where chat_id=88001 and product_id='" + inlineProductId + "'"), "3", "absolute quantity selection is replay-safe");
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77041"), /shop:cart:qty:[0-9a-f-]+:2[\s\S]*shop:cart:qty:[0-9a-f-]+:4/);
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77042, `shop:cart:qty:${inlineProductId}:6`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select quantity::text from public.telegram_mock_cart_items where chat_id=88001 and product_id='" + inlineProductId + "'"), "3", "quantity cannot exceed available mock stock");
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77028, `shop:cart:add:${inlineProductId}`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select quantity::text from public.telegram_mock_cart_items where chat_id=88001 and product_id='" + inlineProductId + "'"), "4", "add-to-cart increments the current quantity");
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77029, "shop:cart:clear")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select count(*)::text from public.telegram_mock_cart_items where chat_id=88001"), "1", "clear screen only requests confirmation");
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77029"), /shop:cart:clear:yes[\s\S]*shop:cart:clear:no/);
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77030, "shop:cart:clear:no")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select count(*)::text from public.telegram_mock_cart_items where chat_id=88001"), "1", "cancel preserves the cart");
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77031, "shop:cart:clear:yes")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select count(*)::text from public.telegram_mock_cart_items where chat_id=88001"), "0", "confirmed clear empties cart");
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77032, `shop:cart:add:${inlineProductId}`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77033, `shop:cart:remove:${inlineProductId}`, 88002)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select quantity::text from public.telegram_mock_cart_items where chat_id=88001 and product_id='" + inlineProductId + "'"), "1", "another private chat cannot remove this cart row");
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77034, `shop:cart:remove:${inlineProductId}`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select count(*)::text from public.telegram_mock_cart_items where chat_id=88001"), "0", "remove callback deletes only the current user's item");
    assert.equal(psql("select count(*)::text from public.web_store_orders"), orderCountBeforeCart, "cart actions never create orders");
    psql("update public.web_store_products set stock_on_hand=0 where id='" + inlineProductId + "'");
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77036, `shop:cart:add:${inlineProductId}`)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77036"), /Tồn kho thử nghiệm không đủ/);
    assert.equal(psql("select count(*)::text from public.telegram_mock_cart_items where chat_id=88001"), "0", "out-of-stock add is rejected with a durable reply");

    // Telegram checkout reads the server's current price/stock, records a
    // source-tagged MOCK order, and never creates a payment or fulfillment job.
    psql("update public.web_store_products set stock_on_hand=8,stock_reserved=0,price_vnd=180000,promo_price_vnd=null,quantity_limit=10 where id='" + inlineProductId + "'");
    psql("insert into public.web_store_mock_inventory(product_id,delivery_payload,cost_vnd) select id,'MOCK:TG-ORDER:'||series::text,159000 from public.web_store_products cross join generate_series(1,8) as g(series) where id='" + inlineProductId + "'");
    psql("insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88001,'" + inlineProductId + "',2,now()+interval '1 day')");
    psql("insert into public.telegram_test_coupons(code,discount_type,discount_value,max_uses,product_ids) values('SAVE10','percent',1000,1,array['" + inlineProductId + "'::uuid])");
    psql("update public.web_store_products set price_vnd=200000,promo_price_vnd=190000 where id='" + inlineProductId + "'");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77050, "/checkout SAVE10"), telegramEnv)).json(), { ok: true, status: "queued" });
    const telegramOrderId = psql("select id::text from public.web_store_orders where channel='TELEGRAM' and telegram_chat_id=88001 order by created_at desc limit 1");
    assert.ok(telegramOrderId);
    assert.equal(psql("select amount_vnd::text||':'||discount_vnd::text||':'||state from public.web_store_orders where id='" + telegramOrderId + "'"), "342000:38000:pending_payment", "percentage coupon uses the current server promotional price, not the stale cart price");
    assert.equal(psql("select unit_price_vnd::text from public.web_store_order_items where order_id='" + telegramOrderId + "'"), "190000", "order snapshots the same promotional selling price charged to the customer");
    assert.equal(psql("select sum(quantity)::text from public.web_store_order_items where order_id='" + telegramOrderId + "'"), "2");
    assert.equal(psql("select source_type from public.web_store_order_items where order_id='" + telegramOrderId + "'"), psql("select source_type from public.web_store_products where id='" + inlineProductId + "'"), "order records its source for later routing");
    assert.equal(psql("select count(*)::text from public.web_store_payment_intents where order_id='" + telegramOrderId + "'"), "0", "MOCK Telegram order has no payment intent/QR");
    assert.equal(psql("select count(*)::text from public.web_store_fulfillment_jobs where order_id='" + telegramOrderId + "'"), "0", "no paid order means no fulfillment");
    assert.equal(psql("select stock_reserved::text from public.web_store_products where id='" + inlineProductId + "'"), "2");
    assert.equal(psql("select count(*)::text from public.telegram_mock_cart_items where chat_id=88001"), "0");
    assert.equal(psql("select telegram_user_id::text||':'||first_name||':'||username from public.telegram_customer_profiles where chat_id=88001"), "88001:Fixture:fixture_customer");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77050, "/checkout SAVE10"), telegramEnv)).json(), { ok: true, status: "duplicate" }, "same Telegram update cannot create a second order");
    assert.equal(psql("select public.telegram_order_action(77050,88004,88004,'en','orders',null,null,'unexpected',null,null)->>'status'"), "duplicate");
    assert.equal(psql("select count(*) from public.telegram_customer_profiles where chat_id=88004"), "0", "duplicate receipt cannot create a profile in another chat");
    assert.equal(psql("select public.telegram_order_action(77050,88001,88001,'en','orders',null,null,'unexpected',null,null)->>'status'"), "duplicate");
    assert.equal(psql("select username from public.telegram_customer_profiles where chat_id=88001"), "fixture_customer", "duplicate receipt cannot overwrite the original profile");

    const ordersAfterCouponCheckout = psql("select count(*)::text from public.web_store_orders where channel='TELEGRAM'");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77170, "/menu"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77170"), /shop:account/);
    const accountCallback = inlineUpdate(77171, "shop:account");
    assert.deepEqual(await (await worker.fetch(callbackRequest(accountCallback), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(callbackRequest(accountCallback), telegramEnv)).json(), { ok: true, status: "duplicate" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77171"), /Số đơn Telegram: 1$/);
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77172, "/account", 88004), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77172"), /Số đơn Telegram: 0$/);
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77173, "/support"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77173"), /https:\/\/t.me\/Lehoaibao09/);
    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77174, "shop:language:en")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77175, "/menu"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select locale from public.telegram_outbox where update_id=77175"), "en");
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77175"), /My orders.*Account/);
    psql("update public.telegram_user_preferences set locale='vi' where chat_id=88001");
    psql("update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null where update_id between 77170 and 77175");
    psql("insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88003,'" + inlineProductId + "',1,now()+interval '1 day')");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77062, "/checkout SAVE10", 88003), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77062"), /Mã giảm giá không còn hiệu lực/);
    assert.equal(psql("select count(*)::text from public.web_store_orders where channel='TELEGRAM'"), ordersAfterCouponCheckout, "coupon max-use limit prevents another order");
    psql("delete from public.telegram_mock_cart_items where chat_id=88003");
    psql("insert into public.telegram_test_coupons(code,discount_type,discount_value,max_uses,product_ids) values('NOFIT','fixed',10000,1,array[gen_random_uuid()]); insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88003,'" + inlineProductId + "',1,now()+interval '1 day')");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77063, "/checkout NOFIT", 88003), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77063"), /Mã giảm giá không áp dụng/);
    assert.equal(psql("select count(*)::text from public.web_store_orders where channel='TELEGRAM'"), ordersAfterCouponCheckout, "product allowlist prevents an ineligible coupon order");
    psql("delete from public.telegram_mock_cart_items where chat_id=88003; update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null,updated_at=now() where update_id in(77062,77063) and status='queued'");

    assert.deepEqual(await (await worker.fetch(callbackRequest(inlineUpdate(77052, `shop:order:${telegramOrderId}`, 88002)), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77052"), /Không tìm thấy đơn hàng/, "another customer cannot read order details");
    const orderSupport = (updateId, action, chatId = 88001) =>
      worker.fetch(callbackRequest(inlineUpdate(updateId, `shop:${action}:${telegramOrderId}`, chatId)), telegramEnv);
    assert.equal((await (await orderSupport(77210, "order")).json()).status, "queued");
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77210"), /Yêu cầu hỗ trợ/);
    assert.equal((await (await orderSupport(77211, "help", 88002)).json()).status, "queued");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77211"), /Không tìm thấy đơn hàng/);
    assert.equal((await (await orderSupport(77212, "warranty")).json()).status, "queued");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77212"), /Chỉ gửi yêu cầu bảo hành cho đơn đã giao/);
    assert.equal(psql("select count(*) from public.telegram_order_support_requests"), "0");
    for (const updateId of [77213, 77214]) {
      assert.equal((await (await orderSupport(updateId, "help")).json()).status, "queued");
    }
    assert.equal((await (await orderSupport(77213, "help")).json()).status, "duplicate");
    assert.equal(psql("select count(*) from public.telegram_order_support_requests where kind='support'"), "1");
    assert.equal(psql("select count(distinct message_text) from public.telegram_outbox where update_id in (77213,77214)"), "1", "repeat taps return the existing ticket ID");
    assert.equal(psql("select has_table_privilege('service_role','public.telegram_order_support_requests','SELECT')"), "f");
    assert.equal(psql("select has_function_privilege('authenticated','public.accept_telegram_order_support_request(bigint,bigint,text,uuid,text)','EXECUTE')"), "f");
    psql("update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null where update_id between 77210 and 77214");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77053, "/orders"), telegramEnv)).json(), { ok: true, status: "queued" }, JSON.stringify(adapterErrors));
    assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77053"), new RegExp(telegramOrderId), "order history links to the requesting customer's order");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77054, `/cancel_order ${telegramOrderId}`), telegramEnv)).json(), { ok: true, status: "queued" }, JSON.stringify(adapterErrors));
    assert.equal(psql("select state from public.web_store_orders where id='" + telegramOrderId + "'"), "cancelled");
    assert.equal(psql("select stock_reserved::text from public.web_store_products where id='" + inlineProductId + "'"), "0", "cancel releases its reservation");
    assert.equal(psql("select uses::text from public.telegram_test_coupons where code='SAVE10'"), "0", "cancel releases the limited-use coupon");

    psql("insert into public.telegram_test_coupons(code,discount_type,discount_value,max_uses,product_ids) values('FREE100','percent',10000,1,array['" + inlineProductId + "'::uuid]); insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88001,'" + inlineProductId + "',1,now()+interval '1 day')");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77064, "/checkout FREE100"), telegramEnv)).json(), { ok: true, status: "queued" });
    const floorDiscountOrder = psql("select id::text from public.web_store_orders where channel='TELEGRAM' and coupon_code='FREE100'");
    assert.equal(psql("select amount_vnd::text||':'||discount_vnd::text from public.web_store_orders where id='" + floorDiscountOrder + "'"), "1:189999", "100% coupon cannot reduce a positive promotional-price order total to zero");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77065, `/cancel_order ${floorDiscountOrder}`), telegramEnv)).json(), { ok: true, status: "queued" });
    psql("update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null,updated_at=now() where update_id in(77064,77065) and status='queued'");

    psql("update public.web_store_products set price_vnd=180000,promo_price_vnd=null where id='" + inlineProductId + "'");
    psql("insert into public.telegram_test_coupons(code,discount_type,discount_value,max_uses,product_ids) values('FIX50','fixed',50000,1,array['" + inlineProductId + "'::uuid])");
    psql("insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88001,'" + inlineProductId + "',1,now()+interval '1 day')");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77055, "/checkout FIX50"), telegramEnv)).json(), { ok: true, status: "queued" });
    const fixedCouponOrder = psql("select id::text from public.web_store_orders where channel='TELEGRAM' and coupon_code='FIX50'");
    assert.equal(psql("select amount_vnd::text||':'||discount_vnd::text from public.web_store_orders where id='" + fixedCouponOrder + "'"), "130000:50000", "fixed amount coupon is applied server-side");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77058, `/cancel_order ${fixedCouponOrder}`), telegramEnv)).json(), { ok: true, status: "queued" });

    const ordersBeforeInvalidCart = psql("select count(*)::text from public.web_store_orders where channel='TELEGRAM'");
    psql("update public.web_store_products set quantity_limit=1 where id='" + inlineProductId + "'; insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88001,'" + inlineProductId + "',2,now()+interval '1 day')");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77060, "/checkout"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77060"), /Giá hoặc tồn kho đã thay đổi/);
    assert.equal(psql("select count(*)::text from public.web_store_orders where channel='TELEGRAM'"), ordersBeforeInvalidCart, "checkout rejects a cart over the current product quantity limit");
    psql("delete from public.telegram_mock_cart_items where chat_id=88001 and product_id='" + inlineProductId + "'; update public.web_store_products set quantity_limit=10,stock_on_hand=0 where id='" + inlineProductId + "'; insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88001,'" + inlineProductId + "',1,now()+interval '1 day')");
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77061, "/checkout"), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77061"), /Giá hoặc tồn kho đã thay đổi/);
    assert.equal(psql("select count(*)::text from public.web_store_orders where channel='TELEGRAM'"), ordersBeforeInvalidCart, "checkout rejects stale stock and never creates an order");
    psql("delete from public.telegram_mock_cart_items where chat_id=88001 and product_id='" + inlineProductId + "'; update public.web_store_products set stock_on_hand=8 where id='" + inlineProductId + "'");
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id in(77060,77061) and status='queued'"), "2", "invalid checkout responses are queued without creating orders");
    psql("update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null,updated_at=now() where update_id in(77060,77061) and status='queued'");

    psql("insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at) values(88003,'" + inlineProductId + "',1,now()+interval '1 day')");
    const concurrentCheckout = await Promise.all([
      worker.fetch(callbackRequest(inlineUpdate(77056, "shop:checkout", 88003)), telegramEnv).then((response) => response.json()),
      worker.fetch(callbackRequest(inlineUpdate(77057, "shop:checkout", 88003)), telegramEnv).then((response) => response.json()),
    ]);
    assert.ok(concurrentCheckout.every((result) => result.status === "queued"), "concurrent checkout attempts are safely answered");
    assert.equal(psql("select count(*)::text from public.web_store_orders where channel='TELEGRAM' and telegram_chat_id=88003"), "1", "chat lock and cart clear prevent duplicate concurrent orders");
    psql("update public.web_store_orders set expires_at=now()-interval '1 minute' where channel='TELEGRAM' and telegram_chat_id=88003 and state='pending_payment'");
    psql("select public.expire_telegram_mock_orders()");
    assert.equal(psql("select state from public.web_store_orders where channel='TELEGRAM' and telegram_chat_id=88003"), "expired", "expired unpaid orders become terminal");
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id between 77050 and 77058 and status='queued'"), "8", "order and cancellation confirmations are durably queued once");
    psql("update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null,updated_at=now() where update_id between 77050 and 77058 and status='queued'");

    psql("insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,updated_at,expires_at) values (88001,'" + inlineProductId + "',1,now()-interval '8 days',now()-interval '1 day')");
    assert.deepEqual(await (await worker.fetch(callbackRequest(cartCallback(77035, "shop:cart")), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.equal(psql("select count(*)::text from public.telegram_mock_cart_items where chat_id=88001"), "0", "expired cart rows are discarded on view");

    psql("update public.telegram_outbox set created_at=now()+interval '1 day' where status='queued' and update_id<77020; update public.telegram_outbox set created_at=now()-interval '1 day' where update_id=77020");
    const markupClaim = JSON.parse(psql("select public.claim_telegram_outbox()::text"));
    assert.ok(markupClaim.reply_markup, "Telegram sender claim contains inline keyboard markup");
    psql(`select public.finish_telegram_outbox(${markupClaim.update_id},true)`);
    assert.equal(psql(`select case when chat_id is null and locale is null and reply_markup is null and status='sent' then 'ok' else 'bad' end from public.telegram_outbox where update_id=${markupClaim.update_id}`), "ok", "terminal outbox rows discard recipient and keyboard payload");
    psql("update public.telegram_outbox set created_at=now()-interval '1 minute' where status='queued' and update_id<77020");
    psql("update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null,updated_at=now() where status='queued' and update_id between 77020 and 77050");

    let telegramSends = 0;
    globalThis.fetch = async (input, options) => {
      if (String(input).includes("api.telegram.org")) {
        telegramSends += 1;
        const sent = JSON.parse(options.body);
        assert.equal(sent.chat_id, telegramSends === 9 ? 88010 : 88001);
        if (telegramSends === 1) {
          assert.match(sent.text, /LHBAppPremiumAI Shop \| Tài khoản AI & App Premium[\s\S]*Mọi ứng dụng Premium – Một nơi duy nhất[\s\S]*đang tắt/);
          assert.match(JSON.stringify(sent.reply_markup), /shop:products[\s\S]*shop:featured[\s\S]*shop:categories[\s\S]*shop:search[\s\S]*shop:cart[\s\S]*shop:language/);
        } else if (telegramSends === 2) {
          assert.match(sent.text, /V10 Test Product[\s\S]*Hết hàng[\s\S]*180000 VND/);
        } else if (telegramSends === 3) {
          assert.match(sent.text, /LHBAppPremiumAI Shop · Admin/);
          assert.match(JSON.stringify(sent.reply_markup), /admin:overview[\s\S]*admin:products[\s\S]*admin:services/);
        } else if (telegramSends === 4) {
          assert.match(sent.text, /Chọn ngôn ngữ cửa hàng/);
          assert.match(JSON.stringify(sent.reply_markup), /shop:language:vi[\s\S]*shop:language:en/);
        } else if (telegramSends === 5) {
          assert.match(sent.text, /LHBAppPremiumAI Shop \| Tài khoản AI & App Premium[\s\S]*Mọi ứng dụng Premium – Một nơi duy nhất/);
        } else if (telegramSends === 6 || telegramSends === 7) {
          assert.match(sent.text, /V10 Test Product/);
        } else if (telegramSends === 8) {
          assert.match(sent.text, /LHBAppPremiumAI Shop \| Tài khoản AI & App Premium[\s\S]*Mọi ứng dụng Premium – Một nơi duy nhất/);
        } else if (telegramSends === 9) {
          assert.match(sent.text, /Telegram ID của tài khoản này là 88010/);
          assert.equal(sent.chat_id, 88010);
        }
        return new Response(JSON.stringify({ ok: true, result: { message_id: 1 } }), { status: 200 });
      }
      return dbFetch(input, options);
    };

    const waits = [];
    await worker.scheduled({}, telegramEnv, { waitUntil: (promise) => waits.push(promise) });
    await Promise.all(waits);
    assert.equal(telegramSends, 1, "one durable greeting is sent for the accepted /start update");
    assert.equal(psql("select status from public.telegram_outbox where update_id=77001"), "sent");
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id=77001 and (chat_id is not null or locale is not null)"), "0", "terminal outbox rows drop recipient identity");
    const repeatedWaits = [];
    await worker.scheduled({}, telegramEnv, { waitUntil: (promise) => repeatedWaits.push(promise) });
    await Promise.all(repeatedWaits);
    assert.equal(telegramSends, 2, "the next scheduled run drains the one queued catalog response");
    assert.equal(psql("select status from public.telegram_outbox where update_id=77003"), "sent");
    for (const updateId of [77004, 77005, 77006, 77007, 77008, 77009]) {
      const commandWaits = [];
      await worker.scheduled({}, telegramEnv, { waitUntil: (promise) => commandWaits.push(promise) });
      await Promise.all(commandWaits);
      assert.equal(psql(`select status from public.telegram_outbox where update_id=${updateId}`), "sent");
    }
    assert.equal(telegramSends, 8, "admin/language/menu/search/detail replies are delivered once by the existing outbox");
    const identityUpdate = {
      update_id: 77010,
      message: { chat: { id: 88010, type: "private" }, from: { id: 88010, language_code: "en" }, text: "/myid" },
    };
    const identityRequest = () => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret }, body: JSON.stringify(identityUpdate),
    });
    assert.deepEqual(await (await worker.fetch(identityRequest(), telegramEnv)).json(), { ok: true, status: "queued" });
    assert.deepEqual(await (await worker.fetch(identityRequest(), telegramEnv)).json(), { ok: true, status: "duplicate" });
    assert.equal(psql("select message_text from public.telegram_outbox where update_id=77010"), "Telegram ID của tài khoản này là 88010.\nTin nhắn này chỉ gửi trong cuộc trò chuyện riêng; hãy dùng để xác minh đúng tài khoản owner.");
    assert.equal(psql("select redact_after_delivery::text from public.telegram_outbox where update_id=77010"), "true");
    const identityWaits = [];
    await worker.scheduled({}, telegramEnv, { waitUntil: (promise) => identityWaits.push(promise) });
    await Promise.all(identityWaits);
    assert.equal(psql("select status from public.telegram_outbox where update_id=77010"), "sent");
    assert.equal(psql("select message_text from public.telegram_outbox where update_id=77010"), "[redacted after delivery]");
    assert.equal(psql("select redact_after_delivery::text from public.telegram_outbox where update_id=77010"), "false");
    const noDuplicateWaits = [];
    await worker.scheduled({}, telegramEnv, { waitUntil: (promise) => noDuplicateWaits.push(promise) });
    await Promise.all(noDuplicateWaits);
    assert.equal(telegramSends, 9, "later scheduler runs do not resend completed Telegram responses");

    assert.equal(psql("select public.accept_telegram_start(77002,88002,'en')->>'status'"), "queued");
    const uncertainClaim = JSON.parse(psql("select public.claim_telegram_outbox()::text"));
    assert.equal(uncertainClaim.update_id, 77002);
    psql("update public.telegram_outbox set updated_at=now()-interval '6 minutes' where update_id=77002");
    assert.equal(psql("select public.review_stale_telegram_outbox()->>'reviewed'"), "1");
    assert.equal(psql("select status from public.telegram_outbox where update_id=77002"), "review");
    assert.equal(psql("select count(*)::text from public.telegram_outbox where update_id=77002 and (chat_id is not null or locale is not null)"), "0", "stale uncertain sends are not retained or retried");

    const orderLookup = await worker.fetch(new Request(`https://shop.example.invalid/api/orders/${order.id}`, {
      headers: { authorization: `Bearer ${accessToken}` },
    }), env);
    const delivered = await orderLookup.json();
    assert.equal(orderLookup.status, 200, JSON.stringify(adapterErrors));
    assert.equal(delivered.state, "fulfilled", JSON.stringify(adapterErrors));
    assert.match(delivered.delivery, /^MOCK:/);

    const persisted = JSON.parse(psql(`select json_build_object(
      'order_state',(select state from public.web_store_orders where id='${order.id}'::uuid),
      'payment_events',(select count(*) from public.web_store_payment_events where transaction_id=910000003 and outcome='confirmed'),
      'ledger_entries',(select count(*) from public.web_store_financial_ledger where order_id='${order.id}'::uuid),
      'customer_payment',(select amount_vnd from public.web_store_financial_ledger where order_id='${order.id}'::uuid and entry_type='customer_payment'),
      'mock_cost',(select amount_vnd from public.web_store_financial_ledger where order_id='${order.id}'::uuid and entry_type='mock_supplier_cost'),
      'job_state',(select state from public.web_store_fulfillment_jobs where order_id='${order.id}'::uuid),
      'job_attempts',(select attempts from public.web_store_fulfillment_jobs where order_id='${order.id}'::uuid),
      'delivered_inventory',(select count(*) from public.web_store_mock_inventory where delivered_order_id='${order.id}'::uuid and state='delivered'),
      'review_events',(select count(*) from public.web_store_review_events where order_id='${order.id}'::uuid)
    )::text`));
    assert.deepEqual(persisted, {
      order_state: "fulfilled",
      payment_events: 1,
      ledger_entries: 2,
      customer_payment: 180000,
      mock_cost: 159000,
      job_state: "delivered",
      job_attempts: 1,
      delivered_inventory: 1,
      review_events: 0,
    });
    assert.equal(psql("select count(*)::text from public.web_store_financial_ledger where idempotency_key like 'mock-cost:%'"), "1");

    const productBase = {
      title_vi: "Dịch vụ hỗ trợ thử nghiệm", title_en: "Mock support service",
      description_vi: "Chỉ cung cấp thông tin tối thiểu.", description_en: "Minimum necessary information only.",
      price_vnd: 25000, cost_vnd: 0, stock_on_hand: 20, quantity_limit: 1,
      category_key: "support", image_url: null, processing_window: "Trong 1 ngày",
      duration_label: "", warranty_policy: "Liên hệ owner", customer_fields: ["email", "order_note"],
      show_website: true, show_telegram: true, sort_order: 2, featured: true,
    };
    const manualProduct = { ...productBase, source_type: "MANUAL_SERVICE", sku: "MOCK-SERVICE-1", cost_vnd: 3500, active: true };
    const createdManual = rpc("create_hybrid_product", {
      p_update_id: 77100, p_chat_id: 88001, p_actor_telegram_id: 88001, p_product: manualProduct,
    });
    assert.equal(createdManual.status, "created");
    assert.equal(rpc("create_hybrid_product", {
      p_update_id: 77100, p_chat_id: 88001, p_actor_telegram_id: 88001, p_product: manualProduct,
    }).status, "duplicate", "replayed admin update does not create a second product");
    const manualProductId = createdManual.product_id;
    assert.equal(psql(`select source_type || ':' || active::text from public.web_store_products where id='${manualProductId}'::uuid`), "MANUAL_SERVICE:true");
    assert.equal(psql(`select publication_state from public.web_store_products where id='${manualProductId}'::uuid`), "published");
    assert.deepEqual(rpc("set_hybrid_product_state", {
      p_update_id: 77105, p_chat_id: 88001, p_actor_telegram_id: 88001,
      p_product_id: manualProductId, p_state: "hidden",
    }), { status: "updated", state: "hidden", active: false });
    assert.equal(psql(`select publication_state || ':' || active::text from public.web_store_products where id='${manualProductId}'::uuid`), "hidden:false");
    assert.deepEqual(rpc("set_hybrid_product_state", {
      p_update_id: 77105, p_chat_id: 88001, p_actor_telegram_id: 88001,
      p_product_id: manualProductId, p_state: "hidden",
    }), { status: "duplicate" }, "replayed state command cannot repeat the state change");
    assert.deepEqual(rpc("set_hybrid_product_state", {
      p_update_id: 77106, p_chat_id: 88001, p_actor_telegram_id: 88001,
      p_product_id: manualProductId, p_state: "published",
    }), { status: "updated", state: "published", active: true });
    assert.equal(psql(`select publication_state || ':' || active::text from public.web_store_products where id='${manualProductId}'::uuid`), "published:true");
    assert.equal(psql(`select count(*)::text from public.web_store_product_audit where product_id='${manualProductId}'::uuid and action='state_change'`), "2");
    const sharedCatalog = await worker.fetch(new Request("https://shop.example.invalid/api/products"), env);
    const sharedRows = (await sharedCatalog.json()).products;
    assert.ok(sharedRows.some((row) => row.id === manualProductId && row.source_type === "MANUAL_SERVICE"
      && row.title.vi === "Dịch vụ hỗ trợ thử nghiệm" && row.title.en === "Mock support service"
      && row.channels.website && row.channels.telegram));
    assert.equal(sharedRows.some((row) => row.customer_fields.includes("password")), false);

    const adminEnv = { ...env, TELEGRAM_BOT_TOKEN: "123456:admin-local-integration-fixture",
      TELEGRAM_ADMIN_IDS: "88001", CHECKOUT_ENABLED: "0", PAYMENT_MODE: "MOCK" };
    const adminSession = await __test.createAdminSession("88001", adminEnv);
    const adminHeaders = { cookie: `${__test.ADMIN_SESSION_COOKIE}=${adminSession.value}` };
    const adminCategory = await worker.fetch(new Request("https://shop.example.invalid/api/admin/categories", {
      method: "PUT", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json" },
      body: JSON.stringify({ category_key: "admin-fixture", title_vi: "Dịch vụ test", title_en: "Test service", sort_order: 1, active: true }),
    }), adminEnv);
    assert.equal(adminCategory.status, 200, await adminCategory.text());
    const adminCreate = await worker.fetch(new Request("https://shop.example.invalid/api/admin/products", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "6e5e3cd4-e10f-48aa-8310-7d2cfa7d83ef" },
      body: JSON.stringify({ sku: "ADMIN-CORE-MOCK-1", title: "Sản phẩm từ Admin", title_en: "Admin-created mock product",
        description: "Fixture only", description_en: "Fixture only", source_type: "MANUAL_SERVICE", category_key: "admin-fixture",
        price_vnd: 10000, promo_price_vnd: 9000, cost_vnd: 1000, direct_cost_vnd: 500, markup_percent: 13,
        manual_concurrency_limit: 2, customer_fields: ["email", "display_name"], show_website: true, show_telegram: true, featured: false }),
    }), adminEnv);
    const adminCreated = await adminCreate.json();
    assert.equal(adminCreate.status, 201, JSON.stringify(adminCreated));
    assert.equal(adminCreated.status, "created");
    assert.equal(psql(`select publication_state || ':' || direct_cost_vnd::text || ':' || promo_price_vnd::text from public.web_store_products where id='${adminCreated.id}'::uuid`), "draft:500:9000",
      "new products remain draft and persist direct cost/promotion server-side");
    assert.equal(psql(`select manual_concurrency_limit::text || ':' || customer_fields::text || ':' || stock_on_hand::text from public.web_store_products where id='${adminCreated.id}'::uuid`), '2:["email", "display_name"]:500',
      "owner manual service stores only allowlisted customer fields and a separate concurrency cap");
    const adminReplay = await worker.fetch(new Request("https://shop.example.invalid/api/admin/products", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "6e5e3cd4-e10f-48aa-8310-7d2cfa7d83ef" },
      body: JSON.stringify({ sku: "ADMIN-CORE-MOCK-1", title: "Sản phẩm từ Admin", title_en: "Admin-created mock product",
        description: "Fixture only", description_en: "Fixture only", source_type: "MANUAL_SERVICE", category_key: "admin-fixture",
        price_vnd: 10000, promo_price_vnd: 9000, cost_vnd: 1000, direct_cost_vnd: 500, markup_percent: 13,
        manual_concurrency_limit: 2, customer_fields: ["email", "display_name"], show_website: true, show_telegram: true, featured: false }),
    }), adminEnv);
    assert.equal((await adminReplay.json()).status, "replayed", "replay returns original admin mutation without duplicate product");
    assert.equal(psql("select count(*)::text from public.web_store_products where sku='ADMIN-CORE-MOCK-1'"), "1");
    const adminPublish = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/products/${adminCreated.id}/state`, {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "040d35c8-1a92-4c0e-a090-2a18352f87a1" },
      body: JSON.stringify({ state: "published" }),
    }), adminEnv);
    assert.equal((await adminPublish.json()).status, "updated");
    const publishedCatalogResponse = await worker.fetch(new Request("https://shop.example.invalid/api/products"), adminEnv);
    const publishedCatalog = (await publishedCatalogResponse.json()).products;
    const publishedAdminProduct = publishedCatalog.find((row) => row.id === adminCreated.id);
    assert.ok(publishedAdminProduct, "Admin-published product appears in the shared public catalog");
    assert.equal(publishedAdminProduct.promo_price_vnd, 9000);
    assert.equal(Object.keys(publishedAdminProduct).some((key) => /cost/i.test(key)), false, "public catalog never exposes supplier or direct costs");
    assert.equal(rpc("accept_telegram_catalog", { p_update_id: 77120, p_chat_id: 88001, p_locale: "vi" }).status, "queued");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77120"), /Sản phẩm từ Admin/,
      "Admin-published Telegram product is emitted through the Telegram customer catalog RPC");
    const adminOverview = await worker.fetch(new Request("https://shop.example.invalid/api/admin/overview", { headers: adminHeaders }), adminEnv);
    assert.equal(adminOverview.status, 200);
    assert.equal((await adminOverview.json()).checkout_enabled, false);
    const adminProductsResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/products", { headers: adminHeaders }), adminEnv);
    const adminProducts = (await adminProductsResponse.json()).products;
    assert.ok(adminProducts.some((row) => row.id === adminCreated.id && row.publication_state === "published"));
    assert.ok(adminProducts.some((row) => row.id === adminCreated.id && row.direct_cost_vnd === 500 && row.promo_price_vnd === 9000));
    const adminUpdate = await worker.fetch(new Request("https://shop.example.invalid/api/admin/products", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "6042e2c4-3ccd-4f09-9d58-a8662b98dd30" },
      body: JSON.stringify({ id: adminCreated.id, sku: "ADMIN-CORE-MOCK-1", title: "Sản phẩm cập nhật", title_en: "Updated mock product",
        description: "Fixture only", description_en: "Fixture only", source_type: "MANUAL_SERVICE", category_key: "admin-fixture",
        price_vnd: 12000, promo_price_vnd: null, cost_vnd: 1000, direct_cost_vnd: 700, markup_percent: 13,
        manual_concurrency_limit: 3, customer_fields: ["email"], show_website: false, show_telegram: true, featured: false }),
    }), adminEnv);
    assert.equal((await adminUpdate.json()).status, "updated");
    assert.equal(psql(`select manual_concurrency_limit::text || ':' || customer_fields::text from public.web_store_products where id='${adminCreated.id}'::uuid`), '3:["email"]');
    assert.equal(rpc("accept_telegram_catalog", { p_update_id: 77121, p_chat_id: 88001, p_locale: "vi" }).status, "queued");
    const editedTelegramCatalog = psql("select message_text from public.telegram_outbox where update_id=77121");
    assert.match(editedTelegramCatalog, /Sản phẩm cập nhật/);
    assert.match(editedTelegramCatalog, /12000/);
    const adminHide = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/products/${adminCreated.id}/state`, {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "734179bf-ea06-46a4-a5de-8917c2d535c1" },
      body: JSON.stringify({ state: "hidden" }),
    }), adminEnv);
    assert.equal((await adminHide.json()).status, "updated");
    assert.equal(rpc("accept_telegram_catalog", { p_update_id: 77122, p_chat_id: 88001, p_locale: "vi" }).status, "queued");
    const hiddenTelegramCatalog = psql("select message_text from public.telegram_outbox where update_id=77122");
    assert.equal(hiddenTelegramCatalog.includes("Sản phẩm cập nhật"), false, "hidden products disappear from the Telegram customer catalog");
    psql(`insert into public.web_store_products(sku,title,description,price_vnd,cost_vnd,stock_on_hand,stock_reserved,active,source_mode,source_type)
      values('ADMIN-INVENTORY-MOCK-1','Admin inventory fixture','Fixture only',1000,100,3,1,false,'MOCK','LOCAL_INVENTORY')`);
    const adminInventoryResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory", { headers: adminHeaders }), adminEnv);
    const adminInventory = (await adminInventoryResponse.json()).products;
    assert.equal(adminInventoryResponse.status, 200);
    assert.ok(adminInventory.some((row) => row.sku === "ADMIN-INVENTORY-MOCK-1" && row.stock_on_hand === 3 && row.stock_reserved === 1 && row.available_stock === 2),
      "inventory projection includes a dedicated local fixture with correct available count");
    assert.ok(adminInventory.every((row) => !Object.keys(row).some((key) => /delivery|payload|token|email/i.test(key))));
    assert.equal(adminInventory.some((row) => row.source_type), false, "inventory response exposes only count projection, not supplier mapping");
    const externalCallsBeforeBlockedSync = adapterErrors.length;
    const blockedSupplierSync = await worker.fetch(new Request("https://shop.example.invalid/api/admin/supplier/sync", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "idempotency-key": "77fa58b9-5979-4cef-9d91-3537c2b51fa7" },
    }), adminEnv);
    const blockedSyncResult = await blockedSupplierSync.json();
    assert.equal(blockedSupplierSync.status, 200);
    assert.equal(blockedSyncResult.status, "BLOCKED_WALLET_VERIFICATION");
    assert.match(blockedSyncResult.run_id, /^[0-9a-f-]{36}$/i);
    assert.equal(blockedSyncResult.supplier_mode, "MOCK");
    assert.equal(blockedSyncResult.upstream_called, false);
    assert.equal(blockedSyncResult.purchase_enabled, false);
    assert.equal(adapterErrors.length, externalCallsBeforeBlockedSync, "blocked sync never attempts an upstream network request");
    assert.equal(psql("select mode||':'||status||':'||coalesce(error_code,'') from public.web_store_supplier_sync_runs order by started_at desc limit 1"),
      "MOCK:BLOCKED_WALLET_VERIFICATION:WALLET_VERIFICATION_REQUIRED");
    const supplierFixture = [{ product_id: "qa-hitmeow-read-01", title: "QA supplier snapshot", cost_vnd: 100000, stock: 3,
      product_type: "account", promotions: [], purchase_requirements: {}, automatic_purchase_supported: true }];
    const supplierSyncKey = "8a1b5f3e-1963-4cf4-9fcb-87250aa6e986";
    const supplierSync = rpc("admin_sync_supplier_catalog", { p_request_key: supplierSyncKey, p_actor_telegram_id: 88001, p_products: supplierFixture });
    assert.equal(supplierSync.status, "synchronized");
    assert.equal(supplierSync.created_count, 1);
    const supplierSnapshotId = psql("select id::text from public.web_store_products where source_product_key='qa-hitmeow-read-01'");
    assert.equal(psql(`select publication_state||':'||active::text||':'||supplier_status||':'||price_vnd::text||':'||supplier_stock::text from public.web_store_products where id='${supplierSnapshotId}'::uuid`),
      "draft:false:active:113000:3", "supplier snapshots use 13 percent markup and never publish automatically");
    assert.equal(rpc("admin_sync_supplier_catalog", { p_request_key: supplierSyncKey, p_actor_telegram_id: 88001, p_products: supplierFixture }).status,
      "replayed", "supplier sync replay cannot duplicate products");
    const categoryPricing = rpc("admin_save_category", { p_actor_telegram_id: 88001, p_category: {
      category_key: "qa-supplier-category", title_vi: "QA Supplier", title_en: "QA Supplier", sort_order: 20,
      active: true, markup_percent: 20, markup_fixed_vnd: 500, fixed_price_vnd: null,
    } });
    assert.equal(categoryPricing.status, "saved");
    psql(`update public.web_store_products set category_key='qa-supplier-category' where id='${supplierSnapshotId}'::uuid`);
    const changedSupplierSnapshot = [{ ...supplierFixture[0], cost_vnd: 200000, stock: 2 }];
    const changedSupplierSync = rpc("admin_sync_supplier_catalog", { p_request_key: "2b730ddd-b9c9-4c52-9e8d-5d2f6902a60a",
      p_actor_telegram_id: 88001, p_products: changedSupplierSnapshot });
    assert.equal(changedSupplierSync.price_changed_count, 1);
    assert.equal(changedSupplierSync.stock_changed_count, 1);
    assert.equal(psql(`select price_vnd::text||':'||supplier_stock::text from public.web_store_products where id='${supplierSnapshotId}'::uuid`),
      "240500:2", "category markup percent and fixed VND amount apply to synchronized supplier pricing");
    assert.equal(rpc("admin_save_category", { p_actor_telegram_id: 88001, p_category: {
      category_key: "qa-supplier-category", title_vi: "QA Supplier", title_en: "QA Supplier", sort_order: 20,
      active: true, markup_percent: 20, markup_fixed_vnd: 500, fixed_price_vnd: 250000,
    } }).status, "saved");
    const fixedPriceSync = rpc("admin_sync_supplier_catalog", { p_request_key: "8b8c49fc-c1ee-42b0-8ef0-ea8ca6aa6a73",
      p_actor_telegram_id: 88001, p_products: changedSupplierSnapshot });
    assert.equal(fixedPriceSync.price_changed_count, 1);
    assert.equal(psql(`select price_vnd::text from public.web_store_products where id='${supplierSnapshotId}'::uuid`),
      "250000", "category fixed sale price overrides percentage and fixed amount markup");
    const publishSyncedSupplier = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/products/${supplierSnapshotId}/state`, {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "7aec41b8-221b-4246-b5e2-bd84caa91fd7" },
      body: JSON.stringify({ state: "published" }),
    }), adminEnv);
    assert.equal(publishSyncedSupplier.status, 200, await publishSyncedSupplier.text());
    const supplierOrderResponse = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "mock-supplier-order-01" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: supplierSnapshotId, quantity: 1 }], access_token: "6".repeat(64),
        terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
    }), env);
    const supplierOrder = await supplierOrderResponse.json();
    assert.equal(supplierOrderResponse.status, 201, JSON.stringify(supplierOrder));
    psql("insert into public.telegram_customer_profiles(chat_id,telegram_user_id,locale) values(88004,88004,'vi'),(88005,88005,'vi') on conflict(chat_id) do nothing");
    psql(`update public.web_store_orders set channel='TELEGRAM',sales_channel='TELEGRAM',telegram_chat_id=88005 where id='${supplierOrder.id}'::uuid`);
    const supplierPayment = await sendFakeSePayEvent({ id: 910000031, gateway: "OCB", transactionDate: vietnamTime(new Date(Date.now() + 1000)),
      accountNumber: ocAccount, subAccount: virtualAccount, code: supplierOrder.payment.reference,
      transferType: "in", transferAmount: supplierOrder.payment.amount_vnd, referenceCode: "LOCAL-MOCK-SUPPLIER" });
    assert.equal(supplierPayment.status, 200);
    let supplierFulfillment;
    for (let attempt = 0; attempt < 5; attempt += 1) {
      supplierFulfillment = rpc("process_web_store_fulfillment", {});
      if (supplierFulfillment.order_id === supplierOrder.id) break;
    }
    assert.deepEqual(supplierFulfillment, { status: "mock_supplier_fulfilled", order_id: supplierOrder.id,
      mock_reference: `MOCK-${supplierOrder.id.replaceAll("-", "")}`, cost_vnd: 200000 });
    assert.equal(psql(`select provider||':'||state||':'||attempts::text from public.web_store_supplier_fulfillment_jobs where order_id='${supplierOrder.id}'::uuid`),
      "MOCK:fulfilled:1", "supplier fulfillment creates one MOCK job and never issues a purchase request");
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${supplierOrder.id}'::uuid and entry_type='mock_supplier_cost' and amount_vnd=200000`), "1");
    const supplierDeliveryMessages = [];
    const fetchBeforeSupplierDelivery = globalThis.fetch;
    globalThis.fetch = async (input, options = {}) => {
      if (String(input).includes("api.telegram.org")) {
        supplierDeliveryMessages.push(JSON.parse(options.body));
        return supplierDeliveryMessages.length === 1
          ? new Response(JSON.stringify({ ok: false, error_code: 429, parameters: { retry_after: 7 } }), { status: 429 })
          : new Response(JSON.stringify({ ok: true, result: { message_id: supplierDeliveryMessages.length } }), { status: 200 });
      }
      return dbFetch(input, options);
    };
    const supplierDeliveryEnv = { ...env, PAYMENT_MODE: "MOCK", SUPPLIER_MODE: "MOCK", CHECKOUT_ENABLED: "0",
      TELEGRAM_BOT_TOKEN: "local-mock-telegram-token-only", INVENTORY_ENCRYPTION_KEY: "9b".repeat(32) };
    await __test.sendCustomerDeliveryOne(supplierDeliveryEnv);
    assert.equal(psql(`select status||':'||attempts||':'||last_error_code||':'||(next_attempt_at>now())::text from public.web_store_customer_delivery_outbox where order_id='${supplierOrder.id}'::uuid`),
      "queued:1:TELEGRAM_RATE_LIMITED:true", "Telegram 429 schedules a bounded retry instead of delivery review");
    assert.equal(psql(`select round(extract(epoch from (next_attempt_at-now())))::integer::text from public.web_store_customer_delivery_outbox where order_id='${supplierOrder.id}'::uuid`), "7",
      "429 retry follows Telegram retry_after exactly");
    psql(`update public.web_store_customer_delivery_outbox set next_attempt_at=now()-interval '1 second' where order_id='${supplierOrder.id}'::uuid`);
    await __test.sendCustomerDeliveryOne(supplierDeliveryEnv);
    await __test.sendCustomerDeliveryOne(supplierDeliveryEnv);
    globalThis.fetch = fetchBeforeSupplierDelivery;
    assert.equal(supplierDeliveryMessages.length, 2, "one explicit rate-limit rejection is retried once, then success is not duplicated");
    assert.match(supplierDeliveryMessages[0].text, /MOCK phục vụ kiểm thử/);
    assert.equal(supplierDeliveryMessages[1].text, supplierDeliveryMessages[0].text);
    assert.equal(psql(`select status from public.web_store_customer_delivery_outbox where order_id='${supplierOrder.id}'::uuid`), "sent");
    const fulfillmentAdminResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/fulfillment", { headers: adminHeaders }), adminEnv);
    const fulfillmentAdmin = await fulfillmentAdminResponse.json();
    assert.equal(fulfillmentAdminResponse.status, 200);
    const supplierJobProjection = fulfillmentAdmin.jobs.find(job => job.order_id === supplierOrder.id);
    assert.equal(supplierJobProjection.delivery_state, "sent");
    assert.equal(supplierJobProjection.delivery_attempts, 2);
    assert.equal(JSON.stringify(fulfillmentAdmin).includes("MOCK phục vụ kiểm thử"), false, "Admin fulfillment view excludes delivery payload");
    assert.equal(Object.keys(supplierJobProjection).some(key => /payload|ciphertext|token|secret/i.test(key)), false);
    psql(`update public.web_store_customer_delivery_outbox set status='sending',lease_until=now()+interval '1 minute',updated_at=now() where order_id='${supplierOrder.id}'::uuid`);
    const uncertainDeliveryResult = rpc("finish_web_store_customer_delivery_v2", {
      p_order_id: supplierOrder.id, p_outcome: "uncertain", p_error_code: "TELEGRAM_TRANSPORT_UNCERTAIN", p_retry_after_seconds: null,
    });
    assert.equal(uncertainDeliveryResult.status, "needs_review", "transport uncertainty is never auto-retried");
    assert.equal(psql(`select count(*)::text from public.web_store_owner_notifications where order_id='${supplierOrder.id}'::uuid and kind='fulfillment_review'`), "1",
      "uncertain delivery enqueues one owner reconciliation alert");
    const ownerDeliveryReviewSends = [];
    const fetchBeforeOwnerDeliveryReview = globalThis.fetch;
    globalThis.fetch = async (input, options = {}) => {
      if (String(input).includes("api.telegram.org")) {
        ownerDeliveryReviewSends.push(JSON.parse(options.body));
        return new Response(JSON.stringify({ ok: true, result: { message_id: 1 } }), { status: 200 });
      }
      return dbFetch(input, options);
    };
    await __test.sendOwnerNotificationOne({ ...telegramEnv, TELEGRAM_OWNER_CHAT_ID: "88001" });
    globalThis.fetch = fetchBeforeOwnerDeliveryReview;
    assert.equal(ownerDeliveryReviewSends.length, 1);
    assert.match(ownerDeliveryReviewSends[0].text, /Giao hàng Telegram cần owner kiểm tra/);
    assert.equal(psql(`select status from public.web_store_owner_notifications where order_id='${supplierOrder.id}'::uuid and kind='fulfillment_review'`), "sent");
    psql(`update public.web_store_customer_delivery_outbox set status='sending',attempts=3,lease_until=now()+interval '1 minute',updated_at=now() where order_id='${supplierOrder.id}'::uuid`);
    const finalDeliveryRejection = rpc("finish_web_store_customer_delivery_v2", {
      p_order_id: supplierOrder.id, p_outcome: "rejected", p_error_code: "TELEGRAM_RATE_LIMITED", p_retry_after_seconds: 7,
    });
    assert.equal(finalDeliveryRejection.status, "dead_letter", "the bounded third rate-limit rejection is terminal");
    assert.equal(psql(`select status from public.web_store_customer_delivery_outbox where order_id='${supplierOrder.id}'::uuid`), "dead_letter");
    const terminalFulfillment = rpc("admin_list_fulfillment_jobs", {}).find(job => job.order_id === supplierOrder.id);
    assert.equal(terminalFulfillment.delivery_state, "dead_letter", "Admin projection exposes safe dead-letter state");

    const inventoryKey = "9b".repeat(32);
    const createEncryptedProduct = await worker.fetch(new Request("https://shop.example.invalid/api/admin/products", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "36882cf2-ae67-4eaf-8de7-6d9de8ab3432" },
      body: JSON.stringify({ sku: "LOCAL-ENCRYPTED-1", title: "Local encrypted fixture", title_en: "Local encrypted fixture",
        description: "QA-only fixture", description_en: "QA-only fixture", source_type: "LOCAL_INVENTORY", category_key: null,
        price_vnd: 12000, promo_price_vnd: null, cost_vnd: 0, direct_cost_vnd: 0, markup_percent: 13,
        quantity_limit: 5, customer_fields: [], show_website: true, show_telegram: true, featured: false }),
    }), adminEnv);
    const encryptedProduct = await createEncryptedProduct.json();
    assert.equal(createEncryptedProduct.status, 201, JSON.stringify(encryptedProduct));
    psql(`update public.web_store_products set publication_state='published',active=true where id='${encryptedProduct.id}'::uuid`);
    const makeInventoryForm = (contents, filename, expiresAt) => {
      const form = new FormData();
      form.set("product_id", encryptedProduct.id); form.set("cost_vnd", "700"); form.set("expires_at", expiresAt);
      form.set("file", new File([contents], filename, { type: filename.endsWith(".csv") ? "text/csv" : "application/octet-stream" }));
      return form;
    };
    const lateExpiry = "2031-01-01T00:00:00.000Z", earlyExpiry = "2030-01-01T00:00:00.000Z";
    const latePreviewResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory/preview", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid" },
      body: makeInventoryForm("payload\nqa-local-late-unit\nqa-local-late-unit\n", "late.csv", lateExpiry),
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    const latePreview = await latePreviewResponse.json();
    assert.equal(latePreviewResponse.status, 200);
    assert.deepEqual({ received: latePreview.received_count, duplicates: latePreview.duplicate_in_file, imported: latePreview.will_import },
      { received: 2, duplicates: 1, imported: 1 });
    assert.equal(JSON.stringify(latePreview).includes("qa-local-late-unit"), false, "preview never returns item payloads");
    const manualInventoryValue = "qa-manual-inventory-unit";
    const manualInventoryBody = { product_id: encryptedProduct.id, cost_vnd: 900, expires_at: "2031-03-01T00:00:00.000Z",
      payloads: `${manualInventoryValue}\n${manualInventoryValue}` };
    const manualInventoryPreviewResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory/manual-preview", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json" },
      body: JSON.stringify(manualInventoryBody),
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    const manualInventoryPreview = await manualInventoryPreviewResponse.json();
    assert.equal(manualInventoryPreviewResponse.status, 200);
    assert.equal(manualInventoryPreview.duplicate_in_file, 1);
    assert.equal(JSON.stringify(manualInventoryPreview).includes(manualInventoryValue), false);
    const manualInventoryImport = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory/manual-import", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json",
        "idempotency-key": "41bc943a-53fd-49a7-92a6-14cb1ee1dd54" }, body: JSON.stringify(manualInventoryBody),
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    const manualInventoryImported = await manualInventoryImport.json();
    assert.equal(manualInventoryImport.status, 201, JSON.stringify({ result: manualInventoryImported, adapterErrors }));
    assert.equal(manualInventoryImported.imported_count, 1);
    assert.equal(JSON.stringify(manualInventoryImported).includes(manualInventoryValue), false);
    assert.equal(psql(`select count(*)::text||':'||bool_and(position('${manualInventoryValue}' in payload_ciphertext)=0)::text from public.web_store_inventory_units where product_id='${encryptedProduct.id}'::uuid and unit_cost_vnd=900`),
      "1:true", "manual inventory payload is encrypted before PostgreSQL storage");
    const lateImport = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory/import", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "idempotency-key": "ff8bcece-b455-47ec-8afd-94b77dd50c8d" },
      body: makeInventoryForm("payload\nqa-local-late-unit\nqa-local-late-unit\n", "late.csv", lateExpiry),
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    const lateImportResult = await lateImport.json();
    assert.equal(lateImport.status, 201, JSON.stringify(lateImportResult));
    assert.equal(lateImportResult.imported_count, 1);
    const earlyImport = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory/import", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "idempotency-key": "4eb28bba-5fd0-41a6-81d7-fd5aec335713" },
      body: makeInventoryForm("payload\nqa-local-earliest-unit\n", "early.csv", earlyExpiry),
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    assert.equal(earlyImport.status, 201, await earlyImport.text());
    const encryptedStored = psql(`select count(*)::text||':'||bool_and(payload_ciphertext like 'v1.%' and position('qa-local-' in payload_ciphertext)=0)::text
      from public.web_store_inventory_units where product_id='${encryptedProduct.id}'::uuid`);
    assert.equal(encryptedStored, "3:true", "PostgreSQL stores ciphertext only");
    const inventoryProjectionResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory", { headers: adminHeaders }),
      { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    const inventoryProjection = await inventoryProjectionResponse.json();
    assert.equal(inventoryProjectionResponse.status, 200);
    assert.ok(inventoryProjection.units.every(unit => !Object.keys(unit).some(key => /payload|fingerprint|token/i.test(key))));
    assert.equal(JSON.stringify(inventoryProjection).includes("qa-local-"), false, "inventory projection never returns payload or fingerprint");
    assert.ok(inventoryProjection.movements.some(movement => movement.product_id === encryptedProduct.id && movement.movement_type === "imported"),
      "Admin inventory view includes safe import movement history");
    assert.equal(Object.keys(inventoryProjection.movements[0] || {}).some(key => /payload|ciphertext|fingerprint|token/i.test(key)), false);

    const cancelInventoryToken = "8".repeat(64);
    const cancelInventoryOrderResponse = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "encrypted-local-cancel-01" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: encryptedProduct.id, quantity: 1 }], access_token: cancelInventoryToken,
        terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
    }), env);
    const cancelInventoryOrder = await cancelInventoryOrderResponse.json();
    assert.equal(cancelInventoryOrderResponse.status, 201, JSON.stringify(cancelInventoryOrder));
    assert.equal(psql(`select unit_cost_vnd::text from public.web_store_inventory_units where reservation_order_id='${cancelInventoryOrder.id}'::uuid`), "700",
      "FEFO reserves the earlier-expiring batch first");
    const cancelEncryptedResponse = await worker.fetch(new Request(`https://shop.example.invalid/api/orders/${cancelInventoryOrder.id}/cancel`, {
      method: "POST", headers: { authorization: `Bearer ${cancelInventoryToken}` },
    }), env);
    assert.deepEqual(await cancelEncryptedResponse.json(), { status: "cancelled", order_id: cancelInventoryOrder.id });
    assert.equal(psql(`select state from public.web_store_inventory_units where product_id='${encryptedProduct.id}'::uuid and expires_at=(select min(expires_at) from public.web_store_inventory_units where product_id='${encryptedProduct.id}'::uuid)`), "available",
      "cancel releases the encrypted FEFO reservation exactly once");

    const deliveryToken = "7".repeat(64);
    const deliveryOrderResponse = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "encrypted-local-delivery-01" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: encryptedProduct.id, quantity: 1 }], access_token: deliveryToken,
        terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
    }), env);
    const deliveryOrder = await deliveryOrderResponse.json();
    assert.equal(deliveryOrderResponse.status, 201, JSON.stringify(deliveryOrder));
    psql(`update public.web_store_orders set channel='TELEGRAM',sales_channel='TELEGRAM',telegram_chat_id=88004 where id='${deliveryOrder.id}'::uuid`);
    const encryptedPayment = await sendFakeSePayEvent({ id: 910000030, gateway: "OCB", transactionDate: vietnamTime(new Date(Date.now() + 1000)),
      accountNumber: ocAccount, subAccount: virtualAccount, code: deliveryOrder.payment.reference,
      transferType: "in", transferAmount: deliveryOrder.payment.amount_vnd, referenceCode: "LOCAL-ENCRYPTED-FIXTURE" });
    assert.equal(encryptedPayment.status, 200);
    assert.equal(psql(`select public.process_web_store_fulfillment()->>'order_id'`), deliveryOrder.id);
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${deliveryOrder.id}'::uuid and entry_type='mock_inventory_cost' and amount_vnd=700`), "1");
    const customerDeliveryMessages = [];
    const beforeDeliveryFetch = globalThis.fetch;
    globalThis.fetch = async (input, options = {}) => {
      if (String(input).includes("api.telegram.org")) {
        customerDeliveryMessages.push(JSON.parse(options.body));
        return new Response(JSON.stringify({ ok: true, result: { message_id: customerDeliveryMessages.length } }), { status: 200 });
      }
      return dbFetch(input, options);
    };
    const customerDeliveryEnv = { ...env, PAYMENT_MODE: "MOCK", SUPPLIER_MODE: "MOCK", CHECKOUT_ENABLED: "0",
      TELEGRAM_BOT_TOKEN: "local-mock-telegram-token-only", INVENTORY_ENCRYPTION_KEY: inventoryKey };
    await __test.sendCustomerDeliveryOne(customerDeliveryEnv);
    await __test.sendCustomerDeliveryOne(customerDeliveryEnv);
    globalThis.fetch = beforeDeliveryFetch;
    assert.equal(customerDeliveryMessages.length, 1, "encrypted local delivery is sent at most once across replay");
    assert.equal(customerDeliveryMessages[0].chat_id, 88004);
    assert.match(customerDeliveryMessages[0].text, /qa-local-earliest-unit/);
    assert.equal(psql(`select status from public.web_store_customer_delivery_outbox where order_id='${deliveryOrder.id}'::uuid`), "sent");

    const lastUnit = psql(`select id::text from public.web_store_inventory_units where product_id='${encryptedProduct.id}'::uuid and state='available' limit 1`);
    const quarantineResponse = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/inventory/units/${lastUnit}/quarantine`, {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "idempotency-key": "2d24285d-3909-42bb-b0e2-0486df3b5fd8" },
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    assert.equal((await quarantineResponse.json()).state, "quarantined");
    const restoreResponse = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/inventory/units/${lastUnit}/restore`, {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "idempotency-key": "987ff1df-9f99-467f-8698-c521c8eacaa9" },
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    assert.equal((await restoreResponse.json()).state, "available");
    psql(`update public.web_store_inventory_units set expires_at=now()-interval '1 second' where id='${lastUnit}'::uuid`);
    assert.equal(rpc("expire_local_inventory", {}).status, "expired");
    assert.equal(psql(`select state from public.web_store_inventory_units where id='${lastUnit}'::uuid`), "expired",
      "inventory expiry removes stale units from available stock");

    const concurrentProductResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/products", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "a4651523-ddc7-49d2-92b6-2ff0d6ce9575" },
      body: JSON.stringify({ sku: "LOCAL-CONCURRENT-1", title: "Concurrent local fixture", title_en: "Concurrent local fixture",
        description: "QA-only", description_en: "QA-only", source_type: "LOCAL_INVENTORY", category_key: null,
        price_vnd: 1000, promo_price_vnd: null, cost_vnd: 0, direct_cost_vnd: 0, markup_percent: 13,
        quantity_limit: 1, customer_fields: [], show_website: true, show_telegram: true, featured: false }),
    }), adminEnv);
    const concurrentProduct = await concurrentProductResponse.json();
    assert.equal(concurrentProductResponse.status, 201, JSON.stringify(concurrentProduct));
    psql(`update public.web_store_products set publication_state='published',active=true where id='${concurrentProduct.id}'::uuid`);
    const concurrentForm = new FormData();
    concurrentForm.set("product_id", concurrentProduct.id); concurrentForm.set("cost_vnd", "100");
    concurrentForm.set("expires_at", "2032-01-01T00:00:00.000Z");
    concurrentForm.set("file", new File(["payload\nqa-concurrent-last-unit\n"], "last.csv", { type: "text/csv" }));
    const concurrentImport = await worker.fetch(new Request("https://shop.example.invalid/api/admin/inventory/import", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "idempotency-key": "441a7392-2695-454e-a450-aaf0bd57ea58" },
      body: concurrentForm,
    }), { ...adminEnv, INVENTORY_ENCRYPTION_KEY: inventoryKey });
    assert.equal(concurrentImport.status, 201, await concurrentImport.text());
    const concurrentTokens = ["a".repeat(64), "b".repeat(64)];
    const concurrentKeys = ["concurrent-buyer-a-0001", "concurrent-buyer-b-0001"];
    const concurrentSql = concurrentKeys.map((key, index) => `begin; select pg_sleep(0.2); select public.create_web_store_order(
      '[{"product_id":"${concurrentProduct.id}","quantity":1}]'::jsonb,'vi','${key}','${concurrentTokens[index]}','${env.STORE_TERMS_VERSION}',true)::text; commit;`);
    const concurrentOrders = (await Promise.all(concurrentSql.map(psqlAsync))).map(JSON.parse);
    assert.deepEqual(concurrentOrders.map(order => order.status).sort(), ["created", "unavailable"],
      "two concurrent customers cannot reserve the same final encrypted inventory unit");
    const winningIndex = concurrentOrders.findIndex(order => order.status === "created");
    const winningOrder = concurrentOrders[winningIndex];
    assert.equal(psql(`select count(*)::text from public.web_store_inventory_units where product_id='${concurrentProduct.id}'::uuid and state='reserved'`), "1");
    assert.equal(psql(`select stock_on_hand::text||':'||stock_reserved::text from public.web_store_products where id='${concurrentProduct.id}'::uuid`), "1:1");
    assert.deepEqual(await (await worker.fetch(new Request(`https://shop.example.invalid/api/orders/${winningOrder.id}/cancel`, {
      method: "POST", headers: { authorization: `Bearer ${concurrentTokens[winningIndex]}` },
    }), env)).json(), { status: "cancelled", order_id: winningOrder.id });
    const adminAuditResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/audit", { headers: adminHeaders }), adminEnv);
    const adminAudit = (await adminAuditResponse.json()).entries;
    assert.equal(adminAuditResponse.status, 200);
    assert.ok(adminAudit.some((entry) => entry.product_id === adminCreated.id && entry.sku === "ADMIN-CORE-MOCK-1" && entry.action === "admin_create"));
    assert.ok(adminAudit.some((entry) => entry.product_id === adminCreated.id && entry.action === "admin_state"));
    assert.equal(adminAudit.some((entry) => Object.keys(entry).some((key) => /email|token|payload|telegram_id/i.test(key))), false,
      "audit projection excludes customer data and actor identifiers");
    psql(`insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key,metadata)
      select null,'compensation',1,'admin-ledger-fixture:'||n,jsonb_build_object('secret_marker','never-return')
      from generate_series(1,105) n`);
    const adminLedgerResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/ledger", { headers: adminHeaders }), adminEnv);
    const adminLedger = (await adminLedgerResponse.json()).entries;
    assert.equal(adminLedgerResponse.status, 200);
    assert.equal(adminLedger.length, 100, "ledger RPC exposes only the newest 100 entries");
    assert.ok(adminLedger[0].id > adminLedger.at(-1).id, "ledger entries are newest first with a stable id tiebreaker");
    assert.equal(Object.keys(adminLedger[0]).sort().join(","), "amount_vnd,amount_xtr,created_at,currency,entry_type,id,order_id");
    assert.equal(JSON.stringify(adminLedger).includes("never-return"), false, "ledger projection never returns metadata or private fixture markers");
    const sharedAdminCatalog = await worker.fetch(new Request("https://shop.example.invalid/api/products"), adminEnv);
    const publicAdminProducts = (await sharedAdminCatalog.json()).products;
    assert.equal(publicAdminProducts.some((row) => row.id === adminCreated.id), false, "hidden Admin products are absent from public catalog");
    assert.equal(psql("select count(*)::text from public.web_store_product_audit where product_id=(select id from public.web_store_products where sku='ADMIN-CORE-MOCK-1') and action in ('admin_create','admin_state')"), "3");
    assert.equal(psql("select has_table_privilege('service_role','public.web_store_admin_mutations','select')::text || ':' || has_function_privilege('anon','public.admin_save_product(uuid,bigint,jsonb)','execute')::text"), "false:false");
    const adminSupplierCreate = await worker.fetch(new Request("https://shop.example.invalid/api/admin/products", {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "86b3a30c-8a1b-4e99-81c4-3f411e3c101a" },
      body: JSON.stringify({ sku: "ADMIN-SUPPLIER-MOCK-1", title: "Supplier mapping fixture", title_en: "Supplier mapping fixture",
        source_type: "SUPPLIER_API", source_product_key: "fixture-supplier-product-1", category_key: "admin-fixture",
        cost_vnd: 159000, markup_percent: 13, price_vnd: 1, show_website: true, show_telegram: true }),
    }), adminEnv);
    const supplierMapping = await adminSupplierCreate.json();
    assert.equal(adminSupplierCreate.status, 201, JSON.stringify(supplierMapping));
    assert.equal(psql(`select price_vnd::text || ':' || publication_state from public.web_store_products where id='${supplierMapping.id}'::uuid`), "179670:draft");
    const supplierPublish = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/products/${supplierMapping.id}/state`, {
      method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "9e6cc7d0-6273-45de-92e5-932e13b77f16" },
      body: JSON.stringify({ state: "published" }),
    }), adminEnv);
    assert.equal(supplierPublish.status, 409);
    assert.deepEqual(await supplierPublish.json(), { error: "supplier_unverified" });
    assert.equal(rpc("accept_telegram_catalog", { p_update_id: 77101, p_chat_id: 88001, p_locale: "vi" }).status, "queued");
    assert.match(psql("select message_text from public.telegram_outbox where update_id=77101"), /Dịch vụ hỗ trợ thử nghiệm/);

    const draftProduct = { ...productBase, source_type: "MANUAL_SERVICE", sku: "MOCK-DRAFT-SERVICE" };
    const createdDraft = rpc("create_hybrid_product", {
      p_update_id: 77104, p_chat_id: 88001, p_actor_telegram_id: 88001, p_product: draftProduct,
    });
    assert.equal(createdDraft.status, "created");
    assert.equal(createdDraft.active, false, "owner-created products stay draft until explicitly activated");
    assert.equal(psql(`select active::text from public.web_store_products where id='${createdDraft.product_id}'::uuid`), "false");

    const supplierProduct = { ...productBase, source_type: "SUPPLIER_API", sku: "MOCK-SUPPLIER-MAP-1",
      source_product_key: "supplier-fixture-1", active: true };
    const createdSupplier = rpc("create_hybrid_product", {
      p_update_id: 77102, p_chat_id: 88001, p_actor_telegram_id: 88001, p_product: supplierProduct,
    });
    assert.equal(createdSupplier.status, "created");
    assert.equal(psql(`select active::text from public.web_store_products where id='${createdSupplier.product_id}'::uuid`), "false",
      "supplier mappings stay hidden until the supplier catalog is verified");
    assert.deepEqual(rpc("set_hybrid_product_state", {
      p_update_id: 77107, p_chat_id: 88001, p_actor_telegram_id: 88001,
      p_product_id: createdSupplier.product_id, p_state: "published",
    }), { status: "source_unverified" }, "supplier products cannot bypass the unverified source gate");
    assert.equal(psql(`select publication_state || ':' || active::text from public.web_store_products where id='${createdSupplier.product_id}'::uuid`), "draft:false");

    const localProduct = { ...productBase, source_type: "LOCAL_INVENTORY", sku: "MOCK-LOCAL-1",
      stock_on_hand: 1, cost_vnd: 1200, price_vnd: 12000, quantity_limit: 2, featured: false, active: true };
    const createdLocal = rpc("create_hybrid_product", {
      p_update_id: 77103, p_chat_id: 88001, p_actor_telegram_id: 88001, p_product: localProduct,
    });
    assert.equal(createdLocal.status, "created");
    assert.equal(psql(`select stock_on_hand::text || ':' || (select count(*)::text from public.web_store_mock_inventory where product_id='${createdLocal.product_id}'::uuid and state='available') from public.web_store_products where id='${createdLocal.product_id}'::uuid`), "1:1");
    const localAccess = "d".repeat(64);
    const localCheckout = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "hybrid-local-order-01" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: createdLocal.product_id, quantity: 1 }],
        access_token: localAccess, terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
    }), env);
    const localOrder = await localCheckout.json();
    assert.equal(localCheckout.status, 201, JSON.stringify({ localOrder, adapterErrors }));
    assert.equal(rpc("process_web_store_fulfillment", {}).status, "idle", "unpaid local stock is never allocated");

    const localEvent = {
      id: 910000005, gateway: "OCB", transactionDate: vietnamTime(new Date(Date.now() + 1000)),
      accountNumber: ocAccount, subAccount: virtualAccount, code: localOrder.payment.reference,
      transferType: "in", transferAmount: 12000, referenceCode: "FAKE-LOCAL-INVENTORY",
    };
    const localRaw = new TextEncoder().encode(JSON.stringify(localEvent));
    const localTimestamp = String(Math.floor(Date.now() / 1000));
    const localHeaders = { "x-sepay-timestamp": localTimestamp,
      "x-sepay-signature": await hmac(localTimestamp, localRaw), "content-type": "application/json" };
    const localPayment = await worker.fetch(new Request("https://shop.example.invalid/webhooks/sepay", {
      method: "POST", headers: localHeaders, body: localRaw.slice(),
    }), env);
    assert.equal(localPayment.status, 200, "local inventory needs a verified fake payment before allocation");
    assert.deepEqual(rpc("process_web_store_fulfillment", {}), {
      status: "delivered", order_id: localOrder.id, mock_item_count: 1, cost_vnd: 1200,
    });
    assert.equal(psql(`select state from public.web_store_orders where id='${localOrder.id}'::uuid`), "fulfilled");
    assert.match(psql(`select delivery_payload from public.web_store_fulfillment_jobs where order_id='${localOrder.id}'::uuid`), /MOCK:LOCAL:/);
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${localOrder.id}'::uuid and entry_type='mock_supplier_cost' and amount_vnd=1200`), "1");

    const manualAccess = "e".repeat(64);
    const manualCheckout = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "hybrid-manual-order-01" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: manualProductId, quantity: 1 }],
        access_token: manualAccess, terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
    }), env);
    const manualOrder = await manualCheckout.json();
    assert.equal(manualCheckout.status, 201, JSON.stringify({ manualOrder, adapterErrors }));
    psql("insert into public.telegram_customer_profiles(chat_id,telegram_user_id,locale) values(88003,88003,'vi') on conflict(chat_id) do update set locale='vi'");
    psql(`update public.web_store_orders set channel='TELEGRAM',telegram_chat_id=88003 where id='${manualOrder.id}'::uuid`);
    const manualEvent = {
      id: 910000004, gateway: "OCB", transactionDate: vietnamTime(new Date(Date.now() + 1000)),
      accountNumber: ocAccount, subAccount: virtualAccount, code: manualOrder.payment.reference,
      transferType: "in", transferAmount: 25000, referenceCode: "FAKE-MANUAL-MOCK",
    };
    const manualRaw = new TextEncoder().encode(JSON.stringify(manualEvent));
    const manualTimestamp = String(Math.floor(Date.now() / 1000));
    const manualHeaders = { "x-sepay-timestamp": manualTimestamp,
      "x-sepay-signature": await hmac(manualTimestamp, manualRaw), "content-type": "application/json" };
    const manualPayment = await worker.fetch(new Request("https://shop.example.invalid/webhooks/sepay", {
      method: "POST", headers: manualHeaders, body: manualRaw.slice(),
    }), env);
    assert.equal(manualPayment.status, 200, "owner work is only queued after verified fake payment");
    assert.deepEqual(rpc("process_web_store_fulfillment", {}), { status: "manual_queued", order_id: manualOrder.id });
    assert.equal(psql(`select state from public.web_store_manual_service_jobs where order_id='${manualOrder.id}'::uuid`), "waiting_owner");
    assert.equal(psql(`select state from public.web_store_fulfillment_jobs where order_id='${manualOrder.id}'::uuid`), "waiting_owner");
    assert.equal(psql(`select count(*)::text from public.web_store_owner_notifications where order_id='${manualOrder.id}'::uuid and kind='manual_service_paid'`), "1");
    assert.equal(psql(`select stock_on_hand::text || ':' || stock_reserved::text from public.web_store_products where id='${manualProductId}'::uuid`), "20:0",
      "manual service catalog capacity is not consumed as stock");
    assert.equal(psql(`select count(*)::text from public.web_store_customer_service_notifications where order_id='${manualOrder.id}'::uuid and state='waiting_owner'`), "1",
      "verified Telegram service order queues one customer status notice");

    const ownerSends = [];
    globalThis.fetch = async (input, options = {}) => {
      if (String(input).includes("api.telegram.org")) {
        ownerSends.push(JSON.parse(options.body));
        return new Response(JSON.stringify({ ok: true, result: { message_id: ownerSends.length } }), { status: 200 });
      }
      return dbFetch(input, options);
    };
    await __test.sendOwnerNotificationOne({ ...telegramEnv, TELEGRAM_OWNER_CHAT_ID: "88001" });
    await __test.sendOwnerNotificationOne({ ...telegramEnv, TELEGRAM_OWNER_CHAT_ID: "88001" });
    assert.equal(ownerSends.length, 1, "an owner notification is sent no more than once");
    assert.equal(ownerSends[0].chat_id, 88001);
    assert.match(ownerSends[0].text, /Dịch vụ hỗ trợ thử nghiệm/);
    assert.equal(ownerSends[0].reply_markup.inline_keyboard.flat().length, 5, "owner notification provides accept, progress, info, complete and reject buttons");
    assert.equal(JSON.stringify(ownerSends[0]).includes("customer@example"), false, "owner notification does not expose customer contact data");
    assert.equal(psql(`select status from public.web_store_owner_notifications where order_id='${manualOrder.id}'::uuid`), "sent");
    const customerSends = [];
    const sendCustomerNotice = async () => {
      globalThis.fetch = async (input, options = {}) => {
        if (String(input).includes("api.telegram.org")) {
          customerSends.push(JSON.parse(options.body));
          return new Response(JSON.stringify({ ok: true, result: { message_id: customerSends.length } }), { status: 200 });
        }
        return dbFetch(input, options);
      };
      await __test.sendCustomerServiceNotificationOne({ ...telegramEnv, TELEGRAM_BOT_TOKEN: "customer-notice-fixture" });
      globalThis.fetch = dbFetch;
    };
    await sendCustomerNotice();
    await sendCustomerNotice();
    assert.equal(customerSends.length, 1, "initial status notification is at-most-once");
    assert.equal(customerSends[0].chat_id, 88003);
    assert.match(customerSends[0].text, /chờ owner tiếp nhận/);
    assert.match(customerSends[0].text, /Không gửi mật khẩu, OTP/);
    globalThis.fetch = dbFetch;

    const manualQueueResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/manual-services", {
      headers: { cookie: `${__test.ADMIN_SESSION_COOKIE}=${adminSession.value}` },
    }), adminEnv);
    assert.equal(manualQueueResponse.status, 200);
    const manualQueue = await manualQueueResponse.json();
    assert.ok(manualQueue.jobs.some((job) => job.order_id === manualOrder.id));
    assert.equal(JSON.stringify(manualQueue).includes(manualAccess), false, "owner queue must not expose order access tokens");
    assert.equal(JSON.stringify(manualQueue).includes("customer@example.test"), false, "owner queue must not expose customer PII values");
    const stateHeaders = { cookie: `${__test.ADMIN_SESSION_COOKIE}=${adminSession.value}`, origin: "https://shop.example.invalid", "content-type": "application/json" };
    psql(`update public.web_store_products set manual_concurrency_limit=1 where id='${manualProductId}'::uuid`);
    const competitorCheckout = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "manual-capacity-competitor-01" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: manualProductId, quantity: 1 }],
        access_token: "f".repeat(64), terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
    }), env);
    const competitorOrder = await competitorCheckout.json();
    assert.equal(competitorCheckout.status, 201);
    psql(`update public.web_store_orders set state='paid' where id='${competitorOrder.id}'::uuid`);
    psql(`insert into public.web_store_manual_service_jobs(order_id,state) values('${competitorOrder.id}'::uuid,'processing')`);
    const stateRequest = (key,state,note="") => worker.fetch(new Request(`https://shop.example.invalid/api/admin/manual-services/${manualOrder.id}/state`, {
      method: "POST", headers: { ...stateHeaders, "idempotency-key": key }, body: JSON.stringify({ state, note }),
    }), adminEnv);
    const capacityProbe = JSON.parse(psql(`select public.admin_set_manual_service_state_v2('dc83caa7-1457-494a-95f5-022e8af5730a'::uuid,88001,'${manualOrder.id}'::uuid,'accepted','')::text`));
    assert.equal(capacityProbe.status, "capacity_full", "database enforces the per-service cap transactionally");
    const capacityResponse = await stateRequest("4f01b665-ea8f-4d6c-8524-4fc6f5964978","accepted");
    assert.equal(capacityResponse.status, 409,
      `owner cannot exceed the configured concurrent-service cap through the Worker; body=${await capacityResponse.text()}; adapter=${JSON.stringify(adapterErrors)}`);
    psql(`update public.web_store_manual_service_jobs set state='completed' where order_id='${competitorOrder.id}'::uuid`);
    assert.equal((await stateRequest("4f01b665-ea8f-4d6c-8524-4fc6f5964978","accepted","Owner accepted.")).status, 200);
    assert.equal((await stateRequest("4f01b665-ea8f-4d6c-8524-4fc6f5964978","accepted","Owner accepted.")).status, 200, "replayed owner action is safe");
    const conflictingReplay = await stateRequest("4f01b665-ea8f-4d6c-8524-4fc6f5964978","rejected","Owner declined after review.");
    assert.equal(conflictingReplay.status, 409, "same idempotency key cannot change the action");
    assert.equal((await stateRequest("e93ddf7a-015e-4f45-9a72-87d1e74d4f42","processing")).status, 200);
    assert.equal((await stateRequest("e93ddf7a-015e-4f45-9a72-87d1e74d4f43","awaiting_customer","Vui lòng gửi email liên hệ hỗ trợ.")).status, 200);
    await sendCustomerNotice();
    await sendCustomerNotice();
    await sendCustomerNotice();
    assert.equal(customerSends.length, 4, "each accepted/progress/request status change produces one customer notice");
    assert.match(customerSends[3].text,/chờ bạn phản hồi/);
    assert.equal((await stateRequest("e93ddf7a-015e-4f45-9a72-87d1e74d4f44","processing")).status, 200);
    assert.equal((await stateRequest("5c26efbd-6724-4f23-a478-9ad277a47d7c","completed","Mock service completed.")).status, 200);
    assert.equal(psql(`select j.state || ':' || o.state || ':' || f.state from public.web_store_manual_service_jobs j join public.web_store_orders o on o.id=j.order_id join public.web_store_fulfillment_jobs f on f.order_id=j.order_id where j.order_id='${manualOrder.id}'::uuid`), "completed:manual_completed:manual_completed");
    assert.equal(psql(`select count(*)::text||':'||coalesce(sum(amount_vnd),0)::text from public.web_store_financial_ledger where order_id='${manualOrder.id}'::uuid and entry_type='mock_manual_service_cost'`),
      "1:3500", "manual-service completion records its mock cost exactly once");
    assert.equal((await stateRequest("7dc41776-b857-448c-9016-e27cb670023a","refund_requested","Customer asked owner to review a refund.")).status, 200);
    assert.equal((await stateRequest("7dc41776-b857-448c-9016-e27cb670023b","refund_approved","Owner approved; external refund remains manual.")).status, 200);
    assert.equal(psql(`select j.state || ':' || o.state from public.web_store_manual_service_jobs j join public.web_store_orders o on o.id=j.order_id where j.order_id='${manualOrder.id}'::uuid`), "refund_approved:review",
      "owner refund approval is recorded without attempting a real refund");
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${manualOrder.id}'::uuid and entry_type='refund'`), "0", "owner completion does not issue a refund or mutate the ledger");
    assert.equal(psql(`select has_function_privilege('anon','public.admin_set_manual_service_state_v2(uuid,bigint,uuid,text,text)','execute')::text || ':' || has_function_privilege('authenticated','public.admin_set_manual_service_state_v2(uuid,bigint,uuid,text,text)','execute')::text`), "false:false");

    assert.equal(psql(`select state from public.web_store_orders where id='${localOrder.id}'::uuid`), "fulfilled");

    // Phase 02 fixture: all synthetic invoice and payment updates stay inside
    // this disposable PostgreSQL instance; no Bot API invoice is created.
    psql(`update public.web_store_products set stock_on_hand=10,stock_reserved=0,manual_concurrency_limit=5 where id='${createdLocal.product_id}'::uuid;
      insert into public.web_store_mock_inventory(product_id,delivery_payload,cost_vnd)
        select '${createdLocal.product_id}'::uuid,'MOCK:V12-PAYMENT:'||series::text,1200 from generate_series(1,10) series`);
    const starsPriceSave = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/stars/prices/${createdLocal.product_id}`, {
      method: "PUT", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json",
        "idempotency-key": "d8e08747-e98b-4ed9-9f05-09223a75c031" },
      body: JSON.stringify({ amount_stars: 37 }),
    }), adminEnv);
    assert.equal(starsPriceSave.status, 200, await starsPriceSave.text());
    assert.equal(psql(`select amount_stars::text from public.telegram_stars_product_prices where product_id='${createdLocal.product_id}'::uuid`), "37",
      "owner price is an explicit integer XTR and is never derived from VND");
    const starsPriceList = await worker.fetch(new Request("https://shop.example.invalid/api/admin/stars/prices", { headers: adminHeaders }), adminEnv);
    assert.equal(starsPriceList.status, 200);
    assert.ok((await starsPriceList.json()).products.some(item => item.product_id === createdLocal.product_id && item.amount_stars === 37));

    psql(`insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,expires_at)
      values(88100,'${createdLocal.product_id}'::uuid,1,now()+interval '1 day')`);
    assert.deepEqual(await (await worker.fetch(customerCommandRequest(77290, "/checkout", 88100), telegramEnv)).json(), { ok: true, status: "queued" });
    const starsOrderId = psql("select id::text from public.web_store_orders where channel='TELEGRAM' and telegram_chat_id=88100 order by created_at desc limit 1");
    assert.match(starsOrderId, /^[0-9a-f-]{36}$/i);
    const starsOrderCallback = (updateId) => callbackRequest(inlineUpdate(updateId, `shop:stars:${starsOrderId}`, 88100));
    const starsCalls = [];
    const previousStarsFetch = globalThis.fetch;
    const postStarsUpdate = update => new Request("https://shop.example.invalid/webhooks/telegram", {
      method: "POST", headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret },
      body: JSON.stringify(update),
    });
    globalThis.fetch = async (input, options = {}) => {
      const target = String(input);
      if (target.includes("api.telegram.org")) {
        const body = options.body ? JSON.parse(options.body) : {};
        starsCalls.push({ method: target.split("/").at(-1), body });
        return new Response(JSON.stringify({ ok: true, result: target.endsWith("/answerPreCheckoutQuery") ? true : { message_id: starsCalls.length } }), { status: 200 });
      }
      return dbFetch(input, options);
    };
    try {
      const disabledStarsInvoice = await worker.fetch(starsOrderCallback(77291), { ...telegramEnv, CHECKOUT_ENABLED: "0", TELEGRAM_STARS_ENABLED: "0" });
      assert.deepEqual(await disabledStarsInvoice.json(), { ok: true, status: "rejected_disabled" }, "no invoice is sent with checkout locked");
      assert.equal(starsCalls.some(call => call.method === "sendInvoice"), false);
      psql("update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null,updated_at=now() where update_id=77291 and status='queued'");
      const starsEnabledEnv = { ...telegramEnv, PAYMENT_MODE: "SANDBOX", SUPPLIER_MODE: "MOCK", CHECKOUT_ENABLED: "1", TELEGRAM_STARS_ENABLED: "1" };
      const invoiceResponse = await worker.fetch(starsOrderCallback(77292), starsEnabledEnv);
      assert.deepEqual(await invoiceResponse.json(), { ok: true, status: "sent" });
      const sentInvoice = starsCalls.find(call => call.method === "sendInvoice");
      assert.ok(sentInvoice);
      assert.equal(sentInvoice.body.currency, "XTR");
      assert.equal(sentInvoice.body.provider_token, "");
      assert.deepEqual(sentInvoice.body.prices, [{ label: "Order", amount: 37 }]);
      assert.equal(sentInvoice.body.payload, psql(`select invoice_payload from public.telegram_stars_payment_intents where order_id='${starsOrderId}'::uuid`));
      assert.equal(psql(`select invoice_delivery_state from public.telegram_stars_payment_intents where order_id='${starsOrderId}'::uuid`), "sent");

      const starsPayload = sentInvoice.body.payload;
      const rejectBadPayload = await worker.fetch(postStarsUpdate({ update_id: 77293, pre_checkout_query: {
        id: "local-stars-wrong-payload", from: { id: 88100, language_code: "vi" }, currency: "XTR", total_amount: 37, invoice_payload: "unknown-payload-fixture",
      } }), starsEnabledEnv);
      assert.deepEqual(await rejectBadPayload.json(), { ok: true, status: "unknown_invoice" });
      const rejectBadAmount = await worker.fetch(postStarsUpdate({ update_id: 77294, pre_checkout_query: {
        id: "local-stars-wrong-amount", from: { id: 88100, language_code: "vi" }, currency: "XTR", total_amount: 36, invoice_payload: starsPayload,
      } }), starsEnabledEnv);
      assert.deepEqual(await rejectBadAmount.json(), { ok: true, status: "wrong_amount" });
      assert.equal(starsCalls.at(-1).method, "answerPreCheckoutQuery");
      assert.equal(starsCalls.at(-1).body.ok, false);
      const rejectBadCurrency = await worker.fetch(postStarsUpdate({ update_id: 772941, pre_checkout_query: {
        id: "local-stars-wrong-currency", from: { id: 88100, language_code: "vi" }, currency: "USD", total_amount: 37, invoice_payload: starsPayload,
      } }), starsEnabledEnv);
      assert.deepEqual(await rejectBadCurrency.json(), { ok: true, status: "wrong_currency" });
      assert.equal(starsCalls.at(-1).method, "answerPreCheckoutQuery");
      assert.equal(starsCalls.at(-1).body.ok, false);
      const approvePreCheckout = await worker.fetch(postStarsUpdate({ update_id: 77295, pre_checkout_query: {
        id: "local-stars-approved-query", from: { id: 88100, language_code: "vi" }, currency: "XTR", total_amount: 37, invoice_payload: starsPayload,
      } }), starsEnabledEnv);
      assert.deepEqual(await approvePreCheckout.json(), { ok: true, status: "approved" });
      const rejectWrongOwner = await worker.fetch(postStarsUpdate({ update_id: 77296, pre_checkout_query: {
        id: "local-stars-wrong-owner", from: { id: 88101, language_code: "vi" }, currency: "XTR", total_amount: 37, invoice_payload: starsPayload,
      } }), starsEnabledEnv);
      assert.deepEqual(await rejectWrongOwner.json(), { ok: true, status: "wrong_owner" });

      const postInvoiceMessageDate = Number(psql(`select (ceil(extract(epoch from created_at))+1)::bigint::text
        from public.telegram_stars_payment_intents where invoice_payload='${starsPayload}'`));
      const successfulPayment = { update_id: 77297, message: { date: postInvoiceMessageDate,
        chat: { id: 88100, type: "private" }, from: { id: 88100 }, successful_payment: {
          invoice_payload: starsPayload, telegram_payment_charge_id: "local-stars-charge-77296", currency: "XTR", total_amount: 37,
        } } };
      psql("update public.web_store_settings set checkout_enabled=false where singleton");
      const lockedStarsEnv = { ...starsEnabledEnv, PAYMENT_MODE: "MOCK", CHECKOUT_ENABLED: "0", TELEGRAM_STARS_ENABLED: "0" };
      psql(`create function public.reject_stars_ledger_fixture() returns trigger language plpgsql as $$ begin
        if new.currency='XTR' and new.order_id='${starsOrderId}'::uuid then raise exception 'disposable rollback fixture'; end if;
        return new; end $$;
        create trigger reject_stars_ledger_fixture before insert on public.web_store_financial_ledger
        for each row execute function public.reject_stars_ledger_fixture()`);
      const rolledBackPayment = await worker.fetch(postStarsUpdate(successfulPayment), lockedStarsEnv);
      assert.equal(rolledBackPayment.status, 503, "a ledger failure rolls back and causes Telegram to retry the payment update");
      assert.equal(psql(`select state from public.web_store_orders where id='${starsOrderId}'::uuid`), "pending_payment");
      assert.equal(psql(`select status from public.telegram_stars_payment_intents where order_id='${starsOrderId}'::uuid`), "approved");
      assert.equal(psql(`select count(*)::text from public.telegram_stars_payment_events where telegram_payment_charge_id='local-stars-charge-77296'`), "0");
      assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${starsOrderId}'::uuid and currency='XTR'`), "0");
      psql("drop trigger reject_stars_ledger_fixture on public.web_store_financial_ledger; drop function public.reject_stars_ledger_fixture()");
      const concurrentPayments = await Promise.all([
        worker.fetch(postStarsUpdate(successfulPayment), lockedStarsEnv),
        worker.fetch(postStarsUpdate({ ...successfulPayment, update_id: 77301 }), lockedStarsEnv),
      ]);
      psql("update public.web_store_settings set checkout_enabled=true where singleton");
      const concurrentStatuses = await Promise.all(concurrentPayments.map(async response => ({ status: response.status, body: await response.json() })));
      assert.deepEqual(concurrentStatuses.map(result => result.body.status).sort(), ["conflicting_duplicate", "paid"],
        "concurrent updates for one charge serialize into one payment and one durable review, never a unique-constraint 503");
      assert.ok(concurrentStatuses.every(result => result.status === 200));
      assert.deepEqual(await (await worker.fetch(postStarsUpdate(successfulPayment), lockedStarsEnv)).json(), { ok: true, status: "duplicate_update" });
      assert.deepEqual(await (await worker.fetch(postStarsUpdate({ ...successfulPayment, update_id: 77300 }), lockedStarsEnv)).json(), { ok: true, status: "conflicting_duplicate" });
      assert.equal(psql(`select outcome||':'||currency||':'||amount::text from public.telegram_stars_payment_events where telegram_payment_charge_id='local-stars-charge-77296'`), "paid:XTR:37");
      assert.equal(psql("select count(*)::text from public.telegram_stars_payment_reviews where telegram_payment_charge_id='local-stars-charge-77296'"), "2");
      assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${starsOrderId}'::uuid and currency='XTR' and amount_xtr=37 and amount_vnd is null`), "1");
      assert.equal(psql(`select count(*)::text from public.telegram_stars_owner_notifications n join public.telegram_stars_payment_events e on e.id=n.payment_event_id where e.telegram_payment_charge_id='local-stars-charge-77296' and n.status='queued'`), "1");
      assert.equal(psql(`select count(*)::text from public.web_store_fulfillment_jobs where order_id='${starsOrderId}'::uuid and state='pending' and mode='MOCK'`), "1");

      const starsHistory = await worker.fetch(customerCommandRequest(77298, "/paysupport", 88100), lockedStarsEnv);
      assert.deepEqual(await starsHistory.json(), { ok: true, status: "queued" });
      const starsPaymentId = psql(`select id::text from public.telegram_stars_payment_events where telegram_payment_charge_id='local-stars-charge-77296'`);
      assert.match(psql("select reply_markup::text from public.telegram_outbox where update_id=77298"), new RegExp(`shop:stars:refund:${starsPaymentId}`));
      const starsRefundCallback = await worker.fetch(callbackRequest(inlineUpdate(77299, `shop:stars:refund:${starsPaymentId}`, 88100)), lockedStarsEnv);
      assert.deepEqual(await starsRefundCallback.json(), { ok: true, status: "queued" });
      const starsRefundId = psql(`select id::text from public.telegram_stars_refund_requests where payment_event_id='${starsPaymentId}'::uuid`);
      const refundListResponse = await worker.fetch(new Request("https://shop.example.invalid/api/admin/stars/refunds", { headers: adminHeaders }), adminEnv);
      assert.equal(refundListResponse.status, 200);
      assert.ok((await refundListResponse.json()).requests.some(item => item.id === starsRefundId && item.state === "requested"));
      const refundReview = await worker.fetch(new Request(`https://shop.example.invalid/api/admin/stars/refunds/${starsRefundId}/review`, {
        method: "POST", headers: { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json",
          "idempotency-key": "f15b8ea1-b5f9-4e25-ae1c-66fd485e27bb" },
        body: JSON.stringify({ decision: "approve", note: "Disposable local integration fixture; do not issue provider refund." }),
      }), adminEnv);
      assert.deepEqual(await refundReview.json(), { status: "approved", request_id: starsRefundId, refund_status: "provider_disabled" });
      assert.equal(psql(`select state from public.telegram_stars_refund_requests where id='${starsRefundId}'::uuid`), "approved");
      assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${starsOrderId}'::uuid and entry_type='refund'`), "0",
        "an owner approval with the provider gate off never simulates a Stars refund ledger entry");
      psql("update public.web_store_settings set checkout_enabled=false where singleton");
      psql(`update public.telegram_stars_refund_requests set state='needs_review' where id='${starsRefundId}'::uuid`);
      const starsRefundList = await worker.fetch(new Request("https://shop.example.invalid/api/admin/stars/refunds", { headers: adminHeaders }), adminEnv);
      const starsRefundListBody = await starsRefundList.json();
      assert.equal(starsRefundListBody.can_reconcile, true, "MOCK/checkout-off owner can reconcile an uncertain provider outcome");
      assert.ok(starsRefundListBody.requests.some(item => item.id === starsRefundId && item.state === "needs_review"));
      const starsRefundReconcilePath = `https://shop.example.invalid/api/admin/stars/refunds/${starsRefundId}/reconcile`;
      const unresolvedKey = "ef9a99b7-345d-4ed8-89dc-a1fbe1d9b924";
      const unresolvedHeaders = { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": unresolvedKey };
      const unresolvedResponse = await worker.fetch(new Request(starsRefundReconcilePath, { method: "POST", headers: unresolvedHeaders,
        body: JSON.stringify({ decision: "unresolved", note: "Disposable local fixture remains uncertain; do not call provider." }) }), adminEnv);
      assert.deepEqual(await unresolvedResponse.json(), { status: "needs_review", request_id: starsRefundId });
      assert.deepEqual(await (await worker.fetch(new Request(starsRefundReconcilePath, { method: "POST", headers: unresolvedHeaders,
        body: JSON.stringify({ decision: "unresolved", note: "Disposable local fixture remains uncertain; do not call provider." }) }), adminEnv)).json(),
        { status: "needs_review", request_id: starsRefundId }, "refund reconciliation is idempotent");
      const confirmedHeaders = { ...unresolvedHeaders, "idempotency-key": "eea11455-fd82-4b44-9aa9-b80fca9a9e65" };
      const confirmedRefund = await worker.fetch(new Request(starsRefundReconcilePath, { method: "POST", headers: confirmedHeaders,
        body: JSON.stringify({ decision: "confirmed_refunded", note: "Isolated fixture: owner attests an external Stars refund for reconciliation behavior only." }) }), adminEnv);
      assert.deepEqual(await confirmedRefund.json(), { status: "refunded", request_id: starsRefundId });
      assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${starsOrderId}'::uuid and entry_type='refund' and currency='XTR'`), "1",
        "refund ledger is recorded once only after an explicit reconciliation decision");
      assert.equal(psql(`select action||':'||note from public.telegram_stars_refund_audit where request_id='${starsRefundId}'::uuid order by id desc limit 1`),
        "refunded:Isolated fixture: owner attests an external Stars refund for reconciliation behavior only.");
      psql("update public.web_store_settings set checkout_enabled=true where singleton");

      let starsOwnerSends = 0;
      const ownerNotifyFetch = globalThis.fetch;
      globalThis.fetch = async (input, options = {}) => {
        if (String(input).includes("api.telegram.org")) { starsOwnerSends += 1; return new Response(JSON.stringify({ ok: true, result: { message_id: starsOwnerSends } }), { status: 200 }); }
        return dbFetch(input, options);
      };
      await __test.sendTelegramStarsOwnerNotificationOne({ ...starsEnabledEnv, TELEGRAM_OWNER_CHAT_ID: "88001" });
      await __test.sendTelegramStarsOwnerNotificationOne({ ...starsEnabledEnv, TELEGRAM_OWNER_CHAT_ID: "88001" });
      globalThis.fetch = ownerNotifyFetch;
      assert.equal(starsOwnerSends, 1, "Stars payment creates one owner notification and uncertain notifications are not resent");
      assert.equal(psql(`select n.status from public.telegram_stars_owner_notifications n join public.telegram_stars_payment_events e on e.id=n.payment_event_id where e.telegram_payment_charge_id='local-stars-charge-77296'`), "sent");
      assert.equal(psql("select public.process_web_store_fulfillment()->>'status'"), "delivered", "paid local inventory goes through the existing MOCK fulfillment job");
      assert.equal(psql(`select state from public.web_store_orders where id='${starsOrderId}'::uuid`), "fulfilled");
      assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${starsOrderId}'::uuid and entry_type='customer_payment' and currency='XTR' and amount_xtr=37`), "1");
    } finally { globalThis.fetch = previousStarsFetch; }

    // Manual SePay matching is restricted to a verified, exact-value unknown
    // reference, and only exposed by the disposable fixture when SANDBOX is on.
    const reconLocalProduct = { ...productBase, source_type: "LOCAL_INVENTORY", sku: "MOCK-RECON-LOCAL-1",
      stock_on_hand: 1, cost_vnd: 900, price_vnd: 12500, quantity_limit: 1, featured: false, active: true };
    const createdReconLocal = rpc("create_hybrid_product", {
      p_update_id: 77108, p_chat_id: 88001, p_actor_telegram_id: 88001, p_product: reconLocalProduct,
    });
    assert.equal(createdReconLocal.status, "created");
    const reconWebCheckout = await worker.fetch(new Request("https://shop.example.invalid/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "local-v12-reconcile-order-01" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: createdReconLocal.product_id, quantity: 1 }], access_token: "9".repeat(64),
        terms_version: env.STORE_TERMS_VERSION, terms_accepted: true }),
    }), env);
    const reconOrder = await reconWebCheckout.json();
    assert.equal(reconWebCheckout.status, 201);
    const unknownCode = reconOrder.payment.reference === "TSTFFFFFFFFFFFFFFFF" ? "TST0000000000000001" : "TSTFFFFFFFFFFFFFFFF";
    const unknownReferenceResponse = await sendFakeSePayEvent({ id: 910000020, gateway: "OCB", transactionDate: vietnamTime(new Date(Date.now() + 1000)),
      accountNumber: ocAccount, subAccount: virtualAccount, code: unknownCode, transferType: "in", transferAmount: reconOrder.payment.amount_vnd,
      referenceCode: "LOCAL-V12-UNKNOWN-REFERENCE" });
    assert.equal(unknownReferenceResponse.status, 200);
    assert.equal(psql("select reason from public.web_store_payment_events where transaction_id=910000020"), "unknown_reference");
    const reconciliationView = await worker.fetch(new Request("https://shop.example.invalid/api/admin/sepay/reconciliation", { headers: adminHeaders }), adminEnv);
    const reconciliationBody = await reconciliationView.json();
    assert.equal(reconciliationView.status, 200);
    assert.equal(reconciliationBody.can_reconcile, false, "the MOCK/checkout-off Admin cannot reconcile a SePay event");
    assert.ok(reconciliationBody.events.some(item => Number(item.transaction_id) === 910000020 && item.manual_match_allowed === true));
    const manualReconcilePath = "https://shop.example.invalid/api/admin/sepay/reconciliation/910000020";
    const reconcileHeaders = { ...adminHeaders, origin: "https://shop.example.invalid", "content-type": "application/json", "idempotency-key": "7113d125-cc70-4604-b493-21a8188c43fa" };
    const lockedReconcile = await worker.fetch(new Request(manualReconcilePath, { method: "POST", headers: reconcileHeaders,
      body: JSON.stringify({ order_id: reconOrder.id, note: "Fixture check while checkout is locked." }) }), adminEnv);
    assert.equal(lockedReconcile.status, 409);
    const checkoutOnReconcile = await worker.fetch(new Request("https://shop.example.invalid/api/admin/sepay/reconciliation", { headers: adminHeaders }),
      { ...adminEnv, PAYMENT_MODE: "SANDBOX", CHECKOUT_ENABLED: "1" });
    assert.equal((await checkoutOnReconcile.json()).can_reconcile, false, "SePay reconciliation stays disabled while checkout is on");
    const reconSandboxEnv = { ...adminEnv, PAYMENT_MODE: "SANDBOX", CHECKOUT_ENABLED: "0" };
    psql("update public.web_store_settings set checkout_enabled=false where singleton");
    const reconciledResponse = await worker.fetch(new Request(manualReconcilePath, { method: "POST", headers: reconcileHeaders,
      body: JSON.stringify({ order_id: reconOrder.id, note: "Disposable local fixture: exact amount and authenticated OCB receiver verified." }) }), reconSandboxEnv);
    const reconciliationSnapshot = psql(`select json_build_object('order_channel',(select channel from public.web_store_orders where id='${reconOrder.id}'::uuid),
      'order_state',(select state from public.web_store_orders where id='${reconOrder.id}'::uuid),
      'inventory',(select json_build_object('source_type',p.source_type,'active',p.active,'show_website',p.show_website,'show_telegram',p.show_telegram,
        'stock_on_hand',p.stock_on_hand,'stock_reserved',p.stock_reserved,'quantity_limit',p.quantity_limit,
        'available_inventory',(select count(*) from public.web_store_mock_inventory inv where inv.product_id=p.id and inv.state='available'),
        'line_quantity',(select sum(i.quantity) from public.web_store_order_items i where i.order_id='${reconOrder.id}'::uuid),
        'line_source',(select string_agg(distinct i.source_type,',') from public.web_store_order_items i where i.order_id='${reconOrder.id}'::uuid))
        from public.web_store_products p where p.id='${createdReconLocal.product_id}'::uuid))::text`);
    assert.equal(reconciledResponse.status, 200, `${await reconciledResponse.text()}; local reconciliation fixture=${reconciliationSnapshot}`);
    assert.equal(psql("select outcome||':'||reason from public.web_store_payment_events where transaction_id=910000020"), "confirmed:manual_reconciled");
    assert.equal(psql(`select count(*)::text from public.web_store_financial_ledger where order_id='${reconOrder.id}'::uuid and entry_type='customer_payment' and amount_vnd=${reconOrder.payment.amount_vnd}`), "1");
    assert.deepEqual(await (await worker.fetch(new Request(manualReconcilePath, { method: "POST", headers: reconcileHeaders,
      body: JSON.stringify({ order_id: reconOrder.id, note: "Disposable local fixture: exact amount and authenticated OCB receiver verified." }) }), reconSandboxEnv)).json(),
      { status: "reconciled", transaction_id: 910000020, order_id: reconOrder.id }, "an idempotent admin retry returns the recorded reconciliation");
    assert.equal(psql("select public.process_web_store_fulfillment()->>'status'"), "delivered", "manual reconciliation uses existing MOCK local-inventory fulfillment");
    assert.equal(psql(`select state from public.web_store_orders where id='${reconOrder.id}'::uuid`), "fulfilled");

    // Exercise a logical backup and restore into a second disposable database.
    // The restored snapshot is locked before the dump, matching the safe default.
    psql("update public.web_store_settings set checkout_enabled=false where singleton");
    const dump = docker(["exec", container, "pg_dump", "-U", "postgres", "-d", "postgres", "--no-owner", "--no-acl"]);
    docker(["exec", container, "createdb", "-U", "postgres", "--template=template0", "restore_target"]);
    docker([
      "exec", "-i", container, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1",
      "-U", "postgres", "-d", "restore_target",
    ], dump);

    const restored = JSON.parse(psqlIn("restore_target", `select json_build_object(
      'checkout_enabled',(select checkout_enabled from public.web_store_settings where singleton),
      'order_state',(select state from public.web_store_orders where id='${order.id}'::uuid),
      'ledger_entries',(select count(*) from public.web_store_financial_ledger where order_id='${order.id}'::uuid),
      'customer_payment',(select amount_vnd from public.web_store_financial_ledger where order_id='${order.id}'::uuid and entry_type='customer_payment'),
      'mock_cost',(select amount_vnd from public.web_store_financial_ledger where order_id='${order.id}'::uuid and entry_type='mock_supplier_cost'),
      'job_state',(select state from public.web_store_fulfillment_jobs where order_id='${order.id}'::uuid),
      'delivered_inventory',(select count(*) from public.web_store_mock_inventory where delivered_order_id='${order.id}'::uuid and state='delivered')
    )::text`));
    assert.deepEqual(restored, {
      checkout_enabled: false,
      order_state: "fulfilled",
      ledger_entries: 2,
      customer_payment: 180000,
      mock_cost: 159000,
      job_state: "delivered",
      delivered_inventory: 1,
    });
    const beforeRecoveryPass = psqlIn("restore_target", `select json_build_object(
      'ledger',(select count(*) from public.web_store_financial_ledger where order_id='${order.id}'::uuid),
      'delivered',(select count(*) from public.web_store_mock_inventory where delivered_order_id='${order.id}'::uuid and state='delivered'),
      'state',(select state from public.web_store_orders where id='${order.id}'::uuid)
    )::text`);
    psqlIn("restore_target", "select public.process_web_store_fulfillment()::text");
    const afterRecoveryPass = psqlIn("restore_target", `select json_build_object(
      'ledger',(select count(*) from public.web_store_financial_ledger where order_id='${order.id}'::uuid),
      'delivered',(select count(*) from public.web_store_mock_inventory where delivered_order_id='${order.id}'::uuid and state='delivered'),
      'state',(select state from public.web_store_orders where id='${order.id}'::uuid)
    )::text`);
    assert.equal(afterRecoveryPass, beforeRecoveryPass, "restored completed order is not delivered or charged twice");
    psql(`insert into public.web_store_review_events(order_id,reason,details)
      values('${order.id}'::uuid,'local_admin_reader_fixture','{"marker":"LOCAL-REVIEW-DETAILS-ONLY"}'::jsonb)`);
    const mappedPort = docker(["port", container, "5432/tcp"]);
    const hostPort = Number(mappedPort.split(":").at(-1));
    assert.ok(Number.isInteger(hostPort) && hostPort > 0, "temporary PostgreSQL is exposed only on loopback");
    const localPython = process.env.PYTHON_EXECUTABLE ||
      resolve(root, process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python");
    const python = existsSync(localPython) ? localPython : "python";
    const adminReader = execFileSync(python, [resolve(root, "scripts/check_storefront_postgres_admin_reader.py")], {
      encoding: "utf8",
      windowsHide: true,
      env: {
        ...process.env,
        WEB_STORE_LOCAL_ADMIN_DSN: `postgresql://storefront_admin_reader:local-reader-fixture-only@127.0.0.1:${hostPort}/postgres`,
        EXPECT_STORE_ORDER_ID: order.id,
      },
    });
    assert.match(adminReader, /LOCAL_POSTGRES_ADMIN_READER=PASS/);
    const catalogFixture = Array.from({ length: 25 }, (_, index) => ({
      id: `00000000-0000-4000-8000-${String(index + 1).padStart(12, "0")}`,
      sku: `BENCH-${String(index + 1).padStart(3, "0")}`,
      title: `Local mock product ${index + 1}`,
      price_vnd: 180000,
      stock_on_hand: 10,
      stock_reserved: 2,
      active: true,
      source_mode: "MOCK",
    }));
    const priorFetch = globalThis.fetch;
    let catalogStats;
    let webhookStats;
    try {
      globalThis.fetch = async () => new Response(JSON.stringify(catalogFixture), { status: 200 });
      catalogStats = await measureLocal("worker_catalog_25_mock_products", 50, async () => {
        const response = await worker.fetch(new Request("https://shop.example.invalid/api/products"), serviceEnv);
        assert.equal(response.status, 200);
        assert.equal((await response.json()).products.length, catalogFixture.length);
      });

      globalThis.fetch = async () => new Response(JSON.stringify({ success: true, outcome: "confirmed" }), { status: 200 });
      const event = {
        id: 919000001,
        gateway: "OCB",
        transactionDate: vietnamTime(new Date()),
        accountNumber: ocAccount,
        subAccount: virtualAccount,
        code: "BENCHORDER001",
        transferType: "in",
        transferAmount: 180000,
        referenceCode: "LOCAL-MOCK-BENCH",
      };
      const body = new TextEncoder().encode(JSON.stringify(event));
      const timestamp = String(Math.floor(Date.now() / 1000));
      const signature = await hmac(timestamp, body);
      webhookStats = await measureLocal("worker_verified_webhook_in_memory_rpc", 25, async () => {
        const response = await worker.fetch(new Request("https://shop.example.invalid/webhooks/sepay", {
          method: "POST",
          headers: { "x-sepay-timestamp": timestamp, "x-sepay-signature": signature },
          body: body.slice(),
        }), serviceEnv);
        assert.equal(response.status, 200);
        assert.deepEqual(await response.json(), { success: true });
      });
    } finally {
      globalThis.fetch = priorFetch;
    }
    t.diagnostic(`LOCAL_BENCH_ENV ${JSON.stringify({
      node: process.version,
      os: `${os.platform()} ${os.release()}`,
      arch: os.arch(),
      logical_cpus: os.cpus().length,
      cpu_model: os.cpus()[0]?.model || "unknown",
      memory_gib: +(os.totalmem() / (1024 ** 3)).toFixed(1),
      postgres_image: image,
      mode: "serial local fixtures; no external requests",
    })}`);
    t.diagnostic(`LOCAL_BENCH ${JSON.stringify(catalogStats)}`);
    t.diagnostic(`LOCAL_BENCH ${JSON.stringify(webhookStats)}`);
    for (const line of adminReader.trim().split(/\r?\n/)) t.diagnostic(line);
    t.diagnostic("LOCAL_POSTGRES_BACKUP_RESTORE=PASS; two disposable databases; fixture-only logical dump/restore");
    t.diagnostic("LOCAL_POSTGRES_ADMIN_READER=PASS; localhost role uses RLS and column SELECT only; admin route is GET-only/redacted");
    t.diagnostic("LOCAL_POSTGRES_WORKER_E2E=PASS; fake HMAC webhook only; no SePay sandbox/live payment");
  } finally {
    globalThis.fetch = originalFetch;
    try { docker(["rm", "-f", container]); } catch { /* already removed */ }
    if (!imageWasPresent) {
      try { docker(["image", "rm", image]); } catch { /* retain only if Docker still has a dependent object */ }
    }
  }
});
