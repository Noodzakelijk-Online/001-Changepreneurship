export const MAX_RETRY_AFTER_SECONDS = 86_400

export function normalizeRetryAfterSeconds(value, fallback = 0) {
  if (value === null || value === undefined || value === '') return fallback

  const seconds = Number(value)
  if (!Number.isFinite(seconds)) return fallback
  return Math.min(MAX_RETRY_AFTER_SECONDS, Math.max(1, Math.ceil(seconds)))
}

export function createRetryDeadline(retryAfterSeconds, now = Date.now()) {
  const seconds = normalizeRetryAfterSeconds(retryAfterSeconds)
  return seconds ? now + (seconds * 1_000) : null
}

export function secondsUntilRetry(retryAt, now = Date.now()) {
  const deadline = Number(retryAt)
  if (!Number.isFinite(deadline) || deadline <= now) return 0
  return Math.min(
    MAX_RETRY_AFTER_SECONDS,
    Math.max(1, Math.ceil((deadline - now) / 1_000)),
  )
}

function sessionStorageOrNull() {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage
  } catch {
    return null
  }
}

export function readRetryDeadline(storageKey, storage, now = Date.now()) {
  const target = storage === undefined ? sessionStorageOrNull() : storage
  if (!storageKey || !target) return null

  try {
    const deadline = Number(target.getItem(storageKey))
    if (!Number.isFinite(deadline) || deadline <= now) {
      target.removeItem(storageKey)
      return null
    }
    return deadline
  } catch {
    return null
  }
}

export function persistRetryDeadline(storageKey, retryAt, storage, now = Date.now()) {
  const target = storage === undefined ? sessionStorageOrNull() : storage
  const deadline = Number(retryAt)
  if (!storageKey || !target || !Number.isFinite(deadline) || deadline <= now) {
    return false
  }

  try {
    target.setItem(storageKey, String(deadline))
    return true
  } catch {
    return false
  }
}
