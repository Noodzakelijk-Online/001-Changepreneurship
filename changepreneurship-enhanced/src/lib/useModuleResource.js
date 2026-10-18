import { useEffect, useSyncExternalStore } from 'react'

const inactive = Object.freeze({ status: 'ready', module: null, error: null })
const noSubscribe = () => () => {}
const inactiveSnapshot = () => inactive

export function useModuleResource(resource) {
  const snapshot = useSyncExternalStore(resource?.subscribe || noSubscribe, resource?.getSnapshot || inactiveSnapshot)
  useEffect(() => { resource?.load() }, [resource])
  return snapshot
}
