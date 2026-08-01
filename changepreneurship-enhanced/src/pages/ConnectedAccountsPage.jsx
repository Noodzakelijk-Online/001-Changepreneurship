/**
 * ConnectedAccountsPage — External platform connections
 * Shows the user's actual external connections.
 */
import React, { useCallback, useEffect, useState } from 'react'
import apiService from '../services/api'
import { useI18n } from '../contexts/I18nContext.jsx'
import { Link2, Mail, Users, Loader2, CheckCircle2, XCircle, AlertTriangle, RefreshCw } from 'lucide-react'

const PLATFORM_META = {
  EMAIL:       { labelKey: 'connections.platform.email',       icon: Mail },
  MICROMENTOR: { labelKey: 'connections.platform.microMentor', icon: Users },
}

export default function ConnectedAccountsPage() {
  const { t } = useI18n()
  const [connections, setConnections] = useState([])
  const [loading, setLoading]         = useState(true)
  const [loadError, setLoadError]     = useState('')
  const [notice, setNotice]           = useState('')
  const [revokingId, setRevokingId]   = useState(null)

  const loadConnections = useCallback(async () => {
    setLoading(true)
    setLoadError('')
    try {
      const res = await apiService.request('/v1/connections')
      if (!res.success) {
        setLoadError(res.error || res.data?.error || t('connections.error.load'))
        return
      }
      const activeConnections = Array.isArray(res.data?.connections)
        ? res.data.connections.filter(connection => connection?.is_active === true)
        : []
      setConnections(activeConnections)
    } catch {
      setLoadError(t('connections.error.load'))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    loadConnections()
  }, [loadConnections])

  async function revoke(id) {
    if (revokingId !== null) return
    setRevokingId(id)
    setLoadError('')
    setNotice('')
    try {
      const res = await apiService.request(`/v1/connections/${id}/revoke`, { method: 'POST' })
      if (!res.success) {
        setLoadError(res.error || res.data?.error || t('connections.error.revoke'))
        return
      }
      setConnections(prev => prev.filter(c => c.id !== id))
      setNotice(t('connections.notice.revoked'))
    } catch {
      setLoadError(t('connections.error.revoke'))
    } finally {
      setRevokingId(null)
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-2xl mx-auto px-4 py-10">
        <div className="flex items-center gap-3 mb-8">
          <div className="rounded-xl bg-indigo-500/10 border border-indigo-500/20 p-2.5">
            <Link2 className="h-5 w-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">{t('connections.title')}</h1>
            <p className="text-sm text-slate-500">{t('connections.subtitle')}</p>
          </div>
        </div>

        {loadError && (
          <div className="mb-4 flex items-start gap-3 rounded-xl border border-red-500/25 bg-red-500/10 p-4 text-red-200" role="alert">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
            <div className="min-w-0 flex-1">
              <p className="break-words text-sm">{loadError}</p>
              <button
                type="button"
                onClick={loadConnections}
                disabled={loading}
                className="mt-2 inline-flex items-center gap-1.5 rounded-lg border border-red-400/30 px-2.5 py-1.5 text-xs font-medium hover:bg-red-500/10 disabled:opacity-50"
              >
                <RefreshCw className={`h-3 w-3 ${loading ? 'animate-spin' : ''}`} />
                {t('common.tryAgain')}
              </button>
            </div>
          </div>
        )}
        {notice && (
          <p className="mb-4 rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3 text-sm text-emerald-200" role="status" aria-live="polite">
            {notice}
          </p>
        )}

        {loading ? (
          <div className="flex items-center gap-2 text-slate-600" role="status" aria-live="polite">
            <Loader2 className="h-5 w-5 animate-spin" />
            {t('connections.loading')}
          </div>
        ) : loadError && connections.length === 0 ? null : (
          <div className="space-y-3">
            {connections.length === 0 ? (
              <div className="rounded-xl border border-white/8 bg-white/[0.03] p-6 text-center">
                <Link2 className="h-8 w-8 text-slate-700 mx-auto mb-2" />
                <p className="text-sm text-slate-500">{t('connections.empty.title')}</p>
                <p className="text-xs text-slate-600 mt-1">{t('connections.empty.description')}</p>
              </div>
            ) : (
              connections.map(conn => {
                const meta = PLATFORM_META[conn.platform] || { labelKey: null, icon: Link2 }
                const IconComp = meta.icon
                const platformLabel = meta.labelKey ? t(meta.labelKey) : conn.platform
                const accountIdentifier = conn.external_display_name
                  || conn.external_account_email
                  || conn.smtp_username
                return (
                  <div key={conn.id} className="flex items-center gap-3 rounded-xl border border-white/8 bg-white/[0.03] p-4">
                    <div className="rounded-lg bg-white/5 p-2 shrink-0">
                      <IconComp className="h-4 w-4 text-slate-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-white">{platformLabel}</p>
                      {accountIdentifier && <p className="truncate text-xs text-slate-500">{accountIdentifier}</p>}
                    </div>
                    <div className="flex items-center gap-2">
                      {conn.is_active
                        ? <CheckCircle2 className="h-4 w-4 text-emerald-500" aria-label={t('connections.status.active')} />
                        : <XCircle className="h-4 w-4 text-red-500" aria-label={t('connections.status.inactive')} />}
                      <button
                        type="button"
                        onClick={() => revoke(conn.id)}
                        disabled={revokingId !== null}
                        aria-label={t('connections.revokeLabel', { platform: platformLabel })}
                        className="inline-flex items-center gap-1 text-xs text-red-400 underline underline-offset-2 hover:text-red-300 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {revokingId === conn.id && <Loader2 className="h-3 w-3 animate-spin" />}
                        {revokingId === conn.id ? t('connections.revoking') : t('connections.revoke')}
                      </button>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        )}
      </div>
    </div>
  )
}
