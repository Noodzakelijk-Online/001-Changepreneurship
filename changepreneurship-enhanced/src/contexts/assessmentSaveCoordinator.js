export function createAssessmentSaveCoordinator(onStateChange = () => {}) {
  let ownerId = null
  let generation = 0
  let nextRequestId = 0
  let queues = {}
  let pending = {}
  let failures = {}
  let latestRequestIds = {}

  const emit = (phase) => {
    const pendingCount = pending[phase]?.size || 0
    const failureCount = Object.keys(failures[phase] || {}).length
    onStateChange(
      phase,
      failureCount
        ? { status: 'error', error: 'Your latest answer is not saved yet.' }
        : pendingCount
          ? { status: 'saving' }
          : { status: 'saved' },
    )
  }

  const reset = (nextOwnerId = null) => {
    ownerId = nextOwnerId
    generation += 1
    queues = {}
    pending = {}
    failures = {}
    latestRequestIds = {}
  }

  const isCurrent = (requestOrStamp) => (
    requestOrStamp?.ownerId === ownerId
    && requestOrStamp?.generation === generation
  )

  const enqueue = (request, persist) => {
    const queuedRequest = {
      ...request,
      ownerId,
      generation,
      requestId: ++nextRequestId,
    }
    const { phase, key, requestId } = queuedRequest

    if (!latestRequestIds[phase]) latestRequestIds[phase] = {}
    latestRequestIds[phase][key] = requestId
    if (failures[phase]) delete failures[phase][key]
    if (!pending[phase]) pending[phase] = new Set()
    pending[phase].add(requestId)
    emit(phase)

    const previous = queues[phase] || Promise.resolve()
    const queued = previous
      .catch(() => undefined)
      .then(async () => {
        if (!isCurrent(queuedRequest)) return { success: false, stale: true }

        let result
        try {
          result = await persist(queuedRequest)
        } catch (error) {
          result = { success: false, error }
        }

        if (!isCurrent(queuedRequest)) return { success: false, stale: true }

        pending[phase]?.delete(requestId)
        if (latestRequestIds[phase]?.[key] === requestId) {
          if (result?.success) {
            delete failures[phase]?.[key]
          } else if (!result?.stale) {
            if (!failures[phase]) failures[phase] = {}
            failures[phase][key] = queuedRequest
          }
        }
        emit(phase)
        return result
      })

    queues[phase] = queued
    return queued
  }

  const retry = (phase, persist) => {
    const retryable = Object.values(failures[phase] || {}).filter(
      request => latestRequestIds[phase]?.[request.key] === request.requestId,
    )
    return Promise.all(retryable.map((request) => {
      delete failures[phase][request.key]
      const {
        requestId: _requestId,
        ownerId: _ownerId,
        generation: _generation,
        ...retryRequest
      } = request
      return enqueue(retryRequest, persist)
    }))
  }

  return {
    enqueue,
    getOwnerId: () => ownerId,
    hasOutstanding: phase => (
      Boolean(pending[phase]?.size)
      || Boolean(Object.keys(failures[phase] || {}).length)
    ),
    isCurrent,
    reset,
    retry,
    stamp: () => ({ ownerId, generation }),
  }
}
