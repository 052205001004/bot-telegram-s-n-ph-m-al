const API_ORIGIN = "https://canboso.com";
const rateLimitedUntil = new Map();
let probeCache;
let probeInFlight;

export async function probeSupplierConnectivity() {
  if (probeCache?.expires > Date.now()) return probeCache.results;
  if (probeInFlight) return probeInFlight;
  probeInFlight = (async () => {
    const results = await Promise.all(["products", "balance"].map(async resource => {
      const signal = AbortSignal.timeout(8000);
      const start = Date.now();
      try {
        const response = await fetch(new URL(PATHS[resource], API_ORIGIN), {
          method: "GET", redirect: "manual", signal,
          headers: { accept: "application/json" },
        });
        await response.body?.cancel().catch(() => {});
        return { resource, status: response.status === 429 ? "RATE_LIMITED" : "HTTP_RESPONSE_RECEIVED",
          http_status: response.status, elapsed_ms: Date.now() - start };
      } catch {
        return { resource, status: signal.aborted ? "TIMEOUT" : "CONNECTION_FAILED", elapsed_ms: Date.now() - start };
      }
    }));
    probeCache = { results, expires: Date.now() + 300_000 };
    return results;
  })();
  try { return await probeInFlight; }
  finally { probeInFlight = undefined; }
}
const PATHS = Object.freeze({
  products: "/api/v2/telegram-buyer/products",
  balance: "/api/v2/telegram-buyer/balance",
  orders: "/api/v2/telegram-buyer/orders",
  purchase: "/api/v2/telegram-buyer/purchase",
});
const CACHE_TTL_MS = 30_000;
const BALANCE_CACHE_TTL_MS = 5_000;
// The official Buyer API allows 30 catalog and balance requests per key/minute.
const MIN_REQUEST_INTERVAL_MS = 2_000;
const FAILURE_LIMIT = 3;
const CIRCUIT_MS = 30_000;
const catalogCache = new Map();
const circuits = new Map();
const lastRequestAt = new Map();

export const supplierContract = Object.freeze({
  provider: "HitMeow Shop @Premikey_bot",
  documentation: "https://canboso.com/api/swagger/",
  apiOrigin: API_ORIGIN,
  auth: "Buyer key; OpenAPI documents x-buyer-key header and key/api_key query transports; Worker uses header only",
  readEndpoints: Object.freeze({ products: PATHS.products, balance: PATHS.balance, orders: PATHS.orders }),
  purchaseEndpoint: PATHS.purchase,
  purchaseMethod: "POST",
  walletLinkage: "BLOCKED_WALLET_VERIFICATION",
});

function stableJson(value) {
  try {
    const text = JSON.stringify(value);
    return typeof text === "string" && text.length <= 8_192 ? text : null;
  } catch { return null; }
}

export function automaticPurchaseSupported(product) {
  if (!product || !Array.isArray(product.promotions) || product.promotions.length !== 0
      || !product.purchase_requirements || typeof product.purchase_requirements !== "object"
      || Array.isArray(product.purchase_requirements)) return false;
  const requirements = product.purchase_requirements;
  if (product.product_type === "account") return Object.keys(requirements).length === 0;
  if (product.product_type === "upgrade_account") return false;
  if (product.product_type !== "slot" || requirements.customerEmail !== true
      || Object.keys(requirements).some(key => !["customerEmail", "slotMonths", "quantityFixed", "allowedMonths"].includes(key))) return false;
  const quantityFixed = requirements.quantityFixed ?? 1;
  const slotMonths = requirements.slotMonths ?? false;
  const allowedMonths = requirements.allowedMonths ?? [];
  return quantityFixed === 1 && typeof slotMonths === "boolean" && Array.isArray(allowedMonths)
    && allowedMonths.every(month => Number.isSafeInteger(month) && month > 0)
    && (slotMonths ? allowedMonths.length > 0 : allowedMonths.length === 0);
}

function safeInteger(value, min = 0, max = 10 ** 12) {
  return Number.isSafeInteger(value) && value >= min && value <= max;
}

