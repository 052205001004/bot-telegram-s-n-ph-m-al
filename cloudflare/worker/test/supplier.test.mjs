import test from "node:test";
import assert from "node:assert/strict";
import {
  automaticPurchaseSupported,
  __resetSupplierAdapterForTest,
  createSupplierAdapter,
  parseSupplierBalance,
  parseSupplierProducts,
  supplierContract,
} from "../src/supplier.mjs";

const productFixture = {
  success: true,
  walletCurrency: "VND",
  products: [{
    productId: "fixture-plan-1", name: "Fixture subscription", productType: "slot",
    price: { amount: 159000, currency: "VND" }, availability: { available: 4 },
    promotions: [], purchaseRequirements: { customerEmail: true, slotMonths: false, quantityFixed: 1, allowedMonths: [] },
  }],
};

test("documents only the official CanBoSo Buyer API read contract and flags wallet linkage", () => {
  assert.equal(supplierContract.apiOrigin, "https://canboso.com");
  assert.equal(supplierContract.readEndpoints.products, "/api/v2/telegram-buyer/products");
  assert.equal(supplierContract.readEndpoints.balance, "/api/v2/telegram-buyer/balance");
  assert.equal(supplierContract.purchaseMethod, "POST");
  assert.equal(supplierContract.walletLinkage, "BLOCKED_WALLET_VERIFICATION");
});

test("supplier responses are schema validated and normalized without retaining raw payloads", () => {
  const products = parseSupplierProducts(productFixture);
  assert.deepEqual(products[0], {
    product_id: "fixture-plan-1", title: "Fixture subscription", cost_vnd: 159000, stock: 4,
    description: "",
    product_type: "slot", promotions: [],
    purchase_requirements: { customerEmail: true, slotMonths: false, quantityFixed: 1, allowedMonths: [] },
    duration_label: "", automatic_purchase_supported: true,
  });
  const durations = parseSupplierProducts({ ...productFixture, products: [{ ...productFixture.products[0],
    purchaseRequirements: { customerEmail: true, slotMonths: true, quantityFixed: 1, allowedMonths: [1, 3, 6] } }] });
  assert.equal(durations[0].duration_label, "1, 3, 6 months", "slot duration options are carried into the product snapshot only when schema validated");
  assert.throws(() => parseSupplierProducts({ ...productFixture, products: [{ ...productFixture.products[0], price: { amount: 1.25, currency: "VND" } }] }), /SUPPLIER_SCHEMA_INVALID/);
  assert.deepEqual(parseSupplierBalance({ success: true, lang: "vi", currency: "VND", balance: 200000, updatedAt: "2026-12-12T10:00:00Z" }), {
    currency: "VND", balance: 200000, updated_at: "2026-12-12T10:00:00Z",
  });
  assert.throws(() => parseSupplierBalance({ success: true, lang: "vi", currency: "VND", balance: -1, updatedAt: null }), /SUPPLIER_SCHEMA_INVALID/);
  assert.throws(() => parseSupplierBalance({ success: true, lang: "vi", currency: "VND", balance: 1, updatedAt: null, token: "unexpected" }), /SUPPLIER_SCHEMA_INVALID/);
  assert.equal(automaticPurchaseSupported({ product_type: "upgrade_account", promotions: [], purchase_requirements: {} }), false);
  assert.equal(automaticPurchaseSupported({ product_type: "account", promotions: [], purchase_requirements: {} }), true);
});

test("MOCK never sends the stored key to CanBoSo and exposes the wallet-verification blocker", async () => {
  __resetSupplierAdapterForTest();
  let calls = 0;
  const adapter = createSupplierAdapter({
    env: { SUPPLIER_MODE: "MOCK", CHECKOUT_ENABLED: "0", HITMEOW_BUYER_API_KEY: "must-not-be-sent" },
    fetcher: async () => { calls += 1; throw new Error("network must not run"); },
  });
  assert.equal(adapter.status().state, "BLOCKED_WALLET_VERIFICATION");
  assert.deepEqual(await adapter.get("products"), { status: "BLOCKED_WALLET_VERIFICATION" });
  assert.deepEqual(await adapter.get("balance"), { status: "BLOCKED_WALLET_VERIFICATION" });
  assert.deepEqual(await adapter.get("purchase"), { status: "unsupported_operation" });
  assert.equal(calls, 0);
});

test("verified read-only mode is pinned to documented GET endpoints and caches catalog responses", async () => {
  __resetSupplierAdapterForTest();
  const requests = [];
  const adapter = createSupplierAdapter({
    env: { SUPPLIER_MODE: "LIVE_READ_ONLY", HITMEOW_WALLET_VERIFIED: "1", CHECKOUT_ENABLED: "0", HITMEOW_BUYER_API_KEY: "fixture-key" },
    fetcher: async (url, init) => {
      requests.push({ url: new URL(url), init });
      return new Response(JSON.stringify(productFixture), { status: 200, headers: { "content-type": "application/json" } });
    },
  });
  assert.equal((await adapter.get("products")).status, "ok");
  assert.equal((await adapter.get("products")).status, "cached");
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url.origin, "https://canboso.com");
  assert.equal(requests[0].url.pathname, "/api/v2/telegram-buyer/products");
  assert.equal(requests[0].url.search, "", "buyer key never appears in the upstream URL");
  assert.equal(requests[0].init.method, "GET");
  assert.equal(requests[0].init.redirect, "manual");
  assert.equal(requests[0].init.headers["x-buyer-key"], "fixture-key");
});

