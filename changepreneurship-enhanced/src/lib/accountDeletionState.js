const RECEIPT_ID_PATTERN = /^del_[0-9a-f]{32}$/
const RECEIPT_TIMESTAMP_PATTERN =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/
const OPERATION_ID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
const OWNER_ID_PATTERN = /^[A-Za-z0-9_-]{1,128}$/
const DELETION_RETRY_CLASSIFICATIONS = Object.freeze(new Set([
  'deletion_incomplete_cache_fenced',
  'deletion_cache_boundary_unconfirmed',
  'deletion_rate_limited',
]))
const EXECUTION_PENDING_CODES = new Set([
  'ai_execution_stop_pending', 'ai_execution_reconciliation_pending',
])

export const ACCOUNT_DELETION_RECEIPT_STORAGE_KEY =
  'changepreneurship_account_deletion_receipt_v1'
export const ACCOUNT_DELETION_OPERATION_STORAGE_KEY =
  'changepreneurship_account_deletion_operation_v1'
export const ACCOUNT_DELETION_SESSION_GENERATION_STORAGE_KEY =
  'changepreneurship_account_deletion_session_generation_v1'
export const ACCOUNT_DELETION_RECEIPT_TTL_MS = 24 * 60 * 60 * 1_000

const OWNER_LOCAL_STORAGE_KEYS = Object.freeze([
  'cp_onboarding_v1_done',
  'cp_selected_phase',
  'lastLocation',
  'questionProgress',
])

const OWNER_SESSION_STORAGE_KEYS = Object.freeze([
  'changepreneurship_workspace_invitation_token',
  'changepreneurship_workspace_invitation_token:accepted',
])

function browserStorage(name) {
  try {
    return typeof window === 'undefined' ? null : window[name]
  } catch {
    return null
  }
}

export function sanitizeDeletionOperationId(value) {
  return typeof value === 'string' && OPERATION_ID_PATTERN.test(value)
    ? value
    : null
}

