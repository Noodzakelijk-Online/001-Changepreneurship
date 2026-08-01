import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ACCOUNT_DELETION_RECEIPT_STORAGE_KEY,
  ACCOUNT_DELETION_OPERATION_STORAGE_KEY,
  ACCOUNT_DELETION_RECEIPT_TTL_MS,
  clearDeletionOperationId,
  clearDeletionReceipt,
  clearOwnerScopedUiStorage,
  createDeletionOperationId,
  readDeletionOperationId,
  readDeletionReceipt,
  sanitizeDeletionOperationId,
  sanitizeCompletedDeletionReceipt,
  storeDeletionOperationId,
  storeDeletionReceipt,
} from './accountDeletionState.js'

class MemoryStorage {
  constructor(entries = []) {
    this.values = new Map(entries)
  }

  get length() { return this.values.size }
  getItem(key) { return this.values.get(key) ?? null }
  key(index) { return [...this.values.keys()][index] ?? null }
  removeItem(key) { this.values.delete(key) }
  setItem(key, value) { this.values.set(key, String(value)) }
}

const serverReceipt = {
  is_complete: true,
  receipt_id: `del_${'a'.repeat(32)}`,
  deleted_at: '2026-08-01T10:30:00+00:00',
  counts: { assessment_answers: 900 },
  retained_note: 'server-controlled copy is not persisted',
  email: 'deleted-founder@example.test',
}

test('a completed receipt is validated, canonicalized, and stripped to non-identifying fields', () => {
  assert.deepEqual(sanitizeCompletedDeletionReceipt(serverReceipt), {
    receipt_id: `del_${'a'.repeat(32)}`,
    deleted_at: '2026-08-01T10:30:00.000Z',
  })
  assert.equal(sanitizeCompletedDeletionReceipt({ ...serverReceipt, is_complete: false }), null)
  assert.equal(sanitizeCompletedDeletionReceipt({ ...serverReceipt, receipt_id: 'deleted-founder' }), null)
  assert.equal(sanitizeCompletedDeletionReceipt({ ...serverReceipt, deleted_at: 'not-a-date' }), null)
})

test('the sanitized receipt survives reload in the tab, expires, and can be explicitly cleared', () => {
  const storage = new MemoryStorage()
  const now = 1_000
  const receipt = sanitizeCompletedDeletionReceipt(serverReceipt)

  storeDeletionReceipt(receipt, storage, now)
  const storedEnvelope = JSON.parse(storage.getItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY))
  assert.deepEqual(Object.keys(storedEnvelope).sort(), ['expires_at', 'receipt', 'version'])
  assert.deepEqual(storedEnvelope.receipt, receipt)
  assert.equal(JSON.stringify(storedEnvelope).includes('deleted-founder@example.test'), false)
  assert.deepEqual(readDeletionReceipt(storage, now + 1), receipt)

  assert.equal(readDeletionReceipt(storage, now + ACCOUNT_DELETION_RECEIPT_TTL_MS), null)
  assert.equal(storage.getItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY), null)

  storeDeletionReceipt(receipt, storage, now)
  clearDeletionReceipt(storage)
  assert.equal(readDeletionReceipt(storage, now + 1), null)
})

test('invalid durable receipt data fails closed and is removed', () => {
  const storage = new MemoryStorage([
    [ACCOUNT_DELETION_RECEIPT_STORAGE_KEY, JSON.stringify({
      expires_at: 10_000,
      receipt: { receipt_id: 'bad', deleted_at: '2026-08-01T10:30:00Z' },
      version: 1,
    })],
  ])

  assert.equal(readDeletionReceipt(storage, 1_000), null)
  assert.equal(storage.getItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY), null)
})

test('deletion recovery keeps only one canonical high-entropy operation UUID', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const generated = createDeletionOperationId({ randomUUID: () => operationId })

  assert.equal(generated, operationId)
  assert.equal(sanitizeDeletionOperationId(operationId), operationId)
  assert.equal(sanitizeDeletionOperationId('founder@example.test'), null)
  assert.equal(storeDeletionOperationId(operationId, storage, 1_000), operationId)
  assert.equal(readDeletionOperationId(storage, 1_001), operationId)
  const storedEnvelope = JSON.parse(
    storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY),
  )
  assert.deepEqual(
    Object.keys(storedEnvelope).sort(),
    ['expires_at', 'operation_id', 'version'],
  )
  assert.deepEqual(storedEnvelope, {
    expires_at: 1_000 + ACCOUNT_DELETION_RECEIPT_TTL_MS,
    operation_id: operationId,
    version: 1,
  })
  assert.equal(
    storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)
      .includes('founder@example.test'),
    false,
  )

  clearDeletionOperationId(storage)
  assert.equal(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), null)
  assert.equal(readDeletionOperationId(storage, 1_002), null)
  assert.throws(
    () => createDeletionOperationId({ randomUUID: () => 'not-a-uuid' }),
    /Secure deletion recovery is unavailable/,
  )
})

test('expired or malformed deletion operation state is removed', () => {
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const storage = new MemoryStorage()
  storeDeletionOperationId(operationId, storage, 1_000)

  assert.equal(
    readDeletionOperationId(storage, 1_000 + ACCOUNT_DELETION_RECEIPT_TTL_MS),
    null,
  )
  storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, '{bad-json')
  assert.equal(readDeletionOperationId(storage, 1_001), null)
  assert.equal(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), null)
})

test('account deletion clears owner-scoped browser state without deleting locale or receipt proof', () => {
  const local = new MemoryStorage([
    ['cp_onboarding_v1_done', '1'],
    ['cp_selected_phase', 'market_research'],
    ['lastLocation', '{"question":"private"}'],
    ['questionProgress', '{"private-question":true}'],
    ['cp_locale', 'nl'],
  ])
  const session = new MemoryStorage([
    ['changepreneurship_workspace_invitation_token', 'private-token'],
    ['changepreneurship_workspace_invitation_token:accepted', '1'],
    ['reentry_checked_Fri Aug 01 2026', '1'],
    [ACCOUNT_DELETION_OPERATION_STORAGE_KEY, 'pending-recovery'],
    [ACCOUNT_DELETION_RECEIPT_STORAGE_KEY, 'receipt-proof'],
  ])

  clearOwnerScopedUiStorage(local, session)

  assert.equal(local.getItem('cp_onboarding_v1_done'), null)
  assert.equal(local.getItem('cp_selected_phase'), null)
  assert.equal(local.getItem('lastLocation'), null)
  assert.equal(local.getItem('questionProgress'), null)
  assert.equal(local.getItem('cp_locale'), 'nl')
  assert.equal(session.getItem('changepreneurship_workspace_invitation_token'), null)
  assert.equal(session.getItem('changepreneurship_workspace_invitation_token:accepted'), null)
  assert.equal(session.getItem('reentry_checked_Fri Aug 01 2026'), null)
  assert.equal(session.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), 'pending-recovery')
  assert.equal(session.getItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY), 'receipt-proof')
})
