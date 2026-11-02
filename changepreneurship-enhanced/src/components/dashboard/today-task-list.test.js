import test from 'node:test'
import assert from 'node:assert/strict'
import { buildTodayTasks } from './todayTaskList.js'

test('today tasks summarize only the provided recommendation, blockers, and pending approvals', () => {
  const tasks = buildTodayTasks({
    nextAction: { message: 'Validate your customer problem', phase_id: 'idea_discovery' },
    blockers: [{ message: 'Add direct customer evidence' }, { message: 'Confirm pricing assumptions' }],
    pendingActions: [{ id: 'a1' }, { id: 'a2' }],
  })

  assert.deepEqual(tasks.map(({ id }) => id), ['next-action', 'active-blockers', 'pending-actions'])
  assert.equal(tasks[0].title, 'Validate your customer problem')
  assert.equal(tasks[1].detailKey, 'dashboard.todayTasks.activeBlockers')
  assert.deepEqual(tasks[1].detailValues, { count: 2 })
  assert.equal(tasks[2].href, '/action-center')
  assert.equal(tasks[2].detailKey, 'dashboard.todayTasks.approvalSafety')
})

test('today tasks handles empty computed state without inventing work', () => {
  assert.deepEqual(buildTodayTasks(), [])
})

test('a next action without a route uses the safe assessment fallback', () => {
  const tasks = buildTodayTasks({ nextAction: { message: 'Continue' } })

  assert.equal(tasks.length, 1)
  assert.equal(tasks[0].href, '/assessment')
})

test('dashboard task summary copy is resolved from locale keys rather than hardcoded English', () => {
  const tasks = buildTodayTasks({
    nextAction: {},
    blockers: [{}],
    pendingActions: [{}],
  })

  assert.equal(tasks[0].titleKey, 'dashboard.todayTasks.continue')
  assert.equal(tasks[0].detailKey, 'dashboard.todayTasks.recommended')
  assert.equal(tasks[1].titleKey, 'dashboard.todayTasks.reviewBlocker')
  assert.equal(tasks[1].detailKey, 'dashboard.todayTasks.oneActiveBlocker')
  assert.equal(tasks[2].titleKey, 'dashboard.todayTasks.reviewOneAction')
  assert.equal(tasks[2].detailKey, 'dashboard.todayTasks.approvalSafety')
})
