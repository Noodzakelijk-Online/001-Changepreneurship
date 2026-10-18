/**
 * ConnectedAccountsPage — External platform connections
 * Shows the user's actual external connections.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react'
import apiService from '../services/api'
import { useI18n } from '../contexts/I18nContext.jsx'
import { Link2, Mail, Users, Loader2, CheckCircle2, XCircle, AlertTriangle, RefreshCw } from 'lucide-react'
import {
  connectedAccountsPath,
  connectionPagination,
  pageAfterConnectionRemoval,
} from './connectedAccountPagination.js'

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
  const [page, setPage]               = useState(1)
  const [failedPage, setFailedPage]   = useState(null)
  const [pagination, setPagination]   = useState(() => connectionPagination(null))
  const loadSequence                  = useRef(0)

  const loadConnections = useCallback(async (requestedPage = 1) => {
    const requestSequence = loadSequence.current + 1
    loadSequence.current = requestSequence
    setFailedPage(null)
    setLoading(true)
    setLoadError('')
    try {
      const res = await apiService.request(connectedAccountsPath(
        '/v1/connections',
        requestedPage,
        { activeOnly: true },
      ))
      if (requestSequence !== loadSequence.current) return
      if (!res.success) {
        setFailedPage(requestedPage)
        setLoadError(res.error || res.data?.error || t('connections.error.load'))
        return
      }
      const activeConnections = Array.isArray(res.data?.connections)
        ? res.data.connections.filter(connection => connection?.is_active === true)
        : []
      const responsePagination = connectionPagination(res.data?.pagination, requestedPage)
      setConnections(activeConnections)
      setPagination(responsePagination)
      setPage(responsePagination.page)
    } catch {
      if (requestSequence === loadSequence.current) {
        setFailedPage(requestedPage)
        setLoadError(t('connections.error.load'))
      }
    } finally {
      if (requestSequence === loadSequence.current) {
        setLoading(false)
      }
    }
  }, [t])

  useEffect(() => {
    loadConnections(1)
    return () => { loadSequence.current += 1 }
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
      setConnections(prev => prev.filter(connection => connection.id !== id))
      setNotice(t('connections.notice.revoked'))
      await loadConnections(pageAfterConnectionRemoval(page, connections.length))
    } catch {
      setLoadError(t('connections.error.revoke'))
    } finally {
      setRevokingId(null)
    }
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="max-w-2xl mx-auto px-4 py-10">
        <div className="flex items-center gap-3 mb-8">
          <div className="rounded-xl bg-primary/10 border border-primary/20 p-2.5">
            <Link2 className="h-5 w-5 text-primary" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-foreground">{t('connections.title')}</h1>
            <p className="text-sm text-muted-foreground">{t('connections.subtitle')}</p>
          </div>
        </div>

        {loadError && (
          <div className="mb-4 flex items-start gap-3 rounded-xl border border-red-500/25 bg-red-500/10 p-4 text-red-700" role="alert">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" />
            <div className="min-w-0 flex-1">
              <p className="break-words text-sm">{loadError}</p>
              <button
                type="button"
                onClick={() => loadConnections(failedPage ?? page)}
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
          <p className="mb-4 rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3 text-sm text-emerald-700" role="status" aria-live="polite">
            {notice}
          </p>
        )}

        {loading ? (
          <div className="flex items-center gap-2 text-muted-foreground" role="status" aria-live="polite">
            <Loader2 className="h-5 w-5 animate-spin" />
            {t('connections.loading')}
          </div>
        ) : loadError && connections.length === 0 ? null : (
          <div className="space-y-3">
            {connections.length === 0 ? (
              <div className="rounded-xl border border-border bg-muted p-6 text-center">
                <Link2 className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
                <p className="text-sm text-muted-foreground">{t('connections.empty.title')}</p>
                <p className="text-xs text-muted-foreground mt-1">{t('connections.empty.description')}</p>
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
                  <div key={conn.id} className="flex items-center gap-3 rounded-xl border border-border bg-muted p-4">
                    <div className="rounded-lg bg-muted p-2 shrink-0">
                      <IconComp className="h-4 w-4 text-muted-foreground" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-foreground">{platformLabel}</p>
                      {accountIdentifier && <p className="truncate text-xs text-muted-foreground">{accountIdentifier}</p>}
                    </div>
                    <div className="flex items-center gap-2">
                      {conn.is_active
                        ? <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-label={t('connections.status.active')} />
                        : <XCircle className="h-4 w-4 text-red-700" aria-label={t('connections.status.inactive')} />}
                      <button
                        type="button"
                        onClick={() => revoke(conn.id)}
                        disabled={revokingId !== null}
                        aria-label={t('connections.revokeLabel', { platform: platformLabel })}
                        className="inline-flex items-center gap-1 text-xs text-red-700 underline underline-offset-2 hover:text-red-700 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {revokingId === conn.id && <Loader2 className="h-3 w-3 animate-spin" />}
                        {revokingId === conn.id ? t('connections.revoking') : t('connections.revoke')}
                      </button>
                    </div>
                  </div>
                )
              })
            )}
            {pagination.totalPages > 1 && (
              <nav aria-label={t('common.pagination')} className="flex items-center justify-between gap-3 pt-2 text-xs">
                <button
                  type="button"
                  onClick={() => loadConnections(page - 1)}
                  disabled={loading || revokingId !== null || !pagination.hasPrevious}
                  className="min-h-11 rounded-md border border-border px-3 py-2 text-foreground hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {t('common.previous')}
                </button>
                <span className="text-muted-foreground" role="status" aria-live="polite">
                  {t('common.pageOf', { page: pagination.page, totalPages: pagination.totalPages })}
                </span>
                <button
                  type="button"
                  onClick={() => loadConnections(page + 1)}
                  disabled={loading || revokingId !== null || !pagination.hasNext}
                  className="min-h-11 rounded-md border border-border px-3 py-2 text-foreground hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {t('common.next')}
                </button>
              </nav>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
