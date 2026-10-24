import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { phase1Progress, phase1QuestionGroups, phase1ResultDestination, phase1ReviewAnswer } from './phase1GuidedExperience.js'

test('every Phase 1 question belongs to exactly one stable presentation group', () => {
  const source = readFileSync(new URL('./Phase1Form.jsx', import.meta.url), 'utf8')
  const steps = [...source.split('const STEPS = [')[1].split('const QUESTION_GROUPS')[0].matchAll(/^ {4}id: '([^']+)'/gm)].map(([, id]) => ({ id }))
  const groups = [...source.split('const QUESTION_GROUPS = phase1QuestionGroups(STEPS, [')[1].split('])')[0].matchAll(/firstStep: '([^']+)'/g)].map(([, firstStep]) => ({ firstStep }))
  assert.equal(steps.length, 13)
  const resolved = phase1QuestionGroups(steps, groups)
  for (const [index, step] of steps.entries()) assert.equal(resolved.filter(group => index >= group.start && index <= group.end).length, 1, step.id)
  const extended = phase1QuestionGroups([...steps, { id: 'future-step' }], groups)
  assert.equal(extended.at(-1).end, steps.length)
  assert.throws(() => phase1QuestionGroups(steps, [{ firstStep: 'unknown' }]))
})

test('review includes experience and support answers, including explicit zero and false', () => {
  assert.equal(phase1ReviewAnswer({ type: 'skills-profile' }, { domain_skill_level: 0, relevant_experience_years: 0, execution_history: false }), 'Skill level: 0/5\nRelevant experience (years): 0\nSimilar project completed: No')
  assert.equal(phase1ReviewAnswer({ type: 'skills-support' }, { has_relevant_mentor: false, has_technical_cofounder: false, using_nocode_tools: true }, 'nl'), 'Betrokken mentor: Nee\nToegewijde technische medeoprichter: Nee\nHandmatige of no-code eerste test: Ja')
})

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

test('saved result uses its guided light surface and exposes every safety blocker', () => {
  const source = readFileSync(new URL('./Phase1Form.jsx', import.meta.url), 'utf8')
  const result = source.slice(source.indexOf('function ResultScreen('), source.indexOf('// ─── TASK-15'))
  assert.match(source, /import '\.\/guidedAssessment\.css'/)
  assert.match(source, /import '\.\/phase1Guided\.css'/)
  assert.match(result, /className="cp-guided-assessment cp-phase1-result"/)
  assert.match(result, /aria-labelledby="phase1-result-heading"/)
  assert.match(result, /resultHeadingRef\.current\?\.focus/)
  assert.match(result, /activeBlockers\.map\(/)
  assert.doesNotMatch(result, /activeBlockers\.slice|text-white|text-gray-300|opacity-60/)
  assert.doesNotMatch(result, /matrix\.pattern_tags/, 'internal classifier tags stay in the Brain rather than becoming a founder curriculum')
  assert.match(result, /Continue to my idea/)
  assert.match(result, /phase1ResultDestination\(result\)/)
})
