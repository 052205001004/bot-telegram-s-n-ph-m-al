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
    OCB_VIRTUAL_ACCOUNT: "SBSEPAYX9KA2B7MN4QR",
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
  const env = {
    VIETQR_BANK_BIN: "970448", VIETQR_ACCOUNT_NUMBER: "1234567890", VIETQR_ACCOUNT_NAME: "LHB SANDBOX TEST",
    OCB_ACCOUNT_NUMBER: "1234567890", OCB_VIRTUAL_ACCOUNT: "SBSEPAYX9KA2B7MN4QR",
  };
  assert.equal(__test.dynamicVietQrReady(env), true);
  assert.equal(__test.vietQrInput(env, { amount_vnd: 180000, reference: "TEST1234567890ABCDEF" }).accountNo, env.OCB_VIRTUAL_ACCOUNT);
  assert.equal(__test.vietQrInput(env, { amount_vnd: 180000, reference: "TEST1234567890ABCDEF" }).amount, 180000);
  assert.equal(__test.dynamicVietQrReady({ ...env, OCB_VIRTUAL_ACCOUNT: "123456" }), false, "OCB sandbox QR requires an official Test Mode VA");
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
    OCB_ACCOUNT_NUMBER: "1234567890", OCB_VIRTUAL_ACCOUNT: "SBSEPAYX9KA2B7MN4QR",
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
      price_vnd: 159000, promo_price_vnd: 149000, stock_on_hand: 4, stock_reserved: 1, active: true, source_mode: "MOCK",
      title_en: "Fixture EN", description: "Mô tả", description_en: "Description", source_type: "LOCAL_INVENTORY",
      category_key: "apps", image_url: "https://example.invalid/product.png", processing_window: "Instant",
      duration_label: "30 days", warranty_policy: "7 days", quantity_limit: 2,
      customer_fields: ["email", "password"], show_website: true, show_telegram: false, sort_order: 4, featured: true,
    }]), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const response = await worker.fetch(new Request("https://shop.example/api/products"), sandboxEnv());
    assert.equal(response.status, 200);
    assert.deepEqual(requested.searchParams.get("select").split(","), [
      "id", "sku", "title", "title_en", "description", "description_en", "price_vnd", "promo_price_vnd", "stock_on_hand", "stock_reserved", "active", "source_mode", "source_type", "category_key", "image_url", "processing_window", "duration_label", "warranty_policy", "quantity_limit", "customer_fields", "show_website", "show_telegram", "sort_order", "featured",
    ]);
    assert.equal(requested.searchParams.get("show_website"), "eq.true");
    assert.equal(requested.searchParams.get("order"), "featured.desc,sort_order.asc,sku.asc");
    assert.deepEqual(await response.json(), { products: [{
      id: "11111111-1111-4111-8111-111111111111", sku: "MOCK-1", name: "Fixture",
      name_vi: "Fixture", name_en: "Fixture EN", source_type: "LOCAL_INVENTORY", title: { vi: "Fixture", en: "Fixture EN" },
      description: { vi: "Mô tả", en: "Description" }, price_vnd: 159000, promo_price_vnd: 149000, stock_count: 3,
      description_vi: "Mô tả", description_en: "Description",
      category_key: "apps", image_url: "https://example.invalid/product.png", processing_window: "Instant",
      duration_label: "30 days", warranty_policy: "7 days", quantity_limit: 2,
      customer_fields: ["email"], channels: { website: true, telegram: false }, sort_order: 4, featured: true,
    }] });
  } finally { globalThis.fetch = originalFetch; }
});

