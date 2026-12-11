import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import os from "node:os";
import { resolve } from "node:path";
import test from "node:test";
import worker from "../src/index.mjs";

const image = process.env.POSTGRES_TEST_IMAGE || "postgres:16-alpine";
const container = `lhb-worker-pg-${process.pid}-${Date.now().toString(36)}`;
const root = resolve(process.cwd(), "../..");
const migration = resolve(root, "supabase/migrations/20261211000100_web_store_mock_sandbox.sql");
const grantsMigration = resolve(root, "supabase/migrations/20261211000200_limit_staging_service_role.sql");
const telegramMigration = resolve(root, "supabase/migrations/20261211000300_telegram_webhook_mock.sql");
const dbOrigin = "https://postgres-adapter.test.invalid";
const dbKey = "local-integration-fixture-only";
const adapterErrors = [];
const webhookSecret = "local-webhook-fixture-only";
const ocAccount = "1234567890";
const virtualAccount = "SBX12345";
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
    case "expire_web_store_orders":
      sql = "select public.expire_web_store_orders()::text";
      break;
    case "accept_telegram_start":
      sql = `select public.accept_telegram_start(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_chat_id")}::bigint,${sqlLiteral("p_locale")})::text`;
      break;
    case "claim_telegram_outbox":
      sql = "select coalesce(public.claim_telegram_outbox(),'null'::jsonb)::text";
      break;
    case "finish_telegram_outbox":
      sql = `select public.finish_telegram_outbox(${sqlLiteral("p_update_id")}::bigint,${sqlLiteral("p_sent")}::boolean)::text`;
      break;
    case "review_stale_telegram_outbox":
      sql = "select public.review_stale_telegram_outbox()::text";
      break;
    default:
      throw new Error(`Unimplemented local RPC: ${name}`);
  }
  const output = psql(sql, params);
  return JSON.parse(output);
}

function dbFetch(input, options = {}) {
  const url = new URL(input instanceof Request ? input.url : String(input));
  if (url.origin !== dbOrigin) throw new Error("Integration adapter blocks non-local network requests");
  const headers = new Headers(options.headers || (input instanceof Request ? input.headers : undefined));
  if (headers.get("apikey") !== dbKey || headers.get("authorization") !== `Bearer ${dbKey}`) {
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
      const rows = psql("select coalesce(json_agg(row_to_json(p)),'[]'::json)::text from (select id,sku,title,price_vnd,stock_on_hand,stock_reserved,active,source_mode from public.web_store_products where active and source_mode='MOCK' order by sku) p");
      return Promise.resolve(new Response(rows, { status: 200, headers: { "content-type": "application/json" } }));
    }
    const match = /^\/rest\/v1\/rpc\/([a-z_]+)$/.exec(url.pathname);
    if (!match || options.method !== "POST") return Promise.resolve(new Response("not found", { status: 404 }));
    const params = JSON.parse(String(options.body || "{}"));
    return Promise.resolve(new Response(JSON.stringify(rpc(match[1], params)), {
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

test("Worker checkout → signed fake webhook → PostgreSQL ledger → one-time mock delivery", { timeout: 120_000 }, async (t) => {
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
      and not has_function_privilege('anon','public.accept_telegram_start(bigint,bigint,text)','execute')
      and not has_function_privilege('authenticated','public.claim_telegram_outbox()','execute')
      and not has_table_privilege('service_role','public.telegram_outbox','select')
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

    const telegramSecret = "local-telegram-secret-fixture-only";
    const telegramEnv = { ...env, TELEGRAM_WEBHOOK_SECRET: telegramSecret, TELEGRAM_BOT_TOKEN: "local-mock-telegram-token-only" };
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

    let telegramSends = 0;
    globalThis.fetch = async (input, options) => {
      if (String(input).includes("api.telegram.org")) {
        telegramSends += 1;
        assert.deepEqual(JSON.parse(options.body), {
          chat_id: 88001,
          text: "LHBAppPremiumAI Shop | Tài khoản AI & App Premium\nMọi ứng dụng Premium – Một nơi duy nhất.\nDanh mục đang được hoàn thiện. Hỗ trợ: @Lehoaibao09",
        });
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
    assert.equal(telegramSends, 1, "a completed greeting is not sent again by later scheduler runs");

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
