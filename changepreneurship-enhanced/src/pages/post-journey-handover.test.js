import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const cockpitSource = readFileSync(new URL('./PostJourneyCockpitPage.jsx', import.meta.url), 'utf8')
const financeSource = readFileSync(new URL('./FinancialRecordsPage.jsx', import.meta.url), 'utf8')

test('PostJourneyCockpitPage wires launch-readiness and 019-FAB handover-bundle endpoints with static apiService paths', () => {
  assert.match(cockpitSource, /apiService\.request\('\/v1\/post-journey\/launch-readiness'\)/)
  assert.match(cockpitSource, /apiService\.request\('\/v1\/post-journey\/handover-bundle\?format=json'\)/)
  assert.match(cockpitSource, /019-FAB/)
  assert.match(cockpitSource, /LAUNCH_READY/)
  assert.match(cockpitSource, /DRAFT_COMPLETE/)
  assert.match(cockpitSource, /AI_RESEARCH/)
})

test('PostJourneyCockpitPage includes self-contained EN/NL copy for Launch-Readiness Gate and 019-FAB boundary', () => {
  assert.match(cockpitSource, /const HANDOVER_COPY = \{/)
  assert.match(cockpitSource, /\ben:\s*\{/)
  assert.match(cockpitSource, /\bnl:\s*\{/)
  assert.match(cockpitSource, /data-testid="launch-readiness-gate"/)
  assert.match(cockpitSource, /data-testid="handover-bundle-card"/)
  assert.match(cockpitSource, /data-testid="fab-boundary-notice"/)
  assert.match(cockpitSource, /\['json', 'csv', 'pdf'\]/)
})

test('FinancialRecordsPage enforces pre-launch vs post-launch 019-FAB scope boundary in EN and NL', () => {
  assert.match(financeSource, /const SCOPE_BOUNDARY_COPY = \{/)
  assert.match(financeSource, /019-FAB/)
  assert.match(financeSource, /data-testid="fab-boundary-notice"/)
  assert.match(financeSource, /detectPostLaunchOperationalScope/)
  assert.match(financeSource, /btw/)
  assert.match(financeSource, /payroll/i)

  const regexMatch = financeSource.match(/const POST_LAUNCH_SCOPE_REGEX = (\/.*\/[gimsuy]*)/)
  assert.ok(regexMatch, 'Expected POST_LAUNCH_SCOPE_REGEX definition')
  const scopeRegex = new Function(`return ${regexMatch[1]}`)()
  for (const blocked of [
    'dagelijkse boekhouding',
    'post-launch bookkeeping',
    'VAT-return',
    'vat_filing',
    'bank reconciliation',
    'bankmutaties importeren',
    'general ledger',
  ]) {
    assert.ok(scopeRegex.test(blocked), `Expected POST_LAUNCH_SCOPE_REGEX to match "${blocked}"`)
  }
  assert.equal(scopeRegex.test('Opening cash reserve EUR 24000'), false)
  assert.equal(scopeRegex.test('Pre-launch notary fee estimate'), false)
})
