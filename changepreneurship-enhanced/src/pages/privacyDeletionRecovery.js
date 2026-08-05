import {
  sanitizeCompletedDeletionReceipt,
  sanitizeDeletionOperationId,
} from '../lib/accountDeletionState.js'

const ACCOUNT_CONFIRMATION = 'DELETE MY ACCOUNT'
const DEFAULT_RECOVERY_TIMEOUT_MS = 10_000
const MAX_RECOVERY_TIMEOUT_MS = 60_000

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
      const result = response.ok
        ? { success: true, data, status: response.status }
        : {
            success: false,
            data,
            error: data?.error || raw?.error || `HTTP ${response.status}`,
            status: response.status,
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
  return status === null || result?.data?.code === 'deletion_status_unknown'
}

export function buildDeletionRecovery(result) {
  const status = Number.isInteger(result?.status) ? result.status : null
  const code = result?.data?.code || null
  const error = publicError(result)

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
    return {
      kind: 'recovery_rate_limited',
      title: 'Wait before checking deletion status again',
      message: error || 'Deletion status checks are temporarily rate limited.',
      nextAction: 'Wait for the retry time shown by the server, then check status once. Do not resubmit account deletion.',
      safeToRetry: false,
      requiresManualAction: false,
      canCheckStatus: true,
    }
  }

  if (error && /no account data was changed/i.test(error)) {
    return {
      kind: 'rolled_back',
      title: 'Account deletion did not run',
      message: error,
      nextAction: 'Your account is unchanged. Check your connection and retry once. If the same error returns, contact support instead of repeating the request.',
      safeToRetry: true,
      requiresManualAction: false,
    }
  }

  if (isDeletionOutcomeAmbiguous(result)) {
    return {
      kind: 'ambiguous_network',
      title: 'Deletion status could not be confirmed',
      message: 'The connection ended before the server response arrived. The deletion may already have completed.',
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
