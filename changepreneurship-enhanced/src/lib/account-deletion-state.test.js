import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ACCOUNT_DELETION_RECEIPT_STORAGE_KEY,
  ACCOUNT_DELETION_OPERATION_STORAGE_KEY,
  ACCOUNT_DELETION_RECEIPT_TTL_MS,
  ACCOUNT_DELETION_SESSION_GENERATION_STORAGE_KEY,
  clearDeletionOperationId,
  clearDeletionReceipt,
  clearOwnerScopedUiStorage,
  consumeDeletionOperationRetryClassification,
  createDeletionSessionBinding,
  createDeletionOperationId,
  readDeletionOperationId,
  readDeletionOperationState,
  readDeletionReceipt,
  readDeletionSessionGeneration,
  rotateDeletionSessionGeneration,
  sanitizeDeletionOperationId,
  sanitizeCompletedDeletionReceipt,
  storeDeletionOperationId,
  storeDeletionOperationRetryClassification,
  storeDeletionRecoveryRetryDeadline,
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

class SelectiveWriteFailureStorage extends MemoryStorage {
  constructor(failedKeys, entries = []) {
    super(entries)
    this.failedKeys = new Set(failedKeys)
  }

  setItem(key, value) {
    if (!this.failedKeys.has(key)) super.setItem(key, value)
  }
}

const serverReceipt = {
  is_complete: true,
  receipt_id: `del_${'a'.repeat(32)}`,
  deleted_at: '2026-08-01T10:30:00+00:00',
  counts: { assessment_answers: 900 },
  retained_note: 'server-controlled copy is not persisted',
  email: 'deleted-founder@example.test',
}

const sessionGenerationA = '11111111-1111-4111-8111-111111111111'
const sessionGenerationB = '22222222-2222-4222-8222-222222222222'
const cryptoFor = value => ({ randomUUID: () => value })

test('a completed receipt is validated and stripped to minimal pseudonymized proof fields', () => {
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
  const ownerSession = createDeletionSessionBinding(17, {
    generation: 4,
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  const generated = createDeletionOperationId({ randomUUID: () => operationId })

  assert.equal(generated, operationId)
  assert.equal(sanitizeDeletionOperationId(operationId), operationId)
  assert.equal(sanitizeDeletionOperationId('founder@example.test'), null)
  assert.equal(
    storeDeletionOperationId(operationId, ownerSession, storage, 1_000),
    operationId,
  )
  assert.equal(
    readDeletionOperationId(ownerSession, storage, 1_001),
    operationId,
  )
  const storedEnvelope = JSON.parse(
    storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY),
  )
  assert.deepEqual(
    Object.keys(storedEnvelope).sort(),
    [
      'expires_at',
      'operation_id',
      'owner_id',
      'recovery_retry_not_before',
      'retry_classification',
      'retry_not_before',
      'session_generation',
      'version',
    ],
  )
  assert.deepEqual(storedEnvelope, {
    expires_at: 1_000 + ACCOUNT_DELETION_RECEIPT_TTL_MS,
    operation_id: operationId,
    owner_id: '17',
    recovery_retry_not_before: null,
    retry_classification: null,
    retry_not_before: null,
    session_generation: sessionGenerationA,
    version: 5,
  })
  assert.equal(
    storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)
      .includes('founder@example.test'),
    false,
  )

  clearDeletionOperationId(storage)
  assert.equal(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), null)
  assert.equal(readDeletionOperationId(ownerSession, storage, 1_002), null)
  assert.throws(
    () => createDeletionOperationId({ randomUUID: () => 'not-a-uuid' }),
    /Secure deletion recovery is unavailable/,
  )
})

test('the operation UUID falls back to secure random values when randomUUID is unavailable', () => {
  const source = Uint8Array.from({ length: 16 }, (_, index) => index)
  const operationId = createDeletionOperationId({
    getRandomValues(target) {
      target.set(source)
      return target
    },
  })

  assert.match(
    operationId,
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
  )
  assert.equal(operationId[14], '4')
  assert.match(operationId[19], /[89ab]/)
})

