export const COMMITMENT_DISCLOSURE_VERSION = 'commitment-confirmation-v1'

export const COMMITMENT_TYPES = Object.freeze([
  'QUIT_JOB',
  'INCORPORATE',
  'TAKE_LOAN',
  'SIGN_LEASE',
  'ACCEPT_INVESTMENT',
  'HIRE_DEVELOPER',
  'BUY_INVENTORY',
  'PAID_ADS',
  'PUBLIC_LAUNCH',
  'SEND_INVESTOR_MATERIALS',
])

export function commitmentTypeForAction(action) {
  const directType = typeof action?.action_type === 'string'
    ? action.action_type.trim().toUpperCase()
    : ''
  if (COMMITMENT_TYPES.includes(directType)) return directType

  const explicitType = typeof action?.action_data?.commitment_type === 'string'
    ? action.action_data.commitment_type.trim().toUpperCase()
    : ''
  return COMMITMENT_TYPES.includes(explicitType) ? explicitType : null
}
