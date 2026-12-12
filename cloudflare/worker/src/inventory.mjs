import { unzipSync } from "fflate";

const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;
const MAX_XML_BYTES = 512 * 1024;
const MAX_ROWS = 250;
const MAX_PAYLOAD_BYTES = 4_000;
const INVENTORY_SALT = new TextEncoder().encode("LHBAppPremiumAI inventory v12 key derivation");

function decodeXml(value) {
  return value.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos);/gi, (_, entity) => {
    if (entity === "amp") return "&";
    if (entity === "lt") return "<";
    if (entity === "gt") return ">";
    if (entity === "quot") return '"';
    if (entity === "apos") return "'";
    const codePoint = entity[1]?.toLowerCase() === "x" ? Number.parseInt(entity.slice(2), 16) : Number.parseInt(entity.slice(1), 10);
    if (!Number.isInteger(codePoint) || codePoint < 0 || codePoint > 0x10ffff || (codePoint >= 0xd800 && codePoint <= 0xdfff)) {
      throw new Error("INVENTORY_XLSX_INVALID");
    }
    return String.fromCodePoint(codePoint);
  });
}

function cellText(xml) {
  return decodeXml(xml.replace(/<[^>]*>/g, ""));
}

function rowsFromCsv(text) {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') { cell += '"'; i += 1; }
      else if (char === '"') quoted = false;
      else cell += char;
    } else if (char === '"' && cell.length === 0) quoted = true;
    else if (char === ',') { row.push(cell); cell = ""; }
    else if (char === "\n" || char === "\r") {
      if (char === "\r" && text[i + 1] === "\n") i += 1;
      row.push(cell); rows.push(row); row = []; cell = "";
      if (rows.length > MAX_ROWS + 1) throw new Error("INVENTORY_TOO_MANY_ROWS");
    } else cell += char;
  }
  if (quoted) throw new Error("INVENTORY_CSV_INVALID");
  if (cell.length || row.length) { row.push(cell); rows.push(row); }
  return rows;
}

function firstColumnValues(rows) {
  const hasHeader = String(rows[0]?.[0] || "").trim().toLowerCase() === "payload"
    || String(rows[0]?.[0] || "").trim().toLowerCase() === "code";
  if (hasHeader && rows[0].slice(1).some(value => String(value || "").trim())) throw new Error("INVENTORY_FILE_INVALID");
  const values = hasHeader ? rows.slice(1) : rows;
  if (values.length > MAX_ROWS) throw new Error("INVENTORY_TOO_MANY_ROWS");
  const result = [];
  for (const row of values) {
    if (!Array.isArray(row) || row.some(value => typeof value !== "string")) throw new Error("INVENTORY_FILE_INVALID");
    const payload = String(row[0] || "").replace(/^\uFEFF/, "").trim();
    if (!payload && row.every(value => !String(value).trim())) continue;
    if (!payload || row.slice(1).some(value => String(value).trim())) throw new Error("INVENTORY_FILE_INVALID");
    if (payload.length > 4_096 || new TextEncoder().encode(payload).length > MAX_PAYLOAD_BYTES
        || /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(payload)) {
      throw new Error("INVENTORY_ITEM_INVALID");
    }
    result.push(payload);
  }
  if (!result.length) throw new Error("INVENTORY_EMPTY");
  return result;
}