test("product listing falls back safely when the staging database lacks hybrid columns", async () => {
  const originalFetch = globalThis.fetch;
  const requests = [];
  globalThis.fetch = async (url) => {
    const requested = new URL(String(url));
    requests.push(requested);
    if (requests.length === 1) {
      return new Response(JSON.stringify({ code: "42703", message: "column web_store_products.title_en does not exist" }), {
        status: 400, headers: { "content-type": "application/json" },
      });
    }
    return new Response(JSON.stringify([{
      id: "11111111-1111-4111-8111-111111111111", sku: "V10-MOCK-159K", title: "Fixture",
      price_vnd: 180000, stock_on_hand: 1, stock_reserved: 0,
      active: true, source_mode: "MOCK",
    }]), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const response = await worker.fetch(new Request("https://shop.example/api/products"), sandboxEnv());
    assert.equal(response.status, 200);
    assert.equal(requests.length, 2, "only a missing-column response triggers the legacy read");
    assert.match(requests[0].searchParams.get("select"), /title_en/);
    assert.deepEqual(requests[1].searchParams.get("select").split(","), [
      "id", "sku", "title", "price_vnd", "stock_on_hand", "stock_reserved", "active", "source_mode",
    ]);
    assert.equal(requests[1].searchParams.get("active"), "eq.true");
    assert.equal(requests[1].searchParams.get("source_mode"), "eq.MOCK");
    const body = await response.json();
    assert.equal(body.products.length, 1);
    assert.equal(body.products[0].source_type, "UNCLASSIFIED");
    assert.deepEqual(body.products[0].channels, { website: true, telegram: false });
    assert.equal(body.products[0].stock_count, 1);
    assert.equal(body.products[0].customer_fields.length, 0);
    assert.deepEqual(body.products[0].description, { vi: "", en: "" }, "fallback does not read a column outside the staging grant");
  } finally { globalThis.fetch = originalFetch; }
});

test("product listing falls back safely when staging has only the base MOCK schema", async () => {
  const originalFetch = globalThis.fetch;
  const requested = [];
  globalThis.fetch = async (url) => {
    const parsed = new URL(String(url));
    requested.push(parsed);
    if (requested.length === 1) return new Response(JSON.stringify({
      code: "PGRST204", message: "Could not find the 'title_en' column of 'web_store_products' in the schema cache",
    }), { status: 400, headers: { "content-type": "application/json" } });
    return new Response(JSON.stringify([{
      id: "22222222-2222-4222-8222-222222222222", sku: "V10-MOCK-159K", title: "Fixture MOCK",
      price_vnd: 180000, stock_on_hand: 1, stock_reserved: 0,
      active: true, source_mode: "MOCK",
    }]), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const response = await worker.fetch(new Request("https://shop.example/api/products"), sandboxEnv());
    assert.equal(response.status, 200);
    assert.equal(requested.length, 2);
    assert.equal(requested[1].searchParams.get("select"), "id,sku,title,price_vnd,stock_on_hand,stock_reserved,active,source_mode");
    assert.equal(requested[1].searchParams.has("show_website"), false);
    assert.deepEqual((await response.json()).products[0], {
      id: "22222222-2222-4222-8222-222222222222", sku: "V10-MOCK-159K", name: "Fixture MOCK",
      name_vi: "Fixture MOCK", name_en: "Fixture MOCK", source_type: "UNCLASSIFIED",
      title: { vi: "Fixture MOCK", en: "Fixture MOCK" },
      description: { vi: "", en: "" },
      description_vi: "", description_en: "", price_vnd: 180000,
      promo_price_vnd: null, stock_count: 1, category_key: null, image_url: null, processing_window: "", duration_label: "",
      warranty_policy: "", quantity_limit: 1, customer_fields: [],
      channels: { website: true, telegram: false }, sort_order: 0, featured: false,
    });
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
      subAccount: "SBSEPAYX9KA2B7MN4QR",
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
      subAccount: "SBSEPAYX9KA2B7MN4QR", code: "TESTORDER123", transferType: "in", transferAmount: 1000,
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

const telegramSecret = "mock-telegram-webhook-secret-only";
const telegramEnv = (overrides = {}) => ({
  SUPABASE_URL: "https://db.example.invalid",
  SUPABASE_SERVICE_ROLE_KEY: "fixture-service-role-secret",
  TELEGRAM_WEBHOOK_SECRET: telegramSecret,
  TELEGRAM_BOT_USERNAME: "LHBAppPremiumAI_Bot",
  ...overrides,
});

function telegramStart({ updateId = 101, chatId = 5001, language = "vi", type = "private", text = "/start" } = {}) {
  return {
    update_id: updateId,
    message: { chat: { id: chatId, type }, from: { id: chatId, language_code: language }, text },
  };
}

function telegramRequest(update, headers = {}) {
  return new Request("https://shop.example/webhooks/telegram", {
    method: "POST",
    headers: { "content-type": "application/json", "x-telegram-bot-api-secret-token": telegramSecret, ...headers },
    body: typeof update === "string" ? update : JSON.stringify(update),
  });
}

test("Telegram webhook fails closed when disabled or unauthenticated before database access", async () => {
  const originalFetch = globalThis.fetch;
  let calls = 0;
  globalThis.fetch = async () => { calls += 1; throw new Error("unexpected database call"); };
  try {
    const disabled = await worker.fetch(telegramRequest(telegramStart()), {});
    assert.equal(disabled.status, 503);
    const unauthorized = await worker.fetch(telegramRequest(telegramStart(), { "x-telegram-bot-api-secret-token": "wrong" }), telegramEnv());
    assert.equal(unauthorized.status, 401);
    const wrongType = await worker.fetch(new Request("https://shop.example/webhooks/telegram", {
      method: "POST", headers: { "x-telegram-bot-api-secret-token": telegramSecret, "content-type": "text/plain" }, body: "{}",
    }), telegramEnv());
    assert.equal(wrongType.status, 415);
    assert.equal(calls, 0);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram webhook bounds and validates updates, ignores group messages, and queues private /start", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), body: JSON.parse(options.body) });
    if (String(url).endsWith("/answerPreCheckoutQuery")) return new Response(JSON.stringify({ ok: true, result: true }), { status: 200 });
    return new Response(JSON.stringify({ status: String(url).endsWith("/rpc/create_hybrid_product") ? "created" : "queued" }), { status: 200 });
  };
  try {
    const oversized = await worker.fetch(telegramRequest("x".repeat(32 * 1024 + 1)), telegramEnv());
    assert.equal(oversized.status, 413);
    const malformed = await worker.fetch(telegramRequest("{"), telegramEnv());
    assert.equal(malformed.status, 400);
    const invalidId = await worker.fetch(telegramRequest({ update_id: -1 }), telegramEnv());
    assert.equal(invalidId.status, 400);
    const group = await worker.fetch(telegramRequest(telegramStart({ type: "group" })), telegramEnv());
    assert.equal(group.status, 200);
    assert.deepEqual(await group.json(), { ok: true, ignored: true });
    const otherCommand = await worker.fetch(telegramRequest(telegramStart({ text: "/admin" })), telegramEnv());
    assert.equal(otherCommand.status, 200);
    assert.deepEqual(await otherCommand.json(), { ok: true, ignored: true }, "admin command fails closed without an owner allowlist");
    const otherBotCommand = await worker.fetch(telegramRequest(telegramStart({ text: "/start@SomeOtherBot" })), telegramEnv());
    assert.equal(otherBotCommand.status, 200, "commands for other bots are acknowledged without processing");
    assert.deepEqual(await otherBotCommand.json(), { ok: true, ignored: true });
    const paymentUpdate = await worker.fetch(telegramRequest({
      update_id: 102,
      message: { chat: { id: 5001, type: "private" }, from: { id: 5001 }, successful_payment: { currency: "XTR", total_amount: 1 } },
    }), telegramEnv());
    assert.equal(paymentUpdate.status, 400, "an incomplete successful_payment event is rejected before persistence");
    const preCheckoutUpdate = await worker.fetch(telegramRequest({ update_id: 103, pre_checkout_query: {
      id: "mock-only", from: { id: 5001, language_code: "vi" }, currency: "XTR", total_amount: 1, invoice_payload: "fixture-payload",
    } }), telegramEnv({ TELEGRAM_BOT_TOKEN: "telegram-fixture-token" }));
    assert.equal(preCheckoutUpdate.status, 200, "disabled Stars checkout is explicitly rejected instead of left retrying");
    assert.deepEqual(await preCheckoutUpdate.json(), { ok: true, status: "rejected_disabled" });
    const preCheckoutAnswer = calls.find((call) => call.url.endsWith("/answerPreCheckoutQuery"));
    assert.deepEqual(preCheckoutAnswer.body, {
      pre_checkout_query_id: "mock-only", ok: false,
      error_message: "Thanh toán Telegram Stars đang tắt.",
    });
    const privateStart = await worker.fetch(telegramRequest(telegramStart({ language: "vi-VN", text: "/start@LHBAppPremiumAI_Bot" })), telegramEnv());
    assert.equal(privateStart.status, 200);
    assert.deepEqual(await privateStart.json(), { ok: true, status: "queued" });
    const rpcCalls = calls.filter((call) => call.url.includes("/rpc/"));
    assert.equal(rpcCalls.length, 1);
    assert.match(rpcCalls[0].url, /\/rpc\/accept_telegram_store_screen$/);
    assert.deepEqual(rpcCalls[0].body, { p_update_id: 101, p_chat_id: 5001, p_locale: "vi", p_screen: "home", p_page: 1, p_category_key: null });
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram inline callbacks are private, idempotent, answered, and dispatched to functional storefront RPCs", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    const target = String(url);
    const body = options.body ? JSON.parse(options.body) : {};
    calls.push({ target, body });
    if (target.endsWith("/rpc/accept_telegram_store_screen")) return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
    if (target.includes("api.telegram.org")) return new Response(JSON.stringify({ ok: true, result: true }), { status: 200 });
    if (target.endsWith("/rpc/claim_telegram_outbox")) return new Response(JSON.stringify({ update_id: 301, chat_id: 5001, locale: "vi", message_text: "Danh mục", reply_markup: { inline_keyboard: [[{ text: "Chi tiết", callback_data: "shop:home" }]] } }), { status: 200 });
    if (target.endsWith("/rpc/finish_telegram_outbox")) return new Response(JSON.stringify({ updated: true }), { status: 200 });
    throw new Error("unexpected request");
  };
  try {
    const update = { update_id: 301, callback_query: { id: "callback-fixture", from: { id: 5001, language_code: "vi" }, data: "shop:products", message: { message_id: 1, chat: { id: 5001, type: "private" } } } };
    const request = (body) => telegramRequest(body);
    const context = { waitUntil(promise) { this.tasks ||= []; this.tasks.push(promise); } };
    const response = await worker.fetch(telegramRequest(update), telegramEnv({ TELEGRAM_BOT_TOKEN: "callback-fixture-token" }), context);
    assert.deepEqual(await response.json(), { ok: true, status: "queued" });
    await Promise.all(context.tasks);
    assert.deepEqual(calls.find((call) => call.target.endsWith("/rpc/accept_telegram_store_screen")).body, {
      p_update_id: 301, p_chat_id: 5001, p_locale: "vi", p_screen: "products", p_page: 1, p_category_key: null,
    });
    assert.equal(calls.filter((call) => call.target.endsWith("/answerCallbackQuery")).length, 1);
    const send = calls.find((call) => call.target.endsWith("/sendMessage"));
    assert.deepEqual(send.body.reply_markup, { inline_keyboard: [[{ text: "Chi tiết", callback_data: "shop:home" }]] });
    const ownerAction = { ...update, update_id: 303, callback_query: { ...update.callback_query,
      data: "admin:service:11111111-1111-4111-8111-111111111111:accepted" } };
    assert.equal(__test.privateTelegramCallback(ownerAction).data, ownerAction.callback_query.data);
    for (const data of ["shop:stars:history", "shop:stars:11111111-1111-4111-8111-111111111111", "shop:stars:refund:11111111-1111-4111-8111-111111111111"]) {
      const starsAction = { ...update, callback_query: { ...update.callback_query, data } };
      assert.equal(__test.privateTelegramCallback(starsAction).data, data);
    }
    assert.equal(__test.telegramUpdateRequestKey(303), __test.telegramUpdateRequestKey(303), "callback replay maps to a stable idempotency key");

    const invalid = { ...update, update_id: 302, callback_query: { ...update.callback_query, data: "shop:product:not-a-uuid" } };
    assert.deepEqual(await (await worker.fetch(telegramRequest(invalid), telegramEnv())).json(), { ok: true, ignored: true });
    assert.equal(__test.privateTelegramCallback(invalid), null);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram manual-service callback buttons require owner and route to the protected RPC", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, options = {}) => {
    const target = String(input); const body = options.body ? JSON.parse(options.body) : null; calls.push({ target, body });
    if (target.endsWith("/answerCallbackQuery")) return new Response(JSON.stringify({ ok: true }), { status: 200 });
    if (target.endsWith("/rpc/admin_set_manual_service_state_v2")) return new Response(JSON.stringify({ status: "updated" }), { status: 200 });
    if (target.endsWith("/rpc/claim_web_store_customer_service_notification")) return new Response("null", { status: 200 });
    return new Response("{}", { status: 200 });
  };
  try {
    const orderId = "11111111-1111-4111-8111-111111111111";
    const env = telegramEnv({ TELEGRAM_BOT_TOKEN: "callback-owner-fixture", TELEGRAM_ADMIN_IDS: "5001", SUPABASE_URL: "https://supabase.example", SUPABASE_SERVICE_ROLE_KEY: "fixture-only" });
    const update = (id, actor) => ({ update_id: id, callback_query: { id: `owner-${id}`, from: { id: actor }, data: `admin:service:${orderId}:accepted`, message: { chat: { id: actor, type: "private" } } } });
    const ctx = { waitUntil(promise) { this.tasks ||= []; this.tasks.push(promise); } };
    const accepted = await worker.fetch(telegramRequest(update(700, 5001)), env, ctx);
    assert.deepEqual(await accepted.json(), { ok: true, status: "updated" });
    await Promise.all(ctx.tasks);
    const mutation = calls.find((call) => call.target.endsWith("/rpc/admin_set_manual_service_state_v2"));
    assert.equal(mutation.body.p_actor_telegram_id, 5001);
    assert.equal(mutation.body.p_order_id, orderId);
    assert.equal(mutation.body.p_state, "accepted");
    assert.equal(mutation.body.p_request_key, __test.telegramUpdateRequestKey(700));
    const denied = await worker.fetch(telegramRequest(update(701, 5002)), env);
    assert.deepEqual(await denied.json(), { ok: true, status: "forbidden" });
    assert.equal(calls.filter((call) => call.target.endsWith("/rpc/admin_set_manual_service_state_v2")).length, 1);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram Admin command and callbacks are owner-only and use the durable Admin RPC", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, options = {}) => {
    const target = String(input); const body = options.body ? JSON.parse(options.body) : null; calls.push({ target, body });
    if (target.endsWith("/answerCallbackQuery")) return new Response(JSON.stringify({ ok: true }), { status: 200 });
    if (target.endsWith("/rpc/accept_telegram_admin_action")) return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
    if (target.endsWith("/rpc/claim_telegram_outbox")) return new Response("null", { status: 200 });
    return new Response("{}", { status: 200 });
  };
  try {
    const env = telegramEnv({ TELEGRAM_ADMIN_IDS: "5001", TELEGRAM_BOT_TOKEN: "admin-fixture", SUPABASE_URL: "https://supabase.example", SUPABASE_SERVICE_ROLE_KEY: "fixture-only" });
    const denied = await worker.fetch(telegramRequest(telegramStart({ text: "/admin", chatId: 5002 })), env);
    assert.deepEqual(await denied.json(), { ok: true, ignored: true });
    assert.equal(calls.some((call) => call.target.endsWith("/rpc/accept_telegram_admin_action")), false);

    const owner = await worker.fetch(telegramRequest(telegramStart({ text: "/admin" })), env);
    assert.deepEqual(await owner.json(), { ok: true, status: "queued" });
    const ctx = { waitUntil(promise) { this.tasks ||= []; this.tasks.push(promise); } };
    const callback = { update_id: 881, callback_query: { id: "admin-callback-fixture", from: { id: 5001 }, data: "admin:products", message: { chat: { id: 5001, type: "private" } } } };
    const forbiddenCallback = { ...callback, update_id: 882, callback_query: { ...callback.callback_query, from: { id: 5002 }, message: { chat: { id: 5002, type: "private" } } } };
    assert.deepEqual(await (await worker.fetch(telegramRequest(forbiddenCallback), env)).json(), { ok: true, status: "forbidden" });
    const allowed = await worker.fetch(telegramRequest(callback), env, ctx);
    assert.deepEqual(await allowed.json(), { ok: true, status: "queued" });
    await Promise.all(ctx.tasks);
    const adminCalls = calls.filter((call) => call.target.endsWith("/rpc/accept_telegram_admin_action"));
    assert.equal(adminCalls.length, 2);
    assert.equal(adminCalls[0].body.p_actor_telegram_id, 5001);
    assert.equal(adminCalls[0].body.p_action, "home");
    assert.equal(adminCalls[1].body.p_action, "products");
    assert.equal(calls.some((call) => call.target.endsWith("/rpc/admin_set_manual_service_state_v2") && call.body?.p_actor_telegram_id === 5002), false);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram storefront home, featured, category and paginated callbacks route to the server-owned screen RPC", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    const target = String(url);
    const body = options.body ? JSON.parse(options.body) : {};
    calls.push({ target, body });
    if (target.endsWith("/rpc/accept_telegram_store_screen")) return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
    if (target.includes("api.telegram.org")) return new Response(JSON.stringify({ ok: true, result: true }), { status: 200 });
    if (target.endsWith("/rpc/claim_telegram_outbox")) return new Response("null", { status: 200 });
    throw new Error("unexpected request");
  };
  try {
    const uuid = "123e4567-e89b-42d3-a456-426614174000";
    const cb = (updateId, data) => ({ update_id: updateId, callback_query: {
      id: `screen-${updateId}`, from: { id: 5001, language_code: "vi" }, data,
      message: { message_id: updateId, chat: { id: 5001, type: "private" } },
    } });
    const keys = ["shop:featured", "shop:page:products:2", "shop:page:categories:3", "shop:category:premium-apps:2", "shop:c:premium-apps:4"];
    for (const [index, data] of keys.entries()) {
      const response = await worker.fetch(telegramRequest(cb(350 + index, data)), telegramEnv({ TELEGRAM_BOT_TOKEN: "fixture-callback-token" }));
      assert.deepEqual(await response.json(), { ok: true, status: "queued" });
    }
    assert.deepEqual(calls.filter((call) => call.target.endsWith("/rpc/accept_telegram_store_screen")).map((call) => call.body), [
      { p_update_id: 350, p_chat_id: 5001, p_locale: "vi", p_screen: "featured", p_page: 1, p_category_key: null },
      { p_update_id: 351, p_chat_id: 5001, p_locale: "vi", p_screen: "products", p_page: 2, p_category_key: null },
      { p_update_id: 352, p_chat_id: 5001, p_locale: "vi", p_screen: "categories", p_page: 3, p_category_key: null },
      { p_update_id: 353, p_chat_id: 5001, p_locale: "vi", p_screen: "category", p_page: 2, p_category_key: "premium-apps" },
      { p_update_id: 354, p_chat_id: 5001, p_locale: "vi", p_screen: "category", p_page: 4, p_category_key: "premium-apps" },
    ]);
    assert.ok(__test.privateTelegramCallback(cb(355, `shop:cart:qty:${uuid}:10`)));
    assert.equal(__test.privateTelegramCallback(cb(356, `shop:cart:qty:${uuid}:11`)), null);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram mock cart callbacks enforce private-chat ownership and dispatch only bounded cart RPC actions", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    const target = String(url);
    const body = options.body ? JSON.parse(options.body) : {};
    calls.push({ target, body });
    if (target.endsWith("/rpc/accept_telegram_cart_action") || target.endsWith("/rpc/accept_telegram_cart_quantity")) return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
    if (target.includes("api.telegram.org")) return new Response(JSON.stringify({ ok: true, result: true }), { status: 200 });
    if (target.endsWith("/rpc/claim_telegram_outbox")) return new Response(JSON.stringify({ update_id: 401, chat_id: 5001, locale: "vi", message_text: "Mock cart", reply_markup: { inline_keyboard: [[{ text: "Continue", callback_data: "shop:products" }]] } }), { status: 200 });
    if (target.endsWith("/rpc/finish_telegram_outbox")) return new Response(JSON.stringify({ updated: true }), { status: 200 });
    throw new Error("unexpected request");
  };
  try {
    const uuid = "123e4567-e89b-42d3-a456-426614174000";
    const callback = (updateId, data, chatId = 5001, fromId = chatId) => ({
      update_id: updateId,
      callback_query: { id: `cart-${updateId}`, from: { id: fromId, language_code: "vi" }, data,
        message: { message_id: updateId, chat: { id: chatId, type: "private" } } },
    });
    const request = (body) => telegramRequest(body);
    const context = { waitUntil(promise) { this.tasks ||= []; this.tasks.push(promise); } };
    const env = telegramEnv({ TELEGRAM_BOT_TOKEN: "callback-fixture-token" });
    for (const [updateId, data, action, productId] of [
      [401, "shop:cart", "view", null],
      [402, `shop:cart:add:${uuid}`, "add", uuid],
      [403, `shop:cart:remove:${uuid}`, "remove", uuid],
      [404, "shop:cart:clear", "clear", null],
      [405, "shop:cart:clear:yes", "clear_confirm", null],
      [406, "shop:cart:clear:no", "clear_cancel", null],
    ]) {
      const response = await worker.fetch(request(callback(updateId, data)), env, context);
      assert.deepEqual(await response.json(), { ok: true, status: "queued" });
      assert.deepEqual(calls.find((call) => call.target.endsWith("/rpc/accept_telegram_cart_action") && call.body.p_update_id === updateId).body, {
        p_update_id: updateId, p_chat_id: 5001, p_locale: "vi", p_action: action, p_product_id: productId,
      });
    }
    const quantityTap = await worker.fetch(request(callback(407, `shop:cart:qty:${uuid}:4`)), env, context);
    assert.deepEqual(await quantityTap.json(), { ok: true, status: "queued" });
    assert.deepEqual(calls.find((call) => call.target.endsWith("/rpc/accept_telegram_cart_quantity")).body, {
      p_update_id: 407, p_chat_id: 5001, p_locale: "vi", p_product_id: uuid, p_quantity: 4,
    });
    await Promise.all(context.tasks);
    assert.equal(calls.filter((call) => call.target.endsWith("/answerCallbackQuery")).length, 7);
    assert.equal(__test.privateTelegramCallback(callback(407, "shop:cart", 5001, 5002)), null, "mismatched actor and private chat is ignored");
    assert.equal(__test.privateTelegramCallback({ ...callback(408, "shop:cart"), callback_query: { ...callback(408, "shop:cart").callback_query, message: { chat: { id: -10, type: "group" } } } }), null, "group chat callbacks are ignored");
    assert.equal(__test.privateTelegramCallback(callback(409, `shop:cart:add:${uuid}`.repeat(2))), null, "oversized callback payload is rejected");
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram menu, search, product, identity, admin, and language commands route to deduplicated RPCs", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  const seenUpdates = new Set();
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), body: JSON.parse(options.body) });
    const updateId = calls.at(-1).body.p_update_id;
    if (seenUpdates.has(updateId)) return new Response(JSON.stringify({ status: "duplicate" }), { status: 200 });
    seenUpdates.add(updateId);
    return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
  };
  try {
    for (const [updateId, text] of [[201, "/catalog"], [202, "/admin"], [203, "/language"], [204, "/unsupported"], [205, "/menu"], [206, "/search V10 Test"], [207, "/product V10-MOCK-159K"], [208, "/myid"], [209, "/categories"], [210, "/search"], [211, "/featured"]]) {
      const response = await worker.fetch(telegramRequest(telegramStart({ updateId, text })), telegramEnv({ TELEGRAM_ADMIN_IDS: "5001" }));
      assert.equal(response.status, 200);
      assert.deepEqual(await response.json(), { ok: true, status: "queued" });
    }
    const replay = await worker.fetch(telegramRequest(telegramStart({ updateId: 203, text: "/language" })), telegramEnv({ TELEGRAM_ADMIN_IDS: "5001" }));
    assert.equal(replay.status, 200);
    assert.deepEqual(await replay.json(), { ok: true, status: "duplicate" });
    assert.equal(calls.length, 12);
    assert.match(calls[0].url, /\/rpc\/accept_telegram_store_screen$/);
    assert.match(calls[1].url, /\/rpc\/accept_telegram_admin_action$/);
    assert.deepEqual(calls[1].body, { p_update_id: 202, p_actor_telegram_id: 5001, p_chat_id: 5001, p_locale: "vi", p_action: "home", p_target_id: null, p_value: null, p_page: 1 });
    assert.match(calls[2].url, /\/rpc\/accept_telegram_language_preference$/);
    assert.deepEqual(calls[2].body, { p_update_id: 203, p_chat_id: 5001, p_fallback_locale: "vi", p_selection: "" });
    assert.match(calls[3].url, /\/rpc\/accept_telegram_store_screen$/);
    assert.match(calls[4].url, /\/rpc\/accept_telegram_store_screen$/);
    assert.deepEqual(calls[4].body, { p_update_id: 205, p_chat_id: 5001, p_locale: "vi", p_screen: "home", p_page: 1, p_category_key: null });
    assert.match(calls[5].url, /\/rpc\/accept_telegram_product_query$/);
    assert.deepEqual(calls[5].body, { p_update_id: 206, p_chat_id: 5001, p_locale: "vi", p_action: "search", p_query: "V10 Test" });
    assert.match(calls[6].url, /\/rpc\/accept_telegram_product_query$/);
    assert.deepEqual(calls[6].body, { p_update_id: 207, p_chat_id: 5001, p_locale: "vi", p_action: "product", p_query: "V10-MOCK-159K" });
    assert.match(calls[7].url, /\/rpc\/accept_telegram_identity$/);
    assert.deepEqual(calls[7].body, { p_update_id: 208, p_chat_id: 5001, p_actor_telegram_id: 5001, p_locale: "vi" });
    assert.deepEqual(calls.slice(8, 11).map(({ body }) => body.p_screen), ["categories", "search", "featured"]);
  } finally { globalThis.fetch = originalFetch; }
});

test("a newly accepted Telegram command schedules immediate outbox delivery without duplicating replays", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  let accepted = false;
  globalThis.fetch = async (url, options = {}) => {
    const target = String(url);
    const body = options.body ? JSON.parse(options.body) : {};
    calls.push({ url: target, body });
    if (target.endsWith("/rpc/accept_telegram_store_screen")) {
      if (accepted) return new Response(JSON.stringify({ status: "duplicate" }), { status: 200 });
      accepted = true;
      return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
    }
    if (target.endsWith("/rpc/claim_telegram_outbox")) {
      return new Response(JSON.stringify({ update_id: 101, chat_id: 5001, locale: "en" }), { status: 200 });
    }
    if (target.includes("api.telegram.org")) return new Response(JSON.stringify({ ok: true }), { status: 200 });
    if (target.endsWith("/rpc/finish_telegram_outbox")) return new Response("{}", { status: 200 });
    throw new Error("unexpected request");
  };
  try {
    const waits = [];
    const context = { waitUntil(promise) { waits.push(promise); } };
    const first = await worker.fetch(telegramRequest(telegramStart()), telegramEnv({ TELEGRAM_BOT_TOKEN: "fixture-token" }), context);
    assert.deepEqual(await first.json(), { ok: true, status: "queued" });
    assert.equal(waits.length, 1);
    await Promise.all(waits);
    assert.equal(calls.filter((call) => call.url.includes("api.telegram.org")).length, 1);

    const replay = await worker.fetch(telegramRequest(telegramStart()), telegramEnv({ TELEGRAM_BOT_TOKEN: "fixture-token" }), context);
    assert.deepEqual(await replay.json(), { ok: true, status: "duplicate" });
    assert.equal(waits.length, 1, "duplicate updates do not schedule a second send");
    assert.equal(calls.filter((call) => call.url.includes("api.telegram.org")).length, 1);
  } finally { globalThis.fetch = originalFetch; }
});

test("hybrid catalog command uses its catalog RPC and product creation fails closed for unlisted admins", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), body: JSON.parse(options.body) });
    return new Response(JSON.stringify({ status: String(url).endsWith("/rpc/create_hybrid_product") ? "created" : "queued" }), { status: 200 });
  };
  try {
    const catalog = await worker.fetch(telegramRequest(telegramStart({ text: "/products" })), telegramEnv());
    assert.deepEqual(await catalog.json(), { ok: true, status: "queued" });
    assert.match(calls[0].url, /\/rpc\/accept_telegram_store_screen$/);
    assert.deepEqual(calls[0].body, { p_update_id: 101, p_chat_id: 5001, p_locale: "vi", p_screen: "products", p_page: 1, p_category_key: null });

    const product = {
      source_type: "MANUAL_SERVICE", sku: "SERVICE-MOCK-1", title_vi: "Hỗ trợ kỹ thuật",
      title_en: "Technical support", description_vi: "Chỉ yêu cầu thông tin cần thiết.",
      description_en: "Only request necessary information.", price_vnd: 25000, cost_vnd: 0,
      stock_on_hand: 20, quantity_limit: 1, sort_order: 0,
    };
    const denied = await worker.fetch(telegramRequest(telegramStart({ text: `/admin_product_add ${JSON.stringify(product)}` })), telegramEnv());
    assert.deepEqual(await denied.json(), { ok: true, ignored: true });
    assert.equal(calls.length, 1, "unlisted Telegram users cannot invoke the product creation RPC");

    const allowed = await worker.fetch(telegramRequest(telegramStart({ text: `/admin_product_add ${JSON.stringify(product)}` })), telegramEnv({ TELEGRAM_ADMIN_IDS: "5001" }));
    assert.deepEqual(await allowed.json(), { ok: true, status: "created" });
    assert.match(calls[1].url, /\/rpc\/create_hybrid_product$/);
    assert.deepEqual(calls[1].body, {
      p_update_id: 101, p_chat_id: 5001, p_actor_telegram_id: 5001, p_product: product,
    });
  } finally { globalThis.fetch = originalFetch; }
});

