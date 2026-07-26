/**
 * PrivacyPage — S11-1
 * Route: /privacy
 *
 * Data privacy dashboard: export data, delete account, revoke connections.
 * CEO §12: Users must be able to control and delete their data.
 */
import React, { useEffect, useState, useCallback } from 'react'
import { Link } from 'react-router'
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

export default function PrivacyPage() {
  const [connections, setConnections] = useState(null)
  const [loadingConns, setLoadingConns] = useState(true)
  const [connectionsError, setConnectionsError] = useState(null)

  // Export
  const [exporting, setExporting] = useState(false)
  const [exportDone, setExportDone] = useState(false)
  const [exportError, setExportError] = useState(null)

  // Delete account
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [deleteReceipt, setDeleteReceipt] = useState(null)
  const [deleteError, setDeleteError] = useState(null)

  const loadConnections = useCallback(async () => {
    setLoadingConns(true)
    setConnections(null)
    setConnectionsError(null)
    try {
      const res = await apiService.request('/v1/privacy/connected-accounts')
      if (res.success) {
        setConnections(res.data?.connections || [])
      } else {
        setConnectionsError(res.error || 'Connected accounts could not be loaded.')
      }
    } catch {
      setConnectionsError('Connected accounts could not be loaded.')
    } finally {
      setLoadingConns(false)
    }
  }, [])

  useEffect(() => { loadConnections() }, [loadConnections])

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
    if (deleteConfirm !== 'DELETE MY ACCOUNT') return
    setDeleting(true)
    setDeleteError(null)
    try {
      const res = await apiService.request('/v1/privacy/delete-account', {
        method: 'POST',
        body: JSON.stringify({ confirm: 'DELETE MY ACCOUNT' }),
      })
      if (res.success || res.data?.receipt_id) {
        setDeleteReceipt(res.data)
      } else {
        setDeleteError(res.error || res.data?.error || 'Deletion failed.')
      }
    } catch {
      setDeleteError('Network error.')
    } finally {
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
                onClick={loadConnections}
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

          {deleteReceipt ? (
            <div className="space-y-2" data-testid="deletion-receipt">
              <div className="flex items-center gap-2 text-sm text-emerald-300">
                <CheckCircle2 className="h-4 w-4" /> Account deleted.
              </div>
              <p className="text-xs text-slate-500">Receipt ID: <span className="font-mono text-slate-400">{deleteReceipt.receipt_id}</span></p>
              <p className="text-xs text-slate-500">Deleted at: {deleteReceipt.deleted_at}</p>
              <p className="text-xs text-slate-600 leading-relaxed">{deleteReceipt.retained_note}</p>
            </div>
          ) : (
            <>
              <div className="mb-3 flex items-start gap-2 text-xs text-amber-400 bg-amber-500/5 border border-amber-500/15 rounded-lg px-3 py-2">
                <AlertTriangle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
                This action is irreversible. All your data will be permanently removed.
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
                  autoComplete="off"
                  placeholder="DELETE MY ACCOUNT"
                  className="w-full bg-white/[0.03] border border-red-500/20 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-700 focus:outline-none focus:border-red-500/40"
                />
              </div>
              <button
                onClick={handleDelete}
                disabled={deleting || deleteConfirm !== 'DELETE MY ACCOUNT'}
                className="flex items-center gap-2 px-4 py-2 bg-red-500/15 border border-red-500/25 text-red-300 text-sm font-medium rounded-lg hover:bg-red-500/25 transition-colors disabled:opacity-40"
              >
                {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                {deleting ? 'Deleting…' : 'Delete my account permanently'}
              </button>
              {deleteError && <p className="text-xs text-red-400 mt-2">{deleteError}</p>}
            </>
          )}
        </div>

      </div>
    </div>
  )
}
