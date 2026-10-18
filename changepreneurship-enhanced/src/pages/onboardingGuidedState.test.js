import test from 'node:test'
import assert from 'node:assert/strict'
import { onboardingAnswerLabel, onboardingAnswersComplete, onboardingFallbackPath } from './onboardingGuidedState.js'

const questions = [{ id: 'problem' }, { id: 'evidence', options: [{ value: 'none', labelKey: 'none.label' }, { value: 'validated', labelKey: 'validated.label' }] }]
test('review/save requires each answer and a supported select choice', () => {
  assert.equal(onboardingAnswersComplete(questions, { problem: 'My problem', evidence: 'none' }), true)
  assert.equal(onboardingAnswersComplete(questions, { problem: ' ', evidence: 'none' }), false)
  assert.equal(onboardingAnswersComplete(questions, { problem: 'My problem', evidence: 'unknown' }), false)
  assert.equal(onboardingAnswersComplete(questions, { problem: 'My problem' }), false)
})
test('onboarding fallback uses canonical assessment slugs', () => {
  assert.equal(onboardingFallbackPath('clear_idea'), '/assessment/idea-discovery')
  assert.equal(onboardingFallbackPath('side_hustle'), '/assessment/market-research')
  assert.equal(onboardingFallbackPath('no_idea'), '/assessment/self-discovery-assessment')
  assert.equal(onboardingFallbackPath('unknown'), '/assessment/self-discovery-assessment')
})
test('review renders translated option labels and preserves entered text', () => {
  assert.equal(onboardingAnswerLabel(questions[1], 'none', key => 'translated ' + key), 'translated none.label')
  assert.equal(onboardingAnswerLabel(questions[0], 'An actual answer', key => key), 'An actual answer')
})
