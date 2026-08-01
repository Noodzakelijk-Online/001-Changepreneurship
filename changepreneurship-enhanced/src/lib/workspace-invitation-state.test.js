import assert from 'node:assert/strict'
import test from 'node:test'
import {
  consumeWorkspaceInvitationAccepted,
  hasWorkspaceInvitationAccepted,
  markWorkspaceInvitationAccepted,
} from './workspaceInvitationState.js'

function memoryStorage() {
  const values = new Map()
  return {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: key => values.delete(key),
  }
}

test('workspace invitation acceptance marker survives navigation and is consumed once', () => {
  const storage = memoryStorage()
  const storageKey = 'test-invitation'

  assert.equal(markWorkspaceInvitationAccepted(storageKey, storage), true)
  assert.equal(hasWorkspaceInvitationAccepted(storageKey, storage), true)
  assert.equal(consumeWorkspaceInvitationAccepted(storageKey, storage), true)
  assert.equal(hasWorkspaceInvitationAccepted(storageKey, storage), false)
  assert.equal(consumeWorkspaceInvitationAccepted(storageKey, storage), false)
})

test('workspace invitation acceptance marker fails closed without storage', () => {
  assert.equal(markWorkspaceInvitationAccepted('test-invitation', null), false)
  assert.equal(hasWorkspaceInvitationAccepted('test-invitation', null), false)
  assert.equal(consumeWorkspaceInvitationAccepted('test-invitation', null), false)
})
