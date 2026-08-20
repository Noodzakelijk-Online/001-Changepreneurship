const PHASE_SAVE_TIMEOUT_MS = 30_000
const PHASE_GENERATION_TIMEOUT_MS = 90_000
const PHASE_SAVE_TIMEOUT_ERROR =
  'Saving the latest answers took too long. Try saving again.'
const PHASE_GENERATION_TIMEOUT_ERROR =
  'Generating the result took too long. Try again.'

function createChannel(dataEndpoint, sessionGeneration) {
  return {
    dataEndpoint,
    dirty: false,
    dirtyVersion: 0,
    listeners: new Set(),
    operationQueue: Promise.resolve({ success: true }),
    pendingValues: {},
    sessionGeneration,
    state: { status: 'idle' },
  }
}

export function createPhaseDeliverableSaveChannelRegistry() {
  const channels = new Map()

  return {
    getChannel({ dataEndpoint, sessionGeneration }) {
      const key = `${sessionGeneration}:${dataEndpoint}`
      if (!channels.has(key)) {
        channels.set(key, createChannel(dataEndpoint, sessionGeneration))
      }
      return channels.get(key)
    },
  }
}

export const phaseDeliverableSaveChannelRegistry =
  createPhaseDeliverableSaveChannelRegistry()

export function publishPhaseDeliverableSaveState(channel, state) {
  channel.state = state
  channel.listeners.forEach(listener => listener(state))
}

export function subscribeToPhaseDeliverableSaveState(channel, listener) {
  channel.listeners.add(listener)
  listener(channel.state)
  return () => {
    channel.listeners.delete(listener)
  }
}

function runBoundedChannelWork(work, { timeoutError, timeoutMs }) {
  const controller = new AbortController()
  let timeoutId
  const timeout = new Promise((resolve) => {
    timeoutId = setTimeout(() => {
      resolve({
        success: false,
        error: timeoutError,
        timedOut: true,
      })
      controller.abort()
    }, timeoutMs)
  })
  const request = Promise.resolve().then(() => work(controller.signal))

  return Promise.race([request, timeout])
    .finally(() => clearTimeout(timeoutId))
}

function enqueueChannelWork(channel, work, timeoutOptions) {
  const queued = channel.operationQueue
    .catch(() => ({ success: false }))
    .then(() => runBoundedChannelWork(work, timeoutOptions))
  channel.operationQueue = queued
  return queued
}

export function enqueuePhaseDeliverableSave(
  channel,
  work,
  {
    timeoutError = PHASE_SAVE_TIMEOUT_ERROR,
    timeoutMs = PHASE_SAVE_TIMEOUT_MS,
  } = {},
) {
  return enqueueChannelWork(channel, work, { timeoutError, timeoutMs })
}

export function enqueuePhaseDeliverableGeneration(
  channel,
  work,
  {
    timeoutError = PHASE_GENERATION_TIMEOUT_ERROR,
    timeoutMs = PHASE_GENERATION_TIMEOUT_MS,
  } = {},
) {
  return enqueueChannelWork(channel, work, { timeoutError, timeoutMs })
}

export function markPhaseDeliverableDirty(channel) {
  channel.dirty = true
  channel.dirtyVersion += 1
  return channel.dirtyVersion
}

export function clearPhaseDeliverableDirty(channel, expectedDirtyVersion) {
  if (channel.dirtyVersion !== expectedDirtyVersion) return false
  channel.dirty = false
  return true
}

export function isPhaseDeliverableDirty(channel) {
  return channel.dirty
}
