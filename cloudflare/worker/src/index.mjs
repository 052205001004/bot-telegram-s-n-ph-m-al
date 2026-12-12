import { generateQR } from "vietqr";
import { createSupplierAdapter, probeSupplierConnectivity, supplierContract } from "./supplier.mjs";
import { openInventoryPayload, parseInventoryUpload, sealInventoryPayload } from "./inventory.mjs";

const MAX_JSON_BYTES = 64 * 1024;
const MAX_API_BYTES = 16 * 1024;
const MAX_TELEGRAM_BYTES = 32 * 1024;
const MAX_INVENTORY_FORM_BYTES = 2 * 1024 * 1024 + 64 * 1024;
const ALLOWED_MODES = new Set(["MOCK", "SANDBOX"]);
const TELEGRAM_SETUP_RECHECK_MS = 6 * 60 * 60 * 1000;
let telegramSetupCheckedAt = 0;
let telegramSetupResult = false;
let telegramSetupPromise;

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
      ...headers,
    },
  });
}

function modeOf(env) {
  const mode = String(env.PAYMENT_MODE || "MOCK").trim().toUpperCase();
  return ALLOWED_MODES.has(mode) ? mode : "DISABLED";
}

function starsCheckoutEnabled(env) {
  return env.PAYMENT_MODE === "SANDBOX" && env.SUPPLIER_MODE === "MOCK"
    && env.CHECKOUT_ENABLED === "1" && env.TELEGRAM_STARS_ENABLED === "1";
}

function starsRefundReconciliationEnabled(env) {
  return env.PAYMENT_MODE === "MOCK" && env.SUPPLIER_MODE === "MOCK"
    && env.CHECKOUT_ENABLED === "0";
}

function sepayManualReconciliationEnabled(env) {
  return env.PAYMENT_MODE === "SANDBOX" && env.SUPPLIER_MODE === "MOCK"
    && env.CHECKOUT_ENABLED === "0";
}

function dynamicVietQrReady(env) {
  return Boolean(
    env?.VIETQR_BANK_BIN === "970448"
    && /^[0-9]{6,19}$/.test(env?.VIETQR_ACCOUNT_NUMBER || "")
    && env.VIETQR_ACCOUNT_NUMBER === env.OCB_ACCOUNT_NUMBER
    // SePay Test Mode OCB requires its official SBSEPAY virtual account in
    // the VietQR receiver field. The linked bank account is only a consistency
    // check; using it as the QR account would bypass the required OCB VA.
    && /^SBSEPAY[A-Z0-9]{12}$/.test(env.OCB_VIRTUAL_ACCOUNT || "")
    && /^[A-Z0-9 ]{5,50}$/.test(env?.VIETQR_ACCOUNT_NAME || "")
  );
}

function vietQrInput(env, payment) {
  if (!dynamicVietQrReady(env) || !payment || !Number.isSafeInteger(payment.amount_vnd)
      || payment.amount_vnd < 1 || typeof payment.reference !== "string"
      || !/^[A-Z0-9]{3,9}[A-F0-9]{16}$/.test(payment.reference)) return null;
  return {
    acqId: env.VIETQR_BANK_BIN,
    accountNo: env.OCB_VIRTUAL_ACCOUNT,
    accountName: env.VIETQR_ACCOUNT_NAME,
    amount: payment.amount_vnd,
    addInfo: payment.reference,
    media: "png",
  };
}

async function buildVietQr(env, payment) {
  const input = vietQrInput(env, payment);
  if (!input) return null;
  const result = await generateQR(input);
  const qr = result?.data?.qrDataURL;
  return result?.code === "00" && typeof qr === "string" && /^data:image\/png;base64,[A-Za-z0-9+/=]+$/.test(qr) ? qr : null;
}

async function attachVietQr(env, order) {
  if (!order || !order.payment || !["created", "already_created"].includes(order.status)) return order;
  if (order.state !== "pending_payment" || (order.payment.status && order.payment.status !== "pending")) {
    order.payment = { state: order.state, amount_vnd: order.payment.amount_vnd };
    return order;
  }
  const qr = await buildVietQr(env, order.payment);
  if (!qr) throw new Error("vietqr_generation_failed");
  order.payment.qr_payload = qr;
  return order;
}

function validTermsUrl(value) {
  try { const url = new URL(value); return url.protocol === "https:" && !url.username && !url.password; } catch { return false; }
}

function isConfigured(env, settings = null) {
  return Boolean(
    modeOf(env) === "SANDBOX"
    && settings?.mode === "MOCK"
    && settings?.checkout_enabled === true
    && settings?.payment_code_prefix === env.SEPAY_PAYMENT_REFERENCE_PREFIX
    && env.SUPABASE_URL
    && env.SUPABASE_SERVICE_ROLE_KEY
    && env.SEPAY_WEBHOOK_SECRET
    && env.WEBHOOK_EVENT_ENCRYPTION_KEY
    && env.OCB_ACCOUNT_NUMBER
    && env.OCB_VIRTUAL_ACCOUNT
    && env.SEPAY_PAYMENT_REFERENCE_PREFIX
    && env.STORE_TERMS_VERSION
    && validTermsUrl(env.STORE_TERMS_URL)
    && dynamicVietQrReady(env)
    && /^[A-Z0-9]{3,9}$/.test(env.SEPAY_PAYMENT_REFERENCE_PREFIX || "")
    && env.SUPPLIER_MODE === "MOCK"
    && env.CHECKOUT_ENABLED === "1"
  );
}

function parseInteger(value, { min = 0, max = Number.MAX_SAFE_INTEGER } = {}) {
  const number = typeof value === "number" ? value : Number(value);
  return Number.isSafeInteger(number) && number >= min && number <= max ? number : null;
}

function constantTimeEqual(left, right) {
  if (typeof left !== "string" || typeof right !== "string") return false;
  const a = new TextEncoder().encode(left);
  const b = new TextEncoder().encode(right);
  let diff = a.length ^ b.length;
  const length = Math.max(a.length, b.length);
  for (let index = 0; index < length; index += 1) diff |= (a[index] || 0) ^ (b[index] || 0);
  return diff === 0;
}

async function readBody(request, limit) {
  const declared = Number(request.headers.get("content-length"));
  if (Number.isFinite(declared) && declared > limit) return { bytes: null, oversized: true };
  if (!request.body) return { bytes: null, oversized: false };
  const reader = request.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) {
        await reader.cancel();
        return { bytes: null, oversized: true };
      }
      chunks.push(value);
    }
  } catch {
    return { bytes: null, oversized: false };
  } finally {
    reader.releaseLock();
  }
  if (!size) return { bytes: null, oversized: false };
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
  return { bytes, oversized: false };
}

async function readJson(request, limit = MAX_API_BYTES) {
  const { bytes, oversized } = await readBody(request, limit);
  if (!bytes || oversized) return null;
  try {
    return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
  } catch {
    return null;
  }
}

function supabaseApiHeaders(apiKey) {
  const headers = { apikey: apiKey };
  // Supabase's newer secret keys are API keys, not JWTs. They belong in
  // apikey only; legacy service_role keys remain JWTs and need Authorization.
  if (!String(apiKey).startsWith("sb_secret_")) headers.authorization = `Bearer ${apiKey}`;
  return headers;
}

async function rpc(env, name, params, { timeoutMs = 0 } = {}) {
  if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) throw new Error("database_unavailable");
  const base = String(env.SUPABASE_URL).replace(/\/+$/, "");
  const controller = timeoutMs > 0 ? new AbortController() : null;
  const timeout = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const response = await fetch(`${base}/rest/v1/rpc/${encodeURIComponent(name)}`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        ...supabaseApiHeaders(env.SUPABASE_SERVICE_ROLE_KEY),
      },
      body: JSON.stringify(params),
      ...(controller ? { signal: controller.signal } : {}),
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      const error = new Error("database_request_failed");
      error.status = response.status;
      error.code = typeof payload?.code === "string" ? payload.code : null;
      throw error;
    }
    return response.json();
  } finally {
    if (timeout !== null) clearTimeout(timeout);
  }
}

async function supabaseProducts(env) {
  if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return [];
  const base = String(env.SUPABASE_URL).replace(/\/+$/, "");
  const url = new URL(`${base}/rest/v1/web_store_products`);
  url.searchParams.set("select", "id,sku,title,title_en,description,description_en,price_vnd,promo_price_vnd,stock_on_hand,stock_reserved,active,source_mode,source_type,category_key,image_url,processing_window,duration_label,warranty_policy,quantity_limit,customer_fields,show_website,show_telegram,sort_order,featured");
  url.searchParams.set("active", "eq.true");
  url.searchParams.set("source_mode", "eq.MOCK");
  url.searchParams.set("show_website", "eq.true");
  url.searchParams.set("order", "featured.desc,sort_order.asc,sku.asc");
  let response = await fetch(url, {
    headers: supabaseApiHeaders(env.SUPABASE_SERVICE_ROLE_KEY),
  });
  let legacySchema = false;
  if (!response.ok && response.status === 400) {
    // The hybrid catalog migration is not assumed to exist on every staging
    // database. Fall back only for a missing-column/schema-cache error.
    const details = await response.text();
    if (/PGRST204|42703|column .* does not exist|could not find .*column.*schema cache/i.test(details)) {
      legacySchema = true;
      const legacyUrl = new URL(`${base}/rest/v1/web_store_products`);
      // The pre-hybrid staging grants intentionally omit description. Keep the
      // compatibility read within the narrow service_role column grant.
      legacyUrl.searchParams.set("select", "id,sku,title,price_vnd,stock_on_hand,stock_reserved,active,source_mode");
      legacyUrl.searchParams.set("active", "eq.true");
      legacyUrl.searchParams.set("source_mode", "eq.MOCK");
      legacyUrl.searchParams.set("order", "sku.asc");
      response = await fetch(legacyUrl, { headers: supabaseApiHeaders(env.SUPABASE_SERVICE_ROLE_KEY) });
    }
  }
  if (!response.ok) throw new Error("database_request_failed");
  const rows = await response.json();
  if (!Array.isArray(rows)) throw new Error("database_response_invalid");
  return rows.map((row) => ({
    id: String(row.id),
    sku: String(row.sku || "").slice(0, 80),
    name: String(row.title || "").slice(0, 160),
    name_vi: String(row.title || "").slice(0, 160),
    name_en: String(row.title_en || row.title || "").slice(0, 160),
    source_type: legacySchema ? "UNCLASSIFIED" : String(row.source_type || "SUPPLIER_API"),
    title: { vi: String(row.title || "").slice(0, 160), en: String(row.title_en || row.title || "").slice(0, 160) },
    description: { vi: String(row.description || "").slice(0, 4000), en: String(row.description_en || "").slice(0, 4000) },
    description_vi: String(row.description || "").slice(0, 4000),
    description_en: String(row.description_en || "").slice(0, 4000),
    price_vnd: parseInteger(row.price_vnd, { min: 1 }),
    promo_price_vnd: parseInteger(row.promo_price_vnd, { min: 1 }) || null,
    stock_count: Math.max(0, (parseInteger(row.stock_on_hand, { min: 0 }) ?? 0) - (parseInteger(row.stock_reserved, { min: 0 }) ?? 0)),
    category_key: row.category_key ? String(row.category_key).slice(0, 80) : null,
    image_url: row.image_url ? String(row.image_url).slice(0, 2048) : null,
    processing_window: String(row.processing_window || "").slice(0, 120),
    duration_label: String(row.duration_label || "").slice(0, 120),
    warranty_policy: String(row.warranty_policy || "").slice(0, 1000),
    quantity_limit: parseInteger(row.quantity_limit, { min: 1, max: 20 }) ?? 1,
    customer_fields: Array.isArray(row.customer_fields) ? row.customer_fields.filter((field) => ["email", "display_name", "order_note"].includes(field)) : [],
    channels: { website: legacySchema || row.show_website === true, telegram: !legacySchema && row.show_telegram === true },
    sort_order: parseInteger(row.sort_order, { min: -100000, max: 100000 }) ?? 0,
    featured: !legacySchema && row.featured === true,
  })).filter((row) => row.sku && row.price_vnd !== null);
}

async function supabaseSettings(env) {
  if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return null;
  const base = String(env.SUPABASE_URL).replace(/\/+$/, "");
  const url = new URL(`${base}/rest/v1/web_store_settings`);
  url.searchParams.set("select", "mode,checkout_enabled,payment_code_prefix");
  url.searchParams.set("singleton", "eq.true");
  url.searchParams.set("limit", "1");
  const response = await fetch(url, {
    headers: supabaseApiHeaders(env.SUPABASE_SERVICE_ROLE_KEY),
  });
  if (!response.ok) throw new Error("database_request_failed");
  const rows = await response.json();
  return Array.isArray(rows) ? rows[0] || null : null;
}

function safeConfig(env, settings = null) {
  const enabled = isConfigured(env, settings);
  return {
    mode: modeOf(env),
    checkout_enabled: enabled,
    payments_enabled: enabled,
    payment_method: enabled ? "SEPAY_OCB_SANDBOX" : null,
    terms_version: env.STORE_TERMS_VERSION || null,
    terms_url: validTermsUrl(env.STORE_TERMS_URL) ? env.STORE_TERMS_URL : null,
    terms_configured: Boolean(env.STORE_TERMS_VERSION && validTermsUrl(env.STORE_TERMS_URL)),
  };
}

async function hmacVerified(secret, timestamp, signature, body, nowSeconds) {
  if (!secret || !/^\d{10}$/.test(timestamp || "") || Math.abs(nowSeconds - Number(timestamp)) > 300) return false;
  const match = /^sha256=([0-9a-f]{64})$/i.exec(signature || "");
  if (!match) return false;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
  const supplied = Uint8Array.from(match[1].match(/.{2}/g), (byte) => Number.parseInt(byte, 16));
  const prefix = new TextEncoder().encode(`${timestamp}.`);
  const message = new Uint8Array(prefix.length + body.length);
  message.set(prefix);
  message.set(body, prefix.length);
  return crypto.subtle.verify("HMAC", key, supplied, message);
}

async function sha256Hex(bytes) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return Array.from(digest, (item) => item.toString(16).padStart(2, "0")).join("");
}

function transactionDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(value)) return null;
  const [datePart, timePart] = value.split(" ");
  const [year, month, day] = datePart.split("-").map(Number);
  const [hour, minute, second] = timePart.split(":").map(Number);
  if (hour > 23 || minute > 59 || second > 59) return null;
  const calendar = new Date(Date.UTC(year, month - 1, day, hour, minute, second));
  if (calendar.getUTCFullYear() !== year || calendar.getUTCMonth() !== month - 1 || calendar.getUTCDate() !== day
      || calendar.getUTCHours() !== hour || calendar.getUTCMinutes() !== minute || calendar.getUTCSeconds() !== second) return null;
  const timestamp = Date.parse(`${value.replace(" ", "T")}+07:00`);
  if (!Number.isFinite(timestamp)) return null;
  const date = new Date(timestamp);
  return date.toISOString();
}

async function encryptedPayload(keyHex, transactionId, rawBody) {
  if (!/^[0-9a-f]{64}$/i.test(keyHex || "")) throw new Error("encryption_not_configured");
  const keyBytes = Uint8Array.from(keyHex.match(/.{2}/g), (byte) => Number.parseInt(byte, 16));
  const key = await crypto.subtle.importKey("raw", keyBytes, "AES-GCM", false, ["encrypt"]);
  const nonce = crypto.getRandomValues(new Uint8Array(12));
  const cipherText = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce, additionalData: new TextEncoder().encode(String(transactionId)) }, key, rawBody));
  const combined = new Uint8Array(nonce.length + cipherText.length);
  combined.set(nonce);
  combined.set(cipherText, nonce.length);
  return `\\x${Array.from(combined, (byte) => byte.toString(16).padStart(2, "0")).join("")}`;
}

async function handleSePay(request, env) {
  if (modeOf(env) !== "SANDBOX" || !env.SEPAY_WEBHOOK_SECRET || !env.WEBHOOK_EVENT_ENCRYPTION_KEY) {
    return json({ error: "webhook_disabled" }, 503);
  }
  const { bytes: rawBody, oversized } = await readBody(request, MAX_JSON_BYTES);
  if (oversized) return json({ error: "invalid_request" }, 413);
  if (!rawBody) return json({ error: "invalid_request" }, 400);
  const timestamp = request.headers.get("x-sepay-timestamp") || "";
  const signature = request.headers.get("x-sepay-signature") || "";
  if (!await hmacVerified(env.SEPAY_WEBHOOK_SECRET, timestamp, signature, rawBody, Math.floor(Date.now() / 1000))) {
    return json({ error: "unauthorized" }, 401);
  }

  let event;
  try { event = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(rawBody)); } catch { return json({ error: "invalid_event" }, 400); }
  if (!event || typeof event !== "object" || Array.isArray(event)) return json({ error: "invalid_event" }, 400);
  const transactionId = parseInteger(event.id, { min: 1 });
  const amount = parseInteger(event.transferAmount, { min: 1 });
  const transactionAt = transactionDate(event.transactionDate);
  if (transactionId === null || amount === null || transactionAt === null
      || typeof event.accountNumber !== "string" || event.accountNumber.length > 40
      || !(event.subAccount === undefined || event.subAccount === null || (typeof event.subAccount === "string" && event.subAccount.length <= 40))
      || typeof event.gateway !== "string" || event.gateway.length > 80
      || !["in", "out"].includes(event.transferType)) {
    return json({ error: "invalid_event" }, 400);
  }
  const code = typeof event.code === "string" && /^[A-Z0-9]{3,30}$/i.test(event.code.trim()) ? event.code.trim().toUpperCase() : null;
  const bankReference = typeof event.referenceCode === "string" && event.referenceCode.length <= 200 ? event.referenceCode : null;
  const payloadDigest = await sha256Hex(rawBody);
  const normalizedSubAccount = typeof event.subAccount === "string" ? event.subAccount : "";
  const subAccountHash = normalizedSubAccount ? await sha256Hex(new TextEncoder().encode(normalizedSubAccount)) : null;
  let encrypted;
  try { encrypted = await encryptedPayload(env.WEBHOOK_EVENT_ENCRYPTION_KEY, transactionId, rawBody); } catch { return json({ error: "webhook_disabled" }, 503); }
  try {
    const result = await rpc(env, "confirm_sepay_payment", {
      p_transaction_id: transactionId,
      p_reference: code,
      p_amount: amount,
      p_gateway: event.gateway,
      p_account_last4: /^\d{4,40}$/.test(event.accountNumber) ? event.accountNumber.slice(-4) : null,
      p_sub_account_hash: subAccountHash,
      p_account_matches: constantTimeEqual(event.accountNumber, env.OCB_ACCOUNT_NUMBER || ""),
      p_sub_account_matches: constantTimeEqual(normalizedSubAccount, env.OCB_VIRTUAL_ACCOUNT || ""),
      p_transfer_type: event.transferType,
      p_transaction_at: transactionAt,
      p_payload_sha256: payloadDigest,
      p_encrypted_payload: encrypted,
      p_bank_reference: bankReference,
    });
    const outcome = Array.isArray(result) ? result[0] : result;
    if (!outcome) return json({ error: "verification_unavailable" }, 503);
    if (typeof outcome.success !== "boolean" && !["confirmed", "review", "duplicate", "invalid_event", "conflicting_duplicate"].includes(outcome.status)) {
      return json({ error: "verification_unavailable" }, 503);
    }
    const outcomeName = String(outcome.outcome || outcome.status || "").slice(0, 40);
    // SePay requires exactly a successful delivery acknowledgment after it has
    // accepted the webhook. This is distinct from confirming a customer's
    // payment: an unmatched/unsafe event is durably quarantined by the RPC,
    // remains unpaid, and must not be retried as though the database failed.
    const durablyHandled = ["confirmed", "duplicate_confirmed", "review", "duplicate_review", "transaction_id_payload_conflict", "duplicate", "conflicting_duplicate"].includes(outcomeName);
    if (!durablyHandled) return json({ error: "verification_unavailable" }, 503);
    return json({ success: true }, 200);
  } catch {
    // Keep provider retry behavior: do not acknowledge an event until DB commit succeeds.
    return json({ error: "verification_unavailable" }, 503);
  }
}

function privateTelegramCommand(update, botUsername = "") {
  if (!update || typeof update !== "object" || Array.isArray(update)
      || !Number.isSafeInteger(update.update_id) || update.update_id < 0) return null;
  const message = update.message;
  if (!message || typeof message !== "object" || Array.isArray(message)
      || message.chat?.type !== "private" || !Number.isSafeInteger(message.chat.id) || message.chat.id < 1
      || !Number.isSafeInteger(message.from?.id) || message.from.id < 1
      || message.from.id !== message.chat.id
      || typeof message.text !== "string" || message.text.length > 4096) return null;
  const command = /^\/([A-Za-z0-9_]{1,32})(?:@([A-Za-z0-9_]{5,32}))?(?:\s+([\s\S]*))?$/.exec(message.text.trim());
  if (!command || (command[2] && command[2].toLowerCase() !== String(botUsername).replace(/^@/, "").toLowerCase())) return null;
  return {
    updateId: update.update_id,
    chatId: message.chat.id,
    actorId: message.from.id,
    username: typeof message.from.username === "string" ? message.from.username.slice(0, 64) : null,
    firstName: typeof message.from.first_name === "string" ? message.from.first_name.slice(0, 128) : null,
    lastName: typeof message.from.last_name === "string" ? message.from.last_name.slice(0, 128) : null,
    // Vietnamese is the store default; an explicit saved preference overrides
    // this fallback inside the server-side screen RPC.
    locale: "vi",
    command: command[1].toLowerCase(),
    args: command[3] || "",
  };
}

function privateTelegramStart(update, botUsername = "") {
  const command = privateTelegramCommand(update, botUsername);
  return command?.command === "start" && !command.args ? {
    updateId: command.updateId, chatId: command.chatId, locale: command.locale,
  } : null;
}

const ORDER_SUPPORT_CALLBACK = /^shop:(help|warranty):([0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})$/i;

function privateTelegramCallback(update) {
  const query = update?.callback_query;
  const message = query?.message;
  if (!query || typeof query !== "object" || Array.isArray(query)
      || typeof query.id !== "string" || query.id.length < 1 || query.id.length > 256
      || typeof query.data !== "string" || new TextEncoder().encode(query.data).length > 64
      || !Number.isSafeInteger(update.update_id) || update.update_id < 0
      || !Number.isSafeInteger(query.from?.id) || query.from.id < 1
      || message?.chat?.type !== "private" || !Number.isSafeInteger(message.chat.id)
      || message.chat.id < 1 || message.chat.id !== query.from.id) return null;
  const match = /^(shop:(?:home|products|featured|categories|search|language|orders|checkout|account)|shop:order(?::cancel)?:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}|shop:product:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}|shop:category:[a-z0-9][a-z0-9_-]{0,45}(?::[1-9][0-9]{0,3})?|shop:c:[a-z0-9][a-z0-9_-]{0,45}:[1-9][0-9]{0,3}|shop:page:(?:products|featured|categories):[1-9][0-9]{0,3}|shop:language:(?:vi|en)|shop:cart(?::(?:(?:add|remove):[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}|qty:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}:(?:0|[1-9]|10)|clear(?::(?:yes|no))?))?)$/i.exec(query.data);
  const adminServiceMatch = /^admin:service:([0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}):(accepted|processing|awaiting_customer|completed|rejected)$/i.exec(query.data);
  const adminActionMatch = /^admin:(home|overview|products|products:[1-9][0-9]{0,3}|product:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}|categories|orders|services|inventory|finance|audit|state:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}:(?:draft|published|hidden|archived))$/i.exec(query.data);
  const starsActionMatch = /^shop:stars:(?:history|[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}|refund:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})$/i.test(query.data);
  if (!match && !adminServiceMatch && !adminActionMatch && !starsActionMatch && !ORDER_SUPPORT_CALLBACK.test(query.data)) return null;
  return {
    updateId: update.update_id, chatId: message.chat.id, actorId: query.from.id,
    username: typeof query.from.username === "string" ? query.from.username.slice(0, 64) : null,
    firstName: typeof query.from.first_name === "string" ? query.from.first_name.slice(0, 128) : null,
    lastName: typeof query.from.last_name === "string" ? query.from.last_name.slice(0, 128) : null,
    queryId: query.id, data: query.data, locale: "vi",
  };
}

function telegramAdminAllowed(actorId, value) {
  const ids = String(value || "").split(/[\s,]+/).filter(Boolean);
  return ids.length > 0 && ids.some((id) => /^[1-9][0-9]{0,18}$/.test(id) && id === String(actorId));
}

function telegramUpdateRequestKey(updateId) {
  if (!Number.isSafeInteger(updateId) || updateId < 0) return "";
  const tail = BigInt(updateId).toString(16).padStart(12, "0").slice(-12);
  return `ffffffff-ffff-4fff-8fff-${tail}`;
}

const ADMIN_SESSION_COOKIE = "__Host-lhb_admin";
const ADMIN_SESSION_TTL_SECONDS = 15 * 60;
const TELEGRAM_LOGIN_MAX_AGE_SECONDS = 5 * 60;
const TELEGRAM_LOGIN_FIELDS = new Set(["auth_date", "first_name", "id", "last_name", "photo_url", "username"]);

function base64UrlEncode(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

function base64UrlDecode(value) {
  if (typeof value !== "string" || !/^[A-Za-z0-9_-]+$/.test(value)) return null;
  try {
    const padded = value.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - value.length % 4) % 4);
    return Uint8Array.from(atob(padded), (character) => character.charCodeAt(0));
  } catch { return null; }
}

async function adminSigningKey(botToken) {
  if (typeof botToken !== "string" || botToken.length < 20 || botToken.length > 256) return null;
  return new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(botToken)));
}

async function hmacHex(keyBytes, value) {
  const key = await crypto.subtle.importKey("raw", keyBytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const signature = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(value)));
  return Array.from(signature, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function verifyTelegramLoginPayload(payload, env, nowSeconds = Math.floor(Date.now() / 1000)) {
  if (!payload || typeof payload !== "object" || Array.isArray(payload) || !env?.TELEGRAM_BOT_TOKEN) return false;
  if (Object.keys(payload).some((key) => key !== "hash" && !TELEGRAM_LOGIN_FIELDS.has(key))) return false;
  if (typeof payload.hash !== "string" || !/^[a-f0-9]{64}$/i.test(payload.hash)) return false;
  const actorId = parseInteger(payload.id, { min: 1, max: Number.MAX_SAFE_INTEGER });
  const authDate = parseInteger(payload.auth_date, { min: 1, max: nowSeconds + 30 });
  if (actorId === null || authDate === null || nowSeconds - authDate > TELEGRAM_LOGIN_MAX_AGE_SECONDS
      || !telegramAdminAllowed(actorId, env.TELEGRAM_ADMIN_IDS)) return false;
  for (const [key, value] of Object.entries(payload)) {
    if (key === "hash") continue;
    if (!(typeof value === "string" || typeof value === "number") || String(value).length > 2048) return false;
  }
  const dataCheckString = Object.keys(payload).filter((key) => key !== "hash").sort()
    .map((key) => `${key}=${String(payload[key])}`).join("\n");
  const keyBytes = await adminSigningKey(env.TELEGRAM_BOT_TOKEN);
  if (!keyBytes) return false;
  const expected = await hmacHex(keyBytes, dataCheckString);
  return constantTimeEqual(expected, payload.hash.toLowerCase());
}

async function createAdminSession(actorId, env, nowSeconds = Math.floor(Date.now() / 1000)) {
  const keyBytes = await adminSigningKey(env?.TELEGRAM_BOT_TOKEN);
  if (!keyBytes || !telegramAdminAllowed(actorId, env.TELEGRAM_ADMIN_IDS)) return null;
  const expiresAt = nowSeconds + ADMIN_SESSION_TTL_SECONDS;
  const subject = await hmacHex(keyBytes, `LHBAdminSubjectV1\n${actorId}`);
  const nonce = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, "0")).join("");
  const claims = base64UrlEncode(new TextEncoder().encode(JSON.stringify({ sub: subject, actor_id: String(actorId), exp: expiresAt, nonce })));
  const signature = await hmacHex(keyBytes, `LHBAdminSessionV1\n${claims}`);
  return { value: `${claims}.${signature}`, expiresAt };
}

