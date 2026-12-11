import test from "node:test";
import assert from "node:assert/strict";
import worker, { __test } from "../src/index.mjs";

const secret = "sandbox-secret-for-fixtures-only";
const now = Math.floor(Date.now() / 1000);

test("Supabase secret API keys use apikey only; legacy JWT keys also use Bearer", () => {
  assert.deepEqual(__test.supabaseApiHeaders("sb_secret_fixture-only"), { apikey: "sb_secret_fixture-only" });
  assert.deepEqual(__test.supabaseApiHeaders("legacy-service-role-jwt"), {
    apikey: "legacy-service-role-jwt",
    authorization: "Bearer legacy-service-role-jwt",
  });
});

async function signature(timestamp, body) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const prefix = new TextEncoder().encode(`${timestamp}.`);
  const message = new Uint8Array(prefix.length + body.length);
  message.set(prefix);
  message.set(body, prefix.length);
  const bytes = new Uint8Array(await crypto.subtle.sign("HMAC", key, message));
  return `sha256=${Array.from(bytes, (item) => item.toString(16).padStart(2, "0")).join("")}`;
}

function sandboxEnv(overrides = {}) {
  return {
    PAYMENT_MODE: "SANDBOX",
    SUPPLIER_MODE: "MOCK",
    CHECKOUT_ENABLED: "0",
    OCB_ACCOUNT_NUMBER: "1234567890",
    OCB_VIRTUAL_ACCOUNT: "SBX12345",
    SEPAY_WEBHOOK_SECRET: secret,
    WEBHOOK_EVENT_ENCRYPTION_KEY: "2".repeat(64),
    SUPABASE_URL: "https://db.example.invalid",
    SUPABASE_SERVICE_ROLE_KEY: "fixture-service-role-secret",
    ...overrides,
  };
}

test("HMAC authenticates timestamp dot raw body and enforces the replay window", async () => {
  const body = new TextEncoder().encode('{"id":17}');
  const valid = await signature(String(now), body);
  assert.equal(await __test.hmacVerified(secret, String(now), valid, body, now), true);
  assert.equal(await __test.hmacVerified(secret, String(now), valid, body, now + 301), false);
  assert.equal(await __test.hmacVerified(secret, String(now), valid, new TextEncoder().encode('{}'), now), false);
  assert.equal(await __test.hmacVerified(secret, String(now), "sha256=bad", body, now), false);
});

test("transaction time uses Vietnam local time and rejects malformed values", () => {
  assert.equal(__test.transactionDate("2026-12-11 12:00:00"), "2026-12-11T05:00:00.000Z");
  assert.equal(__test.transactionDate("not a date"), null);
  assert.equal(__test.transactionDate("2026-99-40 12:00:00"), null);
  assert.equal(__test.transactionDate("2026-02-31 12:00:00"), null);
  assert.equal(__test.transactionDate("2026-12-11 25:00:00"), null);
});

test("checkout is disabled by default and rejects LIVE mode", async () => {
  const defaultConfig = await worker.fetch(new Request("https://shop.example/api/config"), {});
  assert.equal((await defaultConfig.json()).checkout_enabled, false);
  const liveConfig = await worker.fetch(new Request("https://shop.example/api/config"), { PAYMENT_MODE: "LIVE", CHECKOUT_ENABLED: "1" });
  const liveBody = await liveConfig.json();
  assert.equal(liveBody.mode, "DISABLED");
  assert.equal(liveBody.checkout_enabled, false);
});

test("VietQR renderer creates a dynamic local PNG from mock account settings", async () => {
  const env = { VIETQR_BANK_BIN: "970448", VIETQR_ACCOUNT_NUMBER: "1234567890", VIETQR_ACCOUNT_NAME: "LHB SANDBOX TEST" };
  env.OCB_ACCOUNT_NUMBER = env.VIETQR_ACCOUNT_NUMBER;
  assert.equal(__test.dynamicVietQrReady(env), true);
  const qr = await __test.buildVietQr(env, { amount_vnd: 180000, reference: "TEST1234567890ABCDEF" });
  assert.match(qr, /^data:image\/png;base64,/);
  const invalid = await __test.buildVietQr(env, { amount_vnd: 180000, reference: "TOO-LONG-REFERENCE-12345678901234567890" });
  assert.equal(invalid, null);
  assert.equal(await __test.buildVietQr({}, { amount_vnd: 180000, reference: "TEST1234567890ABCDEF" }), null);
});

