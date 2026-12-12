import test from "node:test";
import assert from "node:assert/strict";
import { strToU8, zipSync } from "fflate";
import { openInventoryPayload, parseInventoryUpload, sealInventoryPayload } from "../src/inventory.mjs";

const productId = "82cb57ea-f769-43c2-aa9b-7f5705df5ca1";
const testKey = "9b".repeat(32);

function xlsxFixture() {
  return zipSync({
    xl: {
      "workbook.xml": strToU8('<workbook xmlns:r="r"><sheets><sheet name="Inventory" r:id="rId1"/></sheets></workbook>'),
      _rels: { "workbook.xml.rels": strToU8('<Relationships><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>') },
      worksheets: { "sheet1.xml": strToU8('<worksheet><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row><row r="2"><c r="A2" t="inlineStr"><is><t>fixture-code-1</t></is></c></row><row r="3"><c r="A3" t="inlineStr"><is><t>fixture-code-2</t></is></c></row></sheetData></worksheet>') },
      "sharedStrings.xml": strToU8('<sst><si><t>payload</t></si></sst>'),
    },
  });
}

test("CSV inventory import validates rows and ignores blank lines without returning source values elsewhere", () => {
  assert.deepEqual(parseInventoryUpload(new TextEncoder().encode('payload\r\n"fixture,one"\r\n\r\nfixture-two\r\n'), "items.csv"), ["fixture,one", "fixture-two"]);
  assert.throws(() => parseInventoryUpload(new TextEncoder().encode('payload\n"unclosed'), "items.csv"), /INVENTORY_CSV_INVALID/);
  assert.throws(() => parseInventoryUpload(new TextEncoder().encode('payload,other\nsecret,unexpected'), "items.csv"), /INVENTORY_FILE_INVALID/);
  assert.throws(() => parseInventoryUpload(new TextEncoder().encode('payload,other\nsecret,'), "items.csv"), /INVENTORY_FILE_INVALID/);
});

test("XLSX import reads the first worksheet with bounded ZIP/XML and rejects formulas", () => {
  assert.deepEqual(parseInventoryUpload(xlsxFixture(), "fixture.xlsx"), ["fixture-code-1", "fixture-code-2"]);
  const formula = zipSync({
    xl: {
      "workbook.xml": strToU8('<workbook xmlns:r="r"><sheets><sheet name="Inventory" r:id="rId1"/></sheets></workbook>'),
      _rels: { "workbook.xml.rels": strToU8('<Relationships><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>') },
      worksheets: { "sheet1.xml": strToU8('<worksheet><sheetData><row r="1"><c r="A1"><f>1+1</f><v>2</v></c></row></sheetData></worksheet>') },
    },
  });
  assert.throws(() => parseInventoryUpload(formula, "formula.xlsx"), /INVENTORY_FILE_INVALID/);
  assert.throws(() => parseInventoryUpload(new Uint8Array([1, 2, 3]), "unknown.bin"), /INVENTORY_FILE_TYPE_UNSUPPORTED/);
});

test("inventory payloads use authenticated encryption, product-scoped HMAC dedupe and no plaintext representation", async () => {
  const first = await sealInventoryPayload(testKey, productId, "  fixture-account|fixture-password  ");
  const second = await sealInventoryPayload(testKey, productId, "fixture-account|fixture-password");
  assert.match(first.ciphertext, /^v1\.[A-Za-z0-9_-]+$/);
  assert.match(first.fingerprint, /^[a-f0-9]{64}$/);
  assert.equal(first.fingerprint, second.fingerprint, "same normalized payload deduplicates per product");
  assert.notEqual(first.ciphertext, second.ciphertext, "random AES-GCM IV prevents deterministic ciphertext");
  assert.equal(first.ciphertext.includes("fixture-password"), false);
  assert.equal(await openInventoryPayload(testKey, productId, first.ciphertext), "fixture-account|fixture-password");
  await assert.rejects(openInventoryPayload(testKey, "2e460510-d8c8-45a7-9c46-6f9171924aa9", first.ciphertext));
  await assert.rejects(sealInventoryPayload("invalid-key", productId, "payload"), /INVENTORY_KEY_UNAVAILABLE/);
  const oversizedUnicode = "猫".repeat(1_500);
  await assert.rejects(sealInventoryPayload(testKey, productId, oversizedUnicode), /INVENTORY_ITEM_INVALID/);
  assert.throws(() => parseInventoryUpload(new TextEncoder().encode(oversizedUnicode), "items.csv"), /INVENTORY_ITEM_INVALID/);
});
