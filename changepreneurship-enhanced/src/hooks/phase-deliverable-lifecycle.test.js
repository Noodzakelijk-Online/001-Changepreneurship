import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  canAdvanceWithDeliverable,
  resolveDeliverableLoadResult,
  shouldGenerateDeliverable,
} from './phaseDeliverableLifecycle.js'

const hookSource = readFileSync(new URL('./usePhaseDeliverable.js', import.meta.url), 'utf8')
const phase4Source = readFileSync(
  new URL('../components/assessment/BusinessPillarsPlanning.jsx', import.meta.url),
  'utf8',
)

test('a failed authoritative GET stays an error and cannot auto-generate', () => {
  const outcome = resolveDeliverableLoadResult(
    { success: false, status: 503, error: 'temporarily unavailable' },
    'result',
  )

  assert.deepEqual(outcome, {
    status: 'error',
    deliverable: null,
    error: 'temporarily unavailable',
  })
  assert.equal(
    shouldGenerateDeliverable({
      attempted: false,
      deliverable: null,
      isComplete: true,
      status: outcome.status,
    }),
    false,
  )
})

test('generation begins only after a successful GET confirms no deliverable', () => {
  const absent = resolveDeliverableLoadResult(
    { success: true, data: { result: null } },
    'result',
  )
  const ready = resolveDeliverableLoadResult(
    { success: true, data: { result: { score: 81 } } },
    'result',
  )

  assert.equal(absent.status, 'idle')
  assert.equal(ready.status, 'ready')
  assert.deepEqual(ready.deliverable, { score: 81 })
  assert.equal(
    shouldGenerateDeliverable({
      attempted: false,
      deliverable: absent.deliverable,
      isComplete: true,
      status: absent.status,
    }),
    true,
  )
  assert.equal(
    shouldGenerateDeliverable({
      attempted: false,
      deliverable: ready.deliverable,
      isComplete: true,
      status: ready.status,
    }),
    false,
  )
  assert.match(hookSource, /status: 'loading'/)
  assert.match(hookSource, /generationEligibleRevisionRef\.current = outcome\.status === 'idle'/)
})

test('a remount rejects a deliverable generated before the latest dedicated save', () => {
  const stale = resolveDeliverableLoadResult(
    {
      success: true,
      data: {
        generated_at: '2026-07-30T10:00:00.000000',
        result: { decision: 'OLD_RESULT' },
      },
    },
    'result',
    {
      success: true,
      data: { updated_at: '2026-07-30T10:01:00.000000' },
    },
  )
  const current = resolveDeliverableLoadResult(
    {
      success: true,
      data: {
        generated_at: '2026-07-30T10:02:00.000000',
        result: { decision: 'LATEST_RESULT' },
      },
    },
    'result',
    {
      success: true,
      data: { updated_at: '2026-07-30T10:01:00.000000' },
    },
  )
  const nestedCurrent = resolveDeliverableLoadResult(
    {
      success: true,
      data: {
        report: {
          decision: 'LATEST_REPORT',
          generated_at: '2026-07-30T10:02:00.000000',
        },
      },
    },
    'report',
    {
      success: true,
      data: { updated_at: '2026-07-30T10:01:00.000000' },
    },
  )

  assert.deepEqual(stale, { status: 'idle', deliverable: null, error: null })
  assert.deepEqual(current, {
    status: 'ready',
    deliverable: { decision: 'LATEST_RESULT' },
    error: null,
  })
  assert.equal(nestedCurrent.status, 'ready')
  assert.equal(nestedCurrent.deliverable.decision, 'LATEST_REPORT')
  assert.match(
    hookSource,
    /Promise\.all\(\[\s*apiService\.get\(resultEndpoint\),\s*apiService\.get\(dataEndpoint\),\s*\]\)/,
  )
  assert.match(
    hookSource,
    /resolveDeliverableLoadResult\(res, resultKey, phaseDataResult\)/,
  )
})

test('freshness verification failure cannot authorize a loaded deliverable', () => {
  assert.deepEqual(
    resolveDeliverableLoadResult(
      {
        success: true,
        data: {
          report: {
            generated_at: '2026-07-30T10:02:00.000000',
            decision: 'SCALE',
          },
        },
      },
      'report',
      { success: false, error: 'phase data unavailable' },
    ),
    {
      status: 'error',
      deliverable: null,
      error: 'phase data unavailable',
    },
  )
})

test('retry re-runs the GET and unmount flushes pending dedicated answers', () => {
  assert.match(hookSource, /setLoadAttempt\(current => current \+ 1\)/)
  assert.match(hookSource, /apiService\.get\(resultEndpoint\)/)
  assert.match(
    hookSource,
    /const ownerSession = \{\s*token: sessionToken,\s*generation: sessionGeneration,\s*\}[\s\S]*const ownerPendingValues = saveChannel\.pendingValues[\s\S]*if \(Object\.keys\(ownerPendingValues\)\.length > 0\) \{\s*void flush\(ownerSession\)/,
  )
  assert.match(
    hookSource,
    /queueSessionValue\([\s\S]*ownerSession,\s*apiService\.captureSession\(\),\s*\)/,
  )
  assert.match(hookSource, /responseRevisionRef\.current = nextRevision/)
  assert.match(hookSource, /deliverableRevision: null/)
  assert.match(hookSource, /runRevisionBoundGeneration\(\{/)
  assert.match(hookSource, /const syncResult = await flush\(loadSession\)/)
  assert.match(hookSource, /isPhaseDeliverableDirty\(saveChannel\)/)
  assert.match(hookSource, /enqueuePhaseDeliverableGeneration\(saveChannel/)
  assert.match(
    hookSource,
    /deliverableRevision === responseRevision[\s\S]*canUseDeliverable\(deliverable\)[\s\S]*\? deliverable : null/,
  )
})

test('phase advancement requires a usable, authoritative deliverable', () => {
  assert.equal(
    canAdvanceWithDeliverable({
      status: 'ready',
      deliverable: { decision: 'PROCEED' },
    }),
    true,
  )
  for (const status of ['idle', 'loading', 'generating', 'error']) {
    assert.equal(
      canAdvanceWithDeliverable({
        status,
        deliverable: status === 'error' ? null : { decision: 'PROCEED' },
      }),
      false,
    )
  }
  assert.equal(
    canAdvanceWithDeliverable({ status: 'ready', deliverable: null }),
    false,
  )
  for (const saveStatus of ['saving', 'error']) {
    assert.equal(
      canAdvanceWithDeliverable({
        status: 'ready',
        deliverable: { decision: 'PROCEED' },
        saveState: { status: saveStatus },
      }),
      false,
    )
  }
})

test('phase 4 saves questionnaire answers and generates its canonical blueprint before advancing', () => {
  assert.match(hookSource, /buildSavePayload\(batch\.responses\)/)
  assert.match(phase4Source, /dataEndpoint: '\/v1\/phase4\/pillars'/)
  assert.match(phase4Source, /submitEndpoint: '\/v1\/phase4\/submit'/)
  assert.match(phase4Source, /resultEndpoint: '\/v1\/phase4\/blueprint'/)
  assert.match(phase4Source, /syncResponse\(questionId, answer\)/)
  assert.match(phase4Source, /if \(!canAdvance\) return/)
  assert.match(phase4Source, /await flushDedicatedSave\(\)/)
  assert.match(
    phase4Source,
    /canUseDeliverable: blueprint => blueprint\?\.ready_for_concept_testing === true/,
  )
})
