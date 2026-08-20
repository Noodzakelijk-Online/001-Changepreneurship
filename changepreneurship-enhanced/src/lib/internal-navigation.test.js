import assert from 'node:assert/strict'
import test from 'node:test'

import {
  canonicalInternalPath,
  notificationInternalPath,
} from './internalNavigation.js'

test('notification navigation accepts only canonical same-origin paths', () => {
  assert.equal(canonicalInternalPath('/action-center?tab=pending#next'), '/action-center?tab=pending#next')
  assert.equal(canonicalInternalPath('/assessment/../dashboard'), '/dashboard')
  assert.equal(notificationInternalPath({ href: '/notifications' }), '/notifications')
})

test('notification navigation rejects scheme-relative and backslash host bypasses', () => {
  const unsafe = [
    '//evil.example',
    '/\\evil.example',
    '/\\\\evil.example',
    '/%5cevil.example',
    '/\nevil.example',
    'https://evil.example',
  ]

  unsafe.forEach(value => assert.equal(canonicalInternalPath(value), null, value))
})