test("checkout stays disabled when no dedicated sandbox payment destination is configured", () => {
  const config = __test.safeConfig({
    PAYMENT_MODE: "SANDBOX", CHECKOUT_ENABLED: "1", SUPPLIER_MODE: "MOCK",
    SEPAY_PAYMENT_REFERENCE_PREFIX: "TEST",
    STORE_TERMS_VERSION: "v1", STORE_TERMS_URL: "https://shop.example/terms",
    SUPABASE_URL: "https://db.example.invalid", SUPABASE_SERVICE_ROLE_KEY: "fixture",
    OCB_ACCOUNT_NUMBER: "1234567890", OCB_VIRTUAL_ACCOUNT: "SBX12345",
  }, { mode: "MOCK", checkout_enabled: true, payment_code_prefix: "TEST" });
  assert.equal(__test.dynamicVietQrReady({ LOCAL_QR_RENDERER_READY: "1" }), false);
  assert.equal(config.checkout_enabled, false);
  assert.equal(config.payments_enabled, false);
});

test("terms URL must use HTTPS without embedded credentials", async () => {
  const safe = __test.safeConfig({
    PAYMENT_MODE: "SANDBOX", CHECKOUT_ENABLED: "1", SUPPLIER_MODE: "MOCK",
    STORE_TERMS_VERSION: "v1", STORE_TERMS_URL: "https://user:pass@shop.example/terms",
  }, { mode: "MOCK", checkout_enabled: true, payment_code_prefix: "TEST" });
  assert.equal(safe.terms_configured, false);
  assert.equal(safe.terms_url, null);
  assert.equal(safe.checkout_enabled, false);
});

test("order creation fails closed when QR, terms, supplier or test configuration is incomplete", async () => {
  const response = await worker.fetch(new Request("https://shop.example/api/orders", {
    method: "POST", headers: { "content-type": "application/json", "idempotency-key": "order-test-123" },
    body: JSON.stringify({ locale: "vi", lines: [{ product_id: "product-1", quantity: 1 }] }),
  }), sandboxEnv());
  assert.equal(response.status, 403);
  assert.deepEqual(await response.json(), { error: "checkout_disabled" });
});

test("order creation requires the current terms version before calling the database", async () => {
  const originalFetch = globalThis.fetch;
  let rpcCalls = 0;
  globalThis.fetch = async (url) => {
    if (String(url).includes("web_store_settings")) return new Response(JSON.stringify([{ mode: "MOCK", checkout_enabled: true, payment_code_prefix: "TEST" }]), { status: 200 });
    rpcCalls += 1;
    throw new Error("RPC must not run without consent");
  };
  try {
    const env = sandboxEnv({
      CHECKOUT_ENABLED: "1", VIETQR_BANK_BIN: "970448", VIETQR_ACCOUNT_NUMBER: "1234567890", VIETQR_ACCOUNT_NAME: "LHB SANDBOX TEST", SEPAY_PAYMENT_REFERENCE_PREFIX: "TEST",
      STORE_TERMS_VERSION: "v2", STORE_TERMS_URL: "https://shop.example/terms",
    });
    const response = await worker.fetch(new Request("https://shop.example/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "terms-order-0001" },
      body: JSON.stringify({ locale: "en", lines: [{ product_id: "product-1", quantity: 1 }], access_token: "c".repeat(64), terms_version: "v1", terms_accepted: true }),
    }), env);
    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), { error: "terms_required" });
    assert.equal(rpcCalls, 0);
  } finally { globalThis.fetch = originalFetch; }
});

