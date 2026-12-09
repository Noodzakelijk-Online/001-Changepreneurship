import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const drawerSource = readFileSync(
  new URL('../components/venture/RealityCheckDrawer.jsx', import.meta.url),
  'utf8',
);
const aiInsightsSource = readFileSync(new URL('./AIInsightsPage.jsx', import.meta.url), 'utf8');
const strategySource = readFileSync(new URL('./StrategyEnginePage.jsx', import.meta.url), 'utf8');

function loadDecimalSensitivityFn() {
  const start = drawerSource.indexOf('function parseDecimalToBigInt');
  const end = drawerSource.indexOf('function sourceRouteForCheck');
  assert.ok(start > -1 && end > start, 'Expected pure BigInt decimal math helpers in RealityCheckDrawer.jsx');
  const snippet = drawerSource.slice(start, end);
  return new Function(`${snippet}\nreturn computeDecimalSensitivity;`)();
}

test('RealityCheckDrawer BigInt decimal sensitivity matches Python Decimal ROUND_HALF_UP parity', () => {
  const computeDecimalSensitivity = loadDecimalSensitivityFn();

  // Non-terminating Churn = 3% (0.03): LTV = (49 * 0.80) / 0.03 = 1306.67
  const res = computeDecimalSensitivity({
    arpu: '49',
    grossMarginPct: '80',
    churnPct: '3',
    cac: '150',
    cashReserve: '18000',
    monthlyBurn: '3000',
    reachableAccounts: '1000',
    conversionRatePct: '2',
    acv: '1000',
    statedSom: '90000',
  });
  assert.equal(res.ltv, '1306.67');
  assert.equal(res.ltvCac, '8.71');
  assert.equal(res.payback, '3.8');
  assert.equal(res.runwayMonths, '6.0');
  assert.equal(res.bottomUpSom, '20000.00');
  assert.equal(res.divergenceRatio, '4.50');
  assert.equal(res.divergenceGt3x, true);

  // Within <= 3x divergence
  const aligned = computeDecimalSensitivity({
    arpu: '49',
    grossMarginPct: '80',
    churnPct: '3',
    cac: '150',
    cashReserve: '18000',
    monthlyBurn: '3000',
    reachableAccounts: '1000',
    conversionRatePct: '2',
    acv: '1000',
    statedSom: '30000',
  });
  assert.equal(aligned.divergenceRatio, '1.50');
  assert.equal(aligned.divergenceGt3x, false);

  // Zero/invalid denominators never produce NaN/Infinity
  const zeroDiv = computeDecimalSensitivity({
    arpu: '49',
    grossMarginPct: '80',
    churnPct: '0',
    cac: '0',
    cashReserve: '18000',
    monthlyBurn: '0',
    reachableAccounts: '0',
    conversionRatePct: '0',
    acv: '0',
    statedSom: '0',
  });
  assert.equal(zeroDiv.ltv, null);
  assert.equal(zeroDiv.ltvCac, null);
  assert.equal(zeroDiv.runwayMonths, null);
});

test('RealityCheckDrawer has self-contained EN/NL copy, side-by-side comparison, formula tooltips, and deep links', () => {
  assert.match(drawerSource, /const COPY = \{/);
  assert.match(drawerSource, /\ben:\s*\{/);
  assert.match(drawerSource, /\bnl:\s*\{/);
  assert.match(drawerSource, /expected_vs_stated/);
  assert.match(drawerSource, /copy\.formulaBreakdown/);
  assert.match(drawerSource, /to="\/venture-builder"/);
  assert.match(drawerSource, /to="\/assessment"/);
  assert.match(drawerSource, /to="\/startup-toolkit"/);
  assert.match(drawerSource, /anbiPublicBenefitPct/);
  assert.match(drawerSource, /type="range"/);
});

test('AIInsightsPage and StrategyEnginePage wire RealityCheckDrawer and deterministic reality checks cleanly', () => {
  assert.match(aiInsightsSource, /import RealityCheckDrawer from '@\/components\/venture\/RealityCheckDrawer\.jsx';/);
  assert.match(aiInsightsSource, /const DeterministicRealitySummary =/);
  assert.match(aiInsightsSource, /realityChecks=\{report\?\.reality_checks \|\| null\}/);
  assert.match(aiInsightsSource, /<RealityCheckDrawer/);

  assert.match(strategySource, /import RealityCheckDrawer from '\.\.\/components\/venture\/RealityCheckDrawer\.jsx'/);
  assert.match(strategySource, /realityChecks=\{data\.reality_checks \|\| null\}/);
  assert.match(strategySource, /<RealityCheckDrawer/);
  assert.match(strategySource, /data-testid="strategy-open-reality-check"/);
});
