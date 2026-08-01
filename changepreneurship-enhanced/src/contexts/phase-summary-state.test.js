import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
  PHASE_SUMMARY_UNAVAILABLE_MESSAGE,
  resolveCanonicalPhaseCompletion,
  resolvePhaseSummaryResult,
} from './phaseSummaryState.js'

const contextSource = readFileSync(new URL('./AssessmentContext.jsx', import.meta.url), 'utf8')
const panelSource = readFileSync(new URL('../components/assessment/PhaseCompletionPanel.jsx', import.meta.url), 'utf8')

test('phase summary reads the normalized ApiService data wrapper', () => {
  const summary = {
    score: 78,
    headline: 'Strong evidence discipline',
    summary: 'Your responses show a consistent validation pattern.',
    key_findings: [],
    next_focus: '',
  }

  assert.deepEqual(
    resolvePhaseSummaryResult({
      success: true,
      data: { success: true, summary },
    }),
    { data: summary, error: null },
  )
  assert.match(contextSource, /resolvePhaseSummaryResult\(summaryResult\)/)
  assert.doesNotMatch(contextSource, /score:\s*65/)
})

test('phase summary failures stay truthful and never leave navigation blocked', () => {
  assert.deepEqual(
    resolvePhaseSummaryResult({ success: false, status: 503 }),
    { data: null, error: PHASE_SUMMARY_UNAVAILABLE_MESSAGE },
  )
  assert.deepEqual(
    resolvePhaseSummaryResult({ success: true, data: { success: true } }),
    { data: null, error: PHASE_SUMMARY_UNAVAILABLE_MESSAGE },
  )
  assert.match(panelSource, /const isLoading = !data && !error/)
  assert.match(panelSource, /role="alert"/)
  assert.match(panelSource, /disabled=\{isLoading\}/)
})

test('phase completion requires an explicit canonical completed assessment', () => {
  const assessment = { id: 17, is_completed: true, progress_percentage: 100 }
  assert.deepEqual(
    resolveCanonicalPhaseCompletion({
      success: true,
      data: { assessment },
    }),
    { success: true, assessment, error: null },
  )

  for (const result of [
    { success: false, status: 400 },
    { success: false, status: 503 },
    { success: false, error: 'network failed' },
    { success: true, data: { assessment: { is_completed: false } } },
  ]) {
    assert.deepEqual(resolveCanonicalPhaseCompletion(result), {
      success: false,
      assessment: null,
      error: PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
    })
  }

  assert.match(contextSource, /resolveCanonicalPhaseCompletion\(result\)/)
  assert.match(contextSource, /completionFailed: true/)
  const completionFailureBranch = contextSource.match(
    /if \(!completionState\.success\) \{([\s\S]*?)\n\s*const serverAssessment/,
  )
  assert.ok(completionFailureBranch, 'completion failure branch must remain explicit')
  assert.doesNotMatch(completionFailureBranch[1], /afterClose\?\.\(\)/)
})
