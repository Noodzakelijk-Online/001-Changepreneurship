import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./OutcomeFollowUpPage.jsx', import.meta.url), 'utf8')
const consentPage = readFileSync(new URL('./ConsentSettingsPage.jsx', import.meta.url), 'utf8')
const consentState = readFileSync(new URL('./consentSettingsState.js', import.meta.url), 'utf8')
const backend = readFileSync(new URL('../../../changepreneurship-backend/src/routes/venture_outcomes.py', import.meta.url), 'utf8')

test('outcome follow-up UI uses consented owner-scoped APIs and safe retry identity', () => {
  assert.match(source, /\/v1\/outcome-snapshots/)
  assert.match(source, /Idempotency-Key/)
  assert.match(source, /\/v1\/outcome-follow-ups\/\$\{followUpId\}/)
  assert.match(source, /\/v1\/outcome-follow-ups\/\$\{checkpoint\.id\}\/responses/)
  assert.match(source, /checkpoint\?\.status === 'DUE'/)
  assert.match(source, /apiService\.get\('\/v1\/outcome-snapshots\?per_page=100'\)/)
  assert.match(source, /apiService\.get\('\/v1\/phase2\/history\?per_page=100'\)/)
  assert.match(source, /venture_id: ventureId === '' \? null : Number\(ventureId\)/)
  assert.match(source, /item\.status === 'DUE'/)
  assert.match(backend, /def list_outcome_snapshots\(\)/)
  assert.match(backend, /FollowUpRecord\.exit_snapshot_id\.in_\(snapshot_ids\)/)
  assert.match(backend, /"snapshots": \[/)
  assert.match(source, /needsConsent && <Link to="\/consent-settings"/)
  assert.match(backend, /filter_by\(id=follow_up_id, user_id=user\.id\)/)
  assert.match(backend, /Explicit outcome follow-up consent is required\./)
  assert.match(backend, /path": f"\/outcome-follow-up\?followUpId=\{follow_up\.id\}"/)
})

test('follow-up response status choices exclude statuses rejected by the response API', () => {
  const responseStatuses = source.match(/const RESPONSE_STATUS_OPTIONS = \[([\s\S]*?)\]/)?.[1] || ''
  assert.match(responseStatuses, /CLOSED_RESPONSIBLY/)
  assert.match(responseStatuses, /CLOSED_WITH_LOSS/)
  assert.doesNotMatch(responseStatuses, /STOPPED|NOT_STARTED/)
})

test('baseline status choices match the statuses accepted by the baseline API', () => {
  const baselineStatuses = source.match(/const BASELINE_STATUS_OPTIONS = \[([\s\S]*?)\]/)?.[1] || ''
  const acceptedStatuses = backend.match(/_OUTCOME_STATUSES = \{([^}]+)\}/)?.[1] || ''
  const values = text => [...text.matchAll(/['"]([A-Z_]+)['"]/g)].map(match => match[1])
  assert.deepEqual(values(baselineStatuses).sort(), values(acceptedStatuses).sort())
})

test('formal insolvency is a separately consented, optional self-report limited to the 10-year check-in', () => {
  assert.match(source, /insolvency_reporting_consent/)
  assert.match(source, /checkpoint\.checkpoint === '10Y'/)
  assert.match(source, /outcomes\.insolvency\.notice/)
  assert.match(consentPage, /CONSENT_CATEGORIES\.map/)
  assert.match(consentState, /OUTCOME_INSOLVENCY_REPORTING/)
  assert.match(consentState, /consent_text_version: 'insolvency-v1'/)
  assert.match(backend, /CATEGORY_OUTCOME_INSOLVENCY/)
  assert.match(backend, /Separate insolvency outcome consent is required\./)
  assert.match(backend, /checkpoint\.checkpoint != "10Y"/)
  assert.match(backend, /verification_state="UNVERIFIED"/)
  assert.match(backend, /source_kind="SELF_REPORTED"/)
})