export function parseSupplierProducts(data) {
  if (data?.success !== true || data.walletCurrency !== "VND" || !Array.isArray(data.products)) {
    throw new Error("SUPPLIER_SCHEMA_INVALID");
  }
  if (data.products.length > 2_000) throw new Error("SUPPLIER_SCHEMA_INVALID");
  const seen = new Set();
  return data.products.map(item => {
    const id = item?.productId;
    const name = item?.name;
    const description = item?.description ?? "";
    const cost = item?.price?.amount;
    const stock = item?.availability?.available ?? null;
    if (typeof id !== "string" || !/^[A-Za-z0-9._:-]{1,120}$/.test(id) || seen.has(id)
        || typeof name !== "string" || !name.trim() || name.trim().length > 180
        || /[\u0000-\u001f\u007f]/.test(name)
        || typeof description !== "string" || description.length > 5_000
        || /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(description)
        || item?.price?.currency !== "VND" || !safeInteger(cost)
        || (stock !== null && !safeInteger(stock, 0, 10 ** 7))
        || !Array.isArray(item?.promotions) || !item?.purchaseRequirements
        || typeof item.purchaseRequirements !== "object" || Array.isArray(item.purchaseRequirements)) {
      throw new Error("SUPPLIER_SCHEMA_INVALID");
    }
    if ((item.productType !== undefined && item.productType !== null
        && !["account", "slot", "upgrade_account"].includes(item.productType))
        || !stableJson(item.promotions) || !stableJson(item.purchaseRequirements)) {
      throw new Error("SUPPLIER_SCHEMA_INVALID");
    }
    seen.add(id);
    const normalized = {
      product_id: id,
      title: name.trim(),
      description,
      cost_vnd: cost,
      stock,
      product_type: typeof item.productType === "string" ? item.productType : null,
      promotions: item.promotions,
      purchase_requirements: item.purchaseRequirements,
    };
    const supportedShape = automaticPurchaseSupported(normalized);
    const months = item.purchaseRequirements.allowedMonths;
    const duration_label = supportedShape && item.productType === "slot" && item.purchaseRequirements.slotMonths === true
      ? `${months.join(", ")} months` : "";
    return { ...normalized, duration_label, automatic_purchase_supported: supportedShape };
  });
}

export function parseSupplierBalance(data) {
  const expectedFields = ["success", "lang", "currency", "balance", "updatedAt"];
  if (!data || typeof data !== "object" || Array.isArray(data)
      || Object.keys(data).sort().join(",") !== expectedFields.sort().join(",")
      || data.success !== true || typeof data.lang !== "string" || !["VND", "USD"].includes(data.currency)
      || !Number.isFinite(data.balance) || data.balance < 0 || data.balance > Number.MAX_SAFE_INTEGER
      || (data.updatedAt !== null && data.updatedAt !== undefined
        && (typeof data.updatedAt !== "string" || !Number.isFinite(Date.parse(data.updatedAt))))) {
    throw new Error("SUPPLIER_SCHEMA_INVALID");
  }
  return { currency: data.currency, balance: data.balance, updated_at: data.updatedAt ?? null };
}

function liveReadAllowed(env) {
  return env?.SUPPLIER_MODE === "LIVE_READ_ONLY"
    && env?.HITMEOW_WALLET_VERIFIED === "1"
    && env?.CHECKOUT_ENABLED === "0"
    && env?.HITMEOW_BUYER_API_KEY;
}

function status(env) {
  if (!liveReadAllowed(env)) return {
    state: "BLOCKED_WALLET_VERIFICATION",
    supplier_mode: String(env?.SUPPLIER_MODE || "MOCK"),
    purchase_enabled: false,
    checkout_enabled: env?.CHECKOUT_ENABLED === "1",
  };
  return { state: "READ_ONLY_VERIFIED", supplier_mode: "LIVE_READ_ONLY", purchase_enabled: false, checkout_enabled: false };
}

async function cacheScopeForKey(key) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key)));
  return [...digest].map(byte => byte.toString(16).padStart(2, "0")).join("");
}