test("catalog command degrades to the durable welcome only when its RPC is absent", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push(String(url));
    if (calls.at(-1).endsWith("/rpc/accept_telegram_store_screen")) {
      return new Response(JSON.stringify({ code: "PGRST202", message: "function is not in schema cache" }), { status: 404 });
    }
    return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
  };
  try {
    const response = await worker.fetch(telegramRequest(telegramStart({ text: "/products" })), telegramEnv());
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true, status: "queued" });
    assert.match(calls[0], /\/rpc\/accept_telegram_store_screen$/);
    assert.match(calls[1], /\/rpc\/accept_telegram_start$/);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram search and product detail input is bounded and invalid queries never reach the RPC", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), body: JSON.parse(options.body) });
    return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
  };
  try {
    for (const [updateId, text] of [[301, "/search "], [302, `/search ${"x".repeat(81)}`], [303, "/product sku/with/slash"]]) {
      const response = await worker.fetch(telegramRequest(telegramStart({ updateId, text })), telegramEnv());
      assert.equal(response.status, 200);
      assert.match(calls.at(-1).url, /\/rpc\/accept_telegram_store_screen$/);
    }
    const valid = await worker.fetch(telegramRequest(telegramStart({ updateId: 304, text: "/product sku-1" })), telegramEnv());
    assert.deepEqual(await valid.json(), { ok: true, status: "queued" });
    assert.equal(calls.length, 4);
    assert.match(calls[3].url, /\/rpc\/accept_telegram_product_query$/);
    assert.equal(calls[3].body.p_query, "sku-1");
  } finally { globalThis.fetch = originalFetch; }
});