async function verifyAdminSession(request, env, nowSeconds = Math.floor(Date.now() / 1000)) {
  const cookieHeader = request.headers.get("cookie") || "";
  const encoded = cookieHeader.split(";").map((part) => part.trim()).find((part) => part.startsWith(`${ADMIN_SESSION_COOKIE}=`))?.slice(ADMIN_SESSION_COOKIE.length + 1);
  if (!encoded || encoded.length > 2048 || !env?.TELEGRAM_BOT_TOKEN) return false;
  const parts = encoded.split(".");
  if (parts.length !== 2 || !/^[a-f0-9]{64}$/.test(parts[1])) return false;
  const keyBytes = await adminSigningKey(env.TELEGRAM_BOT_TOKEN);
  if (!keyBytes) return false;
  const expected = await hmacHex(keyBytes, `LHBAdminSessionV1\n${parts[0]}`);
  if (!constantTimeEqual(expected, parts[1])) return false;
  const decoded = base64UrlDecode(parts[0]);
  if (!decoded) return false;
  let claims;
  try { claims = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(decoded)); } catch { return false; }
  if (!claims || typeof claims !== "object" || !/^[a-f0-9]{64}$/.test(claims.sub || "")
      || !Number.isSafeInteger(claims.exp) || claims.exp <= nowSeconds
      || claims.exp > nowSeconds + ADMIN_SESSION_TTL_SECONDS
      || typeof claims.nonce !== "string" || !/^[a-f0-9]{32}$/.test(claims.nonce)) return false;
  if (!/^[1-9][0-9]{0,18}$/.test(claims.actor_id || "")
      || !telegramAdminAllowed(claims.actor_id, env.TELEGRAM_ADMIN_IDS)) return false;
  return constantTimeEqual(claims.sub, await hmacHex(keyBytes, `LHBAdminSubjectV1\n${claims.actor_id}`))
    ? claims.actor_id : false;
}

function sameOriginRequest(request, url) {
  const origin = request.headers.get("origin");
  const site = request.headers.get("sec-fetch-site");
  return origin === url.origin && (!site || site === "same-origin");
}

async function inventoryUpload(request) {
  const type = request.headers.get("content-type") || "";
  if (/^application\/json(?:;|$)/i.test(type)) {
    const value = await readJson(request, MAX_INVENTORY_FORM_BYTES);
    if (!value || typeof value !== "object" || Array.isArray(value)
        || Object.keys(value).sort().join(",") !== "cost_vnd,expires_at,payloads,product_id"
        || typeof value.product_id !== "string" || typeof value.payloads !== "string") return { error: "invalid_request" };
    const productId = value.product_id;
    const costVnd = parseInteger(value.cost_vnd, { min: 0, max: 10 ** 12 });
    const expiryText = typeof value.expires_at === "string" ? value.expires_at.trim() : "";
    const expiresAt = expiryText ? new Date(expiryText) : null;
    if (!/^[0-9a-f-]{36}$/i.test(productId) || costVnd === null
        || (expiresAt && (!Number.isFinite(expiresAt.getTime()) || expiresAt.getTime() <= Date.now()))
        || value.payloads.length > 1_100_000) return { error: "invalid_request" };
    const payloads = value.payloads.split(/\r\n|\n|\r/).map(payload => payload.trim()).filter(Boolean);
    if (!payloads.length) return { error: "inventory_empty" };
    if (payloads.length > 250) return { error: "too_many_inventory_items" };
    if (payloads.some(payload => payload.length > 4_096 || new TextEncoder().encode(payload).length > 4_000
        || /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(payload))) return { error: "inventory_item_invalid" };
    return { productId, costVnd, expiresAt: expiresAt?.toISOString() || null, payloads };
  }
  if (!/^multipart\/form-data;\s*boundary=/i.test(type)) return { error: "invalid_request" };
  const { bytes, oversized } = await readBody(request, MAX_INVENTORY_FORM_BYTES);
  if (oversized) return { error: "upload_too_large" };
  if (!bytes) return { error: "invalid_request" };
  try {
    const form = await new Request(request.url, { method: "POST", headers: { "content-type": type }, body: bytes }).formData();
    const productId = String(form.get("product_id") || "");
    const costVnd = parseInteger(form.get("cost_vnd"), { min: 0, max: 10 ** 12 });
    const expiryText = String(form.get("expires_at") || "").trim();
    const expiresAt = expiryText ? new Date(expiryText) : null;
    const file = form.get("file");
    if (!/^[0-9a-f-]{36}$/i.test(productId) || costVnd === null
        || (expiresAt && (!Number.isFinite(expiresAt.getTime()) || expiresAt.getTime() <= Date.now()))
        || !file || typeof file.arrayBuffer !== "function" || typeof file.name !== "string" || file.size < 1
        || file.size > 2 * 1024 * 1024) return { error: "invalid_request" };
    const payloads = parseInventoryUpload(new Uint8Array(await file.arrayBuffer()), file.name);
    if (payloads.length > 250) return { error: "too_many_inventory_items" };
    return { productId, costVnd, expiresAt: expiresAt?.toISOString() || null, payloads };
  } catch (error) {
    const code = typeof error?.message === "string" && /^INVENTORY_[A-Z0-9_]{1,40}$/.test(error.message)
      ? error.message.toLowerCase() : "inventory_file_invalid";
    return { error: code };
  }
}

async function supplierProfileEncryptionKey(env) {
  if (!/^[a-f0-9]{64}$/i.test(env.INVENTORY_ENCRYPTION_KEY || "")) throw new Error("supplier_encryption_unavailable");
  const master = Uint8Array.from(env.INVENTORY_ENCRYPTION_KEY.match(/../g), value => parseInt(value, 16));
  const key = await crypto.subtle.importKey("raw", master, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const derived = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode("lhb-supplier-profiles-v1")));
  return Array.from(derived, value => value.toString(16).padStart(2, "0")).join("");
}

