/**
 * PrivacyPage — S11-1
 * Route: /privacy
 *
 * Data privacy dashboard: export data, delete account, revoke connections.
 * CEO §12: Users must be able to control and delete their data.
 */
import React, { useEffect, useState, useCallback, useRef } from 'react'
import { Link, useNavigate } from 'react-router'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Loader2,
  Lock,
  RefreshCw,
  Shield,
  Trash2,
  Unlink,
} from 'lucide-react'
import apiService from '@/services/api.js'
import { useAuth } from '@/contexts/AuthContext.jsx'
import { useI18n } from '@/contexts/I18nContext.jsx'
import { useNavigation } from '@/contexts/NavigationContext.jsx'
import {
  ACCOUNT_DELETION_RECEIPT_TTL_MS,
  clearDeletionOperationId,
  consumeDeletionOperationRetryClassification,
  createDeletionSessionBinding,
  createDeletionOperationId,
  readDeletionOperationState,
  sanitizeCompletedDeletionReceipt,
  storeDeletionOperationId,
  storeDeletionExecutionPending,
  storeDeletionOperationRetryClassification,
  storeDeletionRecoveryRetryDeadline,
  storeDeletionReceipt,
} from '@/lib/accountDeletionState.js'
import { useRetryCooldown } from '@/hooks/useRetryCooldown.js'
import {
  createRetryDeadline,
  secondsUntilRetry,
} from '@/utils/retryCooldown.js'
import {
  connectedAccountsPath,
  connectionPagination,
} from './connectedAccountPagination.js'
import {
  buildSecureDeletionRecoveryUnavailable,
  buildDeletionRecovery,
  deletionConfirmationText,
  isDeletionOutcomeAmbiguous,
  requestDeletionReceiptRecovery,
} from './privacyDeletionRecovery.js'

