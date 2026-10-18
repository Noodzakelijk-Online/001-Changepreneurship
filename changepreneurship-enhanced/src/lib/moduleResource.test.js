import test from 'node:test'
import assert from 'node:assert/strict'
import { createModuleResource } from './moduleResource.js'

test('module resources are dormant and immutable until explicitly requested', async () => {
  let calls = 0
  const module = { default: () => null }
  const resource = createModuleResource(() => { calls++; return module })
  const initial = resource.getSnapshot()
  assert.equal(initial.status, 'idle')
  assert.equal(resource.getSnapshot(), initial)
  assert.ok(Object.isFrozen(initial))
  assert.equal(calls, 0)
  await resource.load()
  assert.equal(calls, 1)
  assert.equal(resource.getSnapshot().module, module)
  const ready = resource.getSnapshot()
  await resource.load(); await resource.retry()
  assert.equal(resource.getSnapshot(), ready)
  assert.equal(calls, 1)
})

test('concurrent editor and review loads share one in-flight module', async () => {
  let resolve, calls = 0
  const resource = createModuleResource(() => { calls++; return new Promise(done => { resolve = done }) })
  const first = resource.load(), second = resource.load()
  assert.equal(first, second)
  assert.equal(resource.getSnapshot().status, 'loading')
  await Promise.resolve()
  assert.equal(calls, 1)
  resolve({ default: 'loaded' })
  await first
  assert.equal(resource.getSnapshot().status, 'ready')
})

test('failed loads stay local and retry calls the real loader again', async () => {
  let calls = 0
  const resource = createModuleResource(() => { if (++calls === 1) throw new TypeError('network unavailable'); return { recovered: true } })
  await resource.load()
  assert.equal(resource.getSnapshot().status, 'error')
  await resource.load()
  assert.equal(calls, 1)
  await resource.retry()
  assert.equal(calls, 2)
  assert.equal(resource.getSnapshot().module.recovered, true)
})

test('a late resource cannot replace a different resource snapshot', async () => {
  let resolve
  const a = createModuleResource(() => new Promise(done => { resolve = done }))
  const b = createModuleResource(() => ({ name: 'B' }))
  const pending = a.load()
  await b.load()
  const snapshotB = b.getSnapshot()
  resolve({ name: 'A' }); await pending
  assert.equal(b.getSnapshot(), snapshotB)
  assert.equal(b.getSnapshot().module.name, 'B')
})

test('unsubscribe removes abandoned view listeners without cancelling shared loading', async () => {
  const statuses = []
  const resource = createModuleResource(() => ({ loaded: true }))
  const unsubscribe = resource.subscribe(() => statuses.push(resource.getSnapshot().status))
  const pending = resource.load()
  unsubscribe(); await pending
  assert.deepEqual(statuses, ['loading'])
  assert.equal(resource.getSnapshot().status, 'ready')
})

test('invalid module results fail closed and remain retryable', async () => {
  const resource = createModuleResource(() => undefined)
  await resource.load()
  assert.equal(resource.getSnapshot().status, 'error')
  assert.equal(resource.getSnapshot().module, null)
  await resource.retry()
  assert.equal(resource.getSnapshot().status, 'error')
})

test('render failures close the resource until explicit retry without touching parent drafts', async () => {
  const resource = createModuleResource(() => ({ default: () => null }))
  await resource.load()
  const error = new Error('invalid rendering input')
  resource.reportError(error)
  assert.equal(resource.getSnapshot().status, 'error')
  assert.equal(resource.getSnapshot().error, error)
  await resource.load()
  assert.equal(resource.getSnapshot().status, 'error')
  await resource.retry()
  assert.equal(resource.getSnapshot().status, 'ready')
})

test('bounded literal fallback runs only on explicit retry and stops honestly after exhaustion', async () => {
  const attempts = []
  const resource = createModuleResource(attempt => { attempts.push(attempt); throw new Error('offline') }, { maxRetries: 1 })
  await resource.load()
  assert.equal(resource.getSnapshot().canRetry, true)
  await resource.retry()
  assert.deepEqual(attempts, [0, 1])
  assert.equal(resource.getSnapshot().canRetry, false)
  await resource.retry()
  assert.deepEqual(attempts, [0, 1])
  assert.equal(resource.getSnapshot().status, 'error')
})