test("supplier rate limiting stops without retrying and circuit failures are bounded", async () => {
  __resetSupplierAdapterForTest();
  let calls = 0;
  const limited = createSupplierAdapter({
    env: { SUPPLIER_MODE: "LIVE_READ_ONLY", HITMEOW_WALLET_VERIFIED: "1", CHECKOUT_ENABLED: "0", HITMEOW_BUYER_API_KEY: "fixture-key" },
    fetcher: async () => { calls += 1; return new Response("{}", { status: 429, headers: { "retry-after": "12" } }); },
  });
  assert.deepEqual(await limited.get("products"), { status: "rate_limited", retry_after_seconds: 12 });
  assert.equal((await limited.get("balance")).status, "rate_limited", "provider cooldown covers both GET endpoints");
  assert.equal(calls, 1);

  __resetSupplierAdapterForTest();
  let failedCalls = 0;
  let now = 1_000;
  const unavailable = createSupplierAdapter({
    env: { SUPPLIER_MODE: "LIVE_READ_ONLY", HITMEOW_WALLET_VERIFIED: "1", CHECKOUT_ENABLED: "0", HITMEOW_BUYER_API_KEY: "fixture-key" },
    fetcher: async () => { failedCalls += 1; throw new Error("network unavailable"); }, sleep: async () => {}, now: () => now,
  });
  assert.equal((await unavailable.get("balance")).status, "unavailable");
  now += 2_001;
  assert.equal((await unavailable.get("balance")).status, "unavailable");
  now += 2_001;
  assert.equal((await unavailable.get("balance")).status, "unavailable");
  now += 2_001;
  assert.equal((await unavailable.get("balance")).status, "circuit_open");
  assert.equal(failedCalls, 6, "each safe GET has at most one retry before circuit opens");
});

test("supplier HTTP rejection reports only status and does not retry authentication failures", async () => {
  __resetSupplierAdapterForTest();
  let calls = 0;
  const adapter = createSupplierAdapter({
    env: { SUPPLIER_MODE: "LIVE_READ_ONLY", HITMEOW_WALLET_VERIFIED: "1", CHECKOUT_ENABLED: "0", HITMEOW_BUYER_API_KEY: "fixture-key" },
    fetcher: async () => {
      calls += 1;
      return new Response("sensitive upstream response fixture", { status: 401 });
    },
  });
  assert.deepEqual(await adapter.get("balance"), { status: "unavailable", error_code: "SUPPLIER_AUTH_REJECTED", upstream_status: 401 });
  assert.equal(calls, 1);
});

test("MOCK profile reads use the selected key and pin the outbound request", async () => {
  __resetSupplierAdapterForTest();
  let calls = 0;
  const env = { SUPPLIER_MODE: "MOCK", CHECKOUT_ENABLED: "0", HITMEOW_BUYER_API_KEY: "legacy-fixture" };
  const fetcher = async (url, options) => {
    calls++;
    assert.equal(url.href, "https://canboso.com/api/v2/telegram-buyer/balance");
    assert.equal(options.method, "GET");
    assert.equal(options.redirect, "manual");
    assert.equal(options.headers["x-buyer-key"], "profile-fixture");
    return Response.json({ success: true, lang: "vi", currency: "VND", balance: 170000, updatedAt: null });
  };
  const adapter = createSupplierAdapter({ env, profileReadKey: "profile-fixture", fetcher });
  assert.equal((await adapter.get("balance")).data?.balance, 170000);
  assert.equal((await adapter.get("purchase")).status, "unsupported_operation");
  assert.equal((await createSupplierAdapter({ env: { ...env, CHECKOUT_ENABLED: "1" }, profileReadKey: "profile-fixture", fetcher }).get("balance")).status, "BLOCKED_WALLET_VERIFICATION");
  assert.equal(calls, 1);
});

test("supplier redirects are reported without following or returning the destination", async () => {
  __resetSupplierAdapterForTest();
  let calls = 0;
  const adapter = createSupplierAdapter({
    env: { SUPPLIER_MODE: "MOCK", CHECKOUT_ENABLED: "0" }, profileReadKey: "fixture",
    fetcher: async () => {
      calls++;
      return new Response(null, { status: 302, headers: { location: "https://example.invalid/" } });
    },
  });
  assert.deepEqual(await adapter.get("balance"), { status: "unavailable", error_code: "SUPPLIER_REDIRECT_BLOCKED", upstream_status: 302 });
  assert.equal(calls, 1);
});