function PrivacySettings() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const { t } = useI18n()
  const { clearOwnerState } = useNavigation()
  const [connections, setConnections] = useState(null)
  const [loadingConns, setLoadingConns] = useState(true)
  const [connectionsError, setConnectionsError] = useState(null)
  const [connectionsPage, setConnectionsPage] = useState(1)
  const [failedConnectionsPage, setFailedConnectionsPage] = useState(null)
  const [connectionsPagination, setConnectionsPagination] = useState(() => connectionPagination(null))
  const connectionsLoadSequence = useRef(0)

  // Export
  const [exporting, setExporting] = useState(false)
  const [exportDone, setExportDone] = useState(false)
  const [exportError, setExportError] = useState(null)

  // Delete account
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [deleteRecovery, setDeleteRecovery] = useState(null)
  const deletionOperationId = useRef(null)
  const deleteRetryCooldownSeconds = useRetryCooldown(
    deleteRecovery?.retryNotBefore,
  )
  const recoveryRetryCooldownSeconds = useRetryCooldown(
    deleteRecovery?.recoveryRetryNotBefore,
  )

  const getDeletionOwnerSession = useCallback(() => {
    const session = apiService.captureSession()
    return createDeletionSessionBinding(
      apiService.getCurrentUser()?.id ?? user?.id,
      session,
    )
  }, [user?.id])

  const getDeletionOperationState = useCallback((expectedOperationId = null) => {
    const state = readDeletionOperationState(getDeletionOwnerSession())
    return expectedOperationId && state?.operationId !== expectedOperationId
      ? null
      : state
  }, [getDeletionOwnerSession])

  const getDeletionOperation = useCallback((expectedOperationId = null) => (
    getDeletionOperationState(expectedOperationId)?.operationId || null
  ), [getDeletionOperationState])

  const persistDeletionRetryClassification = useCallback((
    operationId,
    retryClassification,
    retryNotBefore,
  ) => {
    if (getDeletionOperation(operationId) !== operationId) return false
    return storeDeletionOperationRetryClassification(
      retryClassification,
      getDeletionOwnerSession(),
      { retryNotBefore },
    ) === retryClassification
  }, [getDeletionOperation, getDeletionOwnerSession])

  const consumeDeletionRetryClassification = useCallback((operationState) => (
    consumeDeletionOperationRetryClassification(
      operationState?.retryClassification,
      getDeletionOwnerSession(),
    ) === operationState?.operationId
  ), [getDeletionOwnerSession])

  const completeDeletion = useCallback((receipt, operationId) => {
    if (getDeletionOperation(operationId) !== operationId) return false
    const receiptStoredAt = Date.now()
    clearDeletionOperationId()
    deletionOperationId.current = null
    clearOwnerState()
    storeDeletionReceipt(receipt, undefined, receiptStoredAt)
    navigate('/account-deleted', {
      replace: true,
      state: {
        receipt,
        receiptExpiresAt: receiptStoredAt + ACCOUNT_DELETION_RECEIPT_TTL_MS,
      },
    })
    apiService.invalidateSession('Account deletion completed')
    return true
  }, [clearOwnerState, getDeletionOperation, navigate])

  const lookupDeletionReceipt = useCallback(async (operationId) => {
    const operationState = getDeletionOperationState(operationId)
    if (operationState?.operationId !== operationId) {
      return { quarantined: true, receipt: null, result: { stale: true } }
    }
    const lookupStartedAt = Date.now()
    if (
      operationState.recoveryRetryNotBefore
      && operationState.recoveryRetryNotBefore > lookupStartedAt
    ) {
      return {
        quarantined: false,
        receipt: null,
        result: {
          success: false,
          error: 'Deletion status checks are temporarily rate limited.',
          recoveryRetryNotBefore: operationState.recoveryRetryNotBefore,
          retryAfterSeconds: secondsUntilRetry(
            operationState.recoveryRetryNotBefore,
            lookupStartedAt,
          ),
          status: 429,
        },
      }
    }
    const { receipt, result } = await requestDeletionReceiptRecovery(operationId, {
      apiBaseUrl: apiService.getApiBaseUrl(),
    })
    const currentOperationState = getDeletionOperationState(operationId)
    if (currentOperationState?.operationId !== operationId) {
      return { quarantined: true, receipt: null, result: { stale: true } }
    }
    let durableResult = result
    if (result.status === 429) {
      const retryNotBefore = createRetryDeadline(
        result.retryAfterSeconds || 60,
      )
      const persistedRetryNotBefore = storeDeletionRecoveryRetryDeadline(
        retryNotBefore,
        getDeletionOwnerSession(),
      )
      durableResult = persistedRetryNotBefore
        ? { ...result, recoveryRetryNotBefore: persistedRetryNotBefore }
        : { ...result, recoveryStatePersistenceFailed: true }
    }
    return {
      quarantined: false,
      receipt,
      result: durableResult,
    }
  }, [getDeletionOperationState, getDeletionOwnerSession])

  const loadConnections = useCallback(async (requestedPage = 1) => {
    const requestSequence = connectionsLoadSequence.current + 1
    connectionsLoadSequence.current = requestSequence
    setFailedConnectionsPage(null)
    setLoadingConns(true)
    setConnections(null)
    setConnectionsError(null)
    try {
      const res = await apiService.request(connectedAccountsPath(
        '/v1/privacy/connected-accounts',
        requestedPage,
      ))
      if (requestSequence !== connectionsLoadSequence.current) return
      if (res.success) {
        setConnections(res.data?.connections || [])
        const responsePagination = connectionPagination(res.data?.pagination, requestedPage)
        setConnectionsPagination(responsePagination)
        setConnectionsPage(responsePagination.page)
      } else {
        setFailedConnectionsPage(requestedPage)
        setConnectionsError(res.error || 'Connected accounts could not be loaded.')
      }
    } catch {
      if (requestSequence === connectionsLoadSequence.current) {
        setFailedConnectionsPage(requestedPage)
        setConnectionsError('Connected accounts could not be loaded.')
      }
    } finally {
      if (requestSequence === connectionsLoadSequence.current) {
        setLoadingConns(false)
      }
    }
  }, [])

  useEffect(() => {
    loadConnections(1)
    return () => { connectionsLoadSequence.current += 1 }
  }, [loadConnections])

  useEffect(() => {
    const operationState = getDeletionOperationState()
    const operationId = operationState?.operationId
    if (!operationId) {
      deletionOperationId.current = null
      return undefined
    }
    deletionOperationId.current = operationId
    let cancelled = false
    setDeleting(true)
    lookupDeletionReceipt(operationId).then(({ quarantined, receipt, result }) => {
      if (cancelled || quarantined) return
      if (receipt) {
        completeDeletion(receipt, operationId)
      } else {
        setDeleteRecovery(buildDeletionRecovery(
          result.status === 429 ? result : null,
          {
            retryClassification: operationState.retryClassification,
            executionPending: operationState.executionPending,
            retryNotBefore: operationState.retryNotBefore,
          },
        ))
      }
    }).finally(() => {
      if (!cancelled) setDeleting(false)
    })
    return () => { cancelled = true }
  }, [completeDeletion, getDeletionOperationState, lookupDeletionReceipt])

  const handleExport = async () => {
    setExporting(true)
    setExportError(null)
    try {
      const res = await apiService.request('/v1/privacy/export')
      if (res.success) {
        // Trigger browser download
        const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `my-data-export-${new Date().toISOString().split('T')[0]}.json`
        a.click()
        URL.revokeObjectURL(url)
        setExportDone(true)
      } else {
        setExportError(res.error || 'Export failed.')
      }
    } catch {
      setExportError('Network error.')
    } finally {
      setExporting(false)
    }
  }

  const handleDelete = async () => {
    if (
      deleteConfirm !== deletionConfirmationText()
      || (deleteRecovery && !deleteRecovery.safeToRetry)
    ) return
    setDeleting(true)
    const operationState = getDeletionOperationState(
      deletionOperationId.current,
    )
    let operationId = operationState?.operationId || null
    if (!operationId && deleteRecovery?.preserveOperationId) {
      clearDeletionOperationId()
      deletionOperationId.current = null
      setDeleteRecovery(buildSecureDeletionRecoveryUnavailable({
        requestSent: true,
      }))
      setDeleting(false)
      return
    }
    if (deleteRecovery?.preserveOperationId) {
      if (
        deleteRetryCooldownSeconds > 0
        || !operationState?.retryClassification
        || operationState.retryClassification
          !== deleteRecovery.retryClassification
        || !consumeDeletionRetryClassification(operationState)
      ) {
        if (deleteRetryCooldownSeconds > 0) {
          setDeleting(false)
          return
        }
        clearDeletionOperationId()
        deletionOperationId.current = null
        setDeleteRecovery(buildSecureDeletionRecoveryUnavailable({
          requestSent: true,
        }))
        setDeleting(false)
        return
      }
    }
    setDeleteRecovery(null)
    let deletionRequestStarted = false
    try {
      if (!operationId) {
        operationId = createDeletionOperationId()
        const ownerSession = getDeletionOwnerSession()
        if (!storeDeletionOperationId(operationId, ownerSession)) {
          clearDeletionOperationId()
          deletionOperationId.current = null
          setDeleteRecovery(buildSecureDeletionRecoveryUnavailable())
          return
        }
        deletionOperationId.current = operationId
      }
      deletionRequestStarted = true
      const res = await apiService.request('/v1/privacy/delete-account', {
        method: 'POST',
        body: JSON.stringify({
          confirm: deletionConfirmationText(),
          deletion_operation_id: operationId,
        }),
      })
      const receipt = res.success
        ? sanitizeCompletedDeletionReceipt(res.data)
        : null
      if (receipt) {
        completeDeletion(receipt, operationId)
      } else if (isDeletionOutcomeAmbiguous(res)) {
        const recovered = await lookupDeletionReceipt(operationId)
        if (recovered.quarantined) return
        if (recovered.receipt) {
          completeDeletion(recovered.receipt, operationId)
        } else {
          setDeleteRecovery(buildDeletionRecovery(
            recovered.result.status === 429 ? recovered.result : res,
            {
              retryClassification: getDeletionOperationState(operationId)
                ?.retryClassification,
              executionPending: getDeletionOperationState(operationId)?.executionPending,
              retryNotBefore: getDeletionOperationState(operationId)
                ?.retryNotBefore,
            },
          ))
        }
      } else {
        if (getDeletionOperation(operationId) !== operationId) return
        const recovery = buildDeletionRecovery(res, { deletionRequest: true })
        if (recovery.executionPending && storeDeletionExecutionPending(
          recovery.executionPending, getDeletionOwnerSession(),
        ) !== recovery.executionPending) {
          // Keep the UUID; no new operation or automatic mutation is permitted.
          setDeleteRecovery(buildSecureDeletionRecoveryUnavailable({ requestSent: true }))
          return
        }
        if (
          recovery.retryClassification
          && !persistDeletionRetryClassification(
            operationId,
            recovery.retryClassification,
            recovery.retryNotBefore,
          )
        ) {
          clearDeletionOperationId()
          deletionOperationId.current = null
          setDeleteRecovery(buildSecureDeletionRecoveryUnavailable({
            requestSent: true,
          }))
          return
        }
        if (!recovery.preserveOperationId) {
          clearDeletionOperationId()
          deletionOperationId.current = null
        }
        setDeleteRecovery(recovery)
      }
    } catch {
      if (!deletionRequestStarted) {
        clearDeletionOperationId()
        deletionOperationId.current = null
        setDeleteRecovery(buildSecureDeletionRecoveryUnavailable())
        return
      }
      if (operationId) {
        const recovered = await lookupDeletionReceipt(operationId)
        if (recovered.quarantined) return
        if (recovered.receipt) {
          completeDeletion(recovered.receipt, operationId)
        } else {
          setDeleteRecovery(buildDeletionRecovery(
            recovered.result.status === 429 ? recovered.result : null,
            {
              retryClassification: getDeletionOperationState(operationId)
                ?.retryClassification,
              executionPending: getDeletionOperationState(operationId)?.executionPending,
              retryNotBefore: getDeletionOperationState(operationId)
                ?.retryNotBefore,
            },
          ))
        }
      } else {
        setDeleteRecovery(buildDeletionRecovery(null))
      }
    } finally {
      setDeleting(false)
    }
  }

  const checkDeletionStatus = async () => {
    if (recoveryRetryCooldownSeconds > 0) return
    const operationId = getDeletionOperation(deletionOperationId.current)
    if (!operationId) return
    setDeleting(true)
    const recovered = await lookupDeletionReceipt(operationId)
    if (recovered.quarantined) {
      setDeleting(false)
      return
    }
    if (recovered.receipt) {
      completeDeletion(recovered.receipt, operationId)
    } else {
      setDeleteRecovery(buildDeletionRecovery(
        recovered.result.status === 429 ? recovered.result : null,
        {
          retryClassification: getDeletionOperationState(operationId)
            ?.retryClassification,
          executionPending: getDeletionOperationState(operationId)?.executionPending,
          retryNotBefore: getDeletionOperationState(operationId)
            ?.retryNotBefore,
        },
      ))
      setDeleting(false)
    }
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Header */}
      <div className="bg-background border-b border-border">
        <div className="max-w-2xl mx-auto pl-16 pr-4 sm:px-6 py-6 flex items-center gap-4">
          <Link
            to="/account-settings"
            aria-label="Back to account settings"
            className="rounded-lg p-2 text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <ArrowLeft aria-hidden="true" className="h-5 w-5" />
          </Link>
          <div className="flex items-center gap-3">
            <div className="bg-primary/10 border border-primary/20 p-2.5 rounded-lg">
              <Shield className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-foreground">Privacy &amp; Data</h1>
              <p className="text-sm text-muted-foreground">Export, delete, and manage your personal data</p>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-2xl mx-auto px-4 sm:px-6 py-8 space-y-6">

        {/* Export */}
        <div className="rounded-xl border border-border bg-muted p-5" data-testid="export-data">
          <div className="flex items-start gap-3 mb-4">
            <Download className="h-5 w-5 text-primary mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-foreground mb-1">Export My Data</h2>
              <p className="text-xs text-muted-foreground leading-relaxed">
                Download all your personal data as a JSON file — assessments, actions, evidence,
                and connected accounts.
              </p>
            </div>
          </div>
          {exportDone ? (
            <div className="flex items-center gap-2 text-sm text-emerald-700">
              <CheckCircle2 className="h-4 w-4" /> Export downloaded successfully.
            </div>
          ) : (
            <>
              <button
                onClick={handleExport}
                disabled={exporting}
                className="flex items-center gap-2 px-4 py-2 bg-primary/15 border border-primary/25 text-primary text-sm font-medium rounded-lg hover:bg-primary/25 transition-colors disabled:opacity-40"
              >
                {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                {exporting ? 'Preparing export…' : 'Download my data'}
              </button>
              {exportError && <p className="text-xs text-red-700 mt-2">{exportError}</p>}
            </>
          )}
        </div>

        {/* Connected accounts */}
        <div className="rounded-xl border border-border bg-muted p-5" data-testid="connected-accounts">
          <div className="flex items-start gap-3 mb-4">
            <Unlink className="h-5 w-5 text-muted-foreground mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-foreground mb-1">Connected Accounts</h2>
              <p className="text-xs text-muted-foreground">Third-party accounts connected to your platform</p>
            </div>
          </div>
          {loadingConns ? (
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading…
            </div>
          ) : connectionsError ? (
            <div role="alert" className="flex flex-wrap items-center gap-2 text-xs text-red-700">
              <span>{connectionsError}</span>
              <button
                type="button"
                onClick={() => loadConnections(failedConnectionsPage ?? connectionsPage)}
                className="inline-flex items-center gap-1 rounded-md border border-red-500/25 px-2 py-1 text-red-700 transition-colors hover:bg-red-500/10"
              >
                <RefreshCw aria-hidden="true" className="h-3 w-3" />
                Retry
              </button>
            </div>
          ) : connections?.length > 0 ? (
            <div className="space-y-2">
              {connections.map(c => (
                <div key={c.id} className="flex items-center justify-between py-2 border-b border-border last:border-0">
                  <div>
                    <p className="text-sm text-foreground">{c.provider}</p>
                    {c.connected_at && (
                      <p className="text-xs text-muted-foreground">Connected {new Date(c.connected_at).toLocaleDateString()}</p>
                    )}
                  </div>
                  <span className="text-xs text-muted-foreground">Will be revoked on account deletion</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">No connected accounts.</p>
          )}
          {!loadingConns && !connectionsError && connectionsPagination.totalPages > 1 && (
            <nav aria-label="Connected accounts pagination" className="mt-4 flex items-center justify-between gap-3 text-xs">
              <button
                type="button"
                onClick={() => loadConnections(connectionsPage - 1)}
                disabled={!connectionsPagination.hasPrevious}
                className="min-h-11 rounded-md border border-border px-3 py-2 text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Previous
              </button>
              <span className="text-muted-foreground" role="status" aria-live="polite">
                Page {connectionsPagination.page} of {connectionsPagination.totalPages}
              </span>
              <button
                type="button"
                onClick={() => loadConnections(connectionsPage + 1)}
                disabled={!connectionsPagination.hasNext}
                className="min-h-11 rounded-md border border-border px-3 py-2 text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Next
              </button>
            </nav>
          )}
        </div>

        {/* Benchmark */}
        <div className="rounded-xl border border-border bg-muted p-5">
          <div className="flex items-start gap-3">
            <Lock className="h-5 w-5 text-muted-foreground mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-foreground mb-1">Benchmark Contribution</h2>
              <p className="text-xs text-muted-foreground leading-relaxed">
                Platform uses aggregate (never individual) benchmark statistics.
                Deleting your account removes all identifiable contributions.
                Irreversible aggregate statistics (e.g., total users, funnel counts)
                may be retained — these contain no personal identifiers.
              </p>
            </div>
          </div>
        </div>

        {/* Delete account */}
        <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-5" data-testid="delete-account">
          <div className="flex items-start gap-3 mb-4">
            <Trash2 className="h-5 w-5 text-red-700 mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-red-700 mb-1">Delete My Account</h2>
              <p className="text-xs text-muted-foreground leading-relaxed">
                Permanently removes or anonymizes direct identifying founder data and content,
                including assessments, responses, actions, evidence, phase history, and connected
                account tokens. A minimal pseudonymized deletion receipt and, when applicable,
                detached Stripe lifecycle rows remain for erasure proof and financial reconciliation.
                Those retained rows are linkable by the service and are not anonymous. This cannot
                be undone.
              </p>
            </div>
          </div>

          <div className="mb-3 flex items-start gap-2 text-xs text-amber-800 bg-amber-500/5 border border-amber-500/15 rounded-lg px-3 py-2">
            <AlertTriangle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
            This action is irreversible. Your identifiable account data will be permanently removed.
          </div>
          <div className="mb-3">
            <label
              htmlFor="delete-account-confirmation"
              className="text-xs text-muted-foreground block mb-1"
            >
              Type <span className="font-mono text-red-700">DELETE MY ACCOUNT</span> to confirm
            </label>
            <input
              id="delete-account-confirmation"
              type="text"
              value={deleteConfirm}
              onChange={e => setDeleteConfirm(e.target.value)}
              aria-describedby={deleteRecovery ? 'delete-account-recovery' : undefined}
              autoComplete="off"
              placeholder="DELETE MY ACCOUNT"
              className="w-full bg-muted border border-red-500/20 rounded-lg px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:border-red-500/40"
            />
          </div>
          <button
            onClick={handleDelete}
            disabled={
              deleting
              || deleteRetryCooldownSeconds > 0
              || deleteConfirm !== deletionConfirmationText()
              || (deleteRecovery && !deleteRecovery.safeToRetry)
            }
            className="flex items-center gap-2 px-4 py-2 bg-red-500/15 border border-red-500/25 text-red-700 text-sm font-medium rounded-lg hover:bg-red-500/25 transition-colors disabled:opacity-40"
          >
            {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
            {deleting
              ? 'Deleting…'
              : deleteRetryCooldownSeconds > 0
                ? `Retry in ${deleteRetryCooldownSeconds}s`
                : 'Delete my account permanently'}
          </button>
          {deleteRecovery && (
            <div
              id="delete-account-recovery"
              role="alert"
              className="mt-3 space-y-2 rounded-lg border border-amber-500/20 bg-amber-500/[0.07] p-3 text-xs text-amber-800"
              data-testid={`deletion-recovery-${deleteRecovery.kind}`}
            >
              <p className="font-semibold">{deleteRecovery.titleKey ? t(deleteRecovery.titleKey) : deleteRecovery.title}</p>
              <p className="leading-relaxed text-foreground">{deleteRecovery.messageKey ? t(deleteRecovery.messageKey) : deleteRecovery.message}</p>
              <p className="leading-relaxed text-foreground">
                <span className="font-semibold text-amber-800">Next:</span>{' '}
                {deleteRecovery.nextActionKey ? t(deleteRecovery.nextActionKey) : deleteRecovery.nextAction}
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {deleteRecovery.actionHref && (
                  <Link
                    to={deleteRecovery.actionHref}
                    className="inline-flex min-h-11 items-center rounded-md border border-amber-300/25 px-3 py-2 font-medium text-amber-800 hover:bg-amber-400/10"
                  >
                    {deleteRecovery.actionLabelKey ? t(deleteRecovery.actionLabelKey) : deleteRecovery.actionLabel}
                  </Link>
                )}
                {deleteRecovery.canCheckStatus && (
                  <button
                    type="button"
                    onClick={checkDeletionStatus}
                    disabled={deleting || recoveryRetryCooldownSeconds > 0}
                    className="min-h-11 rounded-md border border-amber-300/25 px-3 py-2 font-medium text-amber-800 hover:bg-amber-400/10 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {deleting
                      ? 'Checking status…'
                      : recoveryRetryCooldownSeconds > 0
                        ? `Check again in ${recoveryRetryCooldownSeconds}s`
                        : 'Check deletion status'}
                  </button>
                )}
              </div>
            </div>
          )}
        </div>

      </div>
    </div>
  )
}

export default function PrivacyPage() {
  const { user } = useAuth()
  const generation = apiService.captureSession().generation
  return <PrivacySettings key={`${user?.id}:${generation}`} />
}
