import {
  sanitizeCompletedDeletionReceipt,
  sanitizeDeletionOperationId,
} from '../lib/accountDeletionState.js'
import {
  createRetryDeadline,
  normalizeRetryAfterSeconds,
} from '../utils/retryCooldown.js'

const ACCOUNT_CONFIRMATION = 'DELETE MY ACCOUNT'
const DEFAULT_RECOVERY_TIMEOUT_MS = 10_000
const MAX_RECOVERY_TIMEOUT_MS = 60_000
const RETRY_CLASSIFICATIONS = new Set([
  'deletion_incomplete_cache_fenced',
  'deletion_cache_boundary_unconfirmed',
  'deletion_rate_limited',
])

export function buildSecureDeletionRecoveryUnavailable({
  requestSent = false,
} = {}) {
  if (requestSent) {
    return Object.freeze({
      kind: 'secure_recovery_lost_after_request',
      title: 'Account deletion status needs support',
      message: 'An earlier account deletion request was sent, but this browser no longer has the protected recovery state required to verify or retry it.',
      nextAction: 'Do not start a new deletion operation. Contact support to confirm the account status and recover the original operation if possible.',
      safeToRetry: false,
      requiresManualAction: true,
      actionHref: '/help',
      actionLabel: 'Open help',
    })
  }

  return Object.freeze({
    kind: 'secure_recovery_unavailable',
    title: 'Secure account deletion is unavailable',
    message: 'This browser did not save the recovery key required to verify an irreversible deletion. No deletion request was sent.',
    nextAction: 'Allow session storage for this site, then reload this page and try again.',
    safeToRetry: false,
    requiresManualAction: true,
  })
}

function publicError(result) {
  const value = result?.data?.error || result?.error
  return typeof value === 'string' && value.trim() ? value.trim() : null
}

export function deletionConfirmationText() {
  return ACCOUNT_CONFIRMATION
}

export async function requestDeletionReceiptRecovery(
  operationId,
  {
    apiBaseUrl = '/api',
    fetchImpl = globalThis.fetch,
    timeoutMs = DEFAULT_RECOVERY_TIMEOUT_MS,
  } = {},
) {
  const canonicalOperationId = sanitizeDeletionOperationId(operationId)
  if (!canonicalOperationId || typeof fetchImpl !== 'function') {
    return {
      receipt: null,
      result: { success: false, error: 'Deletion recovery is unavailable.' },
    }
  }

  const boundedTimeoutMs = Number.isFinite(timeoutMs)
    ? Math.min(Math.max(timeoutMs, 1), MAX_RECOVERY_TIMEOUT_MS)
    : DEFAULT_RECOVERY_TIMEOUT_MS
  const abortController = typeof globalThis.AbortController === 'function'
    ? new globalThis.AbortController()
    : null
  const timeoutError = new Error('Deletion recovery timed out.')
  let timeoutId = null

  try {
    const request = (async () => {
      const response = await fetchImpl(
        `${String(apiBaseUrl).replace(/\/+$/, '')}/v1/privacy/delete-account/recover`,
        {
          method: 'POST',
          credentials: 'omit',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ deletion_operation_id: canonicalOperationId }),
          ...(abortController ? { signal: abortController.signal } : {}),
        },
      )
      let raw = null
      try { raw = await response.json() } catch {}
      const data = raw && typeof raw === 'object' && 'data' in raw
        ? raw.data
        : raw
      const retryAfterSeconds = response.status === 429
        ? normalizeRetryAfterSeconds(
            raw?.retry_after_seconds
              ?? data?.retry_after_seconds
              ?? response.headers?.get?.('Retry-After'),
            60,
          )
        : null
      const result = response.ok
        ? { success: true, data, status: response.status }
        : {
            success: false,
            data,
            error: data?.error || raw?.error || `HTTP ${response.status}`,
            status: response.status,
            ...(retryAfterSeconds ? { retryAfterSeconds } : {}),
          }
      return {
        receipt: result.success
          ? sanitizeCompletedDeletionReceipt(result.data)
          : null,
        result,
      }
    })()
    const timeout = new Promise((_, reject) => {
      timeoutId = globalThis.setTimeout(() => {
        abortController?.abort()
        reject(timeoutError)
      }, boundedTimeoutMs)
    })
    return await Promise.race([request, timeout])
  } catch (error) {
    return {
      receipt: null,
      result: {
        success: false,
        error: error === timeoutError
          ? timeoutError.message
          : error instanceof Error
            ? error.message
            : 'Deletion recovery failed.',
      },
    }
  } finally {
    if (timeoutId !== null) globalThis.clearTimeout(timeoutId)
  }
}