test("hybrid Telegram product creation rejects unknown fields without logging submitted values", async () => {
  const originalFetch = globalThis.fetch;
  let calls = 0;
  globalThis.fetch = async () => { calls += 1; return new Response(JSON.stringify({ status: "invalid_product" })); };
  try {
    const diagnostics = [];
    const originalInfo = console.info;
    const originalWarn = console.warn;
    console.info = (...args) => diagnostics.push(JSON.stringify(args));
    console.warn = (...args) => diagnostics.push(JSON.stringify(args));
    try {
      const response = await worker.fetch(telegramRequest(telegramStart({
        text: "/admin_product_add {\"password\":\"fixture-secret-value\"}",
      })), telegramEnv({ TELEGRAM_ADMIN_IDS: "5001" }));
      assert.deepEqual(await response.json(), { ok: true, status: "rejected" });
      assert.equal(calls, 1, "strict product-field validation is performed by the database RPC");
      assert.equal(diagnostics.join("\n").includes("fixture-secret-value"), false);
    } finally { console.info = originalInfo; console.warn = originalWarn; }
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram language preference is explicit, private, replay-safe at the RPC seam, and used for later replies", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    const path = new URL(String(url)).pathname;
    const body = JSON.parse(options.body);
    calls.push({ path, body });
    if (path.endsWith("/rpc/resolve_telegram_locale")) return new Response(JSON.stringify({ locale: "en" }));
    if (path.endsWith("/rpc/accept_telegram_language_preference")) return new Response(JSON.stringify({ status: "queued" }));
    if (path.endsWith("/rpc/accept_telegram_store_screen")) return new Response(JSON.stringify({ status: "queued" }));
    throw new Error("unexpected RPC");
  };
  try {
    const env = telegramEnv({ TELEGRAM_LANGUAGE_PREFERENCES_ENABLED: "1" });
    const selected = await worker.fetch(telegramRequest(telegramStart({ updateId: 901, language: "vi-VN", text: "/language en" })), env);
    assert.deepEqual(await selected.json(), { ok: true, status: "queued" });
    assert.equal(calls[0].path.endsWith("/rpc/accept_telegram_language_preference"), true);
    assert.deepEqual(calls[0].body, { p_update_id: 901, p_chat_id: 5001, p_fallback_locale: "vi", p_selection: "en" });

    const menu = await worker.fetch(telegramRequest(telegramStart({ updateId: 902, language: "vi-VN", text: "/menu" })), env);
    assert.deepEqual(await menu.json(), { ok: true, status: "queued" });
    assert.equal(calls[1].path.endsWith("/rpc/resolve_telegram_locale"), true);
    assert.deepEqual(calls[1].body, { p_chat_id: 5001, p_fallback_locale: "vi" });
    assert.equal(calls[2].path.endsWith("/rpc/accept_telegram_store_screen"), true);
    assert.equal(calls[2].body.p_locale, "en", "saved choice overrides the Vietnamese default for the menu");
  } finally { globalThis.fetch = originalFetch; }
});

