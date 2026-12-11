import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const sourcePath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../functions/api/[[path]].js");
const source = await readFile(sourcePath, "utf8");
const { onRequest } = await import(`data:text/javascript;base64,${Buffer.from(source).toString("base64")}`);

test("Pages API route proxies read-only catalog requests through its service binding", async () => {
  let received;
  const response = await onRequest({
    request: new Request("https://shop.pages.dev/api/products?active=true"),
    env: { STOREFRONT_API: { fetch: async (request) => { received = request; return Response.json({ products: [{ sku: "fixture" }] }); } } },
  });

  assert.equal(received.url, "https://shop.pages.dev/api/products?active=true");
  assert.equal(received.method, "GET");
  assert.equal(response.status, 200);
  assert.match(response.headers.get("cache-control"), /no-store/);
  assert.deepEqual(await response.json(), { products: [{ sku: "fixture" }] });
});

test("Pages API route preserves POST body and idempotency headers, including fail-closed Worker responses", async () => {
  const body = JSON.stringify({ lines: [], terms_accepted: true });
  let received;
  const response = await onRequest({
    request: new Request("https://shop.pages.dev/api/orders", { method: "POST", headers: { "content-type": "application/json", "idempotency-key": "fixture-12345678" }, body }),
    env: { STOREFRONT_API: { fetch: async (request) => { received = request; return Response.json({ error: "checkout_disabled" }, { status: 403 }); } } },
  });

  assert.equal(received.method, "POST");
  assert.equal(received.headers.get("idempotency-key"), "fixture-12345678");
  assert.equal(await received.text(), body);
  assert.equal(response.status, 403);
  assert.deepEqual(await response.json(), { error: "checkout_disabled" });
});

test("Pages API route rejects non-API paths, payment webhooks, unsupported methods, and missing bindings", async () => {
  const env = { STOREFRONT_API: { fetch: async () => Response.json({ unexpected: true }) } };
  const page = await onRequest({ request: new Request("https://shop.pages.dev/about"), env });
  const webhook = await onRequest({ request: new Request("https://shop.pages.dev/api/webhooks/sepay", { method: "POST", body: "{}" }), env });
  const webhookSlash = await onRequest({ request: new Request("https://shop.pages.dev/api/webhooks/sepay/", { method: "POST", body: "{}" }), env });
  const method = await onRequest({ request: new Request("https://shop.pages.dev/api/products", { method: "DELETE" }), env });
  const unavailable = await onRequest({ request: new Request("https://shop.pages.dev/api/products"), env: {} });

  assert.equal(page.status, 404);
  assert.equal(webhook.status, 404);
  assert.equal(webhookSlash.status, 404);
  assert.equal(method.status, 405);
  assert.equal(unavailable.status, 503);
});
