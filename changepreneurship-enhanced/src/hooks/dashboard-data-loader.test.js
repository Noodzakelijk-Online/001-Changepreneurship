import assert from 'node:assert/strict'
import test from 'node:test'

import {
  dashboardApiUrl,
  dashboardSourceCount,
  isCurrentDashboardRequest,
  loadDashboardData,
} from './dashboardDataLoader.js'

const payloadByPath = {
  '/api/analytics/dashboard/overview': { data: { overall_progress: 42 } },
  '/api/analytics/dashboard/entrepreneur-profile': { data: { success_probability: 64 } },
  '/api/assessment/responses/user/user%2F1': { responses: [{ id: 1 }], by_phase: {} },
  '/api/dashboard/executive-summary': { data: { overall_score: 71 } },
  '/api/analytics/dashboard/progress-history': { data: [{ progress: 42 }] },
}

function response(payload, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    async json() {
      return payload
    },
  }
}

function fetchWithFailures(failures = {}) {
  return async (path) => {
    const failure = failures[path]
    if (failure === 'network') throw new TypeError('private network detail')
    if (failure) return response({ error: 'private server detail' }, failure)
    return response(payloadByPath[path])
  }
}

test('loads every dashboard source and encodes the user id', async () => {
  const result = await loadDashboardData({
    fetchImpl: fetchWithFailures(),
    headers: { Authorization: 'Bearer redacted' },
    userId: 'user/1',
  })

  assert.equal(result.failedSources.length, 0)
  assert.equal(Object.keys(result.sourceStatus).length, dashboardSourceCount)
  assert.equal(result.data.metrics.overall_progress, 42)
  assert.equal(result.data.profile.success_probability, 64)
  assert.deepEqual(result.data.responses.responses, [{ id: 1 }])
  assert.equal(result.data.insights.overall_score, 71)
  assert.deepEqual(result.data.progressHistory, [{ progress: 42 }])
})

for (const status of [401, 403, 429, 500]) {
  test(`preserves successful dashboard data when one source returns ${status}`, async () => {
    const path = '/api/analytics/dashboard/overview'
    const result = await loadDashboardData({
      fetchImpl: fetchWithFailures({ [path]: status }),
      headers: {},
      userId: 'user/1',
    })

    assert.equal(result.failedSources.length, 1)
    assert.deepEqual(result.failedSources[0], {
      key: 'metrics',
      label: 'Dashboard overview',
      kind: 'http',
      status,
    })
    assert.equal(result.data.metrics, null)
    assert.equal(result.data.profile.success_probability, 64)
    assert.equal(result.sourceStatus.metrics.state, 'failed')
    assert.equal(result.sourceStatus.profile.state, 'success')
    assert.equal(result.hasUnauthorizedFailure, status === 401)
  })
}

test('uses the configured split-origin API base for every dashboard source', async () => {
  const requestedUrls = []
  const apiBaseUrl = 'https://api.example.test/platform/api/'
  const fetchImpl = async (url) => {
    requestedUrls.push(url)
    const relativePath = url.replace('https://api.example.test/platform', '')
    return response(payloadByPath[relativePath])
  }

  const result = await loadDashboardData({
    apiBaseUrl,
    fetchImpl,
    headers: {},
    userId: 'user/1',
  })

  assert.equal(result.failedSources.length, 0)
  assert.equal(requestedUrls.length, dashboardSourceCount)
  assert.equal(
    requestedUrls[0],
    'https://api.example.test/platform/api/analytics/dashboard/overview',
  )
  assert.equal(
    dashboardApiUrl('/custom/api/', '/dashboard/executive-summary'),
    '/custom/api/dashboard/executive-summary',
  )
})

test('reports network rejection without exposing the rejected error text', async () => {
  const path = '/api/dashboard/executive-summary'
  const result = await loadDashboardData({
    fetchImpl: fetchWithFailures({ [path]: 'network' }),
    headers: {},
    userId: 'user/1',
  })

  assert.deepEqual(result.failedSources[0], {
    key: 'insights',
    label: 'Executive summary',
    kind: 'network',
    status: null,
  })
  assert.equal(JSON.stringify(result).includes('private network detail'), false)
})

test('keeps mixed partial successes explicit and non-empty', async () => {
  const result = await loadDashboardData({
    fetchImpl: fetchWithFailures({
      '/api/analytics/dashboard/entrepreneur-profile': 403,
      '/api/analytics/dashboard/progress-history': 'network',
    }),
    headers: {},
    userId: 'user/1',
  })

  assert.deepEqual(result.failedSources.map(({ key }) => key), ['profile', 'progressHistory'])
  assert.equal(result.data.profile, null)
  assert.equal(result.data.progressHistory, null)
  assert.equal(result.data.metrics.overall_progress, 42)
  assert.deepEqual(result.data.responses.responses, [{ id: 1 }])
  assert.equal(result.data.insights.overall_score, 71)
})

test('a retry replaces source failures with complete successful state', async () => {
  let fail = true
  const fetchImpl = async (path) => {
    if (fail && path === '/api/analytics/dashboard/overview') {
      return response({ error: 'temporary' }, 500)
    }
    return response(payloadByPath[path])
  }

  const first = await loadDashboardData({ fetchImpl, headers: {}, userId: 'user/1' })
  assert.equal(first.failedSources.length, 1)

  fail = false
  const retried = await loadDashboardData({ fetchImpl, headers: {}, userId: 'user/1' })
  assert.equal(retried.failedSources.length, 0)
  assert.equal(retried.data.metrics.overall_progress, 42)
})

test('request guard rejects stale generations and cross-user results', () => {
  const request = { generation: 4, userId: 'user-a' }

  assert.equal(isCurrentDashboardRequest(request, 4, 'user-a'), true)
  assert.equal(isCurrentDashboardRequest(request, 5, 'user-a'), false)
  assert.equal(isCurrentDashboardRequest(request, 4, 'user-b'), false)
  assert.equal(isCurrentDashboardRequest(request, 5, 'user-b'), false)
})