test('expired or malformed deletion operation state is removed', () => {
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const storage = new MemoryStorage()
  const ownerSession = createDeletionSessionBinding('owner-a', {
    generation: 2,
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerSession, storage, 1_000)

  assert.equal(
    readDeletionOperationId(
      ownerSession,
      storage,
      1_000 + ACCOUNT_DELETION_RECEIPT_TTL_MS,
    ),
    null,
  )
  storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, '{bad-json')
  assert.equal(readDeletionOperationId(ownerSession, storage, 1_001), null)
  assert.equal(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), null)
})

test('silent storage write failures cannot authorize an account deletion request', () => {
  const generationStorage = new SelectiveWriteFailureStorage([
    ACCOUNT_DELETION_SESSION_GENERATION_STORAGE_KEY,
  ])

  assert.equal(
    rotateDeletionSessionGeneration(
      generationStorage,
      cryptoFor(sessionGenerationA),
    ),
    null,
  )
  assert.equal(readDeletionSessionGeneration(generationStorage), null)
  assert.equal(createDeletionSessionBinding(17, {
    generation: 4,
    token: 'owner-a-session',
  }, generationStorage, cryptoFor(sessionGenerationA)), null)

  const operationStorage = new SelectiveWriteFailureStorage([
    ACCOUNT_DELETION_OPERATION_STORAGE_KEY,
  ], [[
    ACCOUNT_DELETION_SESSION_GENERATION_STORAGE_KEY,
    sessionGenerationA,
  ]])
  const ownerSession = createDeletionSessionBinding(17, {
    generation: 4,
    token: 'owner-a-session',
  }, operationStorage)

  assert.equal(
    storeDeletionOperationId(
      '123e4567-e89b-42d3-a456-426614174000',
      ownerSession,
      operationStorage,
      1_000,
    ),
    null,
  )
  assert.equal(
    operationStorage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY),
    null,
  )
})

test('a delayed owner-A deletion response cannot complete after owner B replaces the session', async () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerA = createDeletionSessionBinding(17, {
    generation: 4,
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerA, storage, 1_000)

  let releaseResponse
  const delayedResponse = new Promise(resolve => { releaseResponse = resolve })
  let navigationCalls = 0
  let sessionInvalidationCalls = 0
  let ownerStateClearCalls = 0
  const settleDeletion = async () => {
    const receipt = await delayedResponse
    if (readDeletionOperationId(ownerB, storage, 1_001) !== operationId) {
      return false
    }
    ownerStateClearCalls += 1
    navigationCalls += 1
    sessionInvalidationCalls += 1
    return Boolean(receipt)
  }

  rotateDeletionSessionGeneration(storage, cryptoFor(sessionGenerationB))
  const ownerB = createDeletionSessionBinding(29, {
    generation: 5,
    token: 'owner-b-session',
  }, storage)
  const settlement = settleDeletion()
  releaseResponse(sanitizeCompletedDeletionReceipt(serverReceipt))

  assert.equal(await settlement, false)
  assert.equal(ownerStateClearCalls, 0)
  assert.equal(navigationCalls, 0)
  assert.equal(sessionInvalidationCalls, 0)
  assert.equal(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), null)
})

test('the initiating operation remains recoverable after erasure removes the session', async () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerA = createDeletionSessionBinding(17, {
    generation: 4,
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  const erasedSession = createDeletionSessionBinding(null, {
    generation: 5,
    token: null,
  }, storage)
  const recovered = []

  storeDeletionOperationId(operationId, ownerA, storage, 1_000)
  const claimedOperation = readDeletionOperationId(
    erasedSession,
    storage,
    1_001,
  )
  if (claimedOperation) recovered.push(claimedOperation)

  assert.deepEqual(recovered, [operationId])
  assert.notEqual(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), null)
})

test('the owner binding survives reload while the API generation restarts', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const initiatingSession = createDeletionSessionBinding(17, {
    generation: 4,
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))

  storeDeletionOperationId(operationId, initiatingSession, storage, 1_000)
  const reloadedSession = createDeletionSessionBinding(17, {
    generation: 0,
    token: 'owner-a-session',
  }, storage)

  assert.equal(readDeletionSessionGeneration(storage), sessionGenerationA)
  assert.equal(
    storage.getItem(ACCOUNT_DELETION_SESSION_GENERATION_STORAGE_KEY),
    sessionGenerationA,
  )
  assert.equal(
    readDeletionOperationId(reloadedSession, storage, 1_001),
    operationId,
  )
})

