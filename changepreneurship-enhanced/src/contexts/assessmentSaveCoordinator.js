import {
  createRetryDeadline,
  normalizeRetryAfterSeconds,
} from '../utils/retryCooldown.js'

export function createAssessmentSaveCoordinator(
  onStateChange = () => {},
  now = () => Date.now(),
) {
  let ownerId = null
  let generation = 0
  let nextRequestId = 0
  let queues = {}
  let pending = {}
  let failures = {}
  let latestRequestIds = {}
  let phaseCooldowns = {}

  const getPhaseRetryAt = phase => phaseCooldowns[phase] || 0

  const emit = (phase) => {
    const pendingCount = pending[phase]?.size || 0
    const phaseFailures = Object.values(failures[phase] || {})
    const failureCount = phaseFailures.length
    const rateLimitedFailures = phaseFailures.filter(failure => failure.status === 429)
    const phaseRetryAt = getPhaseRetryAt(phase)
    const rateLimited = phaseRetryAt > now() || rateLimitedFailures.length > 0
    const retryAt = rateLimited
      ? Math.max(
          phaseRetryAt,
          ...rateLimitedFailures.map(failure => failure.retryAt || 0),
        )
      : null
    onStateChange(
      phase,
      failureCount || rateLimited
        ? {
            status: 'error',
            error: rateLimited
              ? 'Saving is temporarily rate limited.'
              : 'Your latest answer is not saved yet.',
            rateLimited,
            retryAt,
          }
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
    phaseCooldowns = {}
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
    const existingRetryAt = getPhaseRetryAt(phase)
    if (existingRetryAt > now()) {
      if (!failures[phase]) failures[phase] = {}
      failures[phase][key] = {
        request: queuedRequest,
        retryAt: existingRetryAt,
        status: 429,
      }
      emit(phase)
      return Promise.resolve({
        success: false,
        status: 429,
        retryAt: existingRetryAt,
      })
    }
    if (failures[phase]) delete failures[phase][key]
    if (!pending[phase]) pending[phase] = new Set()
    pending[phase].add(requestId)
    emit(phase)

    const previous = queues[phase] || Promise.resolve()
    const queued = previous
      .catch(() => undefined)
      .then(async () => {
        if (!isCurrent(queuedRequest)) return { success: false, stale: true }

        const queuedRetryAt = getPhaseRetryAt(phase)
        if (queuedRetryAt > now()) {
          pending[phase]?.delete(requestId)
          if (latestRequestIds[phase]?.[key] === requestId) {
            if (!failures[phase]) failures[phase] = {}
            failures[phase][key] = {
              request: queuedRequest,
              retryAt: queuedRetryAt,
              status: 429,
            }
          }
          emit(phase)
          return {
            success: false,
            status: 429,
            retryAt: queuedRetryAt,
          }
        }

        let result
        try {
          result = await persist(queuedRequest)
        } catch (error) {
          result = { success: false, error }
        }

        if (!isCurrent(queuedRequest)) return { success: false, stale: true }

        pending[phase]?.delete(requestId)
        const status = Number(result?.status ?? result?.error?.status) || null
        let rateLimitRetryAt = null
        if (status === 429) {
          const retryAfterSeconds = normalizeRetryAfterSeconds(
            result?.retryAfterSeconds ?? result?.error?.retryAfterSeconds,
            60,
          )
          const nextRetryAt = createRetryDeadline(retryAfterSeconds, now())
          phaseCooldowns[phase] = Math.max(
            getPhaseRetryAt(phase),
            nextRetryAt,
          )
          rateLimitRetryAt = phaseCooldowns[phase]
        }
        if (latestRequestIds[phase]?.[key] === requestId) {
          if (result?.success) {
            delete failures[phase]?.[key]
          } else if (!result?.stale) {
            if (!failures[phase]) failures[phase] = {}
            failures[phase][key] = {
              error: result?.error,
              request: queuedRequest,
              retryAt: status === 429 ? rateLimitRetryAt : null,
              status,
            }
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
      failure => (
        latestRequestIds[phase]?.[failure.request.key]
        === failure.request.requestId
      ),
    )
    const ready = retryable.filter(failure => (
      !failure.retryAt || failure.retryAt <= now()
    ))
    if (!ready.length) {
      emit(phase)
      return Promise.resolve(retryable.map(failure => ({
        success: false,
        status: failure.status,
        retryAt: failure.retryAt,
      })))
    }
    return Promise.all(ready.map((failure) => {
      const { request } = failure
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
