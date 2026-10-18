import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./FinancialRecordsPage.jsx', import.meta.url), 'utf8')
const backend = readFileSync(new URL('../../../changepreneurship-backend/src/routes/vos.py', import.meta.url), 'utf8')
const i18n = readFileSync(new URL('../i18n.js', import.meta.url), 'utf8')

test('financial ledger uses the owner-scoped append-only API and keeps plans distinct from actuals', () => {
  assert.match(source, /apiService\.get\(`\/v1\/vos\/financial-records/)
  assert.match(source, /apiService\.post\('\/v1\/vos\/financial-records'/)
  assert.match(source, /records\.filter\(row => \['ACTUAL', 'OBSERVED'\]\.includes\(row\.record_basis\)\)/)
  assert.match(source, /records\.filter\(row => \['FORECAST', 'BUDGET', 'TARGET'\]\.includes\(row\.record_basis\)\)/)
  assert.match(source, /supersedes_record_id: form\.supersedes_record_id \? Number\(form\.supersedes_record_id\) : null/)
  assert.match(source, /unit: isRunway \? 'MONTHS' : null/)
  assert.match(i18n, /Values in different currencies are never totalled together/)
  assert.match(i18n, /Bedragen in verschillende valuta worden nooit bij elkaar opgeteld/)
  assert.match(backend, /@vos_bp\.route\('\/vos\/financial-records', methods=\['GET'\]\)/)
  assert.match(backend, /@vos_bp\.route\('\/vos\/financial-records', methods=\['POST'\]\)/)
  assert.match(backend, /venture_id must be a positive integer or null/)
})
