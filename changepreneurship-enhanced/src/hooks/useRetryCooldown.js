import { useEffect, useState } from 'react'

import { secondsUntilRetry } from '../utils/retryCooldown.js'

export function useRetryCooldown(retryAt) {
  const [now, setNow] = useState(() => Date.now())
  const remainingSeconds = secondsUntilRetry(retryAt, now)

  useEffect(() => {
    const deadline = Number(retryAt)
    if (!Number.isFinite(deadline) || deadline <= Date.now()) return undefined

    let timer = null
    const tick = () => {
      const currentTime = Date.now()
      setNow(currentTime)
      if (deadline > currentTime) {
        timer = window.setTimeout(
          tick,
          Math.min(1_000, deadline - currentTime),
        )
      }
    }
    timer = window.setTimeout(tick, 0)

    return () => {
      if (timer !== null) window.clearTimeout(timer)
    }
  }, [retryAt])

  return remainingSeconds
}
