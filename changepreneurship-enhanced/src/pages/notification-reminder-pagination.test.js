import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildReminderListQuery,
  mergeReminderRecords,
  reminderOperationForPayload,
} from './notificationReminderPagination.js'

const reminder = (id, dueAt = '2099-01-02T09:30:00Z') => ({
  id,
  due_at: dueAt,
  title: `Reminder ${id}`,
})

test('cursor pages merge without duplicates and retain due-at/id order', () => {
  const merged = mergeReminderRecords(
    [reminder(2), reminder(1)],
    [reminder(2, '2099-01-03T09:30:00Z'), reminder(3)],
  )

  assert.deepEqual(merged.map(item => item.id), [1, 3, 2])
  assert.equal(merged.filter(item => item.id === 2).length, 1)
  assert.equal(buildReminderListQuery(), 'include_failed=true&limit=50')
  assert.equal(
    buildReminderListQuery('opaque+/='),
    'include_failed=true&limit=50&cursor=opaque%2B%2F%3D',
  )
})

test('an unchanged ambiguous submission reuses its operation UUID', () => {
  let sequence = 0
  const createId = () => `operation-${++sequence}`
  const payload = {
    title: 'Review evidence',
    due_at: '2099-01-02T09:30:00.000Z',
    recurrence_seconds: null,
  }

  const first = reminderOperationForPayload(null, payload, createId)
  const retry = reminderOperationForPayload(first, { ...payload }, createId)
  const changed = reminderOperationForPayload(
    first,
    { ...payload, title: 'Review different evidence' },
    createId,
  )
  const afterSuccessReset = reminderOperationForPayload(null, payload, createId)

  assert.equal(retry, first)
  assert.equal(first.operationId, 'operation-1')
  assert.equal(changed.operationId, 'operation-2')
  assert.equal(afterSuccessReset.operationId, 'operation-3')
})
