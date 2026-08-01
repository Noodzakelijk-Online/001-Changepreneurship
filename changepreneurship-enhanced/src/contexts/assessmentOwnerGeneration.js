export function captureAssessmentOwnerGeneration(
  coordinator,
  session = null,
  isSessionCurrent = null,
) {
  const stamp = coordinator.stamp()
  return {
    session,
    stamp,
    isCurrent: () => (
      coordinator.isCurrent(stamp)
      && (
        typeof isSessionCurrent !== 'function'
        || isSessionCurrent(session)
      )
    ),
  }
}

export function runOwnerBoundCallback(
  entry,
  coordinator,
  isSessionCurrent = null,
) {
  if (
    !entry
    || typeof entry.callback !== 'function'
    || !coordinator.isCurrent(entry.stamp)
    || (
      typeof isSessionCurrent === 'function'
      && !isSessionCurrent(entry.session)
    )
  ) {
    return false
  }
  entry.callback()
  return true
}
