import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  PHASE_COMPLETION_UNCONFIRMED_MESSAGE,
  PHASE_SUMMARY_UNAVAILABLE_MESSAGE,
  buildCanonicalAssessmentPhasePatch,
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

test('server assessment state is authoritative when completion is revoked', () => {
  assert.deepEqual(
    buildCanonicalAssessmentPhasePatch({
      id: 17,
      is_completed: false,
      progress_percentage: 62.4,
      started_at: '2026-08-01T10:00:00',
      completed_at: '2026-08-01T11:00:00',
    }),
    {
      assessmentId: 17,
      progress: 62,
      completed: false,
      startedAt: '2026-08-01T10:00:00',
      completedAt: null,
    },
  )
  assert.match(
    contextSource,
    /data: buildCanonicalAssessmentPhasePatch\(serverAssessment\)/,
  )
  assert.doesNotMatch(contextSource, /wasCompleted\s*\|\|/)
})

test('authenticated completion without a server assessment cannot self-certify', () => {
  const completePhaseStart = contextSource.indexOf(
    'const completePhase = async',
  )
  const branchStart = contextSource.indexOf(
    'if (!assessmentId) {',
    completePhaseStart,
  )
  const branchEnd = contextSource.indexOf(
    '// If the phase is already marked completed locally',
    branchStart,
  )
  assert.ok(branchStart >= 0 && branchEnd > branchStart)
  const missingAssessmentBranch = contextSource.slice(branchStart, branchEnd)
  assert.match(missingAssessmentBranch, /completionFailed: true/)
  assert.doesNotMatch(missingAssessmentBranch, /COMPLETE_PHASE/)
  assert.doesNotMatch(missingAssessmentBranch, /cp:phase-complete/)
  assert.doesNotMatch(missingAssessmentBranch, /afterClose/)
})
