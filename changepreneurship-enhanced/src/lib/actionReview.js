// Presentation only. The authenticated server remains the approval authority.
export function actionReviewDeadline(action) {
  const value = action?.expires_at
  if (value == null) return null // Undated legacy records have no invented TTL.
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})?$/.test(value)) return NaN
  const calendar = Date.parse(`${value.slice(0, 10)}T00:00:00Z`)
  if (!Number.isFinite(calendar) || new Date(calendar).toISOString().slice(0, 10) !== value.slice(0, 10)
      || Number(value.slice(11, 13)) > 23 || Number(value.slice(14, 16)) > 59 || Number(value.slice(17, 19)) > 59) return NaN
  // Historical database-naive timestamps are UTC, never the viewer's timezone.
  return Date.parse(/[Zz]$|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`)
}

export function actionReviewPath(action) {
  return action?.workspace_id != null ? '/workspaces' : '/action-center'
}

export function actionApprovalReview(action, { now = Date.now(), workspaceReview = false } = {}) {
  let reason = null
  if (!['PROPOSED', 'REVIEWED'].includes(action?.approval_status)) reason = 'action.review.notPending'
  else if (action.is_stale) reason = 'action.review.stale'
  else {
    const deadline = actionReviewDeadline(action)
    if (!Number.isFinite(now) || (deadline !== null && !Number.isFinite(deadline))) reason = 'action.review.unavailable'
    else if (deadline !== null && deadline <= now) reason = 'action.review.expired'
    else if (workspaceReview && action.workspace_id == null) reason = 'action.review.scopeUnavailable'
    else if (!workspaceReview && action.workspace_id != null) reason = 'action.review.workspace'
  }
  return { canApprove: reason === null, reason, reviewPath: actionReviewPath(action) }
}

const HOLD_MESSAGES = {
  WORKSPACE_REVIEW_REQUIRED: 'action.sync.workspaceHold',
  ACTION_RESOLUTION_REQUIRED: 'action.sync.executionHold',
  AMBIGUOUS_DELIVERY_REQUIRES_RESOLUTION: 'action.sync.deliveryHold',
}

export function actionSyncResult(result) {
  if (!result?.success) return { ok: false, tone: 'error', error: result?.error || result?.data?.error, messageKey: 'action.error.sync' }
  const data = result.data
  if (!data || typeof data !== 'object' || Array.isArray(data)) return { ok: false, tone: 'error', messageKey: 'action.error.sync' }
  const rawHold = data.renewal_blocked
  const hold = rawHold == null ? null : (typeof rawHold === 'string' && rawHold.trim() ? rawHold : 'UNKNOWN_HOLD')
  if (!hold && typeof data.created !== 'boolean') return { ok: false, tone: 'error', messageKey: 'action.error.sync' }
  const refreshRequired = Boolean(data.source_refresh_required)
  const messageKey = hold
    ? (Object.hasOwn(HOLD_MESSAGES, hold) ? HOLD_MESSAGES[hold] : 'action.sync.unknownHold')
    : refreshRequired ? 'action.sync.refreshRequired'
      : data.created ? (data.stale_replaced ? 'action.sync.staleReplaced' : 'action.sync.created')
        : 'action.sync.upToDate'
  return { ok: true, tone: hold || refreshRequired ? 'warning' : 'success', messageKey,
    hold, refreshRequired, action: data.action || null }
}

export function syncHeldActionView(syncResult, {
  pending = [], history = [], showHistory = false, loading = false,
  pendingUnavailable = false, historyUnavailable = false,
} = {}) {
  const reported = syncResult?.hold ? syncResult.action : null
  if (!Number.isInteger(reported?.id) || reported.id < 1) return { action: null, showStandalone: false }
  const pendingMatch = pending.find(action => action.id === reported.id)
  const historyMatch = history.find(action => action.id === reported.id)
  const refreshed = !loading && ((!pendingUnavailable && pendingMatch) || (!historyUnavailable && historyMatch))
  return {
    action: refreshed || reported,
    showStandalone: !pendingMatch && !(showHistory && historyMatch),
  }
}

// Cached clock snapshot for React's external-store contract. No interval,
// network request or timer is started until the first subscriber mounts.
export function createActionReviewClock(deadline, {
  now = Date.now, setTimer = setTimeout, clearTimer = clearTimeout,
  focusTarget = globalThis.window, visibilityTarget = globalThis.document,
} = {}) {
  let snapshot = now()
  let timer = null
  const listeners = new Set()
  const stopTimer = () => { if (timer !== null) clearTimer(timer); timer = null }
  const update = () => {
    if (!listeners.size) return
    snapshot = now()
    stopTimer()
    if (Number.isFinite(deadline) && deadline > snapshot) {
      timer = setTimer(update, Math.min(deadline - snapshot, 2147483647))
    }
    for (const listener of listeners) listener()
  }
  return {
    getSnapshot: () => snapshot,
    subscribe(listener) {
      listeners.add(listener)
      if (listeners.size === 1) {
        focusTarget?.addEventListener('focus', update)
        visibilityTarget?.addEventListener('visibilitychange', update)
        update()
      }
      return () => {
        listeners.delete(listener)
        if (listeners.size === 0) {
          stopTimer()
          focusTarget?.removeEventListener('focus', update)
          visibilityTarget?.removeEventListener('visibilitychange', update)
        }
      }
    },
  }
}
