export function createEmptyDashboardData() {
  return {
    metrics: null,
    profile: null,
    responses: null,
    insights: null,
    progressHistory: null,
  }
}

export function createDashboardState({
  data = createEmptyDashboardData(),
  dataOwnerKey = null,
  error = null,
  failedSources = [],
  hasLoaded = false,
  loading = false,
  sourceStatus = {},
} = {}) {
  return {
    data,
    dataOwnerKey,
    error,
    failedSources,
    hasLoaded,
    loading,
    sourceStatus,
  }
}

export function dashboardOwnerKey({
  isAuthenticated,
  sessionGeneration,
  userId,
}) {
  if (!isAuthenticated || userId === null || userId === undefined) return null
  if (!Number.isInteger(sessionGeneration)) return null
  return `${String(userId)}:${sessionGeneration}`
}

export function maskDashboardStateForOwner(state, activeOwnerKey) {
  if (activeOwnerKey && state?.dataOwnerKey === activeOwnerKey) return state
  return createDashboardState({ loading: Boolean(activeOwnerKey) })
}
