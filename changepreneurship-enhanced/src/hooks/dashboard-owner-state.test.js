import assert from 'node:assert/strict'
import test from 'node:test'

import {
  createDashboardState,
  dashboardOwnerKey,
  maskDashboardStateForOwner,
} from './dashboardOwnerState.js'

test('a replacement owner synchronously masks loaded dashboard data and export readiness', () => {
  const ownerA = dashboardOwnerKey({
    isAuthenticated: true,
    sessionGeneration: 7,
    userId: 'founder-a',
  })
  const ownerB = dashboardOwnerKey({
    isAuthenticated: true,
    sessionGeneration: 8,
    userId: 'founder-b',
  })
  const loadedForA = createDashboardState({
    data: {
      metrics: { private_score: 91 },
      profile: { private_name: 'Founder A' },
      responses: null,
      insights: null,
      progressHistory: null,
    },
    dataOwnerKey: ownerA,
    hasLoaded: true,
    loading: false,
  })

  const visibleToB = maskDashboardStateForOwner(loadedForA, ownerB)

  assert.equal(visibleToB.data.metrics, null)
  assert.equal(visibleToB.data.profile, null)
  assert.equal(visibleToB.hasLoaded, false)
  assert.equal(visibleToB.loading, true)
  assert.deepEqual(visibleToB.failedSources, [])
  assert.deepEqual(visibleToB.sourceStatus, {})
  assert.equal(visibleToB.error, null)
})

test('a hanging replacement-owner source never unmasks the previous owner snapshot', async () => {
  const ownerA = 'founder-a:2'
  const ownerB = 'founder-b:3'
  const loadedForA = createDashboardState({
    data: {
      metrics: { private_score: 88 },
      profile: null,
      responses: null,
      insights: null,
      progressHistory: null,
    },
    dataOwnerKey: ownerA,
    hasLoaded: true,
  })
  const hangingBSource = new Promise(() => {})

  const visibleBeforeBSettles = await Promise.race([
    hangingBSource,
    Promise.resolve(maskDashboardStateForOwner(loadedForA, ownerB)),
  ])

  assert.equal(visibleBeforeBSettles.data.metrics, null)
  assert.equal(visibleBeforeBSettles.hasLoaded, false)
  assert.equal(visibleBeforeBSettles.loading, true)
})