test('owner-bound retry classification survives reload in the same session generation', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerSession = createDeletionSessionBinding(17, {
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerSession, storage, 1_000)

  assert.equal(
    storeDeletionOperationRetryClassification(
      'deletion_incomplete_cache_fenced',
      ownerSession,
      { storage, now: 1_001 },
    ),
    'deletion_incomplete_cache_fenced',
  )

  const reloadedOwner = createDeletionSessionBinding(17, {
    token: 'owner-a-session',
  }, storage)
  assert.deepEqual(readDeletionOperationState(reloadedOwner, storage, 1_002), {
    operationId,
    recoveryRetryNotBefore: null,
    retryClassification: 'deletion_incomplete_cache_fenced',
    retryNotBefore: null,
  })
})

test('retry authorization is consumed before a protected deletion retry', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerSession = createDeletionSessionBinding(17, {
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerSession, storage, 1_000)
  storeDeletionOperationRetryClassification(
    'deletion_incomplete_cache_fenced',
    ownerSession,
    { storage, now: 1_001 },
  )

  assert.equal(
    consumeDeletionOperationRetryClassification(
      'deletion_incomplete_cache_fenced',
      ownerSession,
      { storage, now: 1_002 },
    ),
    operationId,
  )
  assert.deepEqual(readDeletionOperationState(ownerSession, storage, 1_003), {
    operationId,
    recoveryRetryNotBefore: null,
    retryClassification: null,
    retryNotBefore: null,
  })
  assert.equal(
    consumeDeletionOperationRetryClassification(
      'deletion_incomplete_cache_fenced',
      ownerSession,
      { storage, now: 1_004 },
    ),
    null,
  )
})

test('rate-limited retry authorization cannot be consumed before its deadline', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerSession = createDeletionSessionBinding(17, {
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerSession, storage, 1_000)
  storeDeletionOperationRetryClassification(
    'deletion_rate_limited',
    ownerSession,
    { storage, now: 1_001, retryNotBefore: 38_000 },
  )

  assert.deepEqual(readDeletionOperationState(ownerSession, storage, 1_002), {
    operationId,
    recoveryRetryNotBefore: null,
    retryClassification: 'deletion_rate_limited',
    retryNotBefore: 38_000,
  })
  assert.equal(
    consumeDeletionOperationRetryClassification(
      'deletion_rate_limited',
      ownerSession,
      { storage, now: 37_999 },
    ),
    null,
  )
  assert.equal(
    consumeDeletionOperationRetryClassification(
      'deletion_rate_limited',
      ownerSession,
      { storage, now: 38_000 },
    ),
    operationId,
  )
})

test('receipt-recovery cooldown is owner-bound and never authorizes deletion retry', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerSession = createDeletionSessionBinding(17, {
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerSession, storage, 1_000)

  assert.equal(
    storeDeletionRecoveryRetryDeadline(
      61_000,
      ownerSession,
      { storage, now: 1_001 },
    ),
    61_000,
  )
  assert.deepEqual(readDeletionOperationState(ownerSession, storage, 1_002), {
    operationId,
    recoveryRetryNotBefore: 61_000,
    retryClassification: null,
    retryNotBefore: null,
  })
  assert.equal(
    consumeDeletionOperationRetryClassification(
      'deletion_rate_limited',
      ownerSession,
      { storage, now: 61_000 },
    ),
    null,
  )
})

test('another owner cannot claim persisted deletion retry authorization', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerA = createDeletionSessionBinding(17, {
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerA, storage, 1_000)
  storeDeletionOperationRetryClassification(
    'deletion_rate_limited',
    ownerA,
    { storage, now: 1_001, retryNotBefore: 38_000 },
  )

  const ownerB = Object.freeze({
    hasActiveSession: true,
    ownerId: '29',
    sessionGeneration: sessionGenerationA,
  })
  assert.equal(readDeletionOperationState(ownerB, storage, 1_002), null)
  assert.equal(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY), null)
})

test('invalid retry classification fails closed and removes the operation envelope', () => {
  const storage = new MemoryStorage()
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const ownerSession = createDeletionSessionBinding(17, {
    token: 'owner-a-session',
  }, storage, cryptoFor(sessionGenerationA))
  storeDeletionOperationId(operationId, ownerSession, storage, 1_000)

  assert.equal(
    storeDeletionOperationRetryClassification(
      'ambiguous_network',
      ownerSession,
      { storage, now: 1_001 },
    ),
    null,
  )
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