function parseXlsx(bytes) {
  let fileCount = 0;
  let expandedBytes = 0;
  const metadata = unzipSync(bytes, { filter: (entry) => {
    fileCount += 1;
    expandedBytes += entry.originalSize;
    if (fileCount > 128 || entry.originalSize > MAX_XML_BYTES || expandedBytes > MAX_UPLOAD_BYTES) throw new Error("INVENTORY_XLSX_INVALID");
    return ["xl/workbook.xml", "xl/_rels/workbook.xml.rels", "xl/sharedStrings.xml"].includes(entry.name);
  } });
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const workbook = decoder.decode(metadata["xl/workbook.xml"] || new Uint8Array());
  const relationships = decoder.decode(metadata["xl/_rels/workbook.xml.rels"] || new Uint8Array());
  const sheetRef = workbook.match(/<sheet\b[^>]*\br:id="([^"]+)"/);
  if (!sheetRef) throw new Error("INVENTORY_XLSX_INVALID");
  const relationPattern = /<Relationship\b([^>]*)\/?\s*>/g;
  let relation;
  let target = null;
  while ((relation = relationPattern.exec(relationships))) {
    const id = relation[1].match(/\bId="([^"]+)"/)?.[1];
    const href = relation[1].match(/\bTarget="([^"]+)"/)?.[1];
    if (id === sheetRef[1] && href && !href.includes("..") && !href.startsWith("/")) target = href.startsWith("xl/") ? href : `xl/${href}`;
  }
  if (!target || !/^xl\/worksheets\/sheet\d+\.xml$/.test(target)) throw new Error("INVENTORY_XLSX_INVALID");
  const selectedSheet = unzipSync(bytes, { filter: entry => {
    if (entry.name !== target) return false;
    if (entry.originalSize > MAX_XML_BYTES || entry.originalSize > MAX_UPLOAD_BYTES) throw new Error("INVENTORY_XLSX_INVALID");
    return true;
  } });
  if (!selectedSheet[target]) throw new Error("INVENTORY_XLSX_INVALID");
  const sharedText = metadata["xl/sharedStrings.xml"] ? decoder.decode(metadata["xl/sharedStrings.xml"]) : "";
  const shared = [...sharedText.matchAll(/<si\b[^>]*>([\s\S]*?)<\/si>/g)].map(match =>
    [...match[1].matchAll(/<t\b[^>]*>([\s\S]*?)<\/t>/g)].map(part => decodeXml(part[1])).join(""));
  const sheet = decoder.decode(selectedSheet[target]);
  const rows = [];
  for (const rowMatch of sheet.matchAll(/<row\b[^>]*>([\s\S]*?)<\/row>/g)) {
    const row = [];
    for (const cellMatch of rowMatch[1].matchAll(/<c\b([^>]*)>([\s\S]*?)<\/c>/g)) {
      const attributes = cellMatch[1];
      const reference = attributes.match(/\br="([A-Z]+)\d+"/)?.[1];
      if (!reference) continue;
      let column = 0;
      for (const letter of reference) column = column * 26 + letter.charCodeAt(0) - 64;
      column -= 1;
      if (column > 7) throw new Error("INVENTORY_FILE_INVALID");
      const kind = attributes.match(/\bt="([^"]+)"/)?.[1] || "n";
      if (/<f\b/.test(cellMatch[2])) throw new Error("INVENTORY_FILE_INVALID");
      const value = cellMatch[2].match(/<v\b[^>]*>([\s\S]*?)<\/v>/)?.[1] || "";
      const text = kind === "s" ? shared[Number(value)] : kind === "inlineStr"
        ? [...cellMatch[2].matchAll(/<t\b[^>]*>([\s\S]*?)<\/t>/g)].map(part => decodeXml(part[1])).join("")
        : decodeXml(value);
      row[column] = text;
    }
    rows.push(row.map(value => value ?? ""));
    if (rows.length > MAX_ROWS + 1) throw new Error("INVENTORY_TOO_MANY_ROWS");
  }
  return rows;
}

export function parseInventoryUpload(bytes, filename) {
  if (!(bytes instanceof Uint8Array) || bytes.length === 0 || bytes.length > MAX_UPLOAD_BYTES
      || typeof filename !== "string" || filename.length > 255) throw new Error("INVENTORY_FILE_INVALID");
  const lower = filename.toLowerCase();
  let rows;
  if (lower.endsWith(".csv")) {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes).replace(/^\uFEFF/, "");
    if (text.includes("\u0000")) throw new Error("INVENTORY_FILE_INVALID");
    rows = rowsFromCsv(text);
  } else if (lower.endsWith(".xlsx") && bytes[0] === 0x50 && bytes[1] === 0x4b) {
    rows = parseXlsx(bytes);
  } else throw new Error("INVENTORY_FILE_TYPE_UNSUPPORTED");
  return firstColumnValues(rows);
}

