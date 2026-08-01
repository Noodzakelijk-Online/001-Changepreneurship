export function phaseRetryResultsSucceeded(results) {
  const values = Array.isArray(results) ? results : [results]
  return values.every(value => (
    Array.isArray(value)
      ? phaseRetryResultsSucceeded(value)
      : value?.success === true
  ))
}

export async function runRevisionBoundGeneration({
  expectedRevision,
  flush,
  getCurrentRevision,
  isCurrent = () => true,
  submit,
}) {
  const revisionIsCurrent = () => (
    isCurrent() && getCurrentRevision() === expectedRevision
  )
  if (!revisionIsCurrent()) return { stale: true, success: false }

  let syncResult
  try {
    syncResult = await flush()
  } catch (error) {
    if (!revisionIsCurrent()) return { stale: true, success: false }
    return {
      error: error?.message || 'The latest answers are not saved yet.',
      stale: false,
      success: false,
    }
  }
  if (!revisionIsCurrent() || syncResult?.stale) {
    return { stale: true, success: false }
  }
  if (!syncResult?.success) {
    return {
      error: syncResult?.error || 'The latest answers are not saved yet.',
      stale: false,
      success: false,
    }
  }

  let result
  try {
    result = await submit()
  } catch (error) {
    if (!revisionIsCurrent()) return { stale: true, success: false }
    return {
      error: error?.message || 'Could not generate result yet.',
      stale: false,
      success: false,
    }
  }
  if (!revisionIsCurrent()) return { stale: true, success: false }
  if (!result?.success) {
    return {
      error: result?.error || 'Could not generate result yet.',
      result,
      stale: false,
      success: false,
    }
  }
  return { result, stale: false, success: true }
}
