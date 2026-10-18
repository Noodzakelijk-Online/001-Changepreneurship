import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const dashboard = readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')
const card = readFileSync(new URL('./SessionChangesCard.jsx', import.meta.url), 'utf8')
const i18n = readFileSync(new URL('../../i18n.js', import.meta.url), 'utf8')

test('dashboard session diff uses the authenticated API and renders only safe event summaries', () => {
  assert.match(dashboard, /<SessionChangesCard \/>/)
  assert.match(card, /apiService\.request\('\/v1\/venture\/session-diff'\)/)
  assert.match(card, /change\.event/)
  assert.doesNotMatch(card, /change\.details|change\.data|change\.payload/)
})

test('session diff card copy is translated in English and Dutch', () => {
  assert.match(i18n, /'dashboard\.sessionChanges\.title': 'Changes since your previous session'/)
  assert.match(i18n, /'dashboard\.sessionChanges\.title': 'Wijzigingen sinds je vorige sessie'/)
  assert.match(i18n, /'dashboard\.sessionChanges\.event\.APPROVED': 'Een actie is goedgekeurd'/)
})