async function handleAdminApi(request, env, url, ctx) {
  if (url.pathname === "/api/admin/session" && request.method === "POST") {
    if (!sameOriginRequest(request, url)) return json({ error: "unauthorized" }, 403);
    const payload = await readJson(request, 4 * 1024);
    if (!await verifyTelegramLoginPayload(payload, env)) return json({ error: "unauthorized" }, 401);
    const session = await createAdminSession(payload.id, env);
    if (!session) return json({ error: "unauthorized" }, 401);
    return json({ authenticated: true, expires_at: new Date(session.expiresAt * 1000).toISOString() }, 200, {
      "set-cookie": `${ADMIN_SESSION_COOKIE}=${session.value}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${ADMIN_SESSION_TTL_SECONDS}`,
    });
  }
  if (url.pathname === "/api/admin/session" && request.method === "GET") {
    return await verifyAdminSession(request, env) ? json({ authenticated: true }) : json({ error: "unauthorized" }, 401);
  }
  if (url.pathname === "/api/admin/session" && request.method === "DELETE") {
    if (!sameOriginRequest(request, url) || !await verifyAdminSession(request, env)) return json({ error: "unauthorized" }, 401);
    return json({ authenticated: false }, 200, {
      "set-cookie": `${ADMIN_SESSION_COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0`,
    });
  }
  const actorId = await verifyAdminSession(request, env);
  if (!actorId) return json({ error: "unauthorized" }, 401);
  if (["POST", "PUT", "PATCH", "DELETE"].includes(request.method) && !sameOriginRequest(request, url)) {
    return json({ error: "unauthorized" }, 403);
  }
  if (request.method === "GET" && url.pathname === "/api/admin/supplier/status") {
    const supplier = createSupplierAdapter({ env });
    return json({ contract: supplierContract, ...supplier.status() });
  }
  if (url.pathname === "/api/admin/supplier/profiles") {
    if (request.method === "GET") {
      try { return json({ profiles: await rpc(env, "admin_list_supplier_profiles", {}) }); }
      catch { return json({ error: "supplier_profiles_unavailable" }, 503); }
    }
    if (["POST", "PATCH"].includes(request.method)) {
      const editing = request.method === "PATCH";
      if (env.SUPPLIER_MODE !== "MOCK" || env.CHECKOUT_ENABLED !== "0") {
        return json({ error: "supplier_profile_setup_disabled" }, 409);
      }
      const profile = await readJson(request, 4096);
      const name = typeof profile?.name === "string" ? profile.name.trim() : "";
      const urlInput = profile?.base_url;
      const apiKey = profile?.api_key;
      const adapter = profile?.adapter || "UNSUPPORTED";
      let base;
      try { if (typeof urlInput === "string" && urlInput.length <= 512) base = new URL(urlInput); } catch {}
      if (!name || name.length > 80 || !base || base.protocol !== "https:"
          || base.href.length > 512 || base.username || base.password || base.search || base.hash
          || !["UNSUPPORTED", "CANBOSO_BUYER"].includes(adapter)
          || (adapter === "CANBOSO_BUYER" && base.href !== "https://canboso.com/")
          || (editing && !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(profile?.id || ""))
          || ((!editing || apiKey) && (typeof apiKey !== "string" || !/^[!-~]{1,1000}$/.test(apiKey)))) {
        return json({ error: "invalid_supplier_profile" }, 400);
      }
      if (apiKey && !/^[a-f0-9]{64}$/i.test(env.INVENTORY_ENCRYPTION_KEY || "")) {
        return json({ error: "supplier_encryption_unavailable" }, 503);
      }
      try {
        const id = editing ? profile.id : crypto.randomUUID();
        let ciphertext = null;
        if (apiKey) {
          const encryptionKey = await supplierProfileEncryptionKey(env);
          ({ ciphertext } = await sealInventoryPayload(encryptionKey, id, apiKey));
        }
        if (editing) {
          const updated = await rpc(env, "admin_update_supplier_profile", {
            p_id: id, p_name: name, p_base_url: base.href, p_adapter: adapter,
            p_key_ciphertext: ciphertext, p_archive: profile.archive === true,
          });
          if (!updated) return json({ error: "profile_unavailable_or_new_key_required" }, 409);
          return json({ profile: updated });
        }
        const result = await rpc(env, "admin_add_supplier_profile", {
          p_id: id, p_name: name, p_base_url: base.href, p_key_ciphertext: ciphertext, p_actor: actorId,
        });
        return json({ profile: { id: result.id, name: result.name, base_url: result.base_url } }, 201);
      } catch { return json({ error: "supplier_profile_save_failed" }, 503); }
    }
  }
  const profileRead = /^\/api\/admin\/supplier\/profiles\/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\/(balance|products)$/i.exec(url.pathname);
  if (request.method === "POST" && profileRead) {
    if (env.PAYMENT_MODE !== "MOCK" || env.SUPPLIER_MODE !== "MOCK" || env.CHECKOUT_ENABLED !== "0") {
      return json({ error: "supplier_profile_read_disabled" }, 409);
    }
    try {
      const [, id, resource] = profileRead;
      const stored = await rpc(env, "admin_get_canboso_profile_credential", { p_id: id });
      if (!stored?.key_ciphertext) return json({ error: "canboso_profile_unavailable" }, 404);
      const profileReadKey = await openInventoryPayload(await supplierProfileEncryptionKey(env), id, stored.key_ciphertext);
      const result = await createSupplierAdapter({ env, profileReadKey }).get(resource);
      if (!["ok", "cached"].includes(result.status)) {
        return json({ error: result.error_code || result.status, upstream_status: result.upstream_status,
          retry_after_seconds: result.retry_after_seconds }, result.status === "rate_limited" ? 429 : 502);
      }
      return json({ data: result.data, wallet_status: "IDENTITY_CONFIRMATION_REQUIRED" }, 200, { "cache-control": "no-store" });
    } catch { return json({ error: "supplier_profile_read_failed" }, 503); }
  }
  if (request.method === "POST" && url.pathname === "/api/admin/supplier/connectivity") {
    if (env.SUPPLIER_MODE !== "MOCK" || env.CHECKOUT_ENABLED !== "0") {
      return json({ error: "diagnostic_disabled" }, 409);
    }
    return json({ probes: await probeSupplierConnectivity() });
  }
  if (request.method === "GET" && url.pathname === "/api/admin/supplier/sync-history") {
    try { return json({ runs: await rpc(env, "admin_list_supplier_sync_runs", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "POST" && url.pathname === "/api/admin/supplier/sync") {
    const supplier = createSupplierAdapter({ env });
    const state = supplier.status().state;
    const blocked = state !== "READ_ONLY_VERIFIED" || env.SUPPLIER_MODE !== "LIVE_READ_ONLY";
    if (!blocked) {
      const catalog = await supplier.get("products");
      if (catalog.status !== "ok" && catalog.status !== "cached") {
        const run = await rpc(env, "admin_record_supplier_sync", {
          p_actor_telegram_id: actorId, p_mode: "LIVE_READ_ONLY", p_status: "FAILED",
          p_received: 0, p_created: 0, p_updated: 0, p_retired: 0,
          p_error_code: /^[A-Z0-9_]{1,40}$/.test(catalog.error_code || "") ? catalog.error_code : "SUPPLIER_READ_FAILED",
        }).catch(() => null);
        const failed = Array.isArray(run) ? run[0] : run;
        if (failed?.status !== "recorded") return json({ error: "admin_data_unavailable" }, 503);
        return json({ error: catalog.status === "rate_limited" ? "supplier_rate_limited" : "supplier_read_unavailable",
          run_id: failed.id, upstream_called: true, purchase_enabled: false }, 502);
      }
      try {
        const result = await rpc(env, "admin_sync_supplier_catalog", {
          p_request_key: crypto.randomUUID(), p_actor_telegram_id: actorId, p_products: catalog.data,
        });
        const item = Array.isArray(result) ? result[0] : result;
        if (item?.status === "source_mapping_conflict") return json({ error: item.status }, 409);
        if (!["synchronized", "replayed"].includes(item?.status)) return json({ error: "supplier_sync_unavailable" }, 503);
        return json({ ...item, supplier_mode: "LIVE_READ_ONLY", upstream_called: true, purchase_enabled: false });
      } catch { return json({ error: "supplier_sync_unavailable" }, 503); }
    }
    const run = await rpc(env, "admin_record_supplier_sync", {
      p_actor_telegram_id: actorId, p_mode: env.SUPPLIER_MODE === "LIVE_READ_ONLY" ? "LIVE_READ_ONLY" : "MOCK",
      p_status: "BLOCKED_WALLET_VERIFICATION", p_received: 0, p_created: 0, p_updated: 0, p_retired: 0,
      p_error_code: "WALLET_VERIFICATION_REQUIRED",
    }).catch(() => null);
    const item = Array.isArray(run) ? run[0] : run;
    if (item?.status !== "recorded") return json({ error: "admin_data_unavailable" }, 503);
    return json({ status: blocked ? "BLOCKED_WALLET_VERIFICATION" : "MOCK_PREVIEW",
      run_id: item.id, supplier_mode: "MOCK", upstream_called: false, purchase_enabled: false });
  }
  const supplierRead = /^\/api\/admin\/supplier\/(balance|products)$/.exec(url.pathname);
  if (request.method === "GET" && supplierRead) {
    const supplier = createSupplierAdapter({ env });
    const result = await supplier.get(supplierRead[1]);
    if (result.status !== "ok" && result.status !== "cached") {
      return json({ error: result.status === "BLOCKED_WALLET_VERIFICATION" ? result.status : "supplier_read_unavailable",
        ...(result.error_code ? { reason: result.error_code } : {}),
        ...(result.upstream_status ? { upstream_status: result.upstream_status } : {}),
        ...(result.retry_after_seconds ? { retry_after_seconds: result.retry_after_seconds } : {}) },
        result.status === "BLOCKED_WALLET_VERIFICATION" ? 409 : 502);
    }
    return json(supplierRead[1] === "products" ? { products: result.data }
      : { ...result.data, low_balance_warning: result.data.currency === "VND" && result.data.balance < 200_000 });
  }
  if (request.method === "GET" && url.pathname === "/api/admin/stars/prices") {
    try { return json({ products: await rpc(env, "admin_list_telegram_stars_prices", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  const starsPriceMatch = /^\/api\/admin\/stars\/prices\/([0-9a-f-]{36})$/i.exec(url.pathname);
  if (request.method === "PUT" && starsPriceMatch) {
    const requestKey = request.headers.get("idempotency-key") || "";
    const body = await readJson(request, 1024);
    if (!/^[0-9a-f-]{36}$/i.test(requestKey) || !body || typeof body !== "object" || Array.isArray(body)
        || !(body.amount_stars === null || (Number.isSafeInteger(body.amount_stars) && body.amount_stars >= 1 && body.amount_stars <= 1000000000))) {
      return json({ error: "invalid_request" }, 400);
    }
    try {
      const result = await rpc(env, "admin_set_telegram_stars_price", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_product_id: starsPriceMatch[1], p_amount_stars: body.amount_stars,
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "not_found", "idempotency_conflict"].includes(item?.status)) return json({ error: item.status }, 409);
      if (!["saved", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      return json(item);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/stars/refunds") {
    try { return json({ can_reconcile: starsRefundReconciliationEnabled(env),
      requests: await rpc(env, "admin_list_telegram_stars_refunds", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  const starsRefundReviewMatch = /^\/api\/admin\/stars\/refunds\/([0-9a-f-]{36})\/review$/i.exec(url.pathname);
  if (request.method === "POST" && starsRefundReviewMatch) {
    const requestKey = request.headers.get("idempotency-key") || "";
    const body = await readJson(request, 2048);
    if (!/^[0-9a-f-]{36}$/i.test(requestKey) || !body || typeof body !== "object" || Array.isArray(body)
        || !["approve", "decline"].includes(body.decision) || typeof body.note !== "string" || body.note.trim().length < 1 || body.note.length > 500) {
      return json({ error: "invalid_request" }, 400);
    }
    try {
      const result = await rpc(env, "admin_review_telegram_stars_refund", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_request_id: starsRefundReviewMatch[1],
        p_decision: body.decision, p_note: body.note.trim(),
      });
      let item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "not_found", "invalid_transition", "idempotency_conflict"].includes(item?.status)) return json({ error: item.status }, 409);
      if (!["approved", "declined", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      if (item.status === "approved") item = { ...item, refund_status: "provider_disabled" };
      return json(item);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  const starsRefundReconcileMatch = /^\/api\/admin\/stars\/refunds\/([0-9a-f-]{36})\/reconcile$/i.exec(url.pathname);
  if (request.method === "POST" && starsRefundReconcileMatch) {
    if (!starsRefundReconciliationEnabled(env)) return json({ error: "reconciliation_disabled" }, 409);
    const requestKey = request.headers.get("idempotency-key") || "";
    const body = await readJson(request, 2048);
    if (!/^[0-9a-f-]{36}$/i.test(requestKey) || !body || typeof body !== "object" || Array.isArray(body)
        || !["confirmed_refunded", "unresolved"].includes(body.decision)
        || typeof body.note !== "string" || body.note.trim().length < 1 || body.note.length > 500) {
      return json({ error: "invalid_request" }, 400);
    }
    try {
      const result = await rpc(env, "admin_reconcile_telegram_stars_refund", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_request_id: starsRefundReconcileMatch[1],
        p_decision: body.decision, p_note: body.note.trim(),
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "not_found", "invalid_transition", "idempotency_conflict", "already_final", "reconciliation_disabled"].includes(item?.status)) {
        return json({ error: item.status }, 409);
      }
      if (!["refunded", "needs_review", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      return json(item);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/sepay/reconciliation") {
    try {
      return json({ can_reconcile: sepayManualReconciliationEnabled(env),
        events: await rpc(env, "admin_list_sepay_reconciliation", {}) });
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  const sepayReconcileMatch = /^\/api\/admin\/sepay\/reconciliation\/([1-9][0-9]{0,18})$/.exec(url.pathname);
  if (request.method === "POST" && sepayReconcileMatch) {
    const transactionId = Number(sepayReconcileMatch[1]);
    if (!Number.isSafeInteger(transactionId)) return json({ error: "invalid_request" }, 400);
    if (!sepayManualReconciliationEnabled(env)) return json({ error: "reconciliation_disabled" }, 409);
    const requestKey = request.headers.get("idempotency-key") || "";
    const body = await readJson(request, 2048);
    if (!/^[0-9a-f-]{36}$/i.test(requestKey) || !body || typeof body !== "object" || Array.isArray(body)
        || typeof body.order_id !== "string" || !/^[0-9a-f-]{36}$/i.test(body.order_id)
        || typeof body.note !== "string" || body.note.trim().length < 1 || body.note.length > 500) {
      return json({ error: "invalid_request" }, 400);
    }
    try {
      const result = await rpc(env, "admin_reconcile_sepay_payment", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_transaction_id: transactionId,
        p_order_id: body.order_id, p_note: body.note.trim(),
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "checkout_disabled", "not_found", "not_eligible", "order_not_found", "order_not_payable",
        "amount_mismatch", "transaction_before_intent", "already_paid", "capacity_unavailable", "idempotency_conflict"].includes(item?.status)) {
        return json({ error: item.status }, 409);
      }
      if (!["reconciled", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      if (item.status === "reconciled") ctx?.waitUntil?.(sendOwnerNotificationOne(env));
      return json(item);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/overview") {
    try { return json(await rpc(env, "admin_dashboard_snapshot", {})); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/products") {
    try { return json({ products: await rpc(env, "admin_list_hybrid_products", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/inventory") {
    try {
      const [products, batches, units, movements] = await Promise.all([
        rpc(env, "admin_list_hybrid_products", {}), rpc(env, "admin_list_inventory_batches", {}),
        rpc(env, "admin_list_inventory_units", {}), rpc(env, "admin_list_inventory_movements", {}),
      ]);
      return json({ products: (Array.isArray(products) ? products : []).filter((product) => product.source_type === "LOCAL_INVENTORY")
        .map(({ id, sku, title, stock_on_hand, stock_reserved, updated_at }) => ({
          id, sku, title, stock_on_hand, stock_reserved, available_stock: Math.max(0, Number(stock_on_hand || 0) - Number(stock_reserved || 0)), updated_at,
        })), batches: Array.isArray(batches) ? batches : [], units: Array.isArray(units) ? units : [],
        movements: Array.isArray(movements) ? movements : [] });
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/fulfillment") {
    try { return json({ jobs: await rpc(env, "admin_list_fulfillment_jobs", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "POST" && ["/api/admin/inventory/preview", "/api/admin/inventory/import",
    "/api/admin/inventory/manual-preview", "/api/admin/inventory/manual-import"].includes(url.pathname)) {
    const data = await inventoryUpload(request);
    if (data.error) return json({ error: data.error }, data.error === "upload_too_large" ? 413 : 400);
    if (!env.INVENTORY_ENCRYPTION_KEY) return json({ error: "inventory_encryption_unavailable" }, 503);
    try {
      const sealed = await Promise.all(data.payloads.map(payload => sealInventoryPayload(env.INVENTORY_ENCRYPTION_KEY, data.productId, payload)));
      if (url.pathname.includes("preview")) {
        const preview = await rpc(env, "admin_preview_local_inventory_import", {
          p_product_id: data.productId, p_fingerprints: sealed.map(item => item.fingerprint),
        });
        const item = Array.isArray(preview) ? preview[0] : preview;
        if (item?.status === "invalid_request") return json({ error: "invalid_request" }, 400);
        if (item?.status !== "previewed") return json({ error: "admin_data_unavailable" }, 503);
        return json({ ...item, unit_cost_vnd: data.costVnd, expires_at: data.expiresAt, source_file: "validated" });
      }
      const requestKey = request.headers.get("idempotency-key") || "";
      if (!/^[0-9a-f-]{36}$/i.test(requestKey)) return json({ error: "invalid_request" }, 400);
      const result = await rpc(env, "admin_import_inventory_batch", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_product_id: data.productId,
        p_unit_cost_vnd: data.costVnd, p_expires_at: data.expiresAt,
        p_items: sealed.map(item => ({ fingerprint: item.fingerprint, ciphertext: item.ciphertext })),
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "product_not_found", "inventory_mode_conflict", "idempotency_conflict"].includes(item?.status)) {
        return json({ error: item.status }, item.status === "invalid_request" ? 400 : 409);
      }
      if (!["imported", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      return json(item, item.status === "imported" ? 201 : 200);
    } catch { return json({ error: "inventory_import_unavailable" }, 503); }
  }
  const inventoryUnitState = /^\/api\/admin\/inventory\/units\/([0-9a-f-]{36})\/(quarantine|restore)$/i.exec(url.pathname);
  if (request.method === "POST" && inventoryUnitState) {
    const requestKey = request.headers.get("idempotency-key") || "";
    if (!/^[0-9a-f-]{36}$/i.test(requestKey)) return json({ error: "invalid_request" }, 400);
    try {
      const result = await rpc(env, "admin_quarantine_inventory_unit", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_unit_id: inventoryUnitState[1],
        p_quarantine: inventoryUnitState[2] === "quarantine",
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "not_found", "invalid_transition", "idempotency_conflict"].includes(item?.status)) return json({ error: item.status }, 409);
      if (!["updated", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      return json(item);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/categories") {
    try { return json({ categories: await rpc(env, "admin_list_categories", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "PUT" && url.pathname === "/api/admin/categories") {
    const category = await readJson(request, 2 * 1024);
    if (!category || typeof category !== "object" || Array.isArray(category)) return json({ error: "invalid_request" }, 400);
    try {
      const result = await rpc(env, "admin_save_category", { p_actor_telegram_id: actorId, p_category: category });
      const item = Array.isArray(result) ? result[0] : result;
      if (item?.status === "invalid_request") return json({ error: "invalid_request" }, 400);
      if (item?.status !== "saved") return json({ error: "admin_data_unavailable" }, 503);
      return json(item);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/orders") {
    try { return json({ orders: await rpc(env, "admin_list_orders", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/audit") {
    try { return json({ entries: await rpc(env, "admin_list_product_audit", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/ledger") {
    try { return json({ entries: await rpc(env, "admin_list_financial_ledger", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  if (request.method === "GET" && url.pathname === "/api/admin/manual-services") {
    try { return json({ jobs: await rpc(env, "admin_list_manual_service_jobs", {}) }); }
    catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  const manualStateMatch = /^\/api\/admin\/manual-services\/([0-9a-f-]{36})\/state$/i.exec(url.pathname);
  if (request.method === "POST" && manualStateMatch) {
    const requestKey = request.headers.get("idempotency-key") || "";
    if (!/^[0-9a-f-]{36}$/i.test(requestKey)) return json({ error: "invalid_request" }, 400);
    const body = await readJson(request, 1024);
    const allowedStates = ["accepted", "processing", "awaiting_customer", "completed", "rejected", "review", "refund_requested", "refund_approved", "refund_declined"];
    if (!body || !allowedStates.includes(body.state) || (body.note !== undefined && (typeof body.note !== "string" || body.note.length > 400))) {
      return json({ error: "invalid_request" }, 400);
    }
    try {
      const result = await rpc(env, "admin_set_manual_service_state_v2", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_order_id: manualStateMatch[1], p_state: body.state, p_note: body.note || "",
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "not_found", "invalid_transition", "idempotency_conflict", "capacity_full"].includes(item?.status)) {
        return json({ error: item.status }, 409);
      }
      if (!["updated", "unchanged", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      if (["updated", "replayed"].includes(item.status)) {
        try { ctx?.waitUntil?.(sendCustomerServiceNotificationOne(env)); }
        catch { console.warn("admin", { event: "manual_service_notification", outcome: "deferred_to_cron" }); }
      }
      return json(item);
    } catch (error) {
      console.warn("admin", { event: "manual_service_state", outcome: "failed",
        status: Number.isInteger(error?.status) ? error.status : null,
        code: typeof error?.code === "string" && /^[A-Z0-9_]{1,24}$/.test(error.code) ? error.code : null });
      return json({ error: "admin_data_unavailable" }, 503);
    }
  }
  if (request.method === "POST" && url.pathname === "/api/admin/products") {
    const requestKey = request.headers.get("idempotency-key") || "";
    if (!/^[0-9a-f-]{36}$/i.test(requestKey)) return json({ error: "invalid_request" }, 400);
    const product = await readJson(request, 16 * 1024);
    if (!product || typeof product !== "object" || Array.isArray(product)) return json({ error: "invalid_request" }, 400);
    try {
      const result = await rpc(env, "admin_save_product", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_product: product,
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "supplier_unverified", "idempotency_conflict"].includes(item?.status)) {
        return json({ error: item.status }, item.status === "invalid_request" ? 400 : 409);
      }
      if (!["created", "updated", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      return json(item, item.status === "created" ? 201 : 200);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  const stateMatch = /^\/api\/admin\/products\/([0-9a-f-]{36})\/state$/i.exec(url.pathname);
  if (request.method === "POST" && stateMatch) {
    const requestKey = request.headers.get("idempotency-key") || "";
    if (!/^[0-9a-f-]{36}$/i.test(requestKey)) return json({ error: "invalid_request" }, 400);
    const body = await readJson(request, 1024);
    if (!body || !["draft", "published", "hidden", "archived"].includes(body.state)) return json({ error: "invalid_request" }, 400);
    try {
      const result = await rpc(env, "admin_set_product_state", {
        p_request_key: requestKey, p_actor_telegram_id: actorId, p_product_id: stateMatch[1], p_state: body.state,
      });
      const item = Array.isArray(result) ? result[0] : result;
      if (["invalid_request", "supplier_unverified", "not_found", "idempotency_conflict"].includes(item?.status)) return json({ error: item.status }, 409);
      if (!["updated", "unchanged", "replayed"].includes(item?.status)) return json({ error: "admin_data_unavailable" }, 503);
      return json(item);
    } catch { return json({ error: "admin_data_unavailable" }, 503); }
  }
  return json({ error: "not_found" }, 404);
}

async function handleStarsSuccessfulPayment(update, rawBody, env, ctx) {
  const message = update?.message;
  const payment = message?.successful_payment;
  if (!message || !payment || message.chat?.type !== "private" || !Number.isSafeInteger(message.chat?.id)
      || !Number.isSafeInteger(message.from?.id) || message.from.id <= 0
      || message.chat.id !== message.from.id
      || !Number.isSafeInteger(message.date) || message.date <= 0
      || typeof payment.invoice_payload !== "string" || payment.invoice_payload.length < 1 || payment.invoice_payload.length > 128
      || typeof payment.telegram_payment_charge_id !== "string" || payment.telegram_payment_charge_id.length < 1
      || payment.telegram_payment_charge_id.length > 256
      || typeof payment.currency !== "string" || !/^[A-Z]{3}$/.test(payment.currency)
      || !Number.isSafeInteger(payment.total_amount) || payment.total_amount < 1 || payment.total_amount > 1000000000) {
    return json({ error: "invalid_payment_update" }, 400);
  }
  let outcome;
  try {
    const result = await rpc(env, "record_telegram_stars_successful_payment", {
      p_update_id: update.update_id,
      p_customer_telegram_id: message.from.id,
      p_chat_id: message.chat.id,
      p_invoice_payload: payment.invoice_payload,
      p_charge_id: payment.telegram_payment_charge_id,
      p_currency: payment.currency,
      p_amount: payment.total_amount,
      p_message_at: new Date(message.date * 1000).toISOString(),
      p_payload_sha256: await sha256Hex(rawBody),
    });
    outcome = Array.isArray(result) ? result[0] : result;
  } catch {
    console.warn("telegram", { event: "stars_successful_payment", outcome: "rpc_failed" });
    return json({ error: "payment_processing_unavailable" }, 503);
  }
  if (!outcome || !["paid", "review", "duplicate_update", "duplicate_payment", "conflicting_duplicate"].includes(outcome.status)) {
    console.warn("telegram", { event: "stars_successful_payment", outcome: "not_durable" });
    return json({ error: "payment_processing_unavailable" }, 503);
  }
  if (["paid", "review"].includes(outcome.status)) {
    const delivery = Promise.all([sendTelegramOutboxOne(env), sendTelegramStarsOwnerNotificationOne(env)]);
    try { ctx?.waitUntil?.(delivery); } catch { /* cron retries the durable notification queues */ }
  }
  console.info("telegram", { event: "stars_successful_payment", outcome: outcome.status,
    reason: typeof outcome.reason === "string" && /^[a-z_]{1,40}$/.test(outcome.reason) ? outcome.reason : null });
  return json({ ok: true, status: outcome.status });
}

async function handleTelegram(request, env, ctx) {
  if (!env.TELEGRAM_WEBHOOK_SECRET || !env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) {
    return json({ error: "telegram_webhook_disabled" }, 503);
  }
  if (!constantTimeEqual(request.headers.get("x-telegram-bot-api-secret-token") || "", env.TELEGRAM_WEBHOOK_SECRET)) {
    return json({ error: "unauthorized" }, 401);
  }
  const contentType = request.headers.get("content-type") || "";
  if (!/^application\/json(?:\s*;|$)/i.test(contentType)) return json({ error: "invalid_request" }, 415);
  const { bytes, oversized } = await readBody(request, MAX_TELEGRAM_BYTES);
  if (oversized) return json({ error: "invalid_request" }, 413);
  if (!bytes) return json({ error: "invalid_request" }, 400);
  let update;
  try { update = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)); }
  catch { return json({ error: "invalid_update" }, 400); }
  if (!update || typeof update !== "object" || Array.isArray(update)
      || !Number.isSafeInteger(update.update_id) || update.update_id < 0) {
    return json({ error: "invalid_update" }, 400);
  }
  const preCheckout = update.pre_checkout_query;
  if (preCheckout !== undefined) {
    if (!preCheckout || typeof preCheckout !== "object" || Array.isArray(preCheckout)
        || typeof preCheckout.id !== "string" || preCheckout.id.length < 1 || preCheckout.id.length > 256) {
      return json({ error: "invalid_update" }, 400);
    }
    const isVietnamese = String(preCheckout.from?.language_code || "").toLowerCase().startsWith("vi");
    const validQuery = Number.isSafeInteger(preCheckout.from?.id) && preCheckout.from.id > 0
      && typeof preCheckout.currency === "string" && /^[A-Z]{3}$/.test(preCheckout.currency)
      && Number.isSafeInteger(preCheckout.total_amount) && preCheckout.total_amount > 0
      && typeof preCheckout.invoice_payload === "string" && preCheckout.invoice_payload.length >= 1
      && preCheckout.invoice_payload.length <= 128;
    let approved = false;
    let outcomeName = "rejected_disabled";
    if (validQuery && starsCheckoutEnabled(env)) {
      try {
        const result = await rpc(env, "validate_telegram_stars_precheckout", {
          p_customer_telegram_id: preCheckout.from.id,
          p_query_id: preCheckout.id,
          p_invoice_payload: preCheckout.invoice_payload,
          p_currency: preCheckout.currency,
          p_amount: preCheckout.total_amount,
        }, { timeoutMs: 6500 });
        const decision = Array.isArray(result) ? result[0] : result;
        approved = decision?.status === "approved";
        outcomeName = approved ? "approved" : String(decision?.status || "rejected_validation").replace(/[^a-z_]/g, "").slice(0, 40);
      } catch {
        outcomeName = "validation_timeout_or_error";
      }
    } else if (validQuery) outcomeName = "rejected_disabled";
    else outcomeName = "rejected_invalid_query";
    const answered = await telegramApi(env, "answerPreCheckoutQuery", {
      pre_checkout_query_id: preCheckout.id,
      ok: approved,
      ...(approved ? {} : { error_message: outcomeName === "rejected_disabled"
        ? (isVietnamese ? "Thanh toán Telegram Stars đang tắt." : "Telegram Stars checkout is disabled.")
        : (isVietnamese ? "Không thể xác minh đơn, số tiền hoặc tồn kho. Vui lòng thử lại." : "We could not verify this order, amount, or availability. Please try again.") }),
    }, { timeoutMs: 1800 }).catch(() => null);
    if (answered !== true) {
      console.warn("telegram", { event: "stars_precheckout", outcome: "answer_failed" });
      return json({ error: "precheckout_unavailable" }, 503);
    }
    console.info("telegram", { event: "stars_precheckout", outcome: outcomeName });
    return json({ ok: true, status: outcomeName });
  }
  if (update.message?.successful_payment) return handleStarsSuccessfulPayment(update, bytes, env, ctx);
  const command = privateTelegramCommand(update, env.TELEGRAM_BOT_USERNAME || "");
  const callback = privateTelegramCallback(update);
  // Group traffic and non-command private messages are ignored. Successful-payment
  // updates remain retryable until payment processing exists. Returning 503 for
  // ordinary commands wedges Telegram's webhook retry queue.
  if (!command && callback) {
    const data = callback.data.toLowerCase();
    // Acknowledge taps as soon as they arrive; database rendering can continue
    // while Telegram clears the client's callback spinner.
    const callbackAck = telegramApi(env, "answerCallbackQuery", { callback_query_id: callback.queryId }).catch(() => null);
    const starsInvoiceMatch = /^shop:stars:([0-9a-f-]{36})$/i.exec(data);
    const starsRefundMatch = /^shop:stars:refund:([0-9a-f-]{36})$/i.exec(data);
    if (data === "shop:stars:history" || starsRefundMatch) {
      try {
        const rpcName = starsRefundMatch ? "telegram_stars_request_refund" : "telegram_stars_payment_history";
        const params = starsRefundMatch ? {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
          p_payment_id: starsRefundMatch[1], p_reason: "",
        } : {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
        };
        const result = await rpc(env, rpcName, params);
        const outcome = Array.isArray(result) ? result[0] : result;
        await callbackAck;
        if (!["queued", "duplicate"].includes(outcome?.status)) return json({ error: "stars_support_unavailable" }, 503);
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        return json({ ok: true, status: outcome.status });
      } catch {
        await callbackAck;
        return json({ error: "stars_support_unavailable" }, 503);
      }
    }
    if (starsInvoiceMatch) {
      await callbackAck;
      if (!starsCheckoutEnabled(env)) {
        try {
          await rpc(env, "telegram_order_error_reply", {
            p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
            p_message: callback.locale === "vi" ? "Thanh toán Telegram Stars đang tắt." : "Telegram Stars checkout is disabled.",
          });
          ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        } catch { /* disabled checkout remains closed */ }
        await callbackAck;
        return json({ ok: true, status: "rejected_disabled" });
      }
      let prepared;
      try {
        const result = await rpc(env, "prepare_telegram_stars_invoice", {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_order_id: starsInvoiceMatch[1],
        });
        prepared = Array.isArray(result) ? result[0] : result;
      } catch {
        return json({ error: "stars_invoice_unavailable" }, 503);
      }
      if (prepared?.status !== "ready") {
        if (["checkout_disabled", "order_unavailable", "price_unavailable", "capacity_unavailable"].includes(prepared?.status)) {
          ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        }
        if (!["duplicate", "already_sent", "send_in_progress", "needs_review", "intent_expired", "not_found",
          "invalid_request", "checkout_disabled", "order_unavailable", "price_unavailable", "capacity_unavailable"].includes(prepared?.status)) {
          return json({ error: "stars_invoice_unavailable" }, 503);
        }
        return json({ ok: true, status: prepared.status });
      }
      let sentInvoice = null;
      try {
        sentInvoice = await telegramApi(env, "sendInvoice", {
          chat_id: prepared.customer_chat_id,
          title: prepared.title,
          description: prepared.description,
          payload: prepared.invoice_payload,
          provider_token: "",
          currency: "XTR",
          prices: [{ label: "Order", amount: prepared.amount_stars }],
          start_parameter: prepared.start_parameter,
          protect_content: true,
        });
      } catch { /* uncertain invoice delivery is held for review; never resend automatically */ }
      try {
        await rpc(env, "finish_telegram_stars_invoice", {
          p_order_id: prepared.order_id, p_chat_id: prepared.customer_chat_id, p_sent: Boolean(sentInvoice),
        });
      } catch { /* stale sending claims are not retried automatically */ }
      console.info("telegram", { event: "stars_invoice", outcome: sentInvoice ? "sent" : "needs_review" });
      return json({ ok: true, status: sentInvoice ? "sent" : "needs_review" });
    }
    const adminAction = /^admin:(home|overview|products|products:([1-9][0-9]{0,3})|product:([0-9a-f-]{36})|categories|orders|services|inventory|finance|audit|state:([0-9a-f-]{36}):(draft|published|hidden|archived))$/i.exec(data);
    if (adminAction) {
      if (!telegramAdminAllowed(callback.actorId, env.TELEGRAM_ADMIN_IDS)) {
        await callbackAck;
        return json({ ok: true, status: "forbidden" });
      }
      const stateMatch = /^admin:state:([0-9a-f-]{36}):(draft|published|hidden|archived)$/i.exec(data);
      const productMatch = /^admin:product:([0-9a-f-]{36})$/i.exec(data);
      const pageMatch = /^admin:products:([1-9][0-9]{0,3})$/i.exec(data);
      const action = stateMatch ? "state" : productMatch ? "product" : pageMatch ? "products"
        : data === "admin:products" ? "products" : data.slice(6);
      try {
        const result = await rpc(env, "accept_telegram_admin_action", {
          p_update_id: callback.updateId, p_actor_telegram_id: callback.actorId, p_chat_id: callback.chatId,
          p_locale: callback.locale, p_action: action,
          p_target_id: stateMatch?.[1] || productMatch?.[1] || null,
          p_value: stateMatch?.[2] || null, p_page: Number(pageMatch?.[1] || 1),
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        await callbackAck;
        if (!outcome || !["queued", "duplicate"].includes(outcome.status)) return json({ error: "admin_unavailable" }, 503);
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        console.info("telegram", { event: "admin_action", outcome: outcome.status, action });
        return json({ ok: true, status: outcome.status });
      } catch {
        await callbackAck;
        console.warn("telegram", { event: "admin_action", outcome: "rpc_failed" });
        return json({ error: "admin_unavailable" }, 503);
      }
    }
    const manualAction = /^admin:service:([0-9a-f-]{36}):(accepted|processing|awaiting_customer|completed|rejected)$/.exec(data);
    if (manualAction) {
      if (!telegramAdminAllowed(callback.actorId, env.TELEGRAM_ADMIN_IDS)) {
        await callbackAck;
        return json({ ok: true, status: "forbidden" });
      }
      const notes = {
        accepted: "Owner accepted the service.",
        processing: "Owner started processing.",
        awaiting_customer: "Owner requests non-sensitive additional information; contact support.",
        completed: "Service completed.",
        rejected: "Owner declined the service after review; contact support.",
      };
      try {
        const result = await rpc(env, "admin_set_manual_service_state_v2", {
          p_request_key: telegramUpdateRequestKey(callback.updateId),
          p_actor_telegram_id: callback.actorId,
          p_order_id: manualAction[1],
          p_state: manualAction[2],
          p_note: notes[manualAction[2]],
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        await callbackAck;
        if (!outcome || !["updated", "replayed", "invalid_transition", "capacity_full", "not_found", "invalid_request"].includes(outcome.status)) {
          return json({ error: "manual_service_unavailable" }, 503);
        }
        ctx?.waitUntil?.(sendCustomerServiceNotificationOne(env));
        console.info("telegram", { event: "manual_service_action", outcome: outcome.status });
        return json({ ok: true, status: outcome.status });
      } catch {
        await callbackAck;
        console.warn("telegram", { event: "manual_service_action", outcome: "rpc_failed" });
        return json({ error: "manual_service_unavailable" }, 503);
      }
    }
    const categoryPageMatch = /^shop:category:([a-z0-9][a-z0-9_-]{0,45})(?::([1-9][0-9]{0,3}))?$/.exec(data);
    const shortCategoryPageMatch = /^shop:c:([a-z0-9][a-z0-9_-]{0,45}):([1-9][0-9]{0,3})$/.exec(data);
    const pageMatch = /^shop:page:(products|featured|categories):([1-9][0-9]{0,3})$/.exec(data);
    const storeScreen = data === "shop:account" ? "account"
      : data === "shop:home" ? "home"
      : data === "shop:products" ? "products"
        : data === "shop:featured" ? "featured"
          : data === "shop:categories" ? "categories"
          : data === "shop:search" ? "search"
            : categoryPageMatch || shortCategoryPageMatch ? "category" : pageMatch?.[1] || null;
    if (storeScreen) {
      const categoryKey = categoryPageMatch?.[1] || shortCategoryPageMatch?.[1] || null;
      const page = Number(categoryPageMatch?.[2] || shortCategoryPageMatch?.[2] || pageMatch?.[2] || 1);
      try {
        const result = await rpc(env, "accept_telegram_store_screen", {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
          p_screen: storeScreen, p_page: page, p_category_key: categoryKey,
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        if (!outcome || !["queued", "duplicate"].includes(outcome.status)) {
          console.warn("telegram", { event: "store_screen", outcome: "rejected" });
          return json({ error: "update_unavailable" }, 503);
        }
        await callbackAck;
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        console.info("telegram", { event: "store_screen", screen: storeScreen, outcome: outcome.status });
        return json({ ok: true, status: outcome.status });
      } catch {
        await callbackAck;
        console.warn("telegram", { event: "store_screen", outcome: "rpc_failed" });
        return json({ error: "update_unavailable" }, 503);
      }
    }
    const productMatch = /^shop:product:([0-9a-f-]{36})$/.exec(data);
    const categoryMatch = /^shop:category:([a-z0-9][a-z0-9_-]{0,45})$/.exec(data);
    const selectionMatch = /^shop:language:(vi|en)$/.exec(data);
    const quantityMatch = /^shop:cart:qty:([0-9a-f-]{36}):(0|[1-9]|10)$/.exec(data);
    const cartMatch = /^shop:cart(?::(?:(add|remove):([0-9a-f-]{36})|clear(?::(yes|no))?))?$/.exec(data);
    if (quantityMatch) {
      try {
        const result = await rpc(env, "accept_telegram_cart_quantity", {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
          p_product_id: quantityMatch[1], p_quantity: Number(quantityMatch[2]),
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        if (!outcome || !["queued", "duplicate"].includes(outcome.status)) return json({ error: "update_unavailable" }, 503);
        await callbackAck;
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        console.info("telegram", { event: "cart_quantity", outcome: outcome.status });
        return json({ ok: true, status: outcome.status });
      } catch {
        await callbackAck;
        console.warn("telegram", { event: "cart_quantity", outcome: "rpc_failed" });
        return json({ error: "update_unavailable" }, 503);
      }
    }
    if (cartMatch) {
      const cartAction = cartMatch[1] === "add" ? "add"
        : cartMatch[1] === "remove" ? "remove"
          : cartMatch[3] === "yes" ? "clear_confirm"
            : cartMatch[3] === "no" ? "clear_cancel"
              : data === "shop:cart:clear" ? "clear" : "view";
      try {
        const result = await rpc(env, "accept_telegram_cart_action", {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
          p_action: cartAction, p_product_id: cartMatch[1] ? cartMatch[2] : null,
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        if (!outcome || !["queued", "duplicate"].includes(outcome.status)) {
          console.warn("telegram", { event: "cart_callback", outcome: "rejected" });
          return json({ error: "update_unavailable" }, 503);
        }
        await callbackAck;
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        console.info("telegram", { event: "cart_callback", outcome: outcome.status });
        return json({ ok: true, status: outcome.status });
      } catch {
        console.warn("telegram", { event: "cart_callback", outcome: "rpc_failed" });
        return json({ error: "update_unavailable" }, 503);
      }
    }
    const orderDetailMatch = /^shop:order:([0-9a-f-]{36})$/i.exec(data);
    const supportMatch = ORDER_SUPPORT_CALLBACK.exec(data);
    if (supportMatch) {
      try {
        const result = await rpc(env, "accept_telegram_order_support_request", {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
          p_order_id: supportMatch[2], p_kind: supportMatch[1].toLowerCase() === "help" ? "support" : "warranty",
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        if (!["queued", "duplicate"].includes(outcome?.status)) return json({ error: "support_unavailable" }, 503);
        await callbackAck;
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        return json({ ok: true, status: outcome.status });
      } catch {
        await callbackAck;
        return json({ error: "support_unavailable" }, 503);
      }
    }
    const orderCancelMatch = /^shop:order:cancel:([0-9a-f-]{36})$/i.exec(data);
    const orderAction = data === "shop:checkout" ? "checkout"
      : data === "shop:orders" ? "orders"
        : orderDetailMatch ? "detail" : orderCancelMatch ? "cancel" : null;
    if (orderAction) {
      try {
        const result = await rpc(env, "telegram_order_action", {
          p_update_id: callback.updateId, p_chat_id: callback.chatId, p_telegram_user_id: callback.actorId,
          p_locale: callback.locale, p_action: orderAction,
          p_order_id: orderDetailMatch?.[1] || orderCancelMatch?.[1] || null, p_coupon: null,
          p_username: callback.username, p_first_name: callback.firstName, p_last_name: callback.lastName,
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        const normal = ["queued", "duplicate", "not_found", "not_cancellable", "cart_changed",
          "coupon_unavailable", "coupon_not_applicable", "mock_mode_required", "invalid_total"].includes(outcome?.status);
        if (!normal) return json({ error: "order_unavailable" }, 503);
        await callbackAck;
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        console.info("telegram", { event: "customer_order", action: orderAction, outcome: outcome.status });
        return json({ ok: true, status: outcome.status });
      } catch {
        await callbackAck;
        console.warn("telegram", { event: "customer_order", action: orderAction, outcome: "rpc_failed" });
        return json({ error: "order_unavailable" }, 503);
      }
    }
    const callbackAction = productMatch ? "product" : categoryMatch ? "category" : selectionMatch ? "language" : data.slice("shop:".length);
    const selection = selectionMatch?.[1] || "";
    const procedure = selection ? "accept_telegram_language_preference" : "accept_telegram_callback";
    const params = selection ? {
      p_update_id: callback.updateId, p_chat_id: callback.chatId,
      p_fallback_locale: callback.locale, p_selection: selection,
    } : {
      p_update_id: callback.updateId, p_chat_id: callback.chatId, p_locale: callback.locale,
      p_action: callbackAction, p_product_id: productMatch?.[1] || null,
      p_category_key: categoryMatch?.[1] || null,
    };
    try {
      const result = await rpc(env, procedure, params);
      const outcome = Array.isArray(result) ? result[0] : result;
      if (!outcome || !["queued", "duplicate"].includes(outcome.status)) {
        console.warn("telegram", { event: "callback", outcome: "rejected" });
        return json({ error: "update_unavailable" }, 503);
      }
      await callbackAck;
      if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
      console.info("telegram", { event: "callback", outcome: outcome.status });
      return json({ ok: true, status: outcome.status });
    } catch {
      console.warn("telegram", { event: "callback", outcome: "rpc_failed" });
      return json({ error: "update_unavailable" }, 503);
    }
  }
  if (!command && update.callback_query && typeof update.callback_query.id === "string"
      && update.callback_query.id.length > 0 && update.callback_query.id.length <= 256) {
    const message = update.callback_query.message;
    const fromId = update.callback_query.from?.id;
    if (message?.chat?.type === "private" && Number.isSafeInteger(fromId) && fromId === message.chat.id) {
      try {
        await telegramApi(env, "answerCallbackQuery", {
          callback_query_id: update.callback_query.id,
          text: String(update.callback_query.from?.language_code || "").toLowerCase().startsWith("vi")
            ? "Menu này đã cũ. Mở /menu để tiếp tục." : "This menu is out of date. Open /menu to continue.",
        });
      } catch { /* stale buttons never mutate state */ }
    }
    return json({ ok: true, ignored: true });
  }
  const searchTextMessage = update.message;
  if (!command && searchTextMessage?.chat?.type === "private"
      && Number.isSafeInteger(searchTextMessage.chat.id) && searchTextMessage.chat.id > 0
      && Number.isSafeInteger(searchTextMessage.from?.id) && searchTextMessage.from.id === searchTextMessage.chat.id
      && typeof searchTextMessage.text === "string" && searchTextMessage.text.length <= 4096) {
    const query = searchTextMessage.text.trim();
    if (query.length > 0 && query.length <= 80 && !query.startsWith("/")) {
      // Vietnamese is the default. The search RPC resolves a saved language
      // preference atomically in the database without an extra lookup.
      const locale = "vi";
      try {
        const result = await rpc(env, "accept_telegram_search_text", {
          p_update_id: update.update_id, p_chat_id: searchTextMessage.chat.id, p_locale: locale, p_query: query,
        });
        const outcome = Array.isArray(result) ? result[0] : result;
        if (!["queued", "duplicate", "not_pending"].includes(outcome?.status)) return json({ error: "update_unavailable" }, 503);
        if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
        console.info("telegram", { event: "search_text", outcome: outcome.status });
        return json({ ok: true, status: outcome.status });
      } catch {
        console.warn("telegram", { event: "search_text", outcome: "rpc_failed" });
        return json({ error: "update_unavailable" }, 503);
      }
    }
  }
  if (command?.command === "paysupport" && !command.args) {
    try {
      const result = await rpc(env, "telegram_stars_payment_history", {
        p_update_id: command.updateId, p_chat_id: command.chatId, p_locale: command.locale,
      });
      const outcome = Array.isArray(result) ? result[0] : result;
      if (!["queued", "duplicate"].includes(outcome?.status)) return json({ error: "stars_support_unavailable" }, 503);
      if (outcome.status === "queued") ctx?.waitUntil?.(sendTelegramOutboxOne(env));
      return json({ ok: true, status: outcome.status });
    } catch { return json({ error: "stars_support_unavailable" }, 503); }
  }
  if (!command) {
    if (update.message?.chat?.type && update.message.chat.type !== "private") return json({ ok: true, ignored: true });
    return json({ ok: true, ignored: true });
  }
  const adminProductCommand = ["admin", "admin_product_add", "admin_product_state"].includes(command.command);
  if (adminProductCommand && !telegramAdminAllowed(command.actorId, env.TELEGRAM_ADMIN_IDS)) {
    // Do not leak whether an administrator allowlist exists or which IDs it contains.
    return json({ ok: true, ignored: true });
  }
  if (command.command === "admin_product_add" && command.args.length > 3500) return json({ error: "invalid_request" }, 400);
  if (command.command === "language" && command.args.length > 16) {
    return json({ error: "invalid_request" }, 400);
  }
  const languageSelection = command.args.trim().toLowerCase();
  const orderArgs = command.args.trim();
  const orderIdArg = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(orderArgs)
    ? orderArgs : null;
  const couponArg = /^[A-Za-z0-9_-]{3,32}$/.test(orderArgs) ? orderArgs.toUpperCase() : null;
  const customerOrderAction = command.command === "orders" && !orderArgs ? "orders"
    : command.command === "checkout" && (!orderArgs || couponArg) ? "checkout"
      : command.command === "order" && orderIdArg ? "detail"
        : command.command === "cancel_order" && orderIdArg ? "cancel" : null;
  const validLanguageCommand = command.command === "language"
    && (!languageSelection || ["vi", "en", "off"].includes(languageSelection));
  if (command.command !== "language" && env.TELEGRAM_LANGUAGE_PREFERENCES_ENABLED === "1") {
    try {
      const resolved = await rpc(env, "resolve_telegram_locale", {
        p_chat_id: command.chatId,
        p_fallback_locale: command.locale,
      });
      const localeResult = Array.isArray(resolved) ? resolved[0] : resolved;
      if (["vi", "en"].includes(localeResult?.locale)) command.locale = localeResult.locale;
    } catch {
      // Preference lookup is optional; retain Telegram's language fallback.
    }
  }
  let productState = null;
  if (command.command === "admin_product_state") {
    const match = /^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\s+(draft|published|hidden|archived)$/i.exec(command.args.trim());
    if (match) productState = { productId: match[1], state: match[2].toLowerCase() };
  }
  let product = null;
  if (command.command === "admin_product_add") {
    try { product = JSON.parse(command.args); } catch { return json({ ok: true, status: "rejected" }); }
    if (!product || typeof product !== "object" || Array.isArray(product)) return json({ ok: true, status: "rejected" });
  }
  const storeCommandScreens = {
    start: "home", menu: "home", catalog: "products", products: "products",
    categories: "categories", featured: "featured", search: "search",
    account: "account", support: "support",
  };
  const commandScreen = !command.args && Object.hasOwn(storeCommandScreens, command.command)
    ? storeCommandScreens[command.command] : null;
  const queryCommand = command.command === "search" || command.command === "product";
  const validQuery = queryCommand && command.args.trim().length > 0 && command.args.trim().length <= 80
    && (command.command !== "product" || /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/.test(command.args.trim()));
  const supported = Boolean(commandScreen)
    || command.command === "admin" && !command.args
    || validLanguageCommand
    || command.command === "myid" && !command.args
    || validQuery
    || Boolean(customerOrderAction)
    || command.command === "admin_product_add" && Boolean(product)
    || command.command === "admin_product_state" && Boolean(productState);
  // The catalog reply needs the separately reviewed hybrid schema. Older
  // staging projects still queue the durable welcome when that RPC is missing.
  const acceptedCommand = commandScreen ? "store_screen" : queryCommand && validQuery ? "product_query" : customerOrderAction ? "telegram_order" : supported ? command.command : "store_screen";
  try {
    const startParams = {
      p_update_id: command.updateId, p_chat_id: command.chatId, p_locale: command.locale,
    };
    const procedure = acceptedCommand === "admin" ? "accept_telegram_admin_action"
      : acceptedCommand === "store_screen"
      ? "accept_telegram_store_screen"
      : acceptedCommand === "language" ? "accept_telegram_language_preference"
      : acceptedCommand === "product_query" ? "accept_telegram_product_query"
      : acceptedCommand === "telegram_order" ? "telegram_order_action"
      : acceptedCommand === "myid" ? "accept_telegram_identity"
      : acceptedCommand === "admin_product_add" ? "create_hybrid_product"
      : acceptedCommand === "admin_product_state" ? "set_hybrid_product_state" : "accept_telegram_start";
    const params = acceptedCommand === "admin" ? {
      p_update_id: command.updateId, p_actor_telegram_id: command.actorId, p_chat_id: command.chatId,
      p_locale: command.locale, p_action: "home", p_target_id: null, p_value: null, p_page: 1,
    } : acceptedCommand === "store_screen" ? {
      p_update_id: command.updateId, p_chat_id: command.chatId, p_locale: command.locale,
      p_screen: commandScreen || "home",
      p_page: 1, p_category_key: null,
    } : acceptedCommand === "language" ? {
      p_update_id: command.updateId,
      p_chat_id: command.chatId,
      p_fallback_locale: command.locale,
      p_selection: languageSelection,
    } : acceptedCommand === "myid" ? {
      p_update_id: command.updateId,
      p_chat_id: command.chatId,
      p_actor_telegram_id: command.actorId,
      p_locale: command.locale,
    } : acceptedCommand === "product_query" ? {
      p_update_id: command.updateId,
      p_chat_id: command.chatId,
      p_locale: command.locale,
      p_action: command.command,
      p_query: command.args.trim(),
    } : acceptedCommand === "telegram_order" ? {
      p_update_id: command.updateId, p_chat_id: command.chatId, p_telegram_user_id: command.actorId,
      p_locale: command.locale, p_action: customerOrderAction,
      p_order_id: customerOrderAction === "detail" || customerOrderAction === "cancel" ? orderIdArg : null,
      p_coupon: customerOrderAction === "checkout" ? couponArg : null,
      p_username: command.username, p_first_name: command.firstName, p_last_name: command.lastName,
    } : acceptedCommand === "admin_product_add" ? {
      p_update_id: command.updateId,
      p_chat_id: command.chatId,
      p_actor_telegram_id: command.actorId,
      p_product: product,
    } : acceptedCommand === "admin_product_state" ? {
      p_update_id: command.updateId,
      p_chat_id: command.chatId,
      p_actor_telegram_id: command.actorId,
      p_product_id: productState.productId,
      p_state: productState.state,
    } : startParams;
    let result;
    let usedCompatibilityFallback = false;
    try {
      result = await rpc(env, procedure, params);
    } catch (error) {
      if (!(acceptedCommand === "product_query" || ["catalog", "products", "categories", "menu"].includes(command.command))
          || !["PGRST202", "42883"].includes(error?.code)) throw error;
      result = await rpc(env, "accept_telegram_start", startParams);
      usedCompatibilityFallback = true;
    }
    const outcome = Array.isArray(result) ? result[0] : result;
    const effectiveCommand = usedCompatibilityFallback ? "start" : acceptedCommand;
    const acceptable = effectiveCommand === "admin_product_add"
      ? ["created", "duplicate", "duplicate_sku", "invalid_product"]
      : effectiveCommand === "admin_product_state"
        ? ["updated", "duplicate", "unchanged", "not_found", "source_unverified"]
        : ["queued", "duplicate"];
    if (!outcome || !acceptable.includes(outcome.status)) {
      console.warn("telegram", { event: "private_update", command: command.command, outcome: "rpc_rejected" });
      return json({ error: "update_unavailable" }, 503);
    }
    // Keep the durable outbox as the source of truth, but start delivery as soon
    // as a newly accepted update is persisted. The scheduled sender remains the
    // recovery path if this background task cannot claim or send the row.
    if (["queued", "created", "updated"].includes(outcome.status)) {
      ctx?.waitUntil?.(sendTelegramOutboxOne(env));
    }
    console.info("telegram", { event: "private_update", command: command.command, outcome: usedCompatibilityFallback ? "feature_rpc_unavailable_welcome_queued" : outcome.status });
    return json({ ok: true, status: outcome.status === "invalid_product" || outcome.status === "duplicate_sku" ? "rejected" : outcome.status });
  } catch {
    // Telegram retries non-2xx responses. The database RPC claims update_id and
    // enqueues its reply in one transaction, so retries cannot enqueue twice.
    console.warn("telegram", { event: "private_update", command: command.command, outcome: "rpc_failed" });
    return json({ error: "update_unavailable" }, 503);
  }
}

async function sendTelegramOutboxOne(env) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return;
  let claimed;
  try { claimed = await rpc(env, "claim_telegram_outbox", {}); } catch { return; }
  const item = Array.isArray(claimed) ? claimed[0] : claimed;
  if (!item || !Number.isSafeInteger(item.update_id) || !Number.isSafeInteger(item.chat_id)
      || !["vi", "en"].includes(item.locale)) return;
  const text = typeof item.message_text === "string" && item.message_text.length > 0 ? item.message_text : item.locale === "vi"
    ? "LHBAppPremiumAI Shop | Tài khoản AI & App Premium\nMọi ứng dụng Premium – Một nơi duy nhất.\n\n/menu — menu chính\n/products — xem danh mục\n/search <từ khóa> — tìm sản phẩm\n/product <SKU> — xem chi tiết\n\nHỗ trợ: @Lehoaibao09\nThanh toán và đặt hàng đang tắt trong giai đoạn thử nghiệm."
    : "LHBAppPremiumAI Shop | AI & Premium Apps\nAll Your Premium Apps in One Place.\n\n/menu — main menu\n/products — browse catalog\n/search <keyword> — search products\n/product <SKU> — product details\n\nSupport: @Lehoaibao09\nPayments and ordering are disabled during testing.";
  let sent = false;
  try {
    const response = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ chat_id: item.chat_id, text,
        ...(item.reply_markup && typeof item.reply_markup === "object" && !Array.isArray(item.reply_markup)
          ? { reply_markup: item.reply_markup } : {}) }),
    });
    const result = response.ok ? await response.json() : null;
    sent = result?.ok === true;
  } catch {
    // A network error may occur after Telegram accepted the message. Never retry
    // that send automatically; close it as review to avoid duplicate greetings.
  }
  console.info("telegram", { event: "outbox_send", outcome: sent ? "sent" : "review" });
  try {
    await rpc(env, "finish_telegram_outbox", { p_update_id: item.update_id, p_sent: sent });
  } catch {
    // The row remains in sending and is moved to review by stale-claim recovery.
  }
}

async function sendOwnerNotificationOne(env) {
  const chatIdText = String(env.TELEGRAM_OWNER_CHAT_ID || "");
  if (!/^[1-9][0-9]{0,18}$/.test(chatIdText) || !env.TELEGRAM_BOT_TOKEN
      || !env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return;
  const chatId = Number(chatIdText);
  if (!Number.isSafeInteger(chatId) || chatId < 1) return;
  let item;
  try {
    item = await rpc(env, "claim_web_store_owner_notification", { p_owner_chat_id: chatId });
    if (Array.isArray(item)) item = item[0];
  } catch { return; }
  if (!item || !item.id || item.chat_id !== chatId || typeof item.text !== "string") return;
  let sent = false;
  try {
    const response = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ chat_id: chatId, text: item.text,
        ...(item.reply_markup && typeof item.reply_markup === "object" && !Array.isArray(item.reply_markup)
          ? { reply_markup: item.reply_markup } : {}) }),
    });
    sent = response.ok && (await response.json())?.ok === true;
  } catch { /* uncertain delivery is reviewed, never retried automatically */ }
  console.info("telegram", { event: "owner_notification", outcome: sent ? "sent" : "review" });
  try { await rpc(env, "finish_web_store_owner_notification", { p_id: item.id, p_sent: sent }); } catch { /* stale sending remains review-only */ }
}

async function sendCustomerServiceNotificationOne(env) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return;
  let item;
  try {
    item = await rpc(env, "claim_web_store_customer_service_notification", {});
    if (Array.isArray(item)) item = item[0];
  } catch { return; }
  if (!item || typeof item.id !== "string" || !Number.isSafeInteger(item.chat_id) || item.chat_id < 1
      || typeof item.text !== "string" || item.text.length > 1000) return;
  let sent = false;
  try {
    const response = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ chat_id: item.chat_id, text: item.text }),
    });
    sent = response.ok && (await response.json())?.ok === true;
  } catch { /* uncertain delivery is closed for owner review, never retried */ }
  console.info("telegram", { event: "customer_service_notification", outcome: sent ? "sent" : "review" });
  try { await rpc(env, "finish_web_store_customer_service_notification", { p_id: item.id, p_sent: sent }); } catch { /* stale sending remains review-only */ }
}

async function sendTelegramCustomerDelivery(env, payload) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8_000);
  try {
    const response = await fetch("https://api.telegram.org/bot" + env.TELEGRAM_BOT_TOKEN + "/sendMessage", {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(payload), signal: controller.signal,
    });
    if (response.status >= 500) return { outcome: "uncertain", error_code: "TELEGRAM_SERVER_UNCERTAIN", retry_after_seconds: null };
    let result;
    try { result = await response.json(); } catch { return { outcome: "uncertain", error_code: "TELEGRAM_RESPONSE_INVALID", retry_after_seconds: null }; }
    if (response.ok && result?.ok === true) return { outcome: "sent", error_code: null, retry_after_seconds: null };
    if (response.status === 429 || result?.error_code === 429) {
      const retryAfter = parseInteger(result?.parameters?.retry_after, { min: 1, max: 86400 });
      return retryAfter === null
        ? { outcome: "uncertain", error_code: "TELEGRAM_RATE_LIMIT_UNVERIFIED", retry_after_seconds: null }
        : { outcome: "rejected", error_code: "TELEGRAM_RATE_LIMITED", retry_after_seconds: retryAfter };
    }
    if ((response.status >= 400 && response.status < 500) || (response.ok && result?.ok === false)) {
      return { outcome: "rejected", error_code: "TELEGRAM_REJECTED", retry_after_seconds: null };
    }
    return { outcome: "uncertain", error_code: "TELEGRAM_OUTCOME_UNKNOWN", retry_after_seconds: null };
  } catch {
    return { outcome: "uncertain", error_code: "TELEGRAM_TRANSPORT_UNCERTAIN", retry_after_seconds: null };
  } finally { clearTimeout(timeout); }
}

async function sendCustomerDeliveryOne(env) {
  if (env.PAYMENT_MODE !== "MOCK" || env.SUPPLIER_MODE !== "MOCK" || env.CHECKOUT_ENABLED !== "0"
      || !env.INVENTORY_ENCRYPTION_KEY || !env.TELEGRAM_BOT_TOKEN
      || !env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return;
  let item;
  try {
    item = await rpc(env, "claim_web_store_customer_delivery", {});
    if (Array.isArray(item)) item = item[0];
  } catch { return; }
  if (!item || typeof item.order_id !== "string" || !Number.isSafeInteger(item.chat_id) || item.chat_id < 1
      || !["LOCAL_INVENTORY", "MOCK_SUPPLIER"].includes(item.delivery_kind)
      || !Array.isArray(item.payload_ciphertexts) || item.payload_ciphertexts.length > 250) return;

  let message;
  try {
    if (item.delivery_kind === "MOCK_SUPPLIER") {
      if (item.payload_ciphertexts.length !== 0) throw new Error("invalid_mock_delivery");
      message = `Đơn ${item.order_id.slice(0, 8)}: đây là kết quả giao hàng MOCK phục vụ kiểm thử. Không có sản phẩm nhà cung cấp nào được mua.`;
    } else {
      if (item.payload_ciphertexts.length === 0) throw new Error("empty_local_delivery");
      const payloads = [];
      for (const entry of item.payload_ciphertexts) {
        if (!entry || typeof entry.product_id !== "string" || typeof entry.ciphertext !== "string") throw new Error("invalid_local_delivery");
        payloads.push(await openInventoryPayload(env.INVENTORY_ENCRYPTION_KEY, entry.product_id, entry.ciphertext));
      }
      message = `Đơn ${item.order_id.slice(0, 8)} · dữ liệu giao từ kho nội bộ (MOCK)\n\n${payloads.join("\n")}`;
    }
    if (message.length > 3800) throw new Error("delivery_message_too_large");
  } catch {
    try { await rpc(env, "finish_web_store_customer_delivery_v2", {
      p_order_id: item.order_id, p_outcome: "uncertain", p_error_code: "DELIVERY_VALIDATION_FAILED", p_retry_after_seconds: null,
    }); } catch { /* stale claim is moved to review */ }
    console.warn("telegram", { event: "customer_delivery", outcome: "review", kind: item.delivery_kind });
    return;
  }

  const delivery = await sendTelegramCustomerDelivery(env, { chat_id: item.chat_id, text: message });
  console.info("telegram", { event: "customer_delivery", outcome: delivery.outcome, kind: item.delivery_kind });
  try { await rpc(env, "finish_web_store_customer_delivery_v2", {
    p_order_id: item.order_id, p_outcome: delivery.outcome, p_error_code: delivery.error_code,
    p_retry_after_seconds: delivery.retry_after_seconds,
  }); } catch { /* A stale sending claim is marked needs_review by the database. */ }
}

async function sendTelegramStarsOwnerNotificationOne(env) {
  const chatId = Number(env.TELEGRAM_OWNER_CHAT_ID);
  if (!Number.isSafeInteger(chatId) || chatId < 1 || !env.TELEGRAM_BOT_TOKEN
      || !env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return;
  let item;
  try {
    item = await rpc(env, "telegram_stars_owner_notification_claim", { p_owner_chat_id: chatId });
    if (Array.isArray(item)) item = item[0];
  } catch { return; }
  if (!item || typeof item.id !== "string" || item.chat_id !== chatId || typeof item.text !== "string") return;
  let sent = false;
  try { sent = (await telegramApi(env, "sendMessage", { chat_id: chatId, text: item.text }, { timeoutMs: 8000 })) !== null; }
  catch { /* Provider uncertainty is closed for owner review. */ }
  console.info("telegram", { event: "stars_owner_notification", outcome: sent ? "sent" : "review" });
  try { await rpc(env, "telegram_stars_owner_notification_finish", { p_id: item.id, p_sent: sent }); }
  catch { /* A stale sending claim is never retried automatically. */ }
}

async function telegramApi(env, method, payload, { timeoutMs = 0 } = {}) {
  if (!env.TELEGRAM_BOT_TOKEN) return null;
  const controller = timeoutMs > 0 ? new AbortController() : null;
  const timeout = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const response = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
      method: payload ? "POST" : "GET",
      headers: payload ? { "content-type": "application/json" } : undefined,
      body: payload ? JSON.stringify(payload) : undefined,
      ...(controller ? { signal: controller.signal } : {}),
    });
    if (!response.ok) return null;
    const result = await response.json();
    return result?.ok === true ? result.result : null;
  } finally {
    if (timeout !== null) clearTimeout(timeout);
  }
}

async function refundStarPaymentAdapter(env, userId, chargeId, apiCall = telegramApi) {
  // Keep the adapter interface for a later, separately approved release, but
  // V12.1 must never call Telegram's refundStarPayment method.
  void env; void userId; void chargeId; void apiCall;
  return { status: "disabled" };
}

async function ensureTelegramWebhook(env, now = Date.now()) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_WEBHOOK_SECRET) {
    console.warn("telegram", { event: "webhook_setup", stage: "config", outcome: "missing_secret" });
    return false;
  }
  if (!/^[A-Za-z0-9_-]{1,256}$/.test(env.TELEGRAM_WEBHOOK_SECRET)) {
    console.warn("telegram", { event: "webhook_setup", stage: "config", outcome: "invalid_secret_format" });
    return false;
  }
  let target;
  try {
    target = new URL(env.TELEGRAM_WEBHOOK_URL || "");
    if (target.protocol !== "https:" || target.username || target.password || target.search || target.hash
        || target.pathname !== "/webhooks/telegram") {
      console.warn("telegram", { event: "webhook_setup", stage: "config", outcome: "invalid_target" });
      return false;
    }
  } catch {
    console.warn("telegram", { event: "webhook_setup", stage: "config", outcome: "invalid_target" });
    return false;
  }

  if (telegramSetupPromise) return telegramSetupPromise;
  const cacheWindow = telegramSetupResult ? TELEGRAM_SETUP_RECHECK_MS : 5 * 60 * 1000;
  if (telegramSetupCheckedAt && now - telegramSetupCheckedAt < cacheWindow) return telegramSetupResult;
  telegramSetupPromise = (async () => {
    let configured = false;
    try {
      const me = await telegramApi(env, "getMe");
      const wantedUsername = String(env.TELEGRAM_BOT_USERNAME || "").replace(/^@/, "").toLowerCase();
      if (!me?.is_bot || !me.username || me.username.toLowerCase() !== wantedUsername) {
        console.warn("telegram", { event: "webhook_setup", stage: "get_me", outcome: me ? "identity_mismatch" : "failed" });
        return false;
      }
      console.info("telegram", { event: "webhook_setup", stage: "get_me", outcome: "verified" });

      const info = await telegramApi(env, "getWebhookInfo");
      if (!info) {
        console.warn("telegram", { event: "webhook_setup", stage: "get_webhook_info", outcome: "failed" });
        return false;
      }
      console.info("telegram", {
        event: "webhook_setup",
        stage: "get_webhook_info",
        outcome: "received",
        url_matches: info.url === target.href,
        pending_count: Number.isSafeInteger(info.pending_update_count) ? info.pending_update_count : null,
        last_error_present: typeof info.last_error_message === "string" && info.last_error_message.length > 0,
        last_error_at: Number.isSafeInteger(info.last_error_date) ? info.last_error_date : null,
      });
      const registered = await telegramApi(env, "setWebhook", {
        url: target.href,
        secret_token: env.TELEGRAM_WEBHOOK_SECRET,
        allowed_updates: ["message", "callback_query", "pre_checkout_query"],
        max_connections: 10,
      });
      if (registered !== true) {
        console.warn("telegram", { event: "webhook_setup", stage: "set_webhook", outcome: "failed" });
        return false;
      }
      const verified = await telegramApi(env, "getWebhookInfo");
      if (!verified || verified.url !== target.href) {
        console.warn("telegram", { event: "webhook_setup", stage: "verify_webhook", outcome: "mismatch" });
        return false;
      }
      console.info("telegram", { event: "webhook_setup", stage: "verify_webhook", outcome: "ready" });
      configured = true;
      return true;
    } catch {
      console.warn("telegram", { event: "webhook_setup", stage: "telegram_api", outcome: "failed" });
      return false;
    } finally {
      telegramSetupCheckedAt = now;
      telegramSetupResult = configured;
      telegramSetupPromise = undefined;
    }
  })();
  return telegramSetupPromise;
}

async function handleApi(request, env, url, ctx) {
  if (url.pathname.startsWith("/api/admin/")) return handleAdminApi(request, env, url, ctx);
  if (request.method === "GET" && url.pathname === "/api/config") {
    try { return json(safeConfig(env, await supabaseSettings(env))); }
    catch { return json(safeConfig(env)); }
  }
  if (request.method === "GET" && url.pathname === "/api/products") {
    try { return json({ products: await supabaseProducts(env) }); }
    catch { return json({ error: "catalog_unavailable" }, 503); }
  }
  if (request.method === "POST" && url.pathname === "/api/orders") {
    let settings = null;
    try { settings = await supabaseSettings(env); } catch { return json({ error: "checkout_disabled" }, 403); }
    if (!isConfigured(env, settings)) return json({ error: "checkout_disabled" }, 403);
    const idempotencyKey = request.headers.get("idempotency-key") || "";
    if (!/^[a-zA-Z0-9_-]{8,100}$/.test(idempotencyKey)) return json({ error: "invalid_request" }, 400);
    const body = await readJson(request);
    if (!body || !Array.isArray(body.lines) || body.lines.length < 1 || body.lines.length > 20
        || typeof body.access_token !== "string" || !/^[a-f0-9]{64}$/i.test(body.access_token)) return json({ error: "invalid_request" }, 400);
    const lines = body.lines.map((line) => ({
      product_id: typeof line?.product_id === "string" ? line.product_id.slice(0, 80) : "",
      quantity: parseInteger(line?.quantity, { min: 1, max: 10 }),
    }));
    if (lines.some((line) => !line.product_id || line.quantity === null)) return json({ error: "invalid_request" }, 400);
    if (body.terms_accepted !== true || body.terms_version !== env.STORE_TERMS_VERSION) return json({ error: "terms_required" }, 400);
    const locale = body.locale === "en" ? "en" : body.locale === "vi" ? "vi" : null;
    if (!locale) return json({ error: "invalid_request" }, 400);
    try {
      const result = await rpc(env, "create_web_store_order", {
        p_lines: lines,
        p_locale: locale,
        p_idempotency_key: idempotencyKey,
        p_access_token: body.access_token,
        p_terms_version: body.terms_version,
        p_terms_accepted: body.terms_accepted,
      });
      const order = Array.isArray(result) ? result[0] : result;
      if (order?.status === "terms_required") return json({ error: "terms_required" }, 409);
      if (order?.status === "idempotency_conflict" || order?.status === "creation_conflict") return json({ error: "idempotency_conflict" }, 409);
      if (!["created", "already_created"].includes(order?.status) || typeof order.access_token !== "string" || order.access_token !== body.access_token || typeof order.id !== "string") return json({ error: "order_unavailable" }, 503);
      try { await attachVietQr(env, order); } catch { return json({ error: "payment_qr_unavailable" }, 503); }
      return json(order, order.status === "created" ? 201 : 200);
    } catch {
      return json({ error: "order_unavailable" }, 503);
    }
  }
  const orderMatch = /^\/api\/orders\/([0-9a-f-]{36})(?:\/payment)?$/i.exec(url.pathname);
  const orderCancelMatch = /^\/api\/orders\/([0-9a-f-]{36})\/cancel$/i.exec(url.pathname);
  if (request.method === "POST" && orderCancelMatch) {
    if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return json({ error: "order_unavailable" }, 503);
    const token = request.headers.get("authorization")?.match(/^Bearer ([a-f0-9]{64})$/i)?.[1];
    if (!token) return json({ error: "not_found" }, 404);
    try {
      const result = await rpc(env, "cancel_web_store_order", { p_order_id: orderCancelMatch[1], p_access_token: token });
      const item = Array.isArray(result) ? result[0] : result;
      if (item?.status === "cancelled") return json(item);
      if (["not_found", "not_cancellable"].includes(item?.status)) return json({ error: item.status }, item.status === "not_found" ? 404 : 409);
      return json({ error: "order_unavailable" }, 503);
    } catch { return json({ error: "order_unavailable" }, 503); }
  }
  if (request.method === "GET" && orderMatch) {
    if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_ROLE_KEY) return json({ error: "order_unavailable" }, 503);
    const token = request.headers.get("authorization")?.match(/^Bearer (.{20,256})$/)?.[1];
    if (!token) return json({ error: "not_found" }, 404);
    try {
      const result = await rpc(env, "get_web_store_order", { p_order_id: orderMatch[1], p_access_token: token });
      const order = Array.isArray(result) ? result[0] : result;
      if (!order || order.status === "not_found" || order.error === "NOT_FOUND") return json({ error: "not_found" }, 404);
      if (order.status !== "ok") return json({ error: "order_unavailable" }, 503);
      if (url.pathname.endsWith("/payment")) {
        if (order.state === "pending_payment" && order.payment?.status === "pending") {
          try { order.payment.qr_payload = await buildVietQr(env, order.payment); } catch { return json({ error: "payment_qr_unavailable" }, 503); }
        }
        return json(order.payment || {
          state: order.state,
          amount_vnd: order.amount_vnd,
          reference: order.reference || null,
          expires_at: order.expires_at,
          qr_payload: order.qr_payload || null,
        });
      }
      return json(order);
    } catch { return json({ error: "order_unavailable" }, 503); }
  }
  return json({ error: "not_found" }, 404);
}

function headersFor(request, env) {
  const path = new URL(request.url).pathname;
  const adminDocument = path === "/admin" || path === "/admin/" || path === "/admin.html";
  const headers = new Headers({
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
    "content-security-policy": adminDocument
      // The legacy Telegram Login Widget evaluates its own script. Keep this
      // exception on the isolated Admin document only; storefront/API CSP stays strict.
      ? "default-src 'self'; img-src 'self' data: https://telegram.org https://t.me; style-src 'self'; script-src 'self' https://telegram.org 'unsafe-eval'; connect-src 'self'; frame-src https://oauth.telegram.org; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
      : "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    "strict-transport-security": "max-age=31536000; includeSubDomains",
  });
  const origin = request.headers.get("origin");
  const allowed = new Set(String(env.ALLOWED_ORIGINS || "").split(",").map((value) => value.trim()).filter(Boolean));
  if (origin && allowed.has(origin)) {
    headers.set("access-control-allow-origin", origin);
    headers.set("vary", "Origin");
    headers.set("access-control-allow-methods", "GET, POST, OPTIONS");
    headers.set("access-control-allow-headers", "content-type, authorization, idempotency-key");
    headers.set("access-control-max-age", "600");
  }
  return headers;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    let response;
    if (request.method === "OPTIONS") response = new Response(null, { status: 204 });
    else if (url.pathname === "/webhooks/sepay" && request.method === "POST") response = await handleSePay(request, env);
    else if (url.pathname === "/webhooks/telegram" && request.method === "POST") response = await handleTelegram(request, env, ctx);
    else if (url.pathname.startsWith("/api/")) response = await handleApi(request, env, url, ctx);
    // Workers Static Assets canonicalizes /admin.html to /admin. Passing the
    // original extensionless URL lets the assets binding serve admin.html
    // directly instead of creating a /admin -> /admin.html -> /admin loop.
    else if (env.ASSETS && ["/admin", "/admin/"].includes(url.pathname)) response = await env.ASSETS.fetch(request);
    else if (env.ASSETS) response = await env.ASSETS.fetch(request);
    else response = json({ error: "not_found" }, 404);
    const securedHeaders = headersFor(request, env);
    const headers = new Headers(response.headers);
    for (const [name, value] of securedHeaders) headers.set(name, value);
    return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
  },

  async scheduled(controller, env, ctx) {
    const modeAllowed = ALLOWED_MODES.has(modeOf(env));
    const supplierMock = env.SUPPLIER_MODE === "MOCK";
    const supabaseConfigured = Boolean(env.SUPABASE_URL && env.SUPABASE_SERVICE_ROLE_KEY);
    if (!modeAllowed || !supplierMock || !supabaseConfigured) {
      console.warn("telegram", {
        event: "scheduled",
        outcome: "skipped",
        mode_allowed: modeAllowed,
        supplier_mock: supplierMock,
        supabase_configured: supabaseConfigured,
      });
      return;
    }
    console.info("telegram", { event: "scheduled", outcome: "started" });
    ctx.waitUntil(Promise.all([
      rpc(env, "expire_web_store_orders", {}).catch(() => console.warn("telegram", { event: "scheduled_task", task: "order_expiry", outcome: "failed" })),
      rpc(env, "expire_local_inventory", {}).catch(() => console.warn("telegram", { event: "scheduled_task", task: "inventory_expiry", outcome: "failed" })),
      rpc(env, "expire_telegram_mock_orders", {}).catch(() => console.warn("telegram", { event: "scheduled_task", task: "telegram_order_expiry", outcome: "failed" })),
      rpc(env, "process_web_store_fulfillment", {}).catch(() => console.warn("telegram", { event: "scheduled_task", task: "mock_fulfillment", outcome: "failed" })),
      rpc(env, "review_stale_telegram_outbox", {}).catch(() => console.warn("telegram", { event: "scheduled_task", task: "telegram_stale_review", outcome: "failed" })),
      ensureTelegramWebhook(env).then((ready) => console.info("telegram", { event: "scheduled_task", task: "webhook_setup", outcome: ready ? "ready" : "not_ready" })),
      sendTelegramOutboxOne(env),
      sendOwnerNotificationOne(env),
      sendTelegramStarsOwnerNotificationOne(env),
      sendCustomerServiceNotificationOne(env),
      sendCustomerDeliveryOne(env),
    ]));
  },
};

export const __test = { hmacVerified, transactionDate, encryptedPayload, safeConfig, readJson, readBody, constantTimeEqual, modeOf, dynamicVietQrReady, vietQrInput, buildVietQr, supabaseApiHeaders, privateTelegramStart, privateTelegramCommand, privateTelegramCallback, telegramUpdateRequestKey, telegramAdminAllowed, ensureTelegramWebhook, sendOwnerNotificationOne, sendCustomerServiceNotificationOne, sendCustomerDeliveryOne, sendTelegramStarsOwnerNotificationOne, refundStarPaymentAdapter, verifyTelegramLoginPayload, createAdminSession, verifyAdminSession, ADMIN_SESSION_COOKIE };