function randomUuidFromValues(cryptoProvider) {
  if (typeof cryptoProvider?.getRandomValues !== 'function') return null

  const bytes = new Uint8Array(16)
  cryptoProvider.getRandomValues(bytes)
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = [...bytes].map(byte => byte.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

export function createDeletionOperationId(cryptoProvider = globalThis.crypto) {
  const operationId = cryptoProvider?.randomUUID?.()
    || randomUuidFromValues(cryptoProvider)
  const sanitized = sanitizeDeletionOperationId(operationId)
  if (!sanitized) throw new Error('Secure deletion recovery is unavailable')
  return sanitized
}

export function readDeletionSessionGeneration(
  storage = browserStorage('sessionStorage'),
) {
  if (!storage) return null
  try {
    return sanitizeDeletionOperationId(
      storage.getItem(ACCOUNT_DELETION_SESSION_GENERATION_STORAGE_KEY),
    )
  } catch {
    return null
  }
}

export function rotateDeletionSessionGeneration(
  storage = browserStorage('sessionStorage'),
  cryptoProvider = globalThis.crypto,
) {
  if (!storage) return null
  try {
    const sessionGeneration = createDeletionOperationId(cryptoProvider)
    storage.setItem(
      ACCOUNT_DELETION_SESSION_GENERATION_STORAGE_KEY,
      sessionGeneration,
    )
    return readDeletionSessionGeneration(storage) === sessionGeneration
      ? sessionGeneration
      : null
  } catch {
    return null
  }
}

export function createDeletionSessionBinding(
  ownerId,
  session,
  storage = browserStorage('sessionStorage'),
  cryptoProvider = globalThis.crypto,
) {
  const normalizedOwnerId = typeof ownerId === 'number'
    ? String(ownerId)
    : typeof ownerId === 'string'
      ? ownerId.trim()
      : null
  const hasActiveSession = Boolean(session?.token)
  const sessionGeneration = readDeletionSessionGeneration(storage)
    || (hasActiveSession
      ? rotateDeletionSessionGeneration(storage, cryptoProvider)
      : null)
  if (
    !sessionGeneration
    || (hasActiveSession && !OWNER_ID_PATTERN.test(normalizedOwnerId || ''))
  ) return null

  return Object.freeze({
    hasActiveSession,
    ownerId: OWNER_ID_PATTERN.test(normalizedOwnerId || '')
      ? normalizedOwnerId
      : null,
    sessionGeneration,
  })
}

export function storeDeletionOperationId(
  value,
  ownerSession,
  storage = browserStorage('sessionStorage'),
  now = Date.now(),
) {
  const operationId = sanitizeDeletionOperationId(value)
  if (
    !operationId
    || !ownerSession?.hasActiveSession
    || !OWNER_ID_PATTERN.test(ownerSession.ownerId || '')
    || !sanitizeDeletionOperationId(ownerSession.sessionGeneration)
    || !storage
    || !Number.isFinite(now)
  ) return null
  try {
    storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, JSON.stringify({
      expires_at: now + ACCOUNT_DELETION_RECEIPT_TTL_MS,
      operation_id: operationId,
      owner_id: ownerSession.ownerId,
      recovery_retry_not_before: null,
      retry_classification: null,
      retry_not_before: null,
      session_generation: ownerSession.sessionGeneration,
      version: 5,
    }))
    return readDeletionOperationId(ownerSession, storage, now) === operationId
      ? operationId
      : null
  } catch {
    return null
  }
}

export function readDeletionOperationId(
  ownerSession,
  storage = browserStorage('sessionStorage'),
  now = Date.now(),
) {
  return readDeletionOperationState(ownerSession, storage, now)?.operationId || null
}

export function readDeletionOperationState(
  ownerSession,
  storage = browserStorage('sessionStorage'),
  now = Date.now(),
) {
  if (!storage || !Number.isFinite(now)) return null
  try {
    const envelope = JSON.parse(
      storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) || 'null',
    )
    const operationId = sanitizeDeletionOperationId(envelope?.operation_id)
    const storedOwnerId = typeof envelope?.owner_id === 'string'
      && OWNER_ID_PATTERN.test(envelope.owner_id)
      ? envelope.owner_id
      : null
    const retryClassification = envelope?.retry_classification === null
      ? null
      : DELETION_RETRY_CLASSIFICATIONS.has(envelope?.retry_classification)
        ? envelope.retry_classification
        : undefined
    const retryNotBefore = envelope?.retry_not_before === null
      ? null
      : Number.isFinite(envelope?.retry_not_before)
        && envelope.retry_not_before > 0
        && envelope.retry_not_before <= envelope?.expires_at
        ? envelope.retry_not_before
        : undefined
    const recoveryRetryNotBefore = envelope?.recovery_retry_not_before === null
      ? null
      : Number.isFinite(envelope?.recovery_retry_not_before)
        && envelope.recovery_retry_not_before > 0
        && envelope.recovery_retry_not_before <= envelope?.expires_at
        ? envelope.recovery_retry_not_before
        : undefined
    // Optional v5 display hint; it grants no retry or completion authority.
    const executionPending = envelope?.execution_pending == null ? null
      : EXECUTION_PENDING_CODES.has(envelope.execution_pending) ? envelope.execution_pending : undefined
    const retryDeadlineMatchesClassification = (
      retryClassification === 'deletion_rate_limited'
        ? retryNotBefore !== null && retryNotBefore !== undefined
        : retryNotBefore === null
    )
    if (
      envelope?.version !== 5
      || !Number.isFinite(envelope?.expires_at)
      || envelope.expires_at <= now
      || envelope.expires_at > now + ACCOUNT_DELETION_RECEIPT_TTL_MS
      || !operationId
      || !storedOwnerId
      || retryClassification === undefined
      || retryNotBefore === undefined
      || recoveryRetryNotBefore === undefined
      || executionPending === undefined
      || (executionPending !== null && retryClassification !== null)
      || !retryDeadlineMatchesClassification
      || !sanitizeDeletionOperationId(envelope?.session_generation)
      || !ownerSession
      || typeof ownerSession.hasActiveSession !== 'boolean'
      || !sanitizeDeletionOperationId(ownerSession.sessionGeneration)
    ) {
      storage.removeItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)
      return null
    }
    if (
      ownerSession.sessionGeneration !== envelope.session_generation
      || (
        ownerSession.hasActiveSession
        && ownerSession.ownerId !== storedOwnerId
      )
    ) {
      storage.removeItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)
      return null
    }
    return Object.freeze({
      operationId,
      recoveryRetryNotBefore,
      retryClassification,
      retryNotBefore,
      ...(executionPending ? { executionPending } : {}),
    })
  } catch {
    try { storage.removeItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) } catch {}
    return null
  }
}