export function isDeletionOutcomeAmbiguous(result) {
  const status = Number.isInteger(result?.status) ? result.status : null
  return result?.stale === true
    || status === null
    || result?.data?.code === 'deletion_status_unknown'
}

export function buildDeletionRecovery(
  result,
  {
    deletionRequest = false,
    recoveryRetryNotBefore = null,
    retryClassification = null,
    retryNotBefore = null,
    executionPending = null,
    now = Date.now(),
  } = {},
) {
  const status = Number.isInteger(result?.status) ? result.status : null
  const code = result?.data?.code || null
  const error = publicError(result)
  const persistedRetryClassification = RETRY_CLASSIFICATIONS.has(retryClassification)
    ? retryClassification
    : null

  if (result?.recoveryStatePersistenceFailed) {
    return buildSecureDeletionRecoveryUnavailable({ requestSent: true })
  }

  if (code === 'active_subscription') {
    return {
      kind: 'billing_action',
      title: 'Cancel recurring billing before deleting',
      message: error || 'An active recurring billing agreement is blocking account deletion.',
      nextAction: 'Open billing, cancel the recurring agreement with the payment provider, wait for the cancellation to appear here, then start deletion again.',
      safeToRetry: false,
      requiresManualAction: true,
      actionHref: '/billing',
      actionLabel: 'Review billing',
    }
  }

  if (code === 'pending_credit_checkout') {
    return {
      kind: 'billing_pending',
      title: 'Wait for the payment status to settle',
      message: error || 'A credit checkout is still payable or awaiting reconciliation.',
      nextAction: 'Do not submit deletion again yet. Close any checkout window, review billing, and wait for the payment to complete or expire before returning here.',
      safeToRetry: false,
      requiresManualAction: true,
      actionHref: '/billing',
      actionLabel: 'Review billing',
    }
  }

  if (status === 401) {
    return {
      kind: 'session',
      title: 'Sign in before trying again',
      message: 'Your session ended before deletion could be confirmed.',
      nextAction: 'Sign in again. If the account still exists, return here and restart deletion. If sign-in fails with the correct credentials, contact support to confirm the account status.',
      safeToRetry: false,
      requiresManualAction: true,
      actionHref: '/login',
      actionLabel: 'Sign in',
    }
  }

  if (status === 429) {
    if (deletionRequest || persistedRetryClassification) {
      const authorizedClassification = deletionRequest
        ? 'deletion_rate_limited'
        : persistedRetryClassification
      const directRetryNotBefore = deletionRequest
        ? createRetryDeadline(result?.retryAfterSeconds || 60, now)
        : retryNotBefore
      return {
        kind: 'deletion_rate_limited',
        title: 'Wait before retrying account deletion',
        message: error || 'The deletion request is temporarily rate limited.',
        nextAction: 'Wait for the retry time shown by the server, then retry the same protected deletion operation ID. Do not start a new deletion operation.',
        safeToRetry: true,
        preserveOperationId: true,
        retryClassification: authorizedClassification,
        retryNotBefore: directRetryNotBefore,
        requiresManualAction: false,
      }
    }
    return {
      kind: 'recovery_rate_limited',
      title: 'Wait before checking deletion status again',
      message: error || 'Deletion status checks are temporarily rate limited.',
      nextAction: 'Wait for the retry time shown by the server, then check status once. Do not resubmit account deletion.',
      safeToRetry: false,
      requiresManualAction: false,
      canCheckStatus: true,
      recoveryRetryNotBefore: recoveryRetryNotBefore
        || result?.recoveryRetryNotBefore
        || createRetryDeadline(result?.retryAfterSeconds || 60, now),
    }
  }

  if (
    code === 'ai_execution_stop_pending'
    || code === 'ai_execution_reconciliation_pending'
    || ['ai_execution_stop_pending', 'ai_execution_reconciliation_pending'].includes(executionPending)
  ) {
    const pending = ['ai_execution_stop_pending', 'ai_execution_reconciliation_pending'].includes(code)
      ? code : executionPending
    const messageKey = code === pending
      ? pending === 'ai_execution_stop_pending' ? 'privacy.deletion.execution.stop' : 'privacy.deletion.execution.outcome'
      : 'privacy.deletion.execution.earlier'
    return {
      kind: 'ai_execution_pending',
      executionPending: pending,
      title: 'Account deletion is waiting for AI execution checks',
      titleKey: 'privacy.deletion.execution.title',
      message: code === pending
        ? 'Account deletion is not complete. Local execution or its provider/credit outcome is still unresolved.'
        : 'An earlier deletion request was paused for AI execution checks. Its current status has not been confirmed.',
      messageKey,
      nextAction: 'Review the authenticated AI execution status. Do not submit account deletion again. If the blocker clears, contact support before continuing the same protected operation.',
      nextActionKey: 'privacy.deletion.execution.next',
      safeToRetry: false,
      preserveOperationId: true,
      canCheckStatus: true,
      requiresManualAction: true,
      actionHref: '/consent-settings',
      actionLabel: 'Review AI execution status',
      actionLabelKey: 'privacy.deletion.execution.action',
    }
  }

  if (
    code === 'deletion_incomplete_cache_fenced'
    || code === 'deletion_cache_boundary_unconfirmed'
    || persistedRetryClassification
  ) {
    const authorizedClassification = RETRY_CLASSIFICATIONS.has(code)
      ? code
      : persistedRetryClassification
    const rateLimitedRetry = authorizedClassification === 'deletion_rate_limited'
    return {
      kind: rateLimitedRetry
        ? 'deletion_rate_limited'
        : authorizedClassification === 'deletion_incomplete_cache_fenced'
          ? 'cache_fenced_retry'
          : 'cache_boundary_unconfirmed',
      title: rateLimitedRetry
        ? 'Wait before retrying account deletion'
        : 'Account deletion did not complete',
      message: error || (rateLimitedRetry
        ? 'The earlier deletion request was rate limited.'
        : 'The deletion safety boundary could not be completed.'),
      nextAction: rateLimitedRetry
        ? 'Wait before retrying the same protected deletion operation ID. Do not start a new deletion operation.'
        : 'Resolve the temporary service failure, then retry the same protected deletion operation ID. Do not start a new deletion operation.',
      safeToRetry: true,
      preserveOperationId: true,
      retryClassification: authorizedClassification,
      retryNotBefore: rateLimitedRetry ? retryNotBefore : null,
      requiresManualAction: false,
    }
  }

  if (isDeletionOutcomeAmbiguous(result)) {
    return {
      kind: 'ambiguous_network',
      title: 'Deletion status could not be confirmed',
      message: 'A complete deletion receipt is not available. The deletion may already have completed; its status is not confirmed.',
      nextAction: 'The app checked the durable recovery receipt automatically, but it is not available yet. Wait briefly, then check status again. Do not resubmit account deletion.',
      safeToRetry: false,
      requiresManualAction: false,
      canCheckStatus: true,
    }
  }

  return {
    kind: 'unconfirmed_server',
    title: 'Deletion was not confirmed',
    message: error || 'The server did not return a complete deletion receipt.',
    nextAction: 'Do not repeat this irreversible request. Contact support to confirm the account status before trying again.',
    safeToRetry: false,
    requiresManualAction: true,
    actionHref: '/help',
    actionLabel: 'Open help',
  }
}
