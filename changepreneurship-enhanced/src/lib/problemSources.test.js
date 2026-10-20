import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { isReviewableProblemOptions, problemPreviewFacts, PROBLEM_PREVIEW_FIELDS, PROBLEM_CONTEXT_FIELDS } from './problemSources.js'

const option = { id: 'problem-1', title: 'Waiting for support', basis: 'a'.repeat(64), status: 'needs_review',
  preview: { ...Object.fromEntries(PROBLEM_PREVIEW_FIELDS.map(key => [key, ''])), id: 'problem-1', title: 'Waiting for support',
    finding: 'unknown', applicability: 'active_internally', evidence_status: 'unlinked', evidence_links: [],
    component_context: Object.fromEntries(PROBLEM_CONTEXT_FIELDS.map(key => [key, `Saved ${key}`])) } }

test('problem previews require complete normalized facts and common context before acknowledging', () => {
  assert.equal(isReviewableProblemOptions([option]), true)
  assert.equal(isReviewableProblemOptions([]), true)
  for (const key of PROBLEM_PREVIEW_FIELDS) {
    const missing = structuredClone(option)
    delete missing.preview[key]
    assert.equal(isReviewableProblemOptions([missing]), false, key)
  }
  for (const key of PROBLEM_CONTEXT_FIELDS) {
    const missing = structuredClone(option)
    delete missing.preview.component_context[key]
    assert.equal(isReviewableProblemOptions([missing]), false, key)
  }
  for (const bad of [null, {}, [option, option], [{ ...option, preview: null }], [{ ...option, preview: {} }],
    [{ ...option, status: 'validated' }], [{ ...option, preview: { ...option.preview, id: 'another' } }],
    [{ ...option, preview: { ...option.preview, title: 'Different' } }], [{ ...option, preview: { ...option.preview, evidence_links: null } }]]) {
    assert.equal(isReviewableProblemOptions(bad), false)
  }
})

test('problem source evidence references stay typed and duplicate or malformed references fail closed', () => {
  const link = { id: 12, basis: 'b'.repeat(64) }
  assert.equal(isReviewableProblemOptions([{ ...option, preview: { ...option.preview, evidence_links: [link] } }]), true)
  for (const bad of [[link, link], [{ ...link, id: '12' }], [{ ...link, id: 0 }], [{ ...link, id: 2147483648 }], [{ ...link, basis: 'old' }], [{ ...link, private: true }]]) {
    assert.equal(isReviewableProblemOptions([{ ...option, preview: { ...option.preview, evidence_links: bad } }]), false)
  }
})

for (const [key, allowed] of Object.entries({
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'],
})) {
  test(`problem preview ${key} rejects unknown enum values instead of acknowledging hidden state`, () => {
    for (const value of allowed) assert.equal(isReviewableProblemOptions([{ ...option, preview: { ...option.preview, [key]: value } }]), true)
    for (const value of ['', 'future', 'validated', 'CURRENT', null, 1, {}, []]) {
      assert.equal(isReviewableProblemOptions([{ ...option, preview: { ...option.preview, [key]: value } }]), false)
    }
  })
}

test('problem display preserves all 21 topic facts and common context but hides private and opaque fields', () => {
  const topics = ['problem_statement', 'opportunity_statement', 'affected_population', 'problem_owners', 'root_causes', 'symptoms', 'problem_frequency', 'problem_severity',
    'economic_consequences', 'social_consequences', 'existing_coping_mechanisms', 'current_alternatives', 'unmet_needs', 'trigger_events', 'urgency', 'willingness_to_change',
    'barriers_to_resolution', 'opportunity_window', 'evidence_of_problem', 'problem_assumptions', 'problem_solution_fit']
  const preview = { ...option.preview, ...Object.fromEntries(topics.map(key => [key, `Reported ${key}`])), applied_frameworks: ['hidden'], basis: 'opaque',
    component_context: { ...option.preview.component_context, private_methods: 'hidden' } }
  const facts = problemPreviewFacts(preview)
  for (const key of [...topics, ...PROBLEM_CONTEXT_FIELDS]) assert.ok(facts.some(([field]) => field === key), key)
  assert.equal(JSON.stringify(facts).includes('hidden'), false)
  assert.equal(JSON.stringify(facts).includes('opaque'), false)
})

test('problem UI provides inspectable context and fences malformed or stale refreshes without replacing links', () => {
  const source = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const picker = source.slice(source.indexOf('function ProblemLinks'), source.indexOf('export default function VentureDiscovery'))
  assert.match(picker, /isReviewableProblemOptions\(supplied\)/)
  assert.match(picker, /isReviewableProblemOptions\(rows\)/)
  assert.match(picker, /request\.current !== controller/)
  assert.match(picker, /data-testid=\{`problem-preview-\$\{option.id\}`\}/)
  assert.match(picker, /problemPreviewFacts\(option.preview\)/)
  assert.match(picker, /disabled=\{disabled \|\| loading \|\| error \|\|/)
  assert.match(picker, /data-testid=\{`problem-acknowledge-\$\{option.id\}`\} disabled=\{disabled \|\| loading \|\| error\}/)
  assert.equal(picker.slice(picker.indexOf('const refresh = async'), picker.indexOf('return <section')).includes('onChange('), false)
})