test("product listing queries and maps the migration's stock columns", async () => {
  const originalFetch = globalThis.fetch;
  let requested;
  globalThis.fetch = async (url) => {
    requested = new URL(String(url));
    return new Response(JSON.stringify([{
      id: "11111111-1111-4111-8111-111111111111", sku: "MOCK-1", title: "Fixture",
      price_vnd: 159000, stock_on_hand: 4, stock_reserved: 1, active: true, source_mode: "MOCK",
    }]), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const response = await worker.fetch(new Request("https://shop.example/api/products"), sandboxEnv());
    assert.equal(response.status, 200);
    assert.deepEqual(requested.searchParams.get("select").split(","), [
      "id", "sku", "title", "price_vnd", "stock_on_hand", "stock_reserved", "active", "source_mode",
    ]);
    assert.deepEqual(await response.json(), { products: [{
      id: "11111111-1111-4111-8111-111111111111", sku: "MOCK-1", name: "Fixture",
      description: "", price_vnd: 159000, stock_count: 3,
    }] });
  } finally { globalThis.fetch = originalFetch; }
});

test("webhook rejects missing, stale and forged authentication before database access", async () => {
  const originalFetch = globalThis.fetch;
  let calls = 0;
  globalThis.fetch = async () => { calls += 1; throw new Error("unexpected call"); };
  try {
    const body = JSON.stringify({ id: 17, transferAmount: 100, transactionDate: "2026-12-11 12:00:00", accountNumber: "1234", gateway: "OCB", transferType: "in" });
    const bad = await worker.fetch(new Request("https://shop.example/webhooks/sepay", { method: "POST", body }), sandboxEnv());
    assert.equal(bad.status, 401);
    const staleTimestamp = String(now - 301);
    const staleSignature = await signature(staleTimestamp, new TextEncoder().encode(body));
    const stale = await worker.fetch(new Request("https://shop.example/webhooks/sepay", {
      method: "POST", headers: { "x-sepay-timestamp": staleTimestamp, "x-sepay-signature": staleSignature }, body,
    }), sandboxEnv());
    assert.equal(stale.status, 401);
    assert.equal(calls, 0);
  } finally { globalThis.fetch = originalFetch; }
});

test("authenticated webhook calls the atomic RPC and returns SePay's exact delivery acknowledgment", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), options });
    return new Response(JSON.stringify({ success: true, outcome: "confirmed" }), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const event = {
      id: 8123,
      gateway: "OCB",
      transactionDate: "2026-12-11 12:00:00",
      accountNumber: "1234567890",
      subAccount: "SBX12345",
      code: "TESTORDER123",
      transferType: "in",
      transferAmount: 180000,
      referenceCode: "BANKREF123",
    };
    const body = new TextEncoder().encode(JSON.stringify(event));
    const timestamp = String(Math.floor(Date.now() / 1000));
    const sig = await signature(timestamp, body);
    const response = await worker.fetch(new Request("https://shop.example/webhooks/sepay", {
      method: "POST", headers: { "x-sepay-timestamp": timestamp, "x-sepay-signature": sig }, body,
    }), sandboxEnv());
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { success: true });
    assert.equal(calls.length, 1);
    assert.match(calls[0].url, /\/rpc\/confirm_sepay_payment$/);
    const params = JSON.parse(calls[0].options.body);
    assert.equal(params.p_transaction_id, 8123);
    assert.equal(params.p_reference, "TESTORDER123");
    assert.equal(params.p_amount, 180000);
    assert.equal(params.p_account_last4, "7890");
    assert.equal(params.p_account_matches, true);
    assert.equal(params.p_sub_account_matches, true);
    assert.match(params.p_sub_account_hash, /^[a-f0-9]{64}$/);
    assert.match(params.p_payload_sha256, /^[a-f0-9]{64}$/);
    assert.match(params.p_encrypted_payload, /^\\x[0-9a-f]+$/i);
    assert.equal(Object.hasOwn(params, "accountNumber"), false);
    assert.equal(Object.hasOwn(params, "p_account_number"), false);
    assert.equal(Object.hasOwn(params, "p_sub_account"), false);
    assert.notEqual(params.p_encrypted_payload, JSON.stringify(event));
  } finally { globalThis.fetch = originalFetch; }
});

test("durably recorded unmatched payments are acknowledged without confirming an order", async () => {
  const originalFetch = globalThis.fetch;
  let rpcCalls = 0;
  globalThis.fetch = async () => {
    rpcCalls += 1;
    return new Response(JSON.stringify({ success: false, outcome: "review", reason: "unknown_reference" }), {
      status: 200, headers: { "content-type": "application/json" },
    });
  };
  try {
    const event = {
      id: 8124, gateway: "OCB", transactionDate: "2026-12-11 12:00:00", accountNumber: "1234567890",
      subAccount: "SBX12345", code: "TESTORDER123", transferType: "in", transferAmount: 1000,
    };
    const body = new TextEncoder().encode(JSON.stringify(event));
    const timestamp = String(Math.floor(Date.now() / 1000));
    const sig = await signature(timestamp, body);
    const response = await worker.fetch(new Request("https://shop.example/webhooks/sepay", {
      method: "POST", headers: { "x-sepay-timestamp": timestamp, "x-sepay-signature": sig }, body,
    }), sandboxEnv());
    assert.equal(rpcCalls, 1);
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { success: true });
  } finally { globalThis.fetch = originalFetch; }
});