test("product lifecycle changes require the numeric Telegram admin allowlist and call only the private RPC", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), body: JSON.parse(options.body) });
    return new Response(JSON.stringify({ status: "updated", state: "hidden", active: false }), { status: 200 });
  };
  const productId = "b9ea88a5-2648-4c44-82ae-cb286ac12009";
  try {
    const denied = await worker.fetch(telegramRequest(telegramStart({ text: `/admin_product_state ${productId} hidden` })), telegramEnv({ TELEGRAM_ADMIN_IDS: "9000" }));
    assert.deepEqual(await denied.json(), { ok: true, ignored: true });
    assert.equal(calls.length, 0, "non-owner command never reaches the service-role RPC");

    const allowed = await worker.fetch(telegramRequest(telegramStart({ text: `/admin_product_state ${productId} hidden` })), telegramEnv({ TELEGRAM_ADMIN_IDS: "5001" }));
    assert.deepEqual(await allowed.json(), { ok: true, status: "updated" });
    assert.equal(calls.length, 1);
    assert.match(calls[0].url, /\/rpc\/set_hybrid_product_state$/);
    assert.deepEqual(calls[0].body, {
      p_update_id: 101, p_chat_id: 5001, p_actor_telegram_id: 5001,
      p_product_id: productId, p_state: "hidden",
    });
  } finally { globalThis.fetch = originalFetch; }
});

