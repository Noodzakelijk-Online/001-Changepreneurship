/**
 * usePhaseDeliverable — shared wiring for phases 4, 5, 6, 7 to the backend's
 * dedicated per-phase endpoints (ConceptTestResult / VentureEnvironment / PrototypeTestResult).
 *
 * Each of those phases needs the same three moves:
 *  1. Sync every answered question into the phase's own data table (PATCH ".../<data-endpoint>")
 *     so the dedicated backend service (not just the generic AssessmentResponse table) has the data.
 *  2. Once all sections are answered, generate the real deliverable (POST ".../submit").
 *  3. On mount, load any deliverable already generated (GET ".../<result-endpoint>") so returning
 *     users see their result instead of re-triggering generation.
 */
import { useState, useEffect, useRef, useCallback } from 'react'
import apiService from '../services/api'
import { mergePhaseSaveStates } from './phaseDeliverableSaveState.js'
import {
  canAdvanceWithDeliverable,
  hasDeliverablePayload,
  resolveDeliverableLoadResult,
  shouldGenerateDeliverable,
} from './phaseDeliverableLifecycle.js'
import {
  clearSessionBatch,
  collectCurrentSessionBatch,
  isSameSession,
  queueSessionValue,
} from './phaseDeliverableSessionState.js'
import {
  phaseRetryResultsSucceeded,
  runRevisionBoundGeneration,
} from './phaseDeliverableRevision.js'
import {
  clearPhaseDeliverableDirty,
  enqueuePhaseDeliverableGeneration,
  enqueuePhaseDeliverableSave,
  isPhaseDeliverableDirty,
  markPhaseDeliverableDirty,
  phaseDeliverableSaveChannelRegistry,
  publishPhaseDeliverableSaveState,
  subscribeToPhaseDeliverableSaveState,
} from './phaseDeliverableSaveChannel.js'

const SYNC_DEBOUNCE_MS = 800
const buildDefaultSavePayload = responses => ({ responses })
const acceptAnyDeliverable = deliverable => hasDeliverablePayload(deliverable)

