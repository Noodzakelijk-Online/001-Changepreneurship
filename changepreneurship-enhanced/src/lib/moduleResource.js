// Code-only resources: never store founder inputs, sessions or API results here.
export function createModuleResource(loader, { maxRetries = Infinity } = {}) {
  let snapshot = Object.freeze({ status: 'idle', module: null, error: null })
  let pending = null
  let retries = 0
  const listeners = new Set()
  const publish = next => {
    snapshot = Object.freeze({ ...next, canRetry: retries < maxRetries })
    for (const listener of listeners) listener()
  }
  const load = () => {
    if (snapshot.status !== 'idle') return pending || Promise.resolve(snapshot.module)
    // Defer the loader so synchronous failures follow the same local error path.
    pending = Promise.resolve().then(() => loader(retries)).then(module => {
      if (!module || Array.isArray(module) || (typeof module !== 'object' && typeof module !== 'function')) throw new TypeError('Invalid feature module')
      publish({ status: 'ready', module, error: null })
      return module
    }).catch(error => {
      publish({ status: 'error', module: null, error })
      return null
    })
    publish({ status: 'loading', module: null, error: null })
    return pending
  }
  return Object.freeze({
    getSnapshot: () => snapshot,
    subscribe: listener => { listeners.add(listener); return () => listeners.delete(listener) },
    load,
    reportError: error => {
      if (snapshot.status === 'ready') publish({ status: 'error', module: null, error, errorKind: 'render' })
    },
    retry: () => {
      if (snapshot.status !== 'error') return load()
      if (retries >= maxRetries) return Promise.resolve(null)
      retries += 1
      snapshot = Object.freeze({ status: 'idle', module: null, error: null })
      return load()
    },
  })
}
