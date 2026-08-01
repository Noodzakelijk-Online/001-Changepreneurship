const DEFAULT_LOAD_ERROR = 'Could not verify whether this result already exists.'
const DEFAULT_FRESHNESS_ERROR = 'Could not verify whether this result matches your latest answers.'

export function hasDeliverablePayload(value) {
  return Boolean(
    value
    && typeof value === 'object'
    && !Array.isArray(value)
    && Object.keys(value).length > 0,
  )
}

function isDeliverableFreshForPhaseData(result, deliverable, phaseDataResult) {
  const sourceUpdatedAt = phaseDataResult?.data?.updated_at
  if (!sourceUpdatedAt) return true

  const resultGeneratedAt = result?.data?.generated_at ?? deliverable?.generated_at
  const sourceTimestamp = Date.parse(sourceUpdatedAt)
  const resultTimestamp = Date.parse(resultGeneratedAt)
  return (
    Number.isFinite(sourceTimestamp)
    && Number.isFinite(resultTimestamp)
    && resultTimestamp >= sourceTimestamp
  )
}

export function resolveDeliverableLoadResult(result, resultKey, phaseDataResult = null) {
  if (!result?.success) {
    return {
      status: 'error',
      deliverable: null,
      error: result?.error || DEFAULT_LOAD_ERROR,
    }
  }
  if (phaseDataResult && !phaseDataResult.success) {
    return {
      status: 'error',
      deliverable: null,
      error: phaseDataResult.error || DEFAULT_FRESHNESS_ERROR,
    }
  }

  const deliverable = result.data?.[resultKey] ?? null
  if (hasDeliverablePayload(deliverable)) {
    if (!isDeliverableFreshForPhaseData(result, deliverable, phaseDataResult)) {
      return { status: 'idle', deliverable: null, error: null }
    }
    return { status: 'ready', deliverable, error: null }
  }
  return { status: 'idle', deliverable: null, error: null }
}

export function shouldGenerateDeliverable({
  attempted,
  deliverable,
  isComplete,
  status,
}) {
  return Boolean(
    isComplete
    && !attempted
    && !deliverable
    && status === 'idle',
  )
}

export function canAdvanceWithDeliverable({ deliverable, saveState, status }) {
  return Boolean(
    status === 'ready'
    && hasDeliverablePayload(deliverable)
    && saveState?.status !== 'saving'
    && saveState?.status !== 'error',
  )
}
