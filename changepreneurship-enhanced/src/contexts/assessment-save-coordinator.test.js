import assert from 'node:assert/strict'
import test from 'node:test'

import { createAssessmentSaveCoordinator } from './assessmentSaveCoordinator.js'

const deferred = () => {
  let resolve
  const promise = new Promise(next => { resolve = next })
  return { promise, resolve }
}

test('owner changes invalidate queued and in-flight saves', async () => {
  const firstSave = deferred()
  const calls = []
  const coordinator = createAssessmentSaveCoordinator()
  coordinator.reset(1)

  const persist = async (request) => {
    calls.push(`${request.ownerId}:${request.answer}`)
    if (request.answer === 'first') return firstSave.promise
    return { success: true }
  }

  const first = coordinator.enqueue(
    { phase: 'self_discovery', key: 'general:q', answer: 'first' },
    persist,
  )
  const staleQueued = coordinator.enqueue(
    { phase: 'self_discovery', key: 'general:q', answer: 'second' },
    persist,
  )
  await new Promise(resolve => setImmediate(resolve))

  coordinator.reset(2)
  const current = coordinator.enqueue(
    { phase: 'self_discovery', key: 'general:q', answer: 'current-user' },
    persist,
  )
  firstSave.resolve({ success: true })

  const [firstResult, staleResult, currentResult] = await Promise.all([first, staleQueued, current])
  assert.equal(firstResult.stale, true)
  assert.equal(staleResult.stale, true)
  assert.equal(currentResult.success, true)
  assert.deepEqual(calls, ['1:first', '2:current-user'])
})

test('a newer edit removes the failed value from retry eligibility', async () => {
  const calls = []
  const coordinator = createAssessmentSaveCoordinator()
  coordinator.reset(1)

  const persist = async (request) => {
    calls.push(request.answer)
    return request.answer === 'old'
      ? { success: false, error: new Error('offline') }
      : { success: true }
  }

  await coordinator.enqueue(
    { phase: 'market_research', key: 'general:q', answer: 'old' },
    persist,
  )
  const newer = coordinator.enqueue(
    { phase: 'market_research', key: 'general:q', answer: 'new' },
    persist,
  )
  const retries = coordinator.retry('market_research', persist)

  await Promise.all([newer, retries])
  assert.deepEqual(calls, ['old', 'new'])
  assert.equal(coordinator.hasOutstanding('market_research'), false)
})

test('a failed latest save remains outstanding until that value is retried successfully', async () => {
  let shouldFail = true
  const coordinator = createAssessmentSaveCoordinator()
  coordinator.reset(1)

  const persist = async () => (
    shouldFail
      ? { success: false, error: new Error('offline') }
      : { success: true }
  )

  await coordinator.enqueue(
    { phase: 'idea_discovery', key: 'general:q', answer: 'latest' },
    persist,
  )
  assert.equal(coordinator.hasOutstanding('idea_discovery'), true)

  shouldFail = false
  await coordinator.retry('idea_discovery', persist)
  assert.equal(coordinator.hasOutstanding('idea_discovery'), false)
})

test('a rate-limited save cannot retry until its cooldown expires', async () => {
  let currentTime = 1_000
  let calls = 0
  const answers = []
  const states = []
  const coordinator = createAssessmentSaveCoordinator(
    (_phase, state) => states.push(state),
    () => currentTime,
  )
  coordinator.reset(1)

  const persist = async (request) => {
    calls += 1
    answers.push(request.answer)
    return calls === 1
      ? { success: false, status: 429, retryAfterSeconds: 30 }
      : { success: true }
  }

  await coordinator.enqueue(
    { phase: 'business_planning', key: 'general:q', answer: 'latest' },
    persist,
  )
  assert.equal(calls, 1)
  assert.equal(states.at(-1).rateLimited, true)
  assert.equal(states.at(-1).retryAt, 31_000)

  await coordinator.enqueue(
    { phase: 'business_planning', key: 'general:q', answer: 'newest' },
    persist,
  )
  await coordinator.retry('business_planning', persist)
  assert.equal(calls, 1)
  assert.equal(coordinator.hasOutstanding('business_planning'), true)

  currentTime = 31_000
  await coordinator.retry('business_planning', persist)
  assert.equal(calls, 2)
  assert.deepEqual(answers, ['latest', 'newest'])
  assert.equal(coordinator.hasOutstanding('business_planning'), false)
})

test('a superseded in-flight 429 still cools down the phase before the newest answer saves', async () => {
  let currentTime = 1_000
  const firstSave = deferred()
  const calls = []
  const states = []
  const coordinator = createAssessmentSaveCoordinator(
    (_phase, state) => states.push(state),
    () => currentTime,
  )
  coordinator.reset(1)

  const persist = async (request) => {
    calls.push(request.answer)
    if (request.answer === 'superseded') return firstSave.promise
    return { success: true }
  }

  const superseded = coordinator.enqueue(
    { phase: 'market_research', key: 'general:q', answer: 'superseded' },
    persist,
  )
  await new Promise(resolve => setImmediate(resolve))
  const newest = coordinator.enqueue(
    { phase: 'market_research', key: 'general:q', answer: 'newest' },
    persist,
  )

  firstSave.resolve({ success: false, status: 429, retryAfterSeconds: 30 })
  const [supersededResult, newestResult] = await Promise.all([superseded, newest])

  assert.equal(supersededResult.status, 429)
  assert.equal(newestResult.status, 429)
  assert.equal(newestResult.retryAt, 31_000)
  assert.deepEqual(calls, ['superseded'])
  assert.equal(states.at(-1).rateLimited, true)
  assert.equal(states.at(-1).retryAt, 31_000)
  assert.equal(coordinator.hasOutstanding('market_research'), true)

  currentTime = 31_000
  await coordinator.retry('market_research', persist)

  assert.deepEqual(calls, ['superseded', 'newest'])
  assert.equal(coordinator.hasOutstanding('market_research'), false)
})

test('a cooldown blocks every question in its phase without blocking another phase', async () => {
  let currentTime = 1_000
  const calls = []
  const coordinator = createAssessmentSaveCoordinator(
    () => {},
    () => currentTime,
  )
  coordinator.reset(1)

  const persist = async (request) => {
    calls.push(`${request.phase}:${request.key}`)
    return calls.length === 1
      ? { success: false, status: 429, retryAfterSeconds: 30 }
      : { success: true }
  }

  await coordinator.enqueue(
    { phase: 'idea_discovery', key: 'problems:first', answer: 'first' },
    persist,
  )
  await coordinator.enqueue(
    { phase: 'idea_discovery', key: 'problems:second', answer: 'second' },
    persist,
  )
  await coordinator.enqueue(
    { phase: 'market_research', key: 'market:first', answer: 'independent' },
    persist,
  )

  assert.deepEqual(calls, [
    'idea_discovery:problems:first',
    'market_research:market:first',
  ])
  assert.equal(coordinator.hasOutstanding('idea_discovery'), true)
  assert.equal(coordinator.hasOutstanding('market_research'), false)

  currentTime = 31_000
  await coordinator.retry('idea_discovery', persist)

  assert.deepEqual(calls, [
    'idea_discovery:problems:first',
    'market_research:market:first',
    'idea_discovery:problems:first',
    'idea_discovery:problems:second',
  ])
  assert.equal(coordinator.hasOutstanding('idea_discovery'), false)
})