function bytesFromHex(value) {
  if (typeof value !== "string" || !/^[0-9a-f]{64}$/i.test(value)) throw new Error("INVENTORY_KEY_UNAVAILABLE");
  return Uint8Array.from(value.match(/../g), byte => Number.parseInt(byte, 16));
}

async function deriveInventoryKeys(rootSecret) {
  const root = await crypto.subtle.importKey("raw", bytesFromHex(rootSecret), "HKDF", false, ["deriveKey"]);
  const base = { name: "HKDF", hash: "SHA-256", salt: INVENTORY_SALT };
  const [encryption, fingerprint] = await Promise.all([
    crypto.subtle.deriveKey({ ...base, info: new TextEncoder().encode("payload-encryption-v1") }, root,
      { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]),
    crypto.subtle.deriveKey({ ...base, info: new TextEncoder().encode("payload-fingerprint-v1") }, root,
      { name: "HMAC", hash: "SHA-256", length: 256 }, false, ["sign"]),
  ]);
  return { encryption, fingerprint };
}

function base64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function fromBase64Url(value) {
  const raw = atob(value.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - value.length % 4) % 4));
  return Uint8Array.from(raw, char => char.charCodeAt(0));
}

export async function sealInventoryPayload(rootSecret, productId, payload) {
  if (typeof productId !== "string" || !/^[0-9a-f-]{36}$/i.test(productId)
      || typeof payload !== "string" || !payload.trim() || payload.length > 4_096
      || new TextEncoder().encode(payload).length > MAX_PAYLOAD_BYTES) throw new Error("INVENTORY_ITEM_INVALID");
  const keys = await deriveInventoryKeys(rootSecret);
  const normalized = payload.trim().normalize("NFC");
  const fingerprintInput = new TextEncoder().encode(`${productId.toLowerCase()}\0${normalized}`);
  const fingerprintBytes = new Uint8Array(await crypto.subtle.sign("HMAC", keys.fingerprint, fingerprintInput));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const additionalData = new TextEncoder().encode(`lhb-inventory:v1:${productId.toLowerCase()}`);
  const encrypted = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData }, keys.encryption,
    new TextEncoder().encode(normalized)));
  const packed = new Uint8Array(iv.length + encrypted.length);
  packed.set(iv); packed.set(encrypted, iv.length);
  return { ciphertext: `v1.${base64Url(packed)}`, fingerprint: [...fingerprintBytes].map(byte => byte.toString(16).padStart(2, "0")).join("") };
}

export async function openInventoryPayload(rootSecret, productId, ciphertext) {
  if (typeof productId !== "string" || !/^[0-9a-f-]{36}$/i.test(productId)
      || typeof ciphertext !== "string" || !ciphertext.startsWith("v1.")) throw new Error("INVENTORY_CIPHERTEXT_INVALID");
  const packed = fromBase64Url(ciphertext.slice(3));
  if (packed.length < 29 || packed.length > MAX_PAYLOAD_BYTES + 28) throw new Error("INVENTORY_CIPHERTEXT_INVALID");
  const iv = packed.slice(0, 12);
  const encrypted = packed.slice(12);
  const keys = await deriveInventoryKeys(rootSecret);
  const additionalData = new TextEncoder().encode(`lhb-inventory:v1:${productId.toLowerCase()}`);
  const plaintext = await crypto.subtle.decrypt({ name: "AES-GCM", iv, additionalData }, keys.encryption, encrypted);
  return new TextDecoder("utf-8", { fatal: true }).decode(plaintext);
}
