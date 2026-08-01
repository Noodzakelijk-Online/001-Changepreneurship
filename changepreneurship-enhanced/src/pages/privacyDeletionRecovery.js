const ACCOUNT_CONFIRMATION = 'DELETE MY ACCOUNT'

function publicError(result) {
  const value = result?.data?.error || result?.error
  return typeof value === 'string' && value.trim() ? value.trim() : null
}

export function deletionConfirmationText() {
  return ACCOUNT_CONFIRMATION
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
