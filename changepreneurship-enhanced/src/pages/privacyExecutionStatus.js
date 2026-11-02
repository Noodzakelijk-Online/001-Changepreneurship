/** Runtime observations only: never deletion, retry, refund or cancellation authority. */
export function parsePrivacyExecutionStatus(value) {
  if (!value || typeof value !== 'object' || value.version !== 1
    || !['confirmation_pending', 'outcome_pending', 'no_execution_blocker'].includes(value.state)
    || ['local_execution_pending', 'local_stop_pending', 'reconciliation_pending']
      .some(key => typeof value[key] !== 'boolean')
    || value.remote_cancellation_confirmed !== false
    || value.local_execution_pending !== (value.state === 'confirmation_pending')
    || (value.local_stop_pending && !value.local_execution_pending)
    || (value.state === 'outcome_pending' && !value.reconciliation_pending)
    || (value.state === 'no_execution_blocker' && value.reconciliation_pending)) {
    throw new Error('Privacy execution status unavailable')
  }
  return Object.freeze({
    version: 1,
    state: value.state,
    local_execution_pending: value.local_execution_pending,
    local_stop_pending: value.local_stop_pending,
    reconciliation_pending: value.reconciliation_pending,
    remote_cancellation_confirmed: false,
  })
}

export function privacyExecutionMessageKey(execution) {
  const value = parsePrivacyExecutionStatus(execution)
  return value.local_stop_pending ? 'privacy.execution.stopping'
    : value.local_execution_pending ? 'privacy.execution.running'
      : value.reconciliation_pending ? 'privacy.execution.outcome'
        : 'privacy.execution.noBlocker'
}
