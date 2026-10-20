import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const page = readFileSync(new URL('./VentureProfilePage.jsx', import.meta.url), 'utf8')

test('Phase 2 profile preview renders the persisted concept and its testable assumptions', () => {
  assert.match(page, /data\.problem_statement/)
  assert.match(page, /data\.target_user_hypothesis/)
  assert.match(page, /data\.value_proposition/)
  assert.match(page, /data\.assumptions\?\.length > 0/)
  assert.match(page, /data\.open_questions\?\.length > 0/)
})

test('Phase 2 profile preview explains precautionary sector review signals in both locales', () => {
  assert.match(page, /data\.sector_professional_review_required/)
  assert.match(page, /ventureProfile\.sectorReview\.caution/)
  const i18n = readFileSync(new URL('../i18n.js', import.meta.url), 'utf8')
  assert.match(i18n, /'ventureProfile\.sectorReview\.caution': 'This description may involve regulated or professionally governed activity\./)
  assert.match(i18n, /'ventureProfile\.sectorReview\.caution': 'Deze beschrijving kan gaan over gereguleerde of professioneel gereguleerde activiteiten\./)
})

test('Phase 4 profile preview renders saved blueprint sections in the UI', () => {
  assert.match(page, /const blueprint = data\.blueprint_data \|\| \{\}/)
  assert.match(page, /View Business Pillars Blueprint/)
  assert.match(page, /blueprint\.pricing_funding_assumptions/)
  assert.match(page, /blueprint\.cost_margin_logic/)
  assert.match(page, /blueprint\.core_metrics/)
  assert.match(page, /blueprint\.major_risks/)
  assert.match(page, /whitespace-pre-wrap/)
})

test('Phase 4 profile does not show empty placeholder sections', () => {
  assert.match(page, /typeof value === 'string' && value\.trim\(\)/)
  assert.match(page, /blueprintSections\.length > 0/)
})

test('Phase 4 shows structured venture financials and risk register without relying on founder runway', () => {
  assert.match(page, /blueprint\.financial_model/)
  assert.match(page, /break_even_year/)
  assert.match(page, /estimated_runway_months/)
  assert.match(page, /blueprint\.risk_register/)
  assert.match(page, /Personal runway is not used/)
})
