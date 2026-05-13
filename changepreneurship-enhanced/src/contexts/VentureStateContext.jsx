/**
 * VentureStateContext — Sprint E5
 * ================================
 * Single source of truth for the complete venture state in the frontend.
 *
 * Replaces all local phase-gate computations, assessmentData-based locking,
 * and static fallback text that guesses at backend state.
 *
 * Usage:
 *   const { phaseGates, blockers, nextAction, refresh } = useVentureState()
 *
 * Provider placement: wraps AuthenticatedLayout in App.jsx — so every
 * authenticated page has access to the same live venture state.
 *
 * Refresh triggers:
 *   - mount (initial fetch)
 *   - window focus (stale-while-revalidate)
 *   - explicit refresh() call from any component after a mutation
 */
import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react'
import apiService from '../services/api'

const VentureStateContext = createContext(null)

export function VentureStateProvider({ children }) {
  const [ventureState, setVentureState] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const fetchingRef = useRef(false)
  const hasFetchedRef = useRef(false)

  const fetchState = useCallback(async (force = false) => {
    if (fetchingRef.current) return
    fetchingRef.current = true
    setIsLoading(true)
    try {
      let resp
      if (force) {
        resp = await apiService.request('/v1/venture/state/refresh', { method: 'POST' })
      } else {
        resp = await apiService.get('/v1/venture/state')
      }
      if (resp.success) {
        // Endpoint returns { venture_state: {...} }
        const data = resp.data?.venture_state ?? resp.data
        setVentureState(data)
        hasFetchedRef.current = true
      }
    } catch (_) {
      // swallow — context is best-effort; components have fallbacks
    }
    fetchingRef.current = false
    setIsLoading(false)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Initial fetch on mount.
  // Force recompute so legacy/cached gate snapshots self-heal after canonical
  // artifact syncs, instead of keeping a user locked behind stale state.
  useEffect(() => {
    fetchState(true)
  }, [fetchState])

  // Refresh on window focus (stale-while-revalidate pattern)
  useEffect(() => {
    const onFocus = () => {
      if (hasFetchedRef.current) fetchState(false)
    }
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [fetchState])

  // Refresh when any phase completes (custom event bridge — AssessmentContext is outside VentureStateProvider)
  useEffect(() => {
    const onPhaseComplete = () => { if (hasFetchedRef.current) fetchState(true) }
    window.addEventListener('cp:phase-complete', onPhaseComplete)
    return () => window.removeEventListener('cp:phase-complete', onPhaseComplete)
  }, [fetchState])

  // Refresh when evidence is added from any page (Area 2 bridge)
  useEffect(() => {
    const onEvidenceAdded = () => { if (hasFetchedRef.current) fetchState(true) }
    window.addEventListener('cp:evidence-added', onEvidenceAdded)
    return () => window.removeEventListener('cp:evidence-added', onEvidenceAdded)
  }, [fetchState])

  const refresh = useCallback(() => fetchState(true), [fetchState])

  // Derived convenience values — empty/null safe
  const phaseGates      = ventureState?.phase_gates        ?? {}
  const blockers        = ventureState?.blockers            ?? []
  const nextAction      = ventureState?.next_required_action ?? null
  const missingEvidence = ventureState?.missing_evidence    ?? []
  const staleEvidence   = ventureState?.stale_evidence      ?? []
  const deliverables    = ventureState?.deliverables        ?? {}
  const ventureMode     = ventureState?.venture_mode        ?? null
  const currentPhase    = ventureState?.current_phase       ?? null
  const evidenceSummary = ventureState?.evidence_summary    ?? null
  const founderMatrix   = ventureState?.founder_matrix      ?? null
  const notReadyFor     = ventureState?.not_ready_for       ?? []
  // T2/T3: unambiguous completion fields — never mix DRAFT_COMPLETE with validated
  const phaseSummary             = ventureState?.phase_summary             ?? {}
  const sourceVersion            = ventureState?.source_version            ?? null
  const validatedCompletePhases  = ventureState?.validated_complete_phases ?? []
  const draftCompletePhases      = ventureState?.draft_complete_phases     ?? []

  return (
    <VentureStateContext.Provider value={{
      ventureState,
      isLoading,
      refresh,
      phaseGates,
      blockers,
      nextAction,
      missingEvidence,
      staleEvidence,
      evidenceSummary,
      founderMatrix,
      notReadyFor,
      deliverables,
      ventureMode,
      currentPhase,
      // T2/T3: canonical phase completion — use these, not completed_phases
      phaseSummary,
      sourceVersion,
      validatedCompletePhases,
      draftCompletePhases,
      // VSA: convenience helper — true while initial gates fetch is in progress
      gatesLoading: isLoading && Object.keys(phaseGates).length === 0,
    }}>
      {children}
    </VentureStateContext.Provider>
  )
}

/**
 * Hook to consume venture state.
 * Safe to call outside provider — returns empty/null values so components
 * don't crash during SSR or when used outside AuthenticatedLayout.
 */
export function useVentureState() {
  const ctx = useContext(VentureStateContext)
  if (!ctx) {
    return {
      ventureState: null,
      isLoading: false,
      refresh: () => {},
      phaseGates: {},
      blockers: [],
      nextAction: null,
      missingEvidence: [],
      staleEvidence: [],
      evidenceSummary: null,
      founderMatrix: null,
      notReadyFor: [],
      deliverables: {},
      ventureMode: null,
      currentPhase: null,
      // T2/T3 safe defaults
      phaseSummary: {},
      sourceVersion: null,
      validatedCompletePhases: [],
      draftCompletePhases: [],
      gatesLoading: false,
    }
  }
  return ctx
}
