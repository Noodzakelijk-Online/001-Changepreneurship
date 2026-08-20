import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import { flattenAssessmentResponses } from './assessmentResponseState.js'

const contextSource = readFileSync(new URL('./AssessmentContext.jsx', import.meta.url), 'utf8')

test('routing receives exact question/value pairs across phases and sections', () => {
  const flattened = flattenAssessmentResponses({
    self_discovery: {
      responses: {
        motivation: {
          q_motivation: 'independence',
          q_values: ['impact', 'security'],
        },
      },
    },
    market_research: {
      responses: {
        audience: {
          q_customer: 'Independent service founders',
        },
        evidence: {
          q_interviews: 7,
        },
      },
    },
  })

  assert.deepEqual(flattened, {
    q_motivation: 'independence',
    q_values: ['impact', 'security'],
    q_customer: 'Independent service founders',
    q_interviews: 7,
  })
  assert.match(
    contextSource,
    /flattenAssessmentResponses\(\s*assessmentDataRef\.current,\s*\)/,
  )
  assert.match(contextSource, /apiService\.evaluateRouting\(allResponses, phaseNum\)/)
})
