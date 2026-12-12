import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { createContext, runInContext } from "node:vm";

const source = readFileSync(new URL("../../storefront/admin.js", import.meta.url), "utf8");
const html = readFileSync(new URL("../../storefront/admin.html", import.meta.url), "utf8");

test("every Admin sidebar panel clears the old content and ignores stale loads", async () => {
  const views = Array.from(html.matchAll(/data-view="([^"]+)"/g), match => match[1]);
  const panel = { innerHTML: "" };
  const title = { textContent: "" };
  const ctx = createContext({
    window: {},
    document: { querySelector: selector => selector === "#view" ? panel : title, querySelectorAll: () => [] },
    pending: [],
  });
  runInContext(source.slice(0, source.indexOf("const sidebar =")), ctx);
  runInContext(`
    load = view => new Promise((resolve, reject) => pending.push({ view, resolve, reject }));
    bind = () => {};
    function select(view) { state.view = view; return render(); }
  `, ctx);

  for (const view of [...views, ...views].reverse()) {
    const expected = ({ overview: "Financial snapshot", products: "Product catalog", categories: "Quản lý danh mục",
      orders: "Lịch sử đơn hàng", manual: "Owner xử lý dịch vụ riêng", inventory: "Tồn kho riêng",
      supplier: "CanBoSo Buyer API", finance: "Financial Ledger", audit: "Product audit log" })[view];
    const select = runInContext("select", ctx);
    const stale = select(view);
    const intermediate = select(view === "manual" ? "inventory" : "manual");
    const current = select(view);
    assert.match(panel.innerHTML, /Đang tải dữ liệu/);
    const [first, second, latest] = ctx.pending.splice(0);
    latest.resolve();
    await current;
    assert.ok(panel.innerHTML.includes(expected), view);
    const rendered = panel.innerHTML;
    first.reject(new Error("stale request"));
    second.resolve();
    await Promise.all([stale, intermediate]);
    assert.equal(panel.innerHTML, rendered);
  }
});

test("Admin order search matches the order ID, SKU and title within the selected state", () => {
  const ctx = createContext({ window: {} });
  runInContext(source.slice(0, source.indexOf("const sidebar =")), ctx);
  const filter = runInContext("filterOrders", ctx);
  const render = runInContext("orderRows", ctx);
  const orders = [
    { id: "qa-001", state: "fulfilled", items: [{ sku: "QA-STOCK", title: "Kho thử", quantity: 1 }] },
    { id: "qa-002", state: "cancelled", items: [{ sku: "QA-STOCK", title: "Kho thử", quantity: 2 }] },
  ];
  assert.equal(filter(orders, " QA-STOCK ", "fulfilled")[0], orders[0]);
  assert.equal(filter(orders, "KHO THỬ", "").length, 2);
  assert.equal(filter(orders, "qa-002", "fulfilled").length, 0);
  assert.match(render(filter(orders, "qa-002", "")), /QA-STOCK × 2/);
});
