import { useState, useEffect, useCallback } from 'react'
import { useAuth } from '../contexts/AuthContext'
import apiService from '../services/api'

/**
 * Custom hook for fetching all dashboard data
 * Consolidates multiple API calls into a single hook
 */
export const useDashboardData = () => {
  const { user, isAuthenticated } = useAuth()
  const [data, setData] = useState({
    metrics: null,
    profile: null,
    responses: null,
    insights: null,
    progressHistory: null
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const fetchAllData = useCallback(async () => {
    if (!isAuthenticated || !user?.id) {
      setLoading(false)
      return
    }

    try {
      setLoading(true)
      setError(null)

      // Fetch all dashboard data in parallel
      const [metricsRes, profileRes, responsesRes, insightsRes, historyRes] = await Promise.allSettled([
        // Analytics dashboard overview
        fetch('/api/analytics/dashboard/overview', {
          headers: apiService.getHeaders()
        }).then(r => r.ok ? r.json() : null),

        // Entrepreneur profile
        fetch('/api/analytics/dashboard/entrepreneur-profile', {
          headers: apiService.getHeaders()
        }).then(r => r.ok ? r.json() : null),

        // User's assessment responses
        fetch(`/api/assessment/responses/user/${user.id}`, {
          headers: apiService.getHeaders()
        }).then(r => r.ok ? r.json() : null),

        // AI executive summary
        fetch('/api/dashboard/executive-summary', {
          headers: apiService.getHeaders()
        }).then(r => r.ok ? r.json() : null),

        // Progress history
        fetch('/api/analytics/dashboard/progress-history', {
          headers: apiService.getHeaders()
        }).then(r => r.ok ? r.json() : null)
      ])

      const newData = {
        metrics: metricsRes.status === 'fulfilled' ? metricsRes.value?.data : null,
        profile: profileRes.status === 'fulfilled' ? profileRes.value?.data : null,
        responses: responsesRes.status === 'fulfilled' ? responsesRes.value : null,
        insights: insightsRes.status === 'fulfilled' ? insightsRes.value?.data : null,
        progressHistory: historyRes.status === 'fulfilled' ? historyRes.value?.data : null
      }
      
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
        newData.responses.by_phase = normalizedByPhase
      }

      setData(newData)

    } catch (err) {
      console.error('Dashboard data fetch error:', err)
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [isAuthenticated, user?.id])

  const refresh = useCallback(() => {
    fetchAllData()
  }, [fetchAllData])

  useEffect(() => {
    fetchAllData()
  }, [fetchAllData])

  return {
    ...data,
    loading,
    error,
    refresh,
    hasData: !!(data.metrics || data.profile || data.responses || data.insights)
  }
}

export default useDashboardData
