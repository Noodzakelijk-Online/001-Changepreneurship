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
