/** Localized display copy only. Never changes recovery or mutation authority. */
export const PRIVACY_RECOVERY_COPY = Object.freeze({
  secure_recovery_unavailable: 'secureUnavailable',
  secure_recovery_lost_after_request: 'secureLost',
  billing_action: 'billingAction',
  billing_pending: 'billingPending',
  session: 'session',
  deletion_rate_limited: 'deletionRateLimited',
  recovery_rate_limited: 'recoveryRateLimited',
  cache_fenced_retry: 'cache',
  cache_boundary_unconfirmed: 'cache',
  ambiguous_network: 'ambiguous',
  unconfirmed_server: 'unconfirmed',
  ai_execution_pending: 'execution',
})

const EXECUTION_MESSAGES = new Set([
  'privacy.deletion.execution.stop',
  'privacy.deletion.execution.outcome',
  'privacy.deletion.execution.earlier',
])

export function deletionRecoveryCopy(recovery, t) {
  const kind = Object.hasOwn(PRIVACY_RECOVERY_COPY, recovery?.kind)
    ? PRIVACY_RECOVERY_COPY[recovery.kind] : 'unconfirmed'
  if (kind === 'execution') {
    return Object.freeze({
      title: t('privacy.deletion.execution.title'),
      message: t(EXECUTION_MESSAGES.has(recovery.messageKey)
        ? recovery.messageKey : 'privacy.deletion.execution.earlier'),
      nextAction: t('privacy.deletion.execution.next'),
      actionLabel: t('privacy.deletion.execution.action'),
    })
  }
  const action = kind === 'billingAction' || kind === 'billingPending' ? 'billing'
    : kind === 'session' ? 'signIn' : 'help'
  return Object.freeze({
    title: t(`privacy.recovery.${kind}.title`),
    message: t(`privacy.recovery.${kind}.message`),
    nextAction: t(`privacy.recovery.${kind}.next`),
    actionLabel: t(`privacy.recovery.action.${action}`),
  })
}
