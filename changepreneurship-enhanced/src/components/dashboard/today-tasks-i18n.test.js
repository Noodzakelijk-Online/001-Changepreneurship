import test from 'node:test'
import assert from 'node:assert/strict'
import { translate } from '../../i18n.js'

test('today-task summary labels are available in English and Dutch', () => {
  assert.equal(translate('en', 'dashboard.todayTasks.title'), "Today's focus")
  assert.equal(translate('nl', 'dashboard.todayTasks.title'), 'Focus voor vandaag')
  assert.equal(translate('en', 'dashboard.todayTasks.items', { count: 3 }), '3 items')
  assert.equal(translate('nl', 'dashboard.todayTasks.items', { count: 3 }), '3 taken')
  assert.equal(translate('en', 'dashboard.todayTasks.activeBlockers', { count: 2 }), '2 active blockers')
  assert.equal(translate('nl', 'dashboard.todayTasks.activeBlockers', { count: 2 }), '2 actieve blokkades')
})