export default function usePhaseDeliverable({
  dataEndpoint,
  submitEndpoint,
  resultEndpoint,
  resultKey,
  isComplete,
  baseSaveState,
  retryBaseSave,
  buildSavePayload = buildDefaultSavePayload,
  canUseDeliverable = acceptAnyDeliverable,
}) {
  const capturedSession = apiService.captureSession()
  const sessionGeneration = capturedSession.generation
  const sessionToken = capturedSession.token
  const saveChannel = phaseDeliverableSaveChannelRegistry.getChannel({
    dataEndpoint,
    sessionGeneration,
  })
  const [resultState, setResultState] = useState(() => ({
    deliverable: null,
    deliverableRevision: null,
    error: null,
    ownerGeneration: sessionGeneration,
    status: 'loading',
  }))
  const [syncSaveState, setSyncSaveState] = useState(saveChannel.state)
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [responseRevision, setResponseRevision] = useState(0)
  const attemptedSubmit = useRef(false)
  const debounceTimer = useRef(null)
  const mountedRef = useRef(true)
  const responseRevisionRef = useRef(0)
  const deliverableRevisionRef = useRef(null)
  const generationEligibleRevisionRef = useRef(null)
  const resultStateIsCurrent = resultState.ownerGeneration === sessionGeneration
  const deliverable = resultStateIsCurrent ? resultState.deliverable : null
  const deliverableRevision = resultStateIsCurrent
    ? resultState.deliverableRevision
    : null
  const error = resultStateIsCurrent ? resultState.error : null
  const status = resultStateIsCurrent ? resultState.status : 'loading'

  const flush = useCallback((expectedSession = {
    token: sessionToken,
    generation: sessionGeneration,
  }) => {
    if (debounceTimer.current) {
      clearTimeout(debounceTimer.current)
      debounceTimer.current = null
    }
    return enqueuePhaseDeliverableSave(saveChannel, async (signal) => {
        const currentSession = apiService.captureSession()
        const batch = collectCurrentSessionBatch(saveChannel.pendingValues, currentSession)
        if (expectedSession && !isSameSession(expectedSession, currentSession)) {
          return { success: false, stale: true }
        }
        if (Object.keys(batch.responses).length === 0) {
          if (batch.discardedStaleValues) {
            publishPhaseDeliverableSaveState(saveChannel, { status: 'idle' })
          }
          return {
            success: !batch.discardedStaleValues,
            stale: batch.discardedStaleValues,
          }
        }
        if (!apiService.isSessionCurrent(batch.session)) {
          clearSessionBatch(saveChannel.pendingValues, batch)
          return { success: false, stale: true }
        }

        publishPhaseDeliverableSaveState(saveChannel, { status: 'saving' })
        let result
        try {
          result = await apiService.patch(
            dataEndpoint,
            buildSavePayload(batch.responses),
            { signal },
          )
        } catch (requestError) {
          result = { success: false, error: requestError?.message }
        }
        if (!apiService.isSessionCurrent(batch.session)) {
          clearSessionBatch(saveChannel.pendingValues, batch)
          return { success: false, stale: true }
        }
        if (!result.success) {
          const syncError = result.error || 'The phase-specific record is not saved yet.'
          publishPhaseDeliverableSaveState(
            saveChannel,
            { status: 'error', error: syncError },
          )
          return { success: false, error: syncError }
        }

        clearSessionBatch(saveChannel.pendingValues, batch)
        publishPhaseDeliverableSaveState(saveChannel, {
          status: Object.keys(saveChannel.pendingValues).length ? 'saving' : 'saved',
        })
        return { success: true }
      })
  }, [
    buildSavePayload,
    dataEndpoint,
    saveChannel,
    sessionGeneration,
    sessionToken,
  ])

  // Debounced per keystroke: textareas fire this on every character, but the
  // PATCH endpoints are rate-limited (120/hour) — batch and send once the user
  // pauses, instead of one request per character.
  const syncResponse = useCallback((questionId, value) => {
    const ownerSession = {
      token: sessionToken,
      generation: sessionGeneration,
    }
    const queued = queueSessionValue(
      saveChannel.pendingValues,
      questionId,
      value,
      ownerSession,
      apiService.captureSession(),
    )
    if (!queued) return { success: false, stale: true }
    markPhaseDeliverableDirty(saveChannel)
    const nextRevision = responseRevisionRef.current + 1
    responseRevisionRef.current = nextRevision
    deliverableRevisionRef.current = null
    generationEligibleRevisionRef.current = null
    attemptedSubmit.current = false
    setResponseRevision(nextRevision)
    setResultState({
      deliverable: null,
      deliverableRevision: null,
      error: null,
      ownerGeneration: sessionGeneration,
      status: 'generating',
    })
    publishPhaseDeliverableSaveState(saveChannel, { status: 'saving' })
    if (debounceTimer.current) clearTimeout(debounceTimer.current)
    debounceTimer.current = setTimeout(() => {
      void flush(ownerSession).then((syncResult) => {
        if (
          !mountedRef.current
          || !apiService.isSessionCurrent(ownerSession)
          || responseRevisionRef.current !== nextRevision
        ) return
        if (!syncResult.success) {
          setResultState({
            deliverable: null,
            deliverableRevision: null,
            error: syncResult.error || 'The latest answers are not saved yet.',
            ownerGeneration: sessionGeneration,
            status: 'error',
          })
          return
        }
        generationEligibleRevisionRef.current = nextRevision
        attemptedSubmit.current = false
        setResultState({
          deliverable: null,
          deliverableRevision: null,
          error: null,
          ownerGeneration: sessionGeneration,
          status: 'idle',
        })
      })
    }, SYNC_DEBOUNCE_MS)
    return { success: true }
  }, [flush, saveChannel, sessionGeneration, sessionToken])

  useEffect(
    () => subscribeToPhaseDeliverableSaveState(saveChannel, setSyncSaveState),
    [saveChannel],
  )

  useEffect(() => {
    mountedRef.current = true
    responseRevisionRef.current = 0
    deliverableRevisionRef.current = null
    generationEligibleRevisionRef.current = null
    attemptedSubmit.current = false
    setResponseRevision(0)
    const ownerSession = {
      token: sessionToken,
      generation: sessionGeneration,
    }
    const ownerPendingValues = saveChannel.pendingValues
    return () => {
      mountedRef.current = false
      if (debounceTimer.current) {
        clearTimeout(debounceTimer.current)
        debounceTimer.current = null
      }
      if (Object.keys(ownerPendingValues).length > 0) {
        void flush(ownerSession)
      }
    }
  }, [flush, saveChannel, sessionGeneration, sessionToken])

  // Load any deliverable already generated for this user (e.g. on return visit).
  useEffect(() => {
    let cancelled = false
    const loadSession = {
      token: sessionToken,
      generation: sessionGeneration,
    }
    const loadRevision = responseRevisionRef.current
    if (!apiService.isSessionCurrent(loadSession)) {
      return () => { cancelled = true }
    }
    attemptedSubmit.current = false
    deliverableRevisionRef.current = null
    generationEligibleRevisionRef.current = null
    setResultState({
      deliverable: null,
      deliverableRevision: null,
      error: null,
      ownerGeneration: sessionGeneration,
      status: 'loading',
    })
    const loadIsCurrent = () => (
      !cancelled
      && apiService.isSessionCurrent(loadSession)
      && responseRevisionRef.current === loadRevision
    )
    const commitOutcome = (outcome) => {
      deliverableRevisionRef.current = outcome.deliverable ? loadRevision : null
      generationEligibleRevisionRef.current = outcome.status === 'idle'
        ? loadRevision
        : null
      setResultState({
        deliverable: outcome.deliverable,
        deliverableRevision: outcome.deliverable ? loadRevision : null,
        error: outcome.error,
        ownerGeneration: sessionGeneration,
        status: outcome.status,
      })
    }
    const load = async () => {
      try {
        const syncResult = await flush(loadSession)
        if (!loadIsCurrent()) return
        if (!syncResult.success) {
          commitOutcome({
            deliverable: null,
            error: syncResult.error || 'The latest answers are not saved yet.',
            status: 'error',
          })
          return
        }
        if (isPhaseDeliverableDirty(saveChannel)) {
          commitOutcome({ deliverable: null, error: null, status: 'idle' })
          return
        }

        const [res, phaseDataResult] = await Promise.all([
          apiService.get(resultEndpoint),
          apiService.get(dataEndpoint),
        ])
        if (!loadIsCurrent()) return
        commitOutcome(resolveDeliverableLoadResult(res, resultKey, phaseDataResult))
      } catch (requestError) {
        if (!loadIsCurrent()) return
        commitOutcome(resolveDeliverableLoadResult(
          { success: false, error: requestError?.message },
          resultKey,
        ))
      }
    }
    void load()
    return () => { cancelled = true }
  }, [
    dataEndpoint,
    flush,
    loadAttempt,
    resultEndpoint,
    resultKey,
    saveChannel,
    sessionGeneration,
    sessionToken,
  ])

  // Once every section is answered, flush any pending edits then generate the
  // real deliverable exactly once — flushing first avoids submitting against
  // stale data if the user finished typing right before the last section ended.
  useEffect(() => {
    if (!shouldGenerateDeliverable({
      attempted: attemptedSubmit.current,
      deliverable,
      isComplete,
      status,
    })) return
    const generationRevision = responseRevisionRef.current
    if (generationEligibleRevisionRef.current !== generationRevision) return
    const generationSession = {
      token: sessionToken,
      generation: sessionGeneration,
    }
    if (!apiService.isSessionCurrent(generationSession)) return
    const generationDirtyVersion = saveChannel.dirtyVersion
    attemptedSubmit.current = true
    generationEligibleRevisionRef.current = null
    setResultState({
      deliverable: null,
      deliverableRevision: null,
      error: null,
      ownerGeneration: sessionGeneration,
      status: 'generating',
    })
    void runRevisionBoundGeneration({
      expectedRevision: generationRevision,
      flush: () => flush(generationSession),
      getCurrentRevision: () => responseRevisionRef.current,
      isCurrent: () => (
        mountedRef.current
        && apiService.isSessionCurrent(generationSession)
      ),
      submit: () => enqueuePhaseDeliverableGeneration(saveChannel, (signal) => {
        if (
          !mountedRef.current
          || !apiService.isSessionCurrent(generationSession)
          || responseRevisionRef.current !== generationRevision
        ) {
          return { success: false, stale: true }
        }
        return apiService.post(submitEndpoint, undefined, { signal })
      }),
    }).then((outcome) => {
      if (outcome.stale) return
      if (!outcome.success) {
        setResultState({
          deliverable: null,
          deliverableRevision: null,
          error: outcome.error || 'Could not generate result yet.',
          ownerGeneration: sessionGeneration,
          status: 'error',
        })
        return
      }
      const payload = outcome.result.data?.[resultKey]
        ?? outcome.result.data
        ?? null
      if (hasDeliverablePayload(payload)) {
        if (!clearPhaseDeliverableDirty(saveChannel, generationDirtyVersion)) return
        deliverableRevisionRef.current = generationRevision
        setResultState({
          deliverable: payload,
          deliverableRevision: generationRevision,
          error: null,
          ownerGeneration: sessionGeneration,
          status: 'ready',
        })
      } else {
        setResultState({
          deliverable: null,
          deliverableRevision: null,
          error: 'The result service returned no usable result.',
          ownerGeneration: sessionGeneration,
          status: 'error',
        })
      }
    })
  }, [
    isComplete,
    deliverable,
    status,
    submitEndpoint,
    resultKey,
    flush,
    responseRevision,
    saveChannel,
    sessionGeneration,
    sessionToken,
  ])

  const retry = useCallback(() => {
    const retryRevision = responseRevisionRef.current
    attemptedSubmit.current = false
    if (
      retryRevision > 0
      && deliverableRevisionRef.current !== retryRevision
    ) {
      generationEligibleRevisionRef.current = retryRevision
      setResultState({
        deliverable: null,
        deliverableRevision: null,
        error: null,
        ownerGeneration: sessionGeneration,
        status: 'idle',
      })
      return
    }
    generationEligibleRevisionRef.current = null
    setResultState({
      deliverable: null,
      deliverableRevision: null,
      error: null,
      ownerGeneration: sessionGeneration,
      status: 'loading',
    })
    setLoadAttempt(current => current + 1)
  }, [sessionGeneration])

  const retrySave = useCallback(async () => {
    const retryRevision = responseRevisionRef.current
    const retrySession = {
      token: sessionToken,
      generation: sessionGeneration,
    }
    if (!apiService.isSessionCurrent(retrySession)) return []
    const retries = []
    if (baseSaveState?.status === 'error' && retryBaseSave) {
      retries.push(retryBaseSave())
    }
    if (syncSaveState.status === 'error') retries.push(flush(retrySession))
    if (!retries.length) return []

    let results
    try {
      results = await Promise.all(retries)
    } catch (retryError) {
      if (
        mountedRef.current
        && apiService.isSessionCurrent(retrySession)
        && responseRevisionRef.current === retryRevision
      ) {
        setResultState({
          deliverable: null,
          deliverableRevision: null,
          error: retryError?.message || 'The latest answers are not saved yet.',
          ownerGeneration: sessionGeneration,
          status: 'error',
        })
      }
      return [{ success: false, error: retryError }]
    }
    if (
      mountedRef.current
      && apiService.isSessionCurrent(retrySession)
      && responseRevisionRef.current === retryRevision
      && deliverableRevisionRef.current !== retryRevision
      && phaseRetryResultsSucceeded(results)
    ) {
      generationEligibleRevisionRef.current = retryRevision
      attemptedSubmit.current = false
      setResultState({
        deliverable: null,
        deliverableRevision: null,
        error: null,
        ownerGeneration: sessionGeneration,
        status: 'idle',
      })
    }
    return results
  }, [
    baseSaveState?.status,
    flush,
    retryBaseSave,
    sessionGeneration,
    sessionToken,
    syncSaveState.status,
  ])

  const saveState = mergePhaseSaveStates(baseSaveState, syncSaveState)

  return {
    canAdvance: canAdvanceWithDeliverable({
      deliverable: (
        deliverableRevision === responseRevision
        && canUseDeliverable(deliverable)
      ) ? deliverable : null,
      saveState,
      status,
    }),
    deliverable,
    status,
    error,
    syncResponse,
    retry,
    flush,
    saveState,
    retrySave,
  }
}
