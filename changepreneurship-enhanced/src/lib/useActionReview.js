import { useMemo, useSyncExternalStore } from 'react'
import { actionApprovalReview, actionReviewDeadline, createActionReviewClock } from './actionReview.js'

export function useActionReview(action, workspaceReview = false) {
  const pending = ['PROPOSED', 'REVIEWED'].includes(action?.approval_status)
  const deadline = pending ? actionReviewDeadline(action) : null
  const clock = useMemo(() => createActionReviewClock(deadline), [deadline])
  const now = useSyncExternalStore(clock.subscribe, clock.getSnapshot, clock.getSnapshot)
  return actionApprovalReview(action, { now, workspaceReview })
}
