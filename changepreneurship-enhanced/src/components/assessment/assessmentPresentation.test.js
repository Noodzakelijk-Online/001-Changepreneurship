import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { SECTION_PRESENTATION, QUESTION_PRESENTATION, assessmentSectionTitle, assessmentQuestionPresentation, profilePresentation } from './assessmentPresentation.js'
import { isAssessmentQuestionComplete } from './assessmentResponseCompletion.js'

const sectionIds = {
  2: ['core-alignment', 'skills-assessment', 'problem-identification', 'market-promise', 'opportunity-scoring', 'results'],
  3: ['competitive-analysis', 'customer-research', 'stakeholder-mapping', 'problem-classification', 'market-validation', 'research-insights'],
  4: ['customer-segmentation', 'value-proposition', 'business-model', 'financial-planning', 'operational-strategy', 'go-to-market', 'business-plan'],
  5: ['test-design', 'method', 'response', 'evidence', 'results'],
  6: ['venture-summary', 'financial-model', 'go-to-market', 'operations', 'risk-roadmap', 'results'],
  7: ['traction', 'conversion', 'delivery', 'financial-reality', 'customer-response', 'founder-performance', 'results'],
}

test('all 37 active section IDs have short human English and Dutch presentation', () => {
  let count = 0
  for (const [phase, ids] of Object.entries(sectionIds)) {
    assert.deepEqual(Object.keys(SECTION_PRESENTATION[phase]), ids)
    for (const id of ids) {
      count += 1
      for (const locale of ['en', 'nl']) {
        const label = assessmentSectionTitle(phase, { id, title: 'Legacy framework name' }, locale)
        assert.ok(label.length > 3 && label.length <= 40)
        assert.doesNotMatch(label, /canvas|matrix|stakeholder|proposition|go-to-market|traction|conversion|framework/i)
      }
    }
  }
  assert.equal(count, 37)
  assert.equal(assessmentSectionTitle(99, { id: 'future', title: 'Future step' }, 'en'), 'Future step')
})

test('presentation copies cannot change question contracts or mutate canonical questions', () => {
  for (const key of Object.keys(QUESTION_PRESENTATION)) {
    const [phase, id] = key.split(':')
    const original = Object.freeze({
      id, question: 'Original question', description: 'Original description', placeholder: 'Original placeholder', helpText: 'Original help',
      type: 'textarea', required: true, minLength: 4, scaleRange: { min: 0, max: 5 },
      rows: [{ id: 'row-one' }], columns: [{ id: 'column-one' }], categories: [{ id: 'unchanged' }],
      prePopulated: 'Existing suggestion', adaptiveType: 'original', skipIf: { original: true },
    })
    const before = structuredClone(original)
    for (const locale of ['en', 'nl']) {
      const display = assessmentQuestionPresentation(phase, original, locale)
      const { question: _q, description: _d, placeholder: _p, helpText: _h, ...contract } = display
      const { question: _cq, description: _cd, placeholder: _cp, helpText: _ch, ...canonicalContract } = original
      assert.deepEqual(contract, canonicalContract)
      for (const answer of ['', 'An actual recorded answer']) {
        assert.equal(isAssessmentQuestionComplete(display, answer), isAssessmentQuestionComplete(original, answer))
      }
    }
    assert.deepEqual(original, before)
  }
})

test('plain option labels preserve each canonical option value and metadata', () => {
  const question = {
    id: 'problem-type', type: 'multiple-choice', required: true,
    options: [
      { value: 'technical', label: 'Technical Problem', score: 1 },
      { value: 'adaptive', label: 'Adaptive Challenge', score: 2 },
      { value: 'hybrid', label: 'Hybrid Problem', score: 3 },
    ],
  }
  for (const locale of ['en', 'nl']) {
    const display = assessmentQuestionPresentation(3, question, locale)
    assert.deepEqual(display.options.map(({ value, score }) => ({ value, score })), question.options.map(({ value, score }) => ({ value, score })))
    assert.equal(display.id, question.id)
    for (const answer of ['technical', 'adaptive', 'hybrid', '']) {
      assert.equal(isAssessmentQuestionComplete(display, answer), isAssessmentQuestionComplete(question, answer))
    }
  }
  assert.equal(question.options[0].label, 'Technical Problem')
})

test('canvas copy retains six and eight concrete answer topics without named-framework prompts', () => {
  for (const [id, count] of [['value-proposition-canvas', 6], ['business-model-canvas', 8]]) {
    for (const locale of ['en', 'nl']) {
      const display = assessmentQuestionPresentation(4, { id, type: 'textarea', required: true }, locale)
      assert.equal(display.placeholder.split('\n\n').length, count)
      assert.doesNotMatch(`${display.question} ${display.description} ${display.placeholder} ${display.helpText}`, /canvas|value proposition|business model/i)
    }
  }
})

test('unknown questions remain identical and profile copy never exposes unknown internal enum names', () => {
  const question = { id: 'other-question', question: 'Original', type: 'text' }
  assert.equal(assessmentQuestionPresentation(2, question, 'nl'), question)
  assert.equal(assessmentQuestionPresentation(2, undefined, 'nl'), undefined)
  assert.deepEqual(profilePresentation('unrecognized_internal_type', 0.8, 'nl'), { label: 'Persoonlijke begeleiding', score: 80 })
  for (const confidence of [NaN, Infinity, -1, 1.1, 0.69]) assert.equal(profilePresentation('beginner_entrepreneur', confidence, 'en').score, null)
})

test('profile explanation is collapsed by default while evidence banners remain outside it', () => {
  const disclosure = readFileSync(new URL('./AdaptiveProfileDisclosure.jsx', import.meta.url), 'utf8')
  assert.match(disclosure, /<details className="cp-guidance-disclosure">/)
  assert.doesNotMatch(disclosure, /<details[^>]+\bopen(?:\s|=|>)/)
  assert.match(disclosure, /not statistically validated certainty/)
  for (const file of ['IdeaDiscoveryAssessment.jsx', 'MarketResearchTools.jsx', 'BusinessPillarsPlanning.jsx', 'ProductConceptTesting.jsx', 'BusinessDevelopmentDecisionMaking.jsx', 'BusinessPrototypeTesting.jsx']) {
    const source = readFileSync(new URL(file, import.meta.url), 'utf8')
    assert.match(source, /import ProfileDetectionBadge from '\.\/AdaptiveProfileDisclosure\.jsx'/)
    assert.doesNotMatch(source, /Profile detected:/)
  }
  for (const file of ['MarketResearchTools.jsx', 'BusinessPillarsPlanning.jsx']) {
    const source = readFileSync(new URL(file, import.meta.url), 'utf8')
    assert.match(source, /<EvidencePromptBanner /)
    assert.doesNotMatch(source, /<ProfileDetectionBadge[^>]*>[\s\S]*EvidencePromptBanner[\s\S]*<\/ProfileDetectionBadge>/)
  }
})