export function storeDeletionExecutionPending(
  value,
  ownerSession,
  { storage = browserStorage('sessionStorage'), now = Date.now() } = {},
) {
  if (!EXECUTION_PENDING_CODES.has(value) || !ownerSession?.hasActiveSession || !storage) return null
  const state = readDeletionOperationState(ownerSession, storage, now)
  if (!state) return null
  try {
    const envelope = JSON.parse(storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) || 'null')
    storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, JSON.stringify({
      ...envelope, execution_pending: value, retry_classification: null, retry_not_before: null,
    }))
    return readDeletionOperationState(ownerSession, storage, now)?.executionPending === value ? value : null
  } catch {
    // Preserve the original operation key, even when its display hint failed.
    return null
  }
}

export function storeDeletionRecoveryRetryDeadline(
  retryNotBefore,
  ownerSession,
  {
    storage = browserStorage('sessionStorage'),
    now = Date.now(),
  } = {},
) {
  if (!storage || !Number.isFinite(retryNotBefore) || retryNotBefore <= now) {
    return null
  }
  const state = readDeletionOperationState(ownerSession, storage, now)
  if (!state) return null
  try {
    const envelope = JSON.parse(
      storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) || 'null',
    )
    if (retryNotBefore > envelope?.expires_at) return null
    storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, JSON.stringify({
      ...envelope,
      recovery_retry_not_before: retryNotBefore,
    }))
    return readDeletionOperationState(ownerSession, storage, now)
      ?.recoveryRetryNotBefore === retryNotBefore
      ? retryNotBefore
      : null
  } catch {
    return null
  }
}

export function storeDeletionOperationRetryClassification(
  value,
  ownerSession,
  {
    retryNotBefore = null,
    storage = browserStorage('sessionStorage'),
    now = Date.now(),
  } = {},
) {
  if (!DELETION_RETRY_CLASSIFICATIONS.has(value) || !storage) {
    clearDeletionOperationId(storage)
    return null
  }
  const state = readDeletionOperationState(ownerSession, storage, now)
  if (!state) return null
  try {
    const envelope = JSON.parse(
      storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) || 'null',
    )
    const validRetryDeadline = value === 'deletion_rate_limited'
      ? Number.isFinite(retryNotBefore)
        && retryNotBefore > now
        && retryNotBefore <= envelope?.expires_at
      : retryNotBefore === null
    if (!validRetryDeadline) {
      clearDeletionOperationId(storage)
      return null
    }
    storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, JSON.stringify({
      ...envelope,
      retry_classification: value,
      retry_not_before: retryNotBefore,
      execution_pending: null,
    }))
    return readDeletionOperationState(ownerSession, storage, now)
      ?.retryClassification === value
      ? value
      : null
  } catch {
    clearDeletionOperationId(storage)
    return null
  }
}

