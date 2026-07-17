/**
 * usePhaseDeliverable — shared wiring for phases 5, 6, 7 to the backend's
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

const SYNC_DEBOUNCE_MS = 800

export default function usePhaseDeliverable({ dataEndpoint, submitEndpoint, resultEndpoint, resultKey, isComplete }) {
  const [deliverable, setDeliverable] = useState(null)
  const [status, setStatus] = useState('idle') // idle | loading | generating | ready | error
  const [error, setError] = useState(null)
  const attemptedSubmit = useRef(false)
  const debounceTimer = useRef(null)
  const pendingValues = useRef({}) // questionId -> value not yet PATCHed

  const flush = useCallback(() => {
    if (debounceTimer.current) {
      clearTimeout(debounceTimer.current)
      debounceTimer.current = null
    }
    const toSend = pendingValues.current
    if (Object.keys(toSend).length === 0) return Promise.resolve()
    pendingValues.current = {}
    return apiService.patch(dataEndpoint, { responses: toSend }).catch(() => {
      // Best-effort: the generic AssessmentContext save already persisted the answer.
    })
  }, [dataEndpoint])

  // Debounced per keystroke: textareas fire this on every character, but the
  // PATCH endpoints are rate-limited (120/hour) — batch and send once the user
  // pauses, instead of one request per character.
  const syncResponse = useCallback((questionId, value) => {
    pendingValues.current[questionId] = value
    if (debounceTimer.current) clearTimeout(debounceTimer.current)
    debounceTimer.current = setTimeout(flush, SYNC_DEBOUNCE_MS)
  }, [flush])

  useEffect(() => () => { if (debounceTimer.current) clearTimeout(debounceTimer.current) }, [])

  // Load any deliverable already generated for this user (e.g. on return visit).
  useEffect(() => {
    let cancelled = false
    setStatus('loading')
    apiService.get(resultEndpoint).then((res) => {
      if (cancelled) return
      const payload = res.success ? (res.data?.[resultKey] ?? null) : null
      if (payload && Object.keys(payload).length > 0) {
        setDeliverable(payload)
        setStatus('ready')
      } else {
        setStatus('idle')
      }
    }).catch(() => {
      if (!cancelled) setStatus('idle')
    })
    return () => { cancelled = true }
  }, [resultEndpoint, resultKey])

  // Once every section is answered, flush any pending edits then generate the
  // real deliverable exactly once — flushing first avoids submitting against
  // stale data if the user finished typing right before the last section ended.
  useEffect(() => {
    if (!isComplete || deliverable || attemptedSubmit.current) return
    if (status === 'loading' || status === 'generating') return
    attemptedSubmit.current = true
    setStatus('generating')
    flush().then(() => apiService.post(submitEndpoint)).then((res) => {
      if (res.success) {
        const payload = res.data?.[resultKey] ?? res.data ?? null
        setDeliverable(payload)
        setStatus('ready')
      } else {
        setError(res.error || 'Could not generate result yet.')
        setStatus('error')
      }
    }).catch((err) => {
      setError(err?.message || 'Could not generate result yet.')
      setStatus('error')
    })
  }, [isComplete, deliverable, status, submitEndpoint, resultKey, flush])

  const retry = useCallback(() => {
    attemptedSubmit.current = false
    setError(null)
    setStatus('idle')
  }, [])

  return { deliverable, status, error, syncResponse, retry }
}
