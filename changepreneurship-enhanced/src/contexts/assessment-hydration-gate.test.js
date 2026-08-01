import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const appSource = readFileSync(new URL('../App.jsx', import.meta.url), 'utf8')
const contextSource = readFileSync(
  new URL('./AssessmentContext.jsx', import.meta.url),
  'utf8',
)

test('assessment forms stay unmounted until owner-bound hydration succeeds', () => {
  assert.match(
    appSource,
    /assessmentHydration\.status === 'ready'[\s\S]*<CurrentComponent/,
  )
  assert.match(appSource, /assessmentHydration\.status === 'error'/)
  assert.match(appSource, /onClick=\{retryAssessmentHydration\}/)
  assert.match(appSource, /assessment\.hydration\.errorDescription/)
})

test('failed response hydration is all-or-nothing and editing is blocked', () => {
  assert.match(
    contextSource,
    /resolveAssessmentHydrationBatch\(loadedPhases\)[\s\S]*if \(!hydrationBatch\.success\)[\s\S]*throw new Error/,
  )
  assert.match(
    contextSource,
    /if \(!assessmentEditingAllowed\) \{[\s\S]*hydrationBlocked: true/,
  )
  assert.match(
    contextSource,
    /assessmentHydration: visibleHydration/,
  )
  assert.match(
    contextSource,
    /retryAssessmentHydration/,
  )
})
