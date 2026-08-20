export function isSameSession(left, right) {
  return Boolean(
    left
    && right
    && left.token === right.token
    && left.generation === right.generation,
  )
}

export function queueSessionValue(
  pendingValues,
  questionId,
  value,
  ownerSession,
  currentSession = ownerSession,
) {
  if (!isSameSession(ownerSession, currentSession)) return false
  pendingValues[questionId] = {
    value,
    session: {
      token: ownerSession?.token ?? null,
      generation: ownerSession?.generation ?? -1,
    },
  }
  return true
}

export function collectCurrentSessionBatch(pendingValues, currentSession) {
  const responses = {}
  const entries = {}
  let discardedStaleValues = false

  Object.entries(pendingValues).forEach(([questionId, entry]) => {
    if (!isSameSession(entry?.session, currentSession)) {
      delete pendingValues[questionId]
      discardedStaleValues = true
      return
    }
    responses[questionId] = entry.value
    entries[questionId] = entry
  })

  return {
    discardedStaleValues,
    entries,
    responses,
    session: currentSession,
  }
}

export function clearSessionBatch(pendingValues, batch) {
  Object.entries(batch?.entries || {}).forEach(([questionId, entry]) => {
    if (pendingValues[questionId] === entry) {
      delete pendingValues[questionId]
    }
  })
}