export function consumeDeletionOperationRetryClassification(
  expectedValue,
  ownerSession,
  {
    storage = browserStorage('sessionStorage'),
    now = Date.now(),
  } = {},
) {
  if (!DELETION_RETRY_CLASSIFICATIONS.has(expectedValue) || !storage) {
    clearDeletionOperationId(storage)
    return null
  }
  const state = readDeletionOperationState(ownerSession, storage, now)
  if (
    !state
    || state.retryClassification !== expectedValue
    || (state.retryNotBefore !== null && state.retryNotBefore > now)
  ) return null
  try {
    const envelope = JSON.parse(
      storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) || 'null',
    )
    storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, JSON.stringify({
      ...envelope,
      retry_classification: null,
      retry_not_before: null,
    }))
    const consumedState = readDeletionOperationState(ownerSession, storage, now)
    return consumedState?.retryClassification === null
      ? consumedState.operationId
      : null
  } catch {
    clearDeletionOperationId(storage)
    return null
  }
}

export function clearDeletionOperationId(
  storage = browserStorage('sessionStorage'),
) {
  if (!storage) return
  try { storage.removeItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) } catch {}
}

export function sanitizeDeletionReceipt(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null
  if (!RECEIPT_ID_PATTERN.test(value.receipt_id || '')) return null
  if (
    typeof value.deleted_at !== 'string'
    || value.deleted_at.length > 64
    || !RECEIPT_TIMESTAMP_PATTERN.test(value.deleted_at)
  ) return null

  const deletedAtMilliseconds = Date.parse(value.deleted_at)
  if (!Number.isFinite(deletedAtMilliseconds)) return null

  return Object.freeze({
    receipt_id: value.receipt_id,
    deleted_at: new Date(deletedAtMilliseconds).toISOString(),
  })
}

export function sanitizeCompletedDeletionReceipt(value) {
  if (value?.is_complete !== true) return null
  return sanitizeDeletionReceipt(value)
}

export function storeDeletionReceipt(
  value,
  storage = browserStorage('sessionStorage'),
  now = Date.now(),
) {
  const receipt = sanitizeDeletionReceipt(value)
  if (!receipt || !storage || !Number.isFinite(now)) return receipt

  try {
    storage.setItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY, JSON.stringify({
      expires_at: now + ACCOUNT_DELETION_RECEIPT_TTL_MS,
      receipt,
      version: 1,
    }))
  } catch {
    // The route-state copy still provides a truthful one-page confirmation.
  }
  return receipt
}

export function readDeletionReceipt(
  storage = browserStorage('sessionStorage'),
  now = Date.now(),
) {
  if (!storage || !Number.isFinite(now)) return null
  try {
    const raw = storage.getItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY)
    if (!raw) return null
    const envelope = JSON.parse(raw)
    const receipt = sanitizeDeletionReceipt(envelope?.receipt)
    if (
      envelope?.version !== 1
      || !Number.isFinite(envelope?.expires_at)
      || envelope.expires_at <= now
      || envelope.expires_at > now + ACCOUNT_DELETION_RECEIPT_TTL_MS
      || !receipt
    ) {
      storage.removeItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY)
      return null
    }
    return receipt
  } catch {
    try { storage.removeItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY) } catch {}
    return null
  }
}

export function clearDeletionReceipt(storage = browserStorage('sessionStorage')) {
  if (!storage) return
  try { storage.removeItem(ACCOUNT_DELETION_RECEIPT_STORAGE_KEY) } catch {}
}

export function clearOwnerScopedUiStorage(
  local = browserStorage('localStorage'),
  session = browserStorage('sessionStorage'),
) {
  for (const key of OWNER_LOCAL_STORAGE_KEYS) {
    try { local?.removeItem(key) } catch {}
  }
  for (const key of OWNER_SESSION_STORAGE_KEYS) {
    try { session?.removeItem(key) } catch {}
  }

  try {
    const reentryKeys = []
    for (let index = 0; index < (session?.length || 0); index += 1) {
      const key = session.key(index)
      if (key?.startsWith('reentry_checked_')) reentryKeys.push(key)
    }
    for (const key of reentryKeys) session.removeItem(key)
  } catch {}
}