test("manual service owner notification is fail-closed and marked once after send", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).endsWith("/rpc/claim_web_store_owner_notification")) {
      return new Response(JSON.stringify({ id: "notification-fixture", chat_id: 5001, text: "Manual service paid · fixture" }));
    }
    if (String(url).includes("api.telegram.org")) return new Response(JSON.stringify({ ok: true }));
    if (String(url).endsWith("/rpc/finish_web_store_owner_notification")) return new Response(JSON.stringify({ updated: true }));
    throw new Error("unexpected request");
  };
  try {
    await __test.sendOwnerNotificationOne(telegramEnv({
      TELEGRAM_BOT_TOKEN: "test-token-only", TELEGRAM_OWNER_CHAT_ID: "5001",
    }));
    assert.deepEqual(calls.map((call) => call.url.split("/").at(-1)), [
      "claim_web_store_owner_notification", "sendMessage", "finish_web_store_owner_notification",
    ]);
    assert.deepEqual(JSON.parse(calls[1].options.body), { chat_id: 5001, text: "Manual service paid · fixture" });
    assert.deepEqual(JSON.parse(calls[2].options.body), { p_id: "notification-fixture", p_sent: true });
    calls.length = 0;
    await __test.sendOwnerNotificationOne(telegramEnv({ TELEGRAM_BOT_TOKEN: "test-token-only" }));
    assert.equal(calls.length, 0, "notifications are not routed anywhere until a verified owner chat ID exists");
  } finally { globalThis.fetch = originalFetch; }
});

test("customer delivery honors Telegram retry_after and sends uncertain transport results to review", async () => {
  const originalFetch = globalThis.fetch;
  const outcomes = [];
  let telegramMode = "rate-limited";
  globalThis.fetch = async (url, options = {}) => {
    const value = String(url);
    if (value.endsWith("/rpc/claim_web_store_customer_delivery")) {
      return new Response(JSON.stringify({ order_id: "00000000-0000-4000-8000-000000000321", chat_id: 5001,
        delivery_kind: "MOCK_SUPPLIER", payload_ciphertexts: [] }));
    }
    if (value.includes("api.telegram.org")) {
      if (telegramMode === "transport-failure") throw new TypeError("fixture network reset");
      return new Response(JSON.stringify({ ok: false, error_code: 429, parameters: { retry_after: 11 } }), { status: 429 });
    }
    if (value.endsWith("/rpc/finish_web_store_customer_delivery_v2")) {
      outcomes.push(JSON.parse(options.body));
      return new Response(JSON.stringify({ status: "recorded" }));
    }
    throw new Error("unexpected request");
  };
  const env = { PAYMENT_MODE: "MOCK", SUPPLIER_MODE: "MOCK", CHECKOUT_ENABLED: "0",
    TELEGRAM_BOT_TOKEN: "fixture-token-only", INVENTORY_ENCRYPTION_KEY: "aa".repeat(32),
    SUPABASE_URL: "https://db.fixture.invalid", SUPABASE_SERVICE_ROLE_KEY: "fixture-service-key-only" };
  try {
    await __test.sendCustomerDeliveryOne(env);
    telegramMode = "transport-failure";
    await __test.sendCustomerDeliveryOne(env);
    assert.deepEqual(outcomes, [
      { p_order_id: "00000000-0000-4000-8000-000000000321", p_outcome: "rejected", p_error_code: "TELEGRAM_RATE_LIMITED", p_retry_after_seconds: 11 },
      { p_order_id: "00000000-0000-4000-8000-000000000321", p_outcome: "uncertain", p_error_code: "TELEGRAM_TRANSPORT_UNCERTAIN", p_retry_after_seconds: null },
    ]);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram update replay is acknowledged without creating another queued reply", async () => {
  const originalFetch = globalThis.fetch;
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    return new Response(JSON.stringify({ status: "duplicate" }), { status: 200 });
  };
  try {
    const response = await worker.fetch(telegramRequest(telegramStart()), telegramEnv());
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true, status: "duplicate" });
    assert.equal(calls, 1);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram webhook asks Telegram to retry when durable update persistence fails", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response("database unavailable", { status: 503 });
  try {
    const response = await worker.fetch(telegramRequest(telegramStart()), telegramEnv());
    assert.equal(response.status, 503);
    assert.deepEqual(await response.json(), { error: "update_unavailable" });
  } finally { globalThis.fetch = originalFetch; }
});

test("scheduled Telegram delivery uses the encrypted-store token and marks uncertain sends for review", async () => {
  const originalFetch = globalThis.fetch;
  const originalInfo = console.info;
  const originalWarn = console.warn;
  const calls = [];
  const diagnostics = [];
  console.info = (...args) => diagnostics.push(JSON.stringify(args));
  console.warn = (...args) => diagnostics.push(JSON.stringify(args));
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).endsWith("/rpc/claim_telegram_outbox")) {
      return new Response(JSON.stringify({ update_id: 101, chat_id: 5001, locale: "en" }), { status: 200 });
    }
    if (String(url).includes("api.telegram.org")) return new Response(JSON.stringify({ ok: false }), { status: 200 });
    return new Response("{}", { status: 200 });
  };
  try {
    const waits = [];
    await worker.scheduled({}, telegramEnv({ PAYMENT_MODE: "MOCK", SUPPLIER_MODE: "MOCK", TELEGRAM_BOT_TOKEN: "mock-token-not-a-real-credential" }), {
      waitUntil(promise) { waits.push(promise); },
    });
    await Promise.all(waits);
    const renderedDiagnostics = diagnostics.join("\n");
    assert.match(renderedDiagnostics, /"event":"scheduled","outcome":"started"/);
    assert.equal(renderedDiagnostics.includes("mock-token-not-a-real-credential"), false);
    assert.equal(renderedDiagnostics.includes(telegramSecret), false);
    const telegramCall = calls.find((call) => call.url.includes("api.telegram.org"));
    assert.ok(telegramCall);
    assert.match(telegramCall.url, /mock-token-not-a-real-credential\/sendMessage$/);
    assert.deepEqual(JSON.parse(telegramCall.options.body), {
      chat_id: 5001,
      text: "LHBAppPremiumAI Shop | AI & Premium Apps\nAll Your Premium Apps in One Place.\n\n/menu — main menu\n/products — browse catalog\n/search <keyword> — search products\n/product <SKU> — product details\n\nSupport: @Lehoaibao09\nPayments and ordering are disabled during testing.",
    });
    const finish = calls.find((call) => call.url.endsWith("/rpc/finish_telegram_outbox"));
    assert.ok(finish);
    assert.deepEqual(JSON.parse(finish.options.body), { p_update_id: 101, p_sent: false });
  } finally {
    globalThis.fetch = originalFetch;
    console.info = originalInfo;
    console.warn = originalWarn;
  }
});

