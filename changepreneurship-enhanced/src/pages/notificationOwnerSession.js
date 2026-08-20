export function notificationOwnerKey({
  isAuthenticated,
  sessionGeneration,
  userId,
}) {
  if (!isAuthenticated || userId === null || userId === undefined) return null
  if (!Number.isInteger(sessionGeneration)) return null
  return `${String(userId)}:${sessionGeneration}`
}

export async function runOwnerBoundRequest({
  isSessionCurrent,
  ownerSession,
  request,
}) {
  if (!isSessionCurrent(ownerSession)) {
    return { result: null, stale: true }
  }

  let result
  try {
    result = await request()
  } catch (error) {
    if (!isSessionCurrent(ownerSession)) {
      return { result: null, stale: true }
    }
    result = {
      success: false,
      error: error instanceof Error ? error.message : undefined,
    }
  }

  if (!isSessionCurrent(ownerSession)) {
    return { result: null, stale: true }
  }
  return { result, stale: false }
}
