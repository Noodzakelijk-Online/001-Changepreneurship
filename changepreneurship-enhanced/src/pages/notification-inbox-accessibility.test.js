import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./NotificationInboxPage.jsx', import.meta.url), 'utf8')
const navigationSource = readFileSync(new URL('../lib/internalNavigation.js', import.meta.url), 'utf8')

test('notification inbox keeps state actions accessible and owner-scoped', () => {
  assert.match(source, /buildNotificationListQuery\(\{ before, unreadOnly \}\)/)
  assert.match(source, /apiService\.get\(`\/v1\/notifications\?\$\{query\}`\)/)
  assert.match(source, /apiService\.post\(`\/v1\/notifications\/\$\{notification\.id\}\/\$\{action\}`/)
  assert.match(source, /\/v1\/notifications\/reminders/)
  assert.match(source, /<summary[^>]*>\{t\('notifications\.reminders\.schedule'\)\}<\/summary>/)
  assert.match(source, /aria-label=\{t\('notifications\.reminders\.scheduledLabel'\)\}/)
  assert.match(source, /t\('notifications\.loadMore'\)/)
  assert.match(source, /const \{ isAuthenticated, user \} = useAuth\(\)/)
  assert.match(source, /const ownerSession = useMemo\(/)
  assert.match(source, /notificationOwnerKey\(\{/)
  assert.match(source, /<NotificationInboxContent key=\{ownerKey\} ownerSession=\{ownerSession\} \/>/)
  assert.match(source, /const notificationLoadSequence = useRef\(0\)/)
  assert.match(source, /const reminderLoadSequence = useRef\(0\)/)
  assert.match(source, /notificationLoadSequence\.current = requestSequence/)
  assert.match(source, /if \(outcome\.stale \|\| requestSequence !== notificationLoadSequence\.current\) return/)
  assert.match(source, /runOwnerBoundRequest\(\{/)
  assert.match(source, /apiService\.isSessionCurrent\(ownerSession\)/)
  assert.match(source, /setNotifications\(current => append/)
  assert.match(source, /aria-live="polite"/)
  assert.match(source, /<ul aria-label=\{t\('notifications\.listLabel'\)\}/)
  assert.match(source, /<button type="button"/)
  assert.match(source, /notificationInternalPath\(notification\.data\)/)
  assert.match(navigationSource, /parsed\.origin !== VALIDATION_ORIGIN/)
  assert.match(navigationSource, /UNSAFE_PATH_CHARACTERS/)
  assert.match(source, /pb-8 pt-16 sm:px-6 md:py-8/)
})
