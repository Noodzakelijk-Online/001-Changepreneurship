import { useState, useEffect, useCallback, useLayoutEffect, useRef } from 'react'
import { useAuth } from '../contexts/AuthContext'
import apiService from '../services/api'
import { dashboardSourceCount, isCurrentDashboardRequest, loadDashboardData } from './dashboardDataLoader'
import {
  createDashboardState,
  createEmptyDashboardData,
  dashboardOwnerKey,
  maskDashboardStateForOwner,
} from './dashboardOwnerState.js'

const dashboardCache = new Map()

/**
 * Custom hook for fetching all dashboard data
 * Consolidates multiple API calls into a single hook
 */
export const useDashboardData = () => {
  const { user, isAuthenticated } = useAuth()
  const renderedSession = apiService.captureSession()
  const sessionGeneration = renderedSession.generation
  const sessionToken = renderedSession.token
  const activeUserId = isAuthenticated ? user?.id ?? null : null
  const activeOwnerKey = dashboardOwnerKey({
    isAuthenticated,
    sessionGeneration,
    userId: activeUserId,
  })
  const [dashboardState, setDashboardState] = useState(() => {
    const cached = activeOwnerKey ? dashboardCache.get(activeOwnerKey) : null
    if (cached) {
      return createDashboardState({
        data: cached.data,
        dataOwnerKey: activeOwnerKey,
        error: cached.error,
        failedSources: cached.failedSources,
        hasLoaded: true,
        loading: false,
        sourceStatus: cached.sourceStatus,
      })
    }
    return createDashboardState({ loading: Boolean(activeOwnerKey) })
  })
  const requestGenerationRef = useRef(0)
  const activeUserIdRef = useRef(activeUserId)
  const activeOwnerKeyRef = useRef(activeOwnerKey)

  useLayoutEffect(() => {
    activeUserIdRef.current = activeUserId
    activeOwnerKeyRef.current = activeOwnerKey
    requestGenerationRef.current += 1
  }, [activeOwnerKey, activeUserId])

  const fetchAllData = useCallback(async () => {
    requestGenerationRef.current += 1
    const requestSession = {
      token: sessionToken,
      generation: sessionGeneration,
    }
    const request = {
      generation: requestGenerationRef.current,
      ownerKey: activeOwnerKey,
      userId: activeUserId,
    }
    const requestIsCurrent = () => isCurrentDashboardRequest(
      request,
      requestGenerationRef.current,
      activeUserIdRef.current,
    ) && request.ownerKey === activeOwnerKeyRef.current
      && apiService.isSessionCurrent(requestSession)

    if (!activeOwnerKey) {
      setDashboardState(createDashboardState())
      return
    }
    if (!apiService.isSessionCurrent(requestSession)) {
      return
    }

    setDashboardState(current => {
      if (current.dataOwnerKey === request.ownerKey && current.hasLoaded) {
        return current
      }
      return current.dataOwnerKey === request.ownerKey
        ? { ...current, loading: true }
        : current
    })

    try {
      const result = await loadDashboardData({
        apiBaseUrl: apiService.getApiBaseUrl(),
        headers: apiService.getHeaders(requestSession),
        userId: request.userId,
      })
      if (!requestIsCurrent()) return
      if (result.hasUnauthorizedFailure) {
        apiService.invalidateSession(
          'Your dashboard session is no longer valid.',
          requestSession,
        )
        return
      }
      const newData = result.data
      
      // Normalize phase names from backend to frontend format
      // Backend uses "Self Discovery Assessment", frontend uses "self_discovery"
      const phaseNameToId = {
        'Self Discovery Assessment': 'self_discovery',
        'Idea Discovery Assessment': 'idea_discovery',
        'Market Research': 'market_research',
        'Business Pillars Planning': 'business_pillars',
        'Product Concept Testing': 'product_concept_testing',
        'Business Development': 'business_development',
        'Business Prototype Testing': 'business_prototype_testing',
        // Also support backend by_phase keys without " Assessment" suffix
        'Self Discovery': 'self_discovery',
        'Idea Discovery': 'idea_discovery'
      }

      // Normalize backend by_phase keys to frontend phase IDs
      if (newData.responses?.by_phase) {
        const normalizedByPhase = {}
        Object.entries(newData.responses.by_phase).forEach(([backendPhaseName, responses]) => {
          const frontendPhaseId = phaseNameToId[backendPhaseName] || backendPhaseName.toLowerCase().replace(/\s+/g, '_')
          normalizedByPhase[frontendPhaseId] = responses
        })
        newData.responses = { ...newData.responses, by_phase: normalizedByPhase }
      }

      const finalState = createDashboardState({
        data: newData,
        dataOwnerKey: request.ownerKey,
        error: result.failedSources.length
          ? `${result.failedSources.length} of ${dashboardSourceCount} dashboard sources could not be loaded.`
          : null,
        failedSources: result.failedSources,
        hasLoaded: true,
        loading: false,
        sourceStatus: result.sourceStatus,
      })
      dashboardCache.set(request.ownerKey, finalState)
      setDashboardState(finalState)

    } catch {
      if (!requestIsCurrent()) return
      console.error('Dashboard data fetch failed unexpectedly.')
      setDashboardState(createDashboardState({
        data: createEmptyDashboardData(),
        dataOwnerKey: request.ownerKey,
        error: 'Dashboard data could not be loaded.',
        failedSources: [{
          key: 'dashboard',
          label: 'Dashboard data',
          kind: 'unexpected',
          status: null,
        }],
        hasLoaded: true,
        loading: false,
      }))
    }
  }, [activeOwnerKey, activeUserId, sessionGeneration, sessionToken])

  const refresh = useCallback(() => {
    return fetchAllData()
  }, [fetchAllData])

  useEffect(() => {
    fetchAllData()
    return () => {
      requestGenerationRef.current += 1
    }
  }, [fetchAllData])

  const visibleState = maskDashboardStateForOwner(dashboardState, activeOwnerKey)
  const {
    data,
    error,
    failedSources,
    hasLoaded,
    loading,
    sourceStatus,
  } = visibleState
  const hasData = !!(data.metrics || data.profile || data.responses || data.insights)
  const hasFailedSources = failedSources.length > 0

  return {
    ...data,
    loading,
    error,
    failedSources,
    sourceStatus,
    hasFailedSources,
    isPartial: hasFailedSources && hasData,
    canExport: hasLoaded && !loading && !hasFailedSources,
    refresh,
    hasData
  }
}

export default useDashboardData
