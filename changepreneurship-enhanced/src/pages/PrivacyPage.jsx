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
import { useNavigation } from '@/contexts/NavigationContext.jsx'
import {
  ACCOUNT_DELETION_RECEIPT_TTL_MS,
  clearDeletionOperationId,
  createDeletionSessionBinding,
  createDeletionOperationId,
  readDeletionOperationId,
  sanitizeCompletedDeletionReceipt,
  storeDeletionOperationId,
  storeDeletionReceipt,
} from '@/lib/accountDeletionState.js'
import {
  connectedAccountsPath,
  connectionPagination,
} from './connectedAccountPagination.js'
import {
  buildDeletionRecovery,
  deletionConfirmationText,
  isDeletionOutcomeAmbiguous,
  requestDeletionReceiptRecovery,
} from './privacyDeletionRecovery.js'

const SECURE_DELETION_RECOVERY_UNAVAILABLE = Object.freeze({
  kind: 'secure_recovery_unavailable',
  title: 'Secure account deletion is unavailable',
  message: 'This browser did not save the recovery key required to verify an irreversible deletion. No deletion request was sent.',
  nextAction: 'Allow session storage for this site, then reload this page and try again.',
  safeToRetry: false,
  requiresManualAction: true,
})

export default function PrivacyPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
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

  const getDeletionOperation = useCallback((expectedOperationId = null) => {
    const session = apiService.captureSession()
    const ownerSession = createDeletionSessionBinding(
      apiService.getCurrentUser()?.id ?? user?.id,
      session,
    )
    const operationId = readDeletionOperationId(ownerSession)
    return expectedOperationId && operationId !== expectedOperationId
      ? null
      : operationId
  }, [user?.id])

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
    if (getDeletionOperation(operationId) !== operationId) {
      return { quarantined: true, receipt: null, result: { stale: true } }
    }
    const { receipt, result } = await requestDeletionReceiptRecovery(operationId, {
      apiBaseUrl: apiService.getApiBaseUrl(),
    })
    if (getDeletionOperation(operationId) !== operationId) {
      return { quarantined: true, receipt: null, result: { stale: true } }
    }
    return {
      quarantined: false,
      receipt,
      result,
    }
  }, [getDeletionOperation])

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
    const operationId = getDeletionOperation()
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
        ))
      }
    }).finally(() => {
      if (!cancelled) setDeleting(false)
    })
    return () => { cancelled = true }
  }, [completeDeletion, getDeletionOperation, lookupDeletionReceipt])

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
    setDeleteRecovery(null)
    let operationId = getDeletionOperation(deletionOperationId.current)
    let deletionRequestStarted = false
    try {
      if (!operationId) {
        operationId = createDeletionOperationId()
        const session = apiService.captureSession()
        const ownerSession = createDeletionSessionBinding(
          apiService.getCurrentUser()?.id ?? user?.id,
          session,
        )
        if (!storeDeletionOperationId(operationId, ownerSession)) {
          clearDeletionOperationId()
          deletionOperationId.current = null
          setDeleteRecovery(SECURE_DELETION_RECOVERY_UNAVAILABLE)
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
          ))
        }
      } else {
        if (getDeletionOperation(operationId) !== operationId) return
        clearDeletionOperationId()
        deletionOperationId.current = null
        setDeleteRecovery(buildDeletionRecovery(res))
      }
    } catch {
      if (!deletionRequestStarted) {
        clearDeletionOperationId()
        deletionOperationId.current = null
        setDeleteRecovery(SECURE_DELETION_RECOVERY_UNAVAILABLE)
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
      ))
      setDeleting(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      {/* Header */}
      <div className="bg-[#0a0a0f] border-b border-white/[0.06]">
        <div className="max-w-2xl mx-auto px-4 sm:px-6 py-6 flex items-center gap-4">
          <Link
            to="/account-settings"
            aria-label="Back to account settings"
            className="rounded-lg p-2 text-slate-400 transition-colors hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
          >
            <ArrowLeft aria-hidden="true" className="h-5 w-5" />
          </Link>
          <div className="flex items-center gap-3">
            <div className="bg-indigo-500/10 border border-indigo-500/20 p-2.5 rounded-lg">
              <Shield className="h-5 w-5 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Privacy &amp; Data</h1>
              <p className="text-sm text-slate-400">Export, delete, and manage your personal data</p>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-2xl mx-auto px-4 sm:px-6 py-8 space-y-6">

        {/* Export */}
        <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-5" data-testid="export-data">
          <div className="flex items-start gap-3 mb-4">
            <Download className="h-5 w-5 text-cyan-400 mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-white mb-1">Export My Data</h2>
              <p className="text-xs text-slate-400 leading-relaxed">
                Download all your personal data as a JSON file — assessments, actions, evidence,
                and connected accounts.
              </p>
            </div>
          </div>
          {exportDone ? (
            <div className="flex items-center gap-2 text-sm text-emerald-300">
              <CheckCircle2 className="h-4 w-4" /> Export downloaded successfully.
            </div>
          ) : (
            <>
              <button
                onClick={handleExport}
                disabled={exporting}
                className="flex items-center gap-2 px-4 py-2 bg-cyan-500/15 border border-cyan-500/25 text-cyan-300 text-sm font-medium rounded-lg hover:bg-cyan-500/25 transition-colors disabled:opacity-40"
              >
                {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                {exporting ? 'Preparing export…' : 'Download my data'}
              </button>
              {exportError && <p className="text-xs text-red-400 mt-2">{exportError}</p>}
            </>
          )}
        </div>

        {/* Connected accounts */}
        <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-5" data-testid="connected-accounts">
          <div className="flex items-start gap-3 mb-4">
            <Unlink className="h-5 w-5 text-slate-400 mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-white mb-1">Connected Accounts</h2>
              <p className="text-xs text-slate-400">Third-party accounts connected to your platform</p>
            </div>
          </div>
          {loadingConns ? (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading…
            </div>
          ) : connectionsError ? (
            <div role="alert" className="flex flex-wrap items-center gap-2 text-xs text-red-400">
              <span>{connectionsError}</span>
              <button
                type="button"
                onClick={() => loadConnections(failedConnectionsPage ?? connectionsPage)}
                className="inline-flex items-center gap-1 rounded-md border border-red-500/25 px-2 py-1 text-red-300 transition-colors hover:bg-red-500/10"
              >
                <RefreshCw aria-hidden="true" className="h-3 w-3" />
                Retry
              </button>
            </div>
          ) : connections?.length > 0 ? (
            <div className="space-y-2">
              {connections.map(c => (
                <div key={c.id} className="flex items-center justify-between py-2 border-b border-white/[0.04] last:border-0">
                  <div>
                    <p className="text-sm text-white">{c.provider}</p>
                    {c.connected_at && (
                      <p className="text-xs text-slate-500">Connected {new Date(c.connected_at).toLocaleDateString()}</p>
                    )}
                  </div>
                  <span className="text-xs text-slate-500">Will be revoked on account deletion</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No connected accounts.</p>
          )}
          {!loadingConns && !connectionsError && connectionsPagination.totalPages > 1 && (
            <nav aria-label="Connected accounts pagination" className="mt-4 flex items-center justify-between gap-3 text-xs">
              <button
                type="button"
                onClick={() => loadConnections(connectionsPage - 1)}
                disabled={!connectionsPagination.hasPrevious}
                className="min-h-11 rounded-md border border-white/10 px-3 py-2 text-slate-300 transition-colors hover:bg-white/[0.05] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Previous
              </button>
              <span className="text-slate-500" role="status" aria-live="polite">
                Page {connectionsPagination.page} of {connectionsPagination.totalPages}
              </span>
              <button
                type="button"
                onClick={() => loadConnections(connectionsPage + 1)}
                disabled={!connectionsPagination.hasNext}
                className="min-h-11 rounded-md border border-white/10 px-3 py-2 text-slate-300 transition-colors hover:bg-white/[0.05] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Next
              </button>
            </nav>
          )}
        </div>

        {/* Benchmark */}
        <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-5">
          <div className="flex items-start gap-3">
            <Lock className="h-5 w-5 text-slate-500 mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-white mb-1">Benchmark Contribution</h2>
              <p className="text-xs text-slate-400 leading-relaxed">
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
            <Trash2 className="h-5 w-5 text-red-400 mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-bold text-red-300 mb-1">Delete My Account</h2>
              <p className="text-xs text-slate-400 leading-relaxed">
                Permanently removes all your personal data: assessments, responses, actions, evidence,
                phase history, connected account tokens. This cannot be undone.
              </p>
            </div>
          </div>

          <div className="mb-3 flex items-start gap-2 text-xs text-amber-400 bg-amber-500/5 border border-amber-500/15 rounded-lg px-3 py-2">
            <AlertTriangle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
            This action is irreversible. Your identifiable account data will be permanently removed.
          </div>
          <div className="mb-3">
            <label
              htmlFor="delete-account-confirmation"
              className="text-xs text-slate-500 block mb-1"
            >
              Type <span className="font-mono text-red-400">DELETE MY ACCOUNT</span> to confirm
            </label>
            <input
              id="delete-account-confirmation"
              type="text"
              value={deleteConfirm}
              onChange={e => setDeleteConfirm(e.target.value)}
              aria-describedby={deleteRecovery ? 'delete-account-recovery' : undefined}
              autoComplete="off"
              placeholder="DELETE MY ACCOUNT"
              className="w-full bg-white/[0.03] border border-red-500/20 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-700 focus:outline-none focus:border-red-500/40"
            />
          </div>
          <button
            onClick={handleDelete}
            disabled={
              deleting
              || deleteConfirm !== deletionConfirmationText()
              || (deleteRecovery && !deleteRecovery.safeToRetry)
            }
            className="flex items-center gap-2 px-4 py-2 bg-red-500/15 border border-red-500/25 text-red-300 text-sm font-medium rounded-lg hover:bg-red-500/25 transition-colors disabled:opacity-40"
          >
            {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
            {deleting ? 'Deleting…' : 'Delete my account permanently'}
          </button>
          {deleteRecovery && (
            <div
              id="delete-account-recovery"
              role="alert"
              className="mt-3 space-y-2 rounded-lg border border-amber-500/20 bg-amber-500/[0.07] p-3 text-xs text-amber-100"
              data-testid={`deletion-recovery-${deleteRecovery.kind}`}
            >
              <p className="font-semibold">{deleteRecovery.title}</p>
              <p className="leading-relaxed text-slate-300">{deleteRecovery.message}</p>
              <p className="leading-relaxed text-slate-300">
                <span className="font-semibold text-amber-200">Next:</span>{' '}
                {deleteRecovery.nextAction}
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {deleteRecovery.actionHref && (
                  <Link
                    to={deleteRecovery.actionHref}
                    className="inline-flex min-h-11 items-center rounded-md border border-amber-300/25 px-3 py-2 font-medium text-amber-100 hover:bg-amber-400/10"
                  >
                    {deleteRecovery.actionLabel}
                  </Link>
                )}
                {deleteRecovery.canCheckStatus && (
                  <button
                    type="button"
                    onClick={checkDeletionStatus}
                    disabled={deleting}
                    className="min-h-11 rounded-md border border-amber-300/25 px-3 py-2 font-medium text-amber-100 hover:bg-amber-400/10"
                  >
                    {deleting ? 'Checking status…' : 'Check deletion status'}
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