test("Telegram setup verifies bot identity and registers only the fixed HTTPS route", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  let webhook = "";
  globalThis.fetch = async (url, options = {}) => {
    const path = String(url).split("/").at(-1);
    const body = options.body ? JSON.parse(options.body) : undefined;
    calls.push({ path, body });
    if (path === "getMe") return new Response(JSON.stringify({ ok: true, result: { is_bot: true, username: "LHBAppPremiumAI_Bot" } }));
    if (path === "getWebhookInfo") return new Response(JSON.stringify({ ok: true, result: { url: webhook } }));
    if (path === "setWebhook") { webhook = body.url; return new Response(JSON.stringify({ ok: true, result: true })); }
    throw new Error("unexpected Telegram method");
  };
  try {
    const env = telegramEnv({
      TELEGRAM_BOT_TOKEN: "mock-token-only",
      TELEGRAM_WEBHOOK_URL: "https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/webhooks/telegram",
    });
    assert.equal(await __test.ensureTelegramWebhook(env, Date.now() + 100000000), true);
    assert.deepEqual(calls.map((call) => call.path), ["getMe", "getWebhookInfo", "setWebhook", "getWebhookInfo"]);
    assert.deepEqual(calls[2].body, {
      url: env.TELEGRAM_WEBHOOK_URL,
      secret_token: telegramSecret,
      allowed_updates: ["message", "callback_query", "pre_checkout_query"],
      max_connections: 10,
    });
    calls.length = 0;
    assert.equal(await __test.ensureTelegramWebhook(env, Date.now() + 100000001), true);
    assert.deepEqual(calls, [], "successful webhook setup is cached for six hours per Worker isolate");
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram setup reconciles a mismatched webhook without dropping pending updates", async () => {
  const originalFetch = globalThis.fetch;
  const originalInfo = console.info;
  const originalWarn = console.warn;
  const calls = [];
  const diagnostics = [];
  console.info = (...args) => diagnostics.push(JSON.stringify(args));
  console.warn = (...args) => diagnostics.push(JSON.stringify(args));
  let webhook = "https://old.example/hook";
  globalThis.fetch = async (url, options = {}) => {
    const path = String(url).split("/").at(-1);
    calls.push(path);
    if (path === "getMe") return new Response(JSON.stringify({ ok: true, result: { is_bot: true, username: "LHBAppPremiumAI_Bot" } }));
    if (path === "getWebhookInfo") return new Response(JSON.stringify({ ok: true, result: { url: webhook, pending_update_count: 2, last_error_message: "redacted fixture error", last_error_date: 123 } }));
    if (path === "setWebhook") {
      const body = JSON.parse(options.body);
      assert.equal(body.url, "https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/webhooks/telegram");
      assert.equal(Object.hasOwn(body, "drop_pending_updates"), false);
      webhook = body.url;
      return new Response(JSON.stringify({ ok: true, result: true }));
    }
    throw new Error("unexpected Telegram method");
  };
  try {
    const env = telegramEnv({
      TELEGRAM_BOT_TOKEN: "mock-token-only",
      TELEGRAM_WEBHOOK_URL: "https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/webhooks/telegram",
    });
    assert.equal(await __test.ensureTelegramWebhook(env, Date.now() + 200000000), true);
    assert.deepEqual(calls, ["getMe", "getWebhookInfo", "setWebhook", "getWebhookInfo"]);
    const renderedDiagnostics = diagnostics.join("\n");
    for (const forbidden of [env.TELEGRAM_BOT_TOKEN, telegramSecret, env.TELEGRAM_WEBHOOK_URL, "redacted fixture error"]) {
      assert.equal(renderedDiagnostics.includes(forbidden), false, `diagnostics must not contain ${forbidden}`);
    }
    assert.match(renderedDiagnostics, /"url_matches":false/);
    assert.match(renderedDiagnostics, /"pending_count":2/);
    assert.match(renderedDiagnostics, /"last_error_present":true/);
    assert.equal(await __test.ensureTelegramWebhook({ ...env, TELEGRAM_WEBHOOK_SECRET: "secret with spaces" }, Date.now() + 200000001), false);
  } finally {
    globalThis.fetch = originalFetch;
    console.info = originalInfo;
    console.warn = originalWarn;
  }
});

async function telegramLoginHash(token, data) {
  const check = Object.keys(data).sort().map((key) => `${key}=${data[key]}`).join("\n");
  const secretKey = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(token)));
  const key = await crypto.subtle.importKey("raw", secretKey, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const bytes = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(check)));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

test("Telegram Login Widget verifies owner allowlist, signature and freshness", async () => {
  const token = "123456:telegram-admin-fixture-token";
  const env = { TELEGRAM_BOT_TOKEN: token, TELEGRAM_ADMIN_IDS: "88001, 88002" };
  const data = { id: "88001", auth_date: String(now), first_name: "Owner", username: "owner_fixture" };
  const payload = { ...data, hash: await telegramLoginHash(token, data) };
  assert.equal(await __test.verifyTelegramLoginPayload(payload, env, now), true);
  assert.equal(await __test.verifyTelegramLoginPayload({ ...payload, id: "88003" }, env, now), false);
  assert.equal(await __test.verifyTelegramLoginPayload({ ...payload, auth_date: String(now - 301) }, env, now), false);
  assert.equal(await __test.verifyTelegramLoginPayload({ ...payload, first_name: "forged" }, env, now), false);
  assert.equal(await __test.verifyTelegramLoginPayload({ ...payload, unexpected: "field" }, env, now), false);
});

test("owner Admin cookie is signed, short-lived, and rechecks current allowlist", async () => {
  const env = { TELEGRAM_BOT_TOKEN: "123456:telegram-admin-fixture-token", TELEGRAM_ADMIN_IDS: "88001" };
  const session = await __test.createAdminSession("88001", env, now);
  assert.ok(session);
  const request = new Request("https://shop.example/admin", { headers: { cookie: `${__test.ADMIN_SESSION_COOKIE}=${session.value}` } });
  assert.equal(await __test.verifyAdminSession(request, env, now), "88001");
  const parts = session.value.split(".");
  parts[1] = `${parts[1].slice(0, -1)}${parts[1].endsWith("0") ? "1" : "0"}`;
  const forged = new Request("https://shop.example/admin", { headers: { cookie: `${__test.ADMIN_SESSION_COOKIE}=${parts.join(".")}` } });
  assert.equal(await __test.verifyAdminSession(forged, env, now), false);
  assert.equal(await __test.verifyAdminSession(request, { ...env, TELEGRAM_ADMIN_IDS: "88002" }, now), false);
  assert.equal(await __test.verifyAdminSession(request, env, now + 901), false);
});

test("Admin APIs fail closed before authentication and login requires same origin", async () => {
  const denied = await worker.fetch(new Request("https://shop.example/api/admin/overview"), {});
  assert.equal(denied.status, 401);
  const manualQueueDenied = await worker.fetch(new Request("https://shop.example/api/admin/manual-services"), {});
  assert.equal(manualQueueDenied.status, 401);
  const auditDenied = await worker.fetch(new Request("https://shop.example/api/admin/audit"), {});
  assert.equal(auditDenied.status, 401);
  const inventoryDenied = await worker.fetch(new Request("https://shop.example/api/admin/inventory"), {});
  assert.equal(inventoryDenied.status, 401);
  const ledgerDenied = await worker.fetch(new Request("https://shop.example/api/admin/ledger"), {});
  assert.equal(ledgerDenied.status, 401);
  const manualMutationDenied = await worker.fetch(new Request("https://shop.example/api/admin/manual-services/11111111-1111-4111-8111-111111111111/state", {
    method: "POST", headers: { "content-type": "application/json", "idempotency-key": "22222222-2222-4222-8222-222222222222", origin: "https://shop.example" },
    body: JSON.stringify({ state: "completed" }),
  }), {});
  assert.equal(manualMutationDenied.status, 401);
  const response = await worker.fetch(new Request("https://shop.example/api/admin/session", {
    method: "POST", headers: { origin: "https://attacker.example", "content-type": "application/json" }, body: "{}",
  }), {});
  assert.equal(response.status, 403);
});

test("Admin financial ledger is owner-session gated and calls only the bounded read RPC", async () => {
  const originalFetch = globalThis.fetch;
  const entry = { id: 19, order_id: "fixture-order-id", entry_type: "mock_supplier_cost", amount_vnd: 159000, currency: "VND", created_at: "2026-12-12T01:00:00Z" };
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), method: options.method, body: options.body });
    return new Response(JSON.stringify([entry]), { status: 200 });
  };
  try {
    const env = { TELEGRAM_BOT_API_TOKEN: "123456:admin-ledger-fixture-token", TELEGRAM_BOT_TOKEN: "123456:admin-ledger-fixture-token",
      TELEGRAM_ADMIN_IDS: "88001", SUPABASE_URL: "https://db.example.invalid", SUPABASE_SERVICE_ROLE_KEY: "fixture-service-role-secret" };
    const session = await __test.createAdminSession("88001", env, now);
    const response = await worker.fetch(new Request("https://shop.example/api/admin/ledger", {
      headers: { cookie: `${__test.ADMIN_SESSION_COOKIE}=${session.value}` },
    }), env);
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { entries: [entry] });
    assert.equal(calls.length, 1);
    assert.match(calls[0].url, /\/rpc\/admin_list_financial_ledger$/);
    assert.equal(calls[0].method, "POST");
    assert.equal(calls[0].body, "{}");
  } finally { globalThis.fetch = originalFetch; }
});

