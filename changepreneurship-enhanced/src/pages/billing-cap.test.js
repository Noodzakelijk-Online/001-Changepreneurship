import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const source = readFileSync(new URL("./BillingPage.jsx", import.meta.url), "utf8");

test("billing page exposes a user-set monthly cap backed by the authenticated API", () => {
  assert.match(source, /apiService\.patch\("\/v1\/credits\/cap", \{ monthly_cap: cap \}\)/);
  assert.match(source, /aria-label="Monthly spending cap in credits"/);
  assert.match(source, /Leave blank for no cap\./);
  assert.match(source, /Current setting:/);
  assert.match(source, /paid actions will be blocked/);
});

test("billing page validates whole-credit bounds and reflects the saved account", () => {
  assert.match(source, /Number\.isSafeInteger\(cap\)/);
  assert.match(source, /cap > 1_000_000/);
  assert.match(source, /setBilling\(\(current\) => current \? \{ \.\.\.current, account: response\.data\.account \}/);
});

test("billing page exposes organization verification without a pricing discount", () => {
  assert.match(source, /\/v1\/credits\/institutional-verification/);
  assert.match(source, /institution_type: institutionType/);
  assert.match(source, /official_website: officialWebsite\.trim\(\)/);
  assert.match(source, /Institutions use the same actual provider cost × 2\.5 rate as direct founders/);
  assert.match(source, /verification does not change usage pricing/);
  assert.match(source, /Organization verified · the uniform usage rate remains actual provider cost × 2\.5/);
  assert.match(source, /Do not submit personal or confidential documents/);
});