export function createSupplierAdapter({ env, profileReadKey, fetcher = fetch, now = () => Date.now(), sleep = ms => new Promise(resolve => setTimeout(resolve, ms)) }) {
  async function get(resource, { force = false } = {}) {
    if (resource !== "products" && resource !== "balance") return { status: "unsupported_operation" };
    const buyerKey = profileReadKey && env?.SUPPLIER_MODE === "MOCK" && env?.CHECKOUT_ENABLED === "0"
      ? profileReadKey : liveReadAllowed(env) ? env.HITMEOW_BUYER_API_KEY : null;
    if (!buyerKey) return { status: "BLOCKED_WALLET_VERIFICATION" };

    const keyScope = await cacheScopeForKey(buyerKey);
    const cacheKey = `${keyScope}:${resource}`;
    const cooldown = (rateLimitedUntil.get(keyScope) || 0) - now();
    if (cooldown > 0) return { status: "rate_limited", retry_after_seconds: Math.ceil(cooldown / 1000) };
    const cached = catalogCache.get(cacheKey);
    if (!force && cached && cached.expiresAt > now()) return { status: "cached", data: cached.data };
    const circuit = circuits.get(cacheKey) || { failures: 0, openUntil: 0 };
    if (circuit.openUntil > now()) return { status: "circuit_open" };
    const previousRequest = lastRequestAt.get(cacheKey);
    if (lastRequestAt.has(cacheKey) && now() - previousRequest < MIN_REQUEST_INTERVAL_MS) {
      return { status: "rate_limited", retry_after_seconds: 1 };
    }
    lastRequestAt.set(cacheKey, now());

    const url = new URL(PATHS[resource], API_ORIGIN);
    let lastError = null;
    let upstreamStatus;
    for (let attempt = 0; attempt < 2; attempt += 1) {
      upstreamStatus = undefined;
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 8_000);
      try {
        const response = await fetcher(url, {
          method: "GET",
          redirect: "manual",
          cache: "no-store",
          signal: controller.signal,
          headers: { accept: "application/json", "x-buyer-key": buyerKey },
        });
        upstreamStatus = response.status;
        if (response.status >= 300 && response.status < 400) {
          await response.body?.cancel().catch(() => {});
          return { status: "unavailable", error_code: "SUPPLIER_REDIRECT_BLOCKED", upstream_status: response.status };
        }
        if (response.status === 429) {
          const header = response.headers.get("retry-after");
          const parsedRetry = header && /^\d+$/.test(header) ? Number(header) : NaN;
          const retryAfter = Number.isSafeInteger(parsedRetry) && parsedRetry > 0 ? parsedRetry : 12;
          rateLimitedUntil.set(keyScope, now() + retryAfter * 1000);
          await response.body?.cancel().catch(() => {});
          return { status: "rate_limited", retry_after_seconds: retryAfter };
        }
        if (response.status >= 500 && attempt === 0) {
          await response.body?.cancel().catch(() => {});
          await sleep(250);
          continue;
        }
        if (!response.ok) {
          await response.body?.cancel().catch(() => {});
          return { status: "unavailable", error_code: response.status === 401 || response.status === 403
            ? "SUPPLIER_AUTH_REJECTED" : "SUPPLIER_HTTP_ERROR", upstream_status: response.status };
        }
        const maxBytes = resource === "products" ? 2 * 1024 * 1024 : 8_192;
        const reader = response.body?.getReader();
        if (!reader) throw new Error("SUPPLIER_SCHEMA_INVALID");
        const chunks = [];
        let size = 0;
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          size += value.byteLength;
          if (size > maxBytes) {
            await reader.cancel();
            throw new Error("SUPPLIER_SCHEMA_INVALID");
          }
          chunks.push(value);
        }
        const bytes = new Uint8Array(size);
        let offset = 0;
        for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
        let raw;
        try { raw = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)); }
        catch { throw new Error("SUPPLIER_SCHEMA_INVALID"); }
        const data = resource === "products" ? parseSupplierProducts(raw)
          : resource === "balance" ? parseSupplierBalance(raw) : raw;
        circuits.set(cacheKey, { failures: 0, openUntil: 0 });
        const cacheTtl = resource === "products" ? CACHE_TTL_MS : BALANCE_CACHE_TTL_MS;
        catalogCache.set(cacheKey, { data, expiresAt: now() + cacheTtl });
        return { status: "ok", data };
      } catch (error) {
        lastError = controller.signal.aborted ? "SUPPLIER_TIMEOUT"
          : error?.message === "SUPPLIER_SCHEMA_INVALID" ? "SUPPLIER_SCHEMA_INVALID"
          : upstreamStatus === undefined ? "SUPPLIER_CONNECTION_FAILED" : "SUPPLIER_RESPONSE_READ_FAILED";
        if (attempt === 0 && lastError === "SUPPLIER_CONNECTION_FAILED") {
          await sleep(250);
          continue;
        }
        break;
      } finally {
        clearTimeout(timeout);
      }
    }
    const failures = circuit.failures + 1;
    circuits.set(cacheKey, { failures, openUntil: failures >= FAILURE_LIMIT ? now() + CIRCUIT_MS : 0 });
    return { status: "unavailable", error_code: lastError || "SUPPLIER_CONNECTION_FAILED",
      ...(upstreamStatus === undefined ? {} : { upstream_status: upstreamStatus }) };
  }

  return Object.freeze({ status: () => status(env), get });
}

export function __resetSupplierAdapterForTest() {
  catalogCache.clear();
  circuits.clear();
  lastRequestAt.clear();
  rateLimitedUntil.clear();
}
