import assert from 'node:assert/strict'
import test from 'node:test'

import { buildNotificationListQuery } from './notificationListQuery.js'

test('unread pagination is requested from the authoritative server filter', () => {
  assert.equal(
    buildNotificationListQuery({
      before: 73,
      unreadOnly: true,
    }),
    'limit=25&before=73&unread_only=true',
  )
  assert.equal(
    buildNotificationListQuery(),
    'limit=25',
  )
})