test("database failure returns retryable 503 and does not confirm payment", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response("{}", { status: 500 });
  try {
    const event = { id: 17, gateway: "OCB", transactionDate: "2026-12-11 12:00:00", accountNumber: "1234", subAccount: "sbx", code: "TESTORDER123", transferType: "in", transferAmount: 100 };
    const body = new TextEncoder().encode(JSON.stringify(event));
    const timestamp = String(Math.floor(Date.now() / 1000));
    const sig = await signature(timestamp, body);
    const response = await worker.fetch(new Request("https://shop.example/webhooks/sepay", {
      method: "POST", headers: { "x-sepay-timestamp": timestamp, "x-sepay-signature": sig }, body,
    }), sandboxEnv());
    assert.equal(response.status, 503);
  } finally { globalThis.fetch = originalFetch; }
});

test("oversized webhook payload is rejected", async () => {
  const response = await worker.fetch(new Request("https://shop.example/webhooks/sepay", {
    method: "POST", headers: { "content-length": "70000" }, body: "x".repeat(70000),
  }), sandboxEnv());
  assert.equal(response.status, 413);
});

test("streaming body cap rejects oversized requests without Content-Length", async () => {
  const body = new ReadableStream({
    start(controller) {
      controller.enqueue(new Uint8Array(40_000));
      controller.enqueue(new Uint8Array(40_000));
    },
  });
  const request = new Request("https://shop.example/webhooks/sepay", { method: "POST", body, duplex: "half" });
  const result = await __test.readBody(request, 64 * 1024);
  assert.equal(result.bytes, null);
  assert.equal(result.oversized, true);
});

test("sandbox idempotent retry returns a regenerated local VietQR image", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), options });
    if (String(url).includes("web_store_settings")) return new Response(JSON.stringify([{ mode: "MOCK", checkout_enabled: true, payment_code_prefix: "TEST" }]), { status: 200 });
    return new Response(JSON.stringify({
      status: "already_created", id: "33333333-3333-4333-8333-333333333333", access_token: "a".repeat(64), state: "pending_payment",
      payment: { reference: "TEST1234567890ABCDEF", amount_vnd: 180000, expires_at: "2026-12-11T12:00:00.000Z" },
    }), { status: 200 });
  };
  try {
    const env = sandboxEnv({
      CHECKOUT_ENABLED: "1", VIETQR_BANK_BIN: "970448", VIETQR_ACCOUNT_NUMBER: "1234567890", VIETQR_ACCOUNT_NAME: "LHB SANDBOX TEST",
      SEPAY_PAYMENT_REFERENCE_PREFIX: "TEST", STORE_TERMS_VERSION: "v1", STORE_TERMS_URL: "https://shop.example/terms",
    });
    const response = await worker.fetch(new Request("https://shop.example/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "same-order-key-001" },
      body: JSON.stringify({ locale: "vi", lines: [{ product_id: "11111111-1111-4111-8111-111111111111", quantity: 1 }], access_token: "a".repeat(64), terms_version: "v1", terms_accepted: true }),
    }), env);
    assert.equal(response.status, 200);
    const order = await response.json();
    assert.equal(order.status, "already_created");
    assert.match(order.payment.qr_payload, /^data:image\/png;base64,/);
    assert.equal(calls.length, 2);
    assert.match(calls[1].url, /\/rpc\/create_web_store_order$/);
  } finally { globalThis.fetch = originalFetch; }
});

