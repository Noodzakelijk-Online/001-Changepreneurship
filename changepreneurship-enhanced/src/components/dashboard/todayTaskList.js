import { resolveActionPath } from '../../lib/assessmentPhases.js'

/**
 * Build a short dashboard summary from the platform's existing computed state.
 * This is deliberately presentation-only: it does not create or persist tasks.
 */
export function buildTodayTasks({ nextAction, blockers = [], pendingActions = [] } = {}) {
  const tasks = []

  if (nextAction) {
    tasks.push({
      id: 'next-action',
      kind: 'recommended',
      title: nextAction.message || nextAction.title || null,
      titleKey: 'dashboard.todayTasks.continue',
      detailKey: 'dashboard.todayTasks.recommended',
      href: resolveActionPath(nextAction, '/assessment'),
    })
  }

  if (blockers.length > 0) {
    const firstBlocker = blockers[0]
    tasks.push({
      id: 'active-blockers',
      kind: 'blocker',
      title: firstBlocker.message || firstBlocker.dimension || null,
      titleKey: 'dashboard.todayTasks.reviewBlocker',
      detailKey: blockers.length === 1
        ? 'dashboard.todayTasks.oneActiveBlocker'
        : 'dashboard.todayTasks.activeBlockers',
      detailValues: { count: blockers.length },
      href: '/evidence-ledger',
    })
  }

  if (pendingActions.length > 0) {
    tasks.push({
      id: 'pending-actions',
      kind: 'approval',
      titleKey: pendingActions.length === 1
        ? 'dashboard.todayTasks.reviewOneAction'
        : 'dashboard.todayTasks.reviewActions',
      titleValues: { count: pendingActions.length },
      detailKey: 'dashboard.todayTasks.approvalSafety',
      href: '/action-center',
    })
  }

  return tasks
}
