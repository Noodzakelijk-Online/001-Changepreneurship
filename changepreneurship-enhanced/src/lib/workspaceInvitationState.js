export const WORKSPACE_INVITATION_STORAGE_KEY =
  'changepreneurship_workspace_invitation_token'

const INVITATION_TOKEN_PATTERN = /^[A-Za-z0-9_-]{32,256}$/

function sessionStorageOrNull() {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage
  } catch {
    return null
  }
}

function acceptedMarkerKey(storageKey) {
  return `${storageKey}:accepted`
}

export function hasPendingWorkspaceInvitation(
  storageKey = WORKSPACE_INVITATION_STORAGE_KEY,
  storage = sessionStorageOrNull(),
) {
  if (!storage) return false
  try {
    return INVITATION_TOKEN_PATTERN.test(storage.getItem(storageKey) || '')
  } catch {
    return false
  }
}

export function markWorkspaceInvitationAccepted(
  storageKey = WORKSPACE_INVITATION_STORAGE_KEY,
  storage = sessionStorageOrNull(),
) {
  if (!storage) return false
  try {
    storage.setItem(acceptedMarkerKey(storageKey), '1')
    return true
  } catch {
    return false
  }
}

export function hasWorkspaceInvitationAccepted(
  storageKey = WORKSPACE_INVITATION_STORAGE_KEY,
  storage = sessionStorageOrNull(),
) {
  if (!storage) return false
  try {
    return storage.getItem(acceptedMarkerKey(storageKey)) === '1'
  } catch {
    return false
  }
}

export function consumeWorkspaceInvitationAccepted(
  storageKey = WORKSPACE_INVITATION_STORAGE_KEY,
  storage = sessionStorageOrNull(),
) {
  if (!storage) return false
  try {
    const accepted = hasWorkspaceInvitationAccepted(storageKey, storage)
    if (accepted) storage.removeItem(acceptedMarkerKey(storageKey))
    return accepted
  } catch {
    return false
  }
}