test("paid and expired idempotent retries do not return a reusable QR or transfer reference", async () => {
  const originalFetch = globalThis.fetch;
  let currentState = "paid";
  globalThis.fetch = async (url) => {
    if (String(url).includes("web_store_settings")) return new Response(JSON.stringify([{ mode: "MOCK", checkout_enabled: true, payment_code_prefix: "TEST" }]), { status: 200 });
    return new Response(JSON.stringify({
      status: "already_created", id: "33333333-3333-4333-8333-333333333333", access_token: "a".repeat(64), state: currentState,
      payment: { status: currentState === "paid" ? "confirmed" : "expired", reference: "TEST1234567890ABCDEF", amount_vnd: 180000, expires_at: "2026-12-11T12:00:00.000Z" },
    }), { status: 200 });
  };
  try {
    const env = sandboxEnv({
      CHECKOUT_ENABLED: "1", VIETQR_BANK_BIN: "970448", VIETQR_ACCOUNT_NUMBER: "1234567890", VIETQR_ACCOUNT_NAME: "LHB SANDBOX TEST",
      SEPAY_PAYMENT_REFERENCE_PREFIX: "TEST", STORE_TERMS_VERSION: "v1", STORE_TERMS_URL: "https://shop.example/terms",
    });
    for (const orderState of ["paid", "expired"]) {
      currentState = orderState;
      const response = await worker.fetch(new Request("https://shop.example/api/orders", {
        method: "POST", headers: { "content-type": "application/json", "idempotency-key": "same-order-key-001" },
        body: JSON.stringify({ locale: "vi", lines: [{ product_id: "11111111-1111-4111-8111-111111111111", quantity: 1 }], access_token: "a".repeat(64), terms_version: "v1", terms_accepted: true }),
      }), env);
      const order = await response.json();
      assert.equal(response.status, 200);
      assert.equal(order.payment.state, orderState);
      assert.equal(Object.hasOwn(order.payment, "reference"), false);
      assert.equal(Object.hasOwn(order.payment, "expires_at"), false);
      assert.equal(Object.hasOwn(order.payment, "qr_payload"), false);
    }
  } finally { globalThis.fetch = originalFetch; }
});

test("sandbox checkout persists a test order and returns a local dynamic OCB VietQR", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  const accessToken = "b".repeat(64);
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), options });
    if (String(url).includes("web_store_settings")) return new Response(JSON.stringify([{ mode: "MOCK", checkout_enabled: true, payment_code_prefix: "TEST" }]), { status: 200 });
    return new Response(JSON.stringify({
      status: "created", id: "44444444-4444-4444-8444-444444444444", access_token: accessToken,
      state: "pending_payment", payment: { reference: "TEST1234567890ABCDEF", amount_vnd: 180000 },
    }), { status: 200 });
  };
  try {
    const env = sandboxEnv({
      CHECKOUT_ENABLED: "1", VIETQR_BANK_BIN: "970448", VIETQR_ACCOUNT_NUMBER: "1234567890", VIETQR_ACCOUNT_NAME: "LHB SANDBOX TEST",
      SEPAY_PAYMENT_REFERENCE_PREFIX: "TEST", STORE_TERMS_VERSION: "v1", STORE_TERMS_URL: "https://shop.example/terms",
    });
    const response = await worker.fetch(new Request("https://shop.example/api/orders", {
      method: "POST", headers: { "content-type": "application/json", "idempotency-key": "sandbox-order-0001" },
      body: JSON.stringify({ locale: "en", lines: [{ product_id: "11111111-1111-4111-8111-111111111111", quantity: 2 }], access_token: accessToken, terms_version: "v1", terms_accepted: true }),
    }), env);
    assert.equal(response.status, 201);
    const body = await response.json();
    assert.equal(body.status, "created");
    assert.match(body.payment.qr_payload, /^data:image\/png;base64,/);
    assert.equal(calls.length, 2);
    assert.match(calls[1].url, /\/rpc\/create_web_store_order$/);
    assert.deepEqual(JSON.parse(calls[1].options.body), {
      p_lines: [{ product_id: "11111111-1111-4111-8111-111111111111", quantity: 2 }], p_locale: "en",
      p_idempotency_key: "sandbox-order-0001", p_access_token: accessToken,
      p_terms_version: "v1", p_terms_accepted: true,
    });
  } finally { globalThis.fetch = originalFetch; }
});

test("unknown or incorrect order credential returns not found", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ status: "not_found" }), { status: 200 });
  try {
    const response = await worker.fetch(new Request("https://shop.example/api/orders/33333333-3333-4333-8333-333333333333", {
      headers: { authorization: `Bearer ${"a".repeat(64)}` },
    }), sandboxEnv());
    assert.equal(response.status, 404);
    assert.deepEqual(await response.json(), { error: "not_found" });
  } finally { globalThis.fetch = originalFetch; }
});
