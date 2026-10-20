import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { phase1Progress, phase1ResultDestination, phase1ReviewAnswer } from './phase1GuidedExperience.js'

test('progress counts explicit valid answers rather than visited questions or slider defaults', () => {
  const steps = [{ type: 'textarea', field: 'idea' }, { type: 'boolean-radio', field: 'customers' }, { type: 'slider', field: 'hours', min: 0, max: 80 }]
  assert.deepEqual(phase1Progress(steps, {}), { answered: 0, total: 3, percent: 0, complete: false })
  assert.deepEqual(phase1Progress(steps, { idea: 'A real idea', customers: false, hours: 0 }), { answered: 3, total: 3, percent: 100, complete: true })
})

test('result navigation respects actual preparation routes and never invents an unlocked next phase', () => {
  assert.equal(phase1ResultDestination({ recommended_route: 'STABILIZE' }), '/prepare')
  assert.equal(phase1ResultDestination({ recommended_route: 'HARD_STOP' }), '/prepare')
  assert.equal(phase1ResultDestination({ recommended_route: 'CONTINUE', overall_readiness_level: 4 }), '/prepare')
  assert.equal(phase1ResultDestination({ recommended_route: 'CONTINUE', overall_readiness_level: 0 }), '/assessment/idea-discovery')
  assert.equal(phase1ResultDestination({ recommended_route: 'DEEP_TECH' }), '/dashboard')
  assert.equal(phase1ResultDestination({}), '/dashboard')
})

test('review distinguishes unknown from explicit false, zero and none', () => {
  assert.equal(phase1ReviewAnswer({ type: 'boolean-radio', field: 'customers' }, { customers: false }, 'nl'), 'Nee')
  assert.equal(phase1ReviewAnswer({ type: 'boolean-radio', field: 'customers' }, {}, 'nl'), 'Niet beantwoord')
  assert.equal(phase1ReviewAnswer({ type: 'slider', field: 'hours', suffix: 'h' }, { hours: 0 }), '0h')
  assert.equal(phase1ReviewAnswer({ type: 'checklist', field: 'legal', options: [] }, { legal: [] }), 'None apply')
  assert.equal(phase1ReviewAnswer({ type: 'checklist', field: 'legal', options: [] }, {}), 'Not answered')
})

test('guided form keeps review, explicit submit fencing and caller notification after atomic success', () => {
  const source = readFileSync(new URL('./Phase1Form.jsx', import.meta.url), 'utf8')
  assert.match(source, /const \[reviewing, setReviewing\] = useState\(false\)/)
  assert.match(source, /if \(actionInFlight\.current \|\| !progress\.complete \|\| !reviewing\) return/)
  assert.match(source, /actionInFlight\.current = true/)
  assert.match(source, /headers: \{ 'Idempotency-Key': submissionAttempt\.idempotencyKey \}/)
  assert.match(source, /if \(!res\.success\)[\s\S]*window\.dispatchEvent\(new CustomEvent\('cp:phase-complete'/)
  assert.doesNotMatch(source, /Phase 2 is now unlocked/)
})