test("SePay owner reconciliation rejects transaction IDs outside JavaScript's safe integer range", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), body: options.body });
    return new Response("[]", { status: 200 });
  };
  try {
    const env = { TELEGRAM_BOT_API_TOKEN: "123456:sepay-reconcile-fixture-token", TELEGRAM_BOT_TOKEN: "123456:sepay-reconcile-fixture-token",
      TELEGRAM_ADMIN_IDS: "88001", SUPABASE_URL: "https://db.example.invalid", SUPABASE_SERVICE_ROLE_KEY: "fixture-service-role-secret",
      PAYMENT_MODE: "SANDBOX", CHECKOUT_ENABLED: "1" };
    const session = await __test.createAdminSession("88001", env, now);
    const response = await worker.fetch(new Request("https://shop.example/api/admin/sepay/reconciliation/9007199254740992", {
      method: "POST", headers: { cookie: `${__test.ADMIN_SESSION_COOKIE}=${session.value}`, origin: "https://shop.example",
        "content-type": "application/json", "idempotency-key": "a35497cb-bfd8-4447-83e9-d7db8c5e546a" },
      body: JSON.stringify({ order_id: "11111111-1111-4111-8111-111111111111", note: "Unsafe transaction id fixture." }),
    }), env);
    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), { error: "invalid_request" });
    assert.equal(calls.length, 0, "unsafe numeric coercion never reaches the reconciliation RPC");
  } finally { globalThis.fetch = originalFetch; }
});

test("Admin route uses the extensionless asset URL and permits Telegram Login Widget origins", async () => {
  let assetPath = "";
  const result = await worker.fetch(new Request("https://shop.example/admin"), {
    ASSETS: { fetch: async (request) => { assetPath = new URL(request.url).pathname; return new Response("admin"); } },
  });
  assert.equal(assetPath, "/admin");
  assert.equal(await result.text(), "admin");
  assert.match(result.headers.get("content-security-policy"), /https:\/\/telegram\.org/);
  assert.match(result.headers.get("content-security-policy"), /script-src[^;]*'unsafe-eval'/);
  assert.match(result.headers.get("content-security-policy"), /frame-src https:\/\/oauth\.telegram\.org/);
  const storefront = await worker.fetch(new Request("https://shop.example/"), {
    ASSETS: { fetch: async () => new Response("storefront") },
  });
  assert.doesNotMatch(storefront.headers.get("content-security-policy"), /unsafe-eval/);
});

test("Telegram Stars pre-checkout database timeout returns a rejection within the Bot API deadline", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    const target = String(url);
    calls.push(target);
    if (target.includes("/rpc/validate_telegram_stars_precheckout")) {
      return new Promise((_, reject) => options.signal.addEventListener("abort", () => reject(new Error("fixture timeout")), { once: true }));
    }
    if (target.endsWith("/answerPreCheckoutQuery")) return new Response(JSON.stringify({ ok: true, result: true }), { status: 200 });
    throw new Error("unexpected fixture request");
  };
  try {
    const started = Date.now();
    const response = await worker.fetch(telegramRequest({ update_id: 19103, pre_checkout_query: {
      id: "stars-timeout-fixture", from: { id: 5001, language_code: "vi" }, currency: "XTR", total_amount: 1,
      invoice_payload: "timeout-payload-fixture",
    } }), telegramEnv({ TELEGRAM_BOT_TOKEN: "stars-timeout-fixture-token", PAYMENT_MODE: "SANDBOX", SUPPLIER_MODE: "MOCK",
      CHECKOUT_ENABLED: "1", TELEGRAM_STARS_ENABLED: "1" }));
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true, status: "validation_timeout_or_error" });
    assert.ok(Date.now() - started < 9000, "Worker returns within Telegram's pre-checkout deadline");
    assert.equal(calls.some(target => target.endsWith("/answerPreCheckoutQuery")), true);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram Stars successful_payment is persisted from the authenticated webhook before acknowledgment", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), body: JSON.parse(options.body || "{}") });
    if (String(url).endsWith("/rpc/record_telegram_stars_successful_payment")) {
      return new Response(JSON.stringify([{ status: "paid", reason: null }]), { status: 200 });
    }
    if (String(url).endsWith("/rpc/claim_telegram_outbox") || String(url).endsWith("/rpc/telegram_stars_owner_notification_claim")) {
      return new Response("null", { status: 200 });
    }
    throw new Error("unexpected fixture request");
  };
  try {
    const event = { update_id: 19101, message: { date: now, chat: { id: 5001, type: "private" }, from: { id: 5001 },
      successful_payment: { invoice_payload: "tgxtr_payload_fixture", telegram_payment_charge_id: "charge-fixture-19101", currency: "XTR", total_amount: 42 } } };
    const context = { waitUntil(promise) { this.tasks ||= []; this.tasks.push(promise); } };
    const response = await worker.fetch(telegramRequest(event), telegramEnv({ TELEGRAM_BOT_TOKEN: "stars-success-fixture-token" }), context);
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true, status: "paid" });
    const record = calls.find(call => call.url.endsWith("/rpc/record_telegram_stars_successful_payment"));
    assert.deepEqual({ ...record.body, p_payload_sha256: "digest-checked-below" }, {
      p_update_id: 19101, p_customer_telegram_id: 5001, p_chat_id: 5001,
      p_invoice_payload: "tgxtr_payload_fixture", p_charge_id: "charge-fixture-19101", p_currency: "XTR",
      p_amount: 42, p_message_at: new Date(now * 1000).toISOString(), p_payload_sha256: "digest-checked-below",
    });
    assert.match(record.body.p_payload_sha256, /^[0-9a-f]{64}$/);
    await Promise.all(context.tasks);
  } finally { globalThis.fetch = originalFetch; }
});

test("Stars refund adapter remains disabled in every payment mode and never calls Telegram", async () => {
  let calls = 0;
  const adapter = async () => { calls += 1; throw new Error("V12.1 must never invoke a provider refund"); };
  assert.deepEqual(await __test.refundStarPaymentAdapter({ PAYMENT_MODE: "MOCK", CHECKOUT_ENABLED: "0", TELEGRAM_STARS_REFUNDS_ENABLED: "0" }, 5001, "charge-fixture", adapter), { status: "disabled" });
  assert.equal(calls, 0, "the mock adapter has no Telegram side effect");
  assert.deepEqual(await __test.refundStarPaymentAdapter({ PAYMENT_MODE: "LIVE", CHECKOUT_ENABLED: "1", TELEGRAM_STARS_REFUNDS_ENABLED: "1" }, 5001, "charge-fixture", adapter), { status: "disabled" });
  assert.deepEqual(await __test.refundStarPaymentAdapter({ PAYMENT_MODE: "SANDBOX", CHECKOUT_ENABLED: "1", TELEGRAM_STARS_REFUNDS_ENABLED: "1" }, 5001, "charge-fixture", adapter), { status: "disabled" });
  assert.equal(calls, 0, "the adapter has no Telegram side effect even when test env flags are permissive");
});

test("Stars invoice callback cannot issue an invoice while checkout is locked", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    const target = String(url);
    calls.push({ target, body: options.body ? JSON.parse(options.body) : {} });
    if (target.includes("api.telegram.org")) return new Response(JSON.stringify({ ok: true, result: true }), { status: 200 });
    if (target.endsWith("/rpc/telegram_order_error_reply")) return new Response(JSON.stringify({ status: "queued" }), { status: 200 });
    if (target.endsWith("/rpc/claim_telegram_outbox")) return new Response("null", { status: 200 });
    throw new Error("unexpected fixture request");
  };
  try {
    const orderId = "11111111-1111-4111-8111-111111111111";
    const update = { update_id: 19102, callback_query: { id: "stars-invoice-locked", from: { id: 5001 }, data: `shop:stars:${orderId}`,
      message: { message_id: 1, chat: { id: 5001, type: "private" } } } };
    const context = { waitUntil(promise) { this.tasks ||= []; this.tasks.push(promise); } };
    const response = await worker.fetch(telegramRequest(update), telegramEnv({ TELEGRAM_BOT_TOKEN: "stars-invoice-locked-token" }), context);
    assert.deepEqual(await response.json(), { ok: true, status: "rejected_disabled" });
    await Promise.all(context.tasks);
    assert.equal(calls.some(call => call.target.endsWith("/sendInvoice")), false);
    assert.equal(calls.some(call => call.target.endsWith("/rpc/prepare_telegram_stars_invoice")), false);
  } finally { globalThis.fetch = originalFetch; }
});
