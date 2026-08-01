import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildAssessmentResponseWirePayload,
} from './assessmentResponseWire.js'

test('assessment response wire payload preserves structured and scalar JSON types', () => {
  const cases = [
    {
      answer: {
        'creative-work': { passion: 5, skill: 4, potential: 3 },
      },
      expectedType: 'structured-object',
    },
    {
      answer: [{ value: 'education', label: 'Education & Learning', rank: 1 }],
      expectedType: 'structured-list',
    },
    { answer: 7, expectedType: 'scale' },
    { answer: false, expectedType: 'boolean' },
    { answer: 'premium', expectedType: 'text' },
  ]

  for (const { answer, expectedType } of cases) {
    const payload = buildAssessmentResponseWirePayload({
      questionId: 'current-question',
      answer,
      section: 'current-section',
    })
    assert.strictEqual(payload.response_value, answer)
    assert.equal(payload.response_type, expectedType)
  }
})
