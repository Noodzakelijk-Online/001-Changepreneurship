import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  areRequiredAssessmentResponsesComplete,
  hasAssessmentResponse,
  isAssessmentQuestionComplete,
  isAssessmentSaveBlocking,
} from './assessmentResponseCompletion.js'

test('response presence rejects empty nested values without rejecting valid falsey answers', () => {
  assert.equal(hasAssessmentResponse(undefined), false)
  assert.equal(hasAssessmentResponse('   '), false)
  assert.equal(hasAssessmentResponse('None'), false)
  assert.equal(hasAssessmentResponse('null'), false)
  assert.equal(hasAssessmentResponse('none'), true)
  assert.equal(hasAssessmentResponse([]), false)
  assert.equal(hasAssessmentResponse({ draft: [], note: ' ' }), false)
  assert.equal(hasAssessmentResponse(0), true)
  assert.equal(hasAssessmentResponse(false), true)
  assert.equal(hasAssessmentResponse({ note: 'durable answer' }), true)
})

test('phase completion requires every active required response', () => {
  const sections = [{
    id: 'discovery',
    questions: [
      { id: 'required-a', required: true },
      { id: 'required-b', required: true },
      { id: 'optional', required: false },
      { id: 'adaptive-skip', required: true },
    ],
  }]

  assert.equal(areRequiredAssessmentResponsesComplete({
    sections,
    responses: { discovery: { 'required-a': 'answered' } },
    skippedQuestions: ['adaptive-skip'],
  }), false)

  assert.equal(areRequiredAssessmentResponsesComplete({
    sections,
    responses: {
      discovery: {
        'required-a': 'answered',
        'required-b': ['ranked item'],
      },
    },
    skippedQuestions: ['adaptive-skip'],
  }), true)
})

test('structured questions require their declared fields instead of one nested leaf', () => {
  const matrix = {
    type: 'matrix',
    rows: [{ id: 'creative' }, { id: 'technical' }],
    columns: [{ id: 'passion' }, { id: 'skill' }],
  }
  assert.equal(isAssessmentQuestionComplete(matrix, {
    creative: { passion: 5 },
  }), false)
  assert.equal(isAssessmentQuestionComplete(matrix, {
    creative: { passion: 5, skill: 4 },
    technical: { passion: 3, skill: 2 },
  }), true)

  assert.equal(isAssessmentQuestionComplete({
    type: 'multiple-scale',
    areas: ['Health', 'Money'],
  }, { Health: 5 }), false)

  assert.equal(isAssessmentQuestionComplete({
    type: 'stakeholder-map',
    categories: [{ id: 'customers' }, { id: 'suppliers' }],
  }, { customers: 'Founder teams' }), false)

  const competitors = { type: 'competitor-analysis' }
  assert.equal(isAssessmentQuestionComplete(competitors, [
    { title: 'Incumbent', description: '' },
  ]), false)
  assert.equal(isAssessmentQuestionComplete(competitors, [
    { title: 'Incumbent', description: 'Manual workflow vendor' },
    { title: '', description: '' },
  ]), true)
})

test('saving and failed persistence block phase completion', () => {
  assert.equal(isAssessmentSaveBlocking({ status: 'saving' }), true)
  assert.equal(isAssessmentSaveBlocking({ status: 'error' }), true)
  assert.equal(isAssessmentSaveBlocking({ status: 'saved' }), false)
  assert.equal(isAssessmentSaveBlocking(undefined), false)
})

test('phases two through four opt into the durable required-response gate', () => {
  for (const phaseFile of [
    './IdeaDiscoveryAssessment.jsx',
    './MarketResearchTools.jsx',
    './BusinessPillarsPlanning.jsx',
  ]) {
    const source = readFileSync(new URL(phaseFile, import.meta.url), 'utf8')
    assert.match(source, /requireCompleteResponses/)
  }

  const shell = readFileSync(new URL('./AssessmentShell.jsx', import.meta.url), 'utf8')
  assert.match(shell, /guidedAdvanceState\(\{/)
  assert.match(shell, /requireCompleteResponses, sections: effectiveSections, responses, skippedQuestions, saveState/)
  assert.match(shell, /if \(!canContinue \|\| isAdvancing\) return/)
  assert.match(shell, /disabled=\{!section \|\| !canContinue \|\| isAdvancing\}/)
})
