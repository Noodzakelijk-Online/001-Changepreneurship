import { CheckCircle2, Loader2, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { useAuth } from '../contexts/AuthContext.jsx'
import { useNavigation } from '../contexts/NavigationContext.jsx'
import {
  ACCOUNT_DELETION_RECEIPT_TTL_MS,
  clearDeletionOperationId,
  clearDeletionReceipt,
  createDeletionSessionBinding,
  readDeletionOperationState,
  readDeletionReceipt,
  sanitizeDeletionReceipt,
  storeDeletionRecoveryRetryDeadline,
  storeDeletionReceipt,
} from '../lib/accountDeletionState.js'
import { useRetryCooldown } from '../hooks/useRetryCooldown.js'
import apiService from '../services/api.js'
import {
  createRetryDeadline,
  secondsUntilRetry,
} from '../utils/retryCooldown.js'
import {
  buildDeletionRecovery,
  requestDeletionReceiptRecovery,
} from './privacyDeletionRecovery.js'

const RETAINED_RECEIPT_NOTE =
  'A minimal pseudonymized deletion receipt remains as erasure proof and, when relevant, detached Stripe lifecycle rows remain for financial reconciliation. The service can link these retained rows, so they are not anonymous. This page stores only the browser copy shown above.'

export default function AccountDeletionConfirmationPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isLoading, user } = useAuth()
  const { clearOwnerState } = useNavigation()
  const initialReceipt = useMemo(() => {
    const currentTime = Date.now()
    const routeExpiry = Number(location.state?.receiptExpiresAt)
    const routeReceipt = Number.isFinite(routeExpiry)
      && routeExpiry > currentTime
      && routeExpiry <= currentTime + ACCOUNT_DELETION_RECEIPT_TTL_MS
      ? sanitizeDeletionReceipt(location.state?.receipt)
      : null
    return routeReceipt || readDeletionReceipt()
  }, [location.state])
  const [receipt, setReceipt] = useState(initialReceipt)
  const [checking, setChecking] = useState(!initialReceipt)
  const [recovery, setRecovery] = useState(null)
  const recoverySequence = useRef(0)
  const automaticRecoveryStarted = useRef(false)
  const recoveryRetryCooldownSeconds = useRetryCooldown(
    recovery?.recoveryRetryNotBefore,
  )

  const getDeletionOwnerSession = useCallback(() => (
    createDeletionSessionBinding(
      apiService.getCurrentUser()?.id ?? user?.id,
      apiService.captureSession(),
    )
  ), [user?.id])

  const getDeletionOperationState = useCallback((expectedOperationId = null) => {
    const state = readDeletionOperationState(getDeletionOwnerSession())
    return expectedOperationId && state?.operationId !== expectedOperationId
      ? null
      : state
  }, [getDeletionOwnerSession])

  const recoverDeletion = useCallback(async () => {
    const sequence = recoverySequence.current + 1
    recoverySequence.current = sequence
    setChecking(true)
    setRecovery(null)
    const operationState = getDeletionOperationState()
    const operationId = operationState?.operationId
    if (!operationId) {
      setChecking(false)
      return
    }
    const lookupStartedAt = Date.now()
    if (
      operationState.recoveryRetryNotBefore
      && operationState.recoveryRetryNotBefore > lookupStartedAt
    ) {
      setRecovery(buildDeletionRecovery({
        success: false,
        error: 'Deletion status checks are temporarily rate limited.',
        recoveryRetryNotBefore: operationState.recoveryRetryNotBefore,
        retryAfterSeconds: secondsUntilRetry(
          operationState.recoveryRetryNotBefore,
          lookupStartedAt,
        ),
        status: 429,
      }))
      setChecking(false)
      return
    }

    const recovered = await requestDeletionReceiptRecovery(operationId, {
      apiBaseUrl: apiService.getApiBaseUrl(),
    })
    if (sequence !== recoverySequence.current) return
    if (getDeletionOperationState(operationId)?.operationId !== operationId) {
      setChecking(false)
      return
    }
    if (recovered.receipt) {
      const receiptStoredAt = Date.now()
      clearDeletionOperationId()
      clearOwnerState()
      storeDeletionReceipt(recovered.receipt, undefined, receiptStoredAt)
      setReceipt(recovered.receipt)
      setChecking(false)
      apiService.invalidateSession('Account deletion completed')
      return
    }

    let recoveryResult = recovered.result.status === 429
      ? recovered.result
      : null
    if (recovered.result.status === 429) {
      const retryNotBefore = createRetryDeadline(
        recovered.result.retryAfterSeconds || 60,
      )
      const persistedRetryNotBefore = storeDeletionRecoveryRetryDeadline(
        retryNotBefore,
        getDeletionOwnerSession(),
      )
      recoveryResult = persistedRetryNotBefore
        ? {
            ...recovered.result,
            recoveryRetryNotBefore: persistedRetryNotBefore,
          }
        : {
            ...recovered.result,
            recoveryStatePersistenceFailed: true,
          }
    }
    setRecovery(buildDeletionRecovery(recoveryResult))
    setChecking(false)
  }, [clearOwnerState, getDeletionOperationState, getDeletionOwnerSession])

  useEffect(() => {
    if (initialReceipt || isLoading || automaticRecoveryStarted.current) return
    automaticRecoveryStarted.current = true
    recoverDeletion()
  }, [initialReceipt, isLoading, recoverDeletion])

  const finish = () => {
    recoverySequence.current += 1
    clearDeletionReceipt()
    navigate('/', { replace: true })
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0a0a0f] px-4 py-12 text-white">
      <section
        aria-labelledby="account-deletion-result-title"
        className="w-full max-w-lg rounded-2xl border border-white/10 bg-white/[0.03] p-6 shadow-2xl shadow-black/30 sm:p-8"
        data-testid="account-deletion-confirmation"
      >
        {receipt ? (
          <>
            <CheckCircle2 aria-hidden="true" className="h-9 w-9 text-emerald-300" />
            <h1 id="account-deletion-result-title" className="mt-5 text-2xl font-bold">
              Account deleted
            </h1>
            <p className="mt-3 text-sm leading-6 text-slate-300">
              Your session has ended. Direct identifying founder data was removed or anonymized.
            </p>
            <dl
              className="mt-6 space-y-4 rounded-xl border border-white/10 bg-black/20 p-4 text-sm"
              data-testid="deletion-receipt"
            >
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">Receipt ID</dt>
                <dd className="mt-1 break-all font-mono text-xs text-slate-200 sm:text-sm">{receipt.receipt_id}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">Deleted at</dt>
                <dd className="mt-1 text-slate-200">
                  <time dateTime={receipt.deleted_at}>{new Date(receipt.deleted_at).toLocaleString()}</time>
                </dd>
              </div>
            </dl>
            <p className="mt-4 text-xs leading-5 text-slate-500">{RETAINED_RECEIPT_NOTE}</p>
            <button
              type="button"
              onClick={finish}
              className="mt-7 min-h-11 w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300"
            >
              Clear browser copy
            </button>
          </>
        ) : checking ? (
          <>
            <Loader2 aria-hidden="true" className="h-9 w-9 animate-spin text-indigo-300" />
            <h1 id="account-deletion-result-title" className="mt-5 text-2xl font-bold">
              Checking account deletion
            </h1>
            <p className="mt-3 text-sm leading-6 text-slate-300" role="status" aria-live="polite">
              Verifying the saved deletion receipt for this browser tab…
            </p>
            <button
              type="button"
              onClick={finish}
              className="mt-7 min-h-11 w-full rounded-lg border border-white/15 px-4 py-2.5 text-sm font-semibold text-slate-200 hover:bg-white/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300"
            >
              Return home
            </button>
          </>
        ) : (
          <>
            <h1 id="account-deletion-result-title" className="text-2xl font-bold">
              {recovery?.title || 'Deletion confirmation unavailable'}
            </h1>
            <div role="alert" className="mt-3 space-y-2 text-sm leading-6 text-slate-300">
              <p>
                {recovery?.message
                  || 'This page does not contain a valid deletion receipt. Contact support if you need confirmation.'}
              </p>
              {recovery?.nextAction && <p>{recovery.nextAction}</p>}
            </div>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              {recovery?.canCheckStatus && (
                <button
                  type="button"
                  onClick={recoverDeletion}
                  disabled={recoveryRetryCooldownSeconds > 0}
                  className="inline-flex min-h-11 flex-1 items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <RefreshCw aria-hidden="true" className="h-4 w-4" />
                  {recoveryRetryCooldownSeconds > 0
                    ? `Check again in ${recoveryRetryCooldownSeconds}s`
                    : 'Check deletion status again'}
                </button>
              )}
              <button
                type="button"
                onClick={finish}
                className="min-h-11 flex-1 rounded-lg border border-white/15 px-4 py-2.5 text-sm font-semibold text-slate-200 hover:bg-white/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300"
              >
                Return home
              </button>
            </div>
          </>
        )}
      </section>
    </main>
  )
}
