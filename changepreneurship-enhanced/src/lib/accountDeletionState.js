const RECEIPT_ID_PATTERN = /^del_[0-9a-f]{32}$/
const RECEIPT_TIMESTAMP_PATTERN =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/
const OPERATION_ID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

export const ACCOUNT_DELETION_RECEIPT_STORAGE_KEY =
  'changepreneurship_account_deletion_receipt_v1'
export const ACCOUNT_DELETION_OPERATION_STORAGE_KEY =
  'changepreneurship_account_deletion_operation_v1'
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

export function createDeletionOperationId(cryptoProvider = globalThis.crypto) {
  const operationId = cryptoProvider?.randomUUID?.()
  const sanitized = sanitizeDeletionOperationId(operationId)
  if (!sanitized) throw new Error('Secure deletion recovery is unavailable')
  return sanitized
}

export function storeDeletionOperationId(
  value,
  storage = browserStorage('sessionStorage'),
  now = Date.now(),
) {
  const operationId = sanitizeDeletionOperationId(value)
  if (!operationId || !storage || !Number.isFinite(now)) return null
  try {
    storage.setItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY, JSON.stringify({
      expires_at: now + ACCOUNT_DELETION_RECEIPT_TTL_MS,
      operation_id: operationId,
      version: 1,
    }))
  } catch {
    return null
  }
  return operationId
}

export function readDeletionOperationId(
  storage = browserStorage('sessionStorage'),
  now = Date.now(),
) {
  if (!storage || !Number.isFinite(now)) return null
  try {
    const envelope = JSON.parse(
      storage.getItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) || 'null',
    )
    const operationId = sanitizeDeletionOperationId(envelope?.operation_id)
    if (
      envelope?.version !== 1
      || !Number.isFinite(envelope?.expires_at)
      || envelope.expires_at <= now
      || envelope.expires_at > now + ACCOUNT_DELETION_RECEIPT_TTL_MS
      || !operationId
    ) {
      storage.removeItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY)
      return null
    }
    return operationId
  } catch {
    try { storage.removeItem(ACCOUNT_DELETION_OPERATION_STORAGE_KEY) } catch {}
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
