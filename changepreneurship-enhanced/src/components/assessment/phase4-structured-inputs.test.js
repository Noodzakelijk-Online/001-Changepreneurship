import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const shell = readFileSync(new URL('./AssessmentShell.jsx', import.meta.url), 'utf8')
const phase = readFileSync(new URL('./BusinessPillarsPlanning.jsx', import.meta.url), 'utf8')

test('Phase 4 collects optional structured financial projections and a typed risk register', () => {
  assert.match(phase, /id: 'venture-financial-model'[\s\S]*?type: 'financial-model'[\s\S]*?required: false/)
  assert.match(phase, /id: 'risk-register'[\s\S]*?type: 'risk-register'[\s\S]*?required: false/)
  assert.match(shell, /case 'financial-model':\s+return <FinancialModelInput/)
  assert.match(shell, /case 'risk-register':\s+return <RiskRegisterInput/)
  assert.match(shell, /starting_cash_available/)
  assert.match(shell, /Likelihood \(1–5\)/)
  assert.match(shell, /Impact \(1–5\)/)
})

test('optional Phase 4 assumptions do not block completion of required answers', () => {
  assert.match(phase, /section\.questions\.filter\(question => question\.required !== false\)/)
  assert.match(phase, /isAssessmentQuestionComplete\(/)
})
