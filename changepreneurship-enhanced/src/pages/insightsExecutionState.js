// Display and same-page dispatch restraint only. The server remains authoritative
// for execution, billing, reconciliation and all future request authorization.
const blocks = Object.freeze({
  execution_pending: Object.freeze({ kind: 'execution_pending',
    titleKey: 'insights.execution.pendingTitle', messageKey: 'insights.execution.pending' }),
  reconciliation_pending: Object.freeze({ kind: 'reconciliation_pending',
    titleKey: 'insights.execution.reconciliationTitle', messageKey: 'insights.execution.reconciliation' }),
  outcome_unknown: Object.freeze({ kind: 'outcome_unknown',
    titleKey: 'insights.execution.pendingTitle', messageKey: 'insights.execution.unknown' }),
  retry_blocked: Object.freeze({ kind: 'retry_blocked',
    titleKey: 'insights.execution.unavailableTitle', messageKey: 'insights.execution.unavailable' }),
});

export function classifyInsightsExecutionBlock(result, { approvedRequest = false } = {}) {
  const data = result?.data;
  if (data?.error_code === 'AI_EXECUTION_UNCONFIRMED' || data?.execution_status === 'pending') {
    return blocks.execution_pending;
  }
  if (data?.reconciliation_required === true || data?.error_code === 'BILLING_RECONCILIATION_REQUIRED') {
    return blocks.reconciliation_pending;
  }
  if (data?.retryable === false) return blocks.retry_blocked;
  if (result?.outcomeUnconfirmed === true) return blocks.outcome_unknown;
  // Approval is local initiating-request context, never a server-provided flag.
  // A proxy/server error or an empty successful body is not a receipt proving
  // that the approved work did not run. Do not change the shared API contract.
  if (approvedRequest === true && (
    (result?.success === false && data?.retryable !== true
      && (result.status === 408 || (result.status >= 500 && result.status <= 599)))
    || (result?.success === true && !data?.report)
  )) return blocks.outcome_unknown;
  return null;
}

export function createInsightsRequestGate() {
  let busy = false;
  let blocked = null;
  return Object.freeze({
    get busy() { return busy; },
    get blocked() { return blocked; },
    begin() {
      if (busy || blocked) return false;
      busy = true;
      return true;
    },
    observe(result, context) {
      // A later clear/status/quote/cooldown is not retry or refund authority.
      blocked ||= classifyInsightsExecutionBlock(result, context);
      return blocked;
    },
    finish() { busy = false; },
  });
}
