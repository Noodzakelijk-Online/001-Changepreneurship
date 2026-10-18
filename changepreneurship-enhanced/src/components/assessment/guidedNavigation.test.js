import test from 'node:test'
import assert from 'node:assert/strict'
import { adjacentSectionPosition, guidedAdvanceState, moveRankingItem, normalizeRanking, resolveQuestionIndex, sectionAnswerSummary, visibleQuestions } from './guidedNavigation.js'

const sections = [
  { id: 'first', questions: [{ id: 'one' }, { id: 'skip' }, { id: 'three' }] },
  { id: 'second', questions: [{ id: 'four' }] },
  { id: 'results', questions: [] },
]

test('required unanswered questions block Next while optional answers and skipped sections remain navigable', () => {
  assert.equal(guidedAdvanceState({ question: { id: 'one' }, response: ' ' }).canContinue, false)
  assert.equal(guidedAdvanceState({ question: { id: 'one', required: false } }).canContinue, true)
  assert.equal(guidedAdvanceState({ isSkippedSection: true }).canContinue, true)
})

test('review completion requires every required response, not merely the last answer', () => {
  const state = { sections, requireCompleteResponses: true, isResultsSection: true, responses: { first: { one: 'yes' } } }
  assert.equal(guidedAdvanceState(state).canContinue, false)
  assert.equal(guidedAdvanceState({ ...state, responses: { first: { one: 'yes', skip: 'yes', three: 'yes' }, second: { four: 'yes' } } }).canContinue, true)
})

test('saving or failed persistence and a blocked dedicated deliverable prevent the final action', () => {
  const state = { sections: [{ id: 'first', questions: [{ id: 'one' }] }], responses: { first: { one: 'yes' } }, requireCompleteResponses: true, isResultsSection: true }
  for (const status of ['saving', 'error']) assert.equal(guidedAdvanceState({ ...state, saveState: { status } }).canContinue, false)
  assert.equal(guidedAdvanceState({ ...state, saveState: { status: 'saved' } }).canContinue, true)
  assert.equal(guidedAdvanceState({ ...state, canAdvance: false }).canContinue, false)
})

test('last-question and last-skipped-section paths cannot bypass final completion gates', () => {
  const last = { isLastQuestion: true, isLastSection: true, question: { id: 'one' }, response: 'yes', canAdvance: false }
  assert.equal(guidedAdvanceState(last).finalAction, true)
  assert.equal(guidedAdvanceState(last).canContinue, false)
  assert.equal(guidedAdvanceState({ isLastSection: true, isSkippedSection: true, canAdvance: false }).canContinue, false)
})

test('Back selects the last visible question of the previous section and retains its index', () => {
  const position = adjacentSectionPosition(sections, 'second', -1, ['skip'])
  assert.deepEqual(position, { sectionId: 'first', index: 1 })
  assert.equal(resolveQuestionIndex(position, 'first', 2), 1)
})

test('external section change begins at the first question and changed lists clamp the index', () => {
  assert.equal(resolveQuestionIndex({ sectionId: 'first', index: 2 }, 'second', 1), 0)
  assert.equal(resolveQuestionIndex({ sectionId: 'first', index: 2 }, 'first', 1), 0)
  assert.equal(resolveQuestionIndex({ sectionId: 'results', index: 0 }, 'results', 0), 0)
})

test('navigation handles skipped, results and boundary sections without invalid indices', () => {
  assert.equal(adjacentSectionPosition(sections, 'first', -1), null)
  assert.equal(adjacentSectionPosition(sections, 'results', 1), null)
  assert.equal(adjacentSectionPosition(sections, 'missing', 1), null)
  assert.deepEqual(adjacentSectionPosition(sections, 'second', 1), { sectionId: 'results', index: 0 })
  assert.deepEqual(adjacentSectionPosition(sections, 'second', -1, ['one', 'skip', 'three']), { sectionId: 'first', index: 0 })
})

test('visible question count and progress use complete responses, not a visited index', () => {
  assert.equal(visibleQuestions(sections[0], ['skip']).length, 2)
  assert.deepEqual(sectionAnswerSummary(sections[0], { one: 'Answer', three: ' ' }, ['skip']), { count: 2, answered: 1 })
  const matrix = { id: 'matrix', questions: [{ id: 'a', type: 'matrix', rows: [{ id: 'r' }], columns: [{ id: 'c' }, { id: 'd' }] }] }
  assert.equal(sectionAnswerSummary(matrix, { a: { r: { c: 1 } } }).answered, 0)
})

test('ranking normalization preserves server format while rejecting duplicate and unknown values', () => {
  const options = [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }]
  assert.deepEqual(normalizeRanking(options, [{ value: 'b', rank: 2 }, { value: 'a', rank: 1 }, { value: 'a', rank: 3 }, { value: 'missing', rank: 4 }]), [
    { value: 'a', label: 'A', rank: 1 }, { value: 'b', label: 'B', rank: 2 },
  ])
  assert.deepEqual(normalizeRanking(options, ['b']), [{ value: 'b', label: 'B', rank: 1 }])
})

test('ranking reorder is immutable and recalculates sequential ranks', () => {
  const original = [{ value: 'a', label: 'A', rank: 1 }, { value: 'b', label: 'B', rank: 2 }]
  assert.deepEqual(moveRankingItem(original, 0, 1), [{ value: 'b', label: 'B', rank: 1 }, { value: 'a', label: 'A', rank: 2 }])
  assert.equal(original[0].value, 'a')
  assert.equal(moveRankingItem(original, 0, 3), original)
})
