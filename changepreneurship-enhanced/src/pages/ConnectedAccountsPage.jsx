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
  const { locale, t } = useI18n()
  const isNl = locale === 'nl'
  const [connections, setConnections] = useState([])
  const [loading, setLoading]         = useState(true)
  const [loadError, setLoadError]     = useState('')
  const [notice, setNotice]           = useState('')
  const [revokingId, setRevokingId]   = useState(null)
  const [page, setPage]               = useState(1)
  const [failedPage, setFailedPage]   = useState(null)
  const [pagination, setPagination]   = useState(() => connectionPagination(null))
  const [connectPlatform, setConnectPlatform] = useState('EMAIL')
  const [connectName, setConnectName]         = useState('')
  const [connectEmail, setConnectEmail]       = useState('')
  const [smtpHost, setSmtpHost]               = useState('')
  const [smtpPort, setSmtpPort]               = useState('587')
  const [accessToken, setAccessToken]         = useState('')
  const [connecting, setConnecting]           = useState(false)
  const [connectError, setConnectError]       = useState('')
  const [consentNeeded, setConsentNeeded]     = useState(false)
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

        {/* Connect New Account Panel (EMAIL & MICROMENTOR) */}
        <section
          aria-labelledby="connect-account-heading"
          className="mt-6 rounded-2xl border border-border bg-card p-5"
          data-testid="connect-account-panel"
        >
          <div className="flex items-center gap-2 mb-3">
            <Link2 className="h-4 w-4 text-primary" aria-hidden="true" />
            <h2 id="connect-account-heading" className="text-sm font-semibold text-foreground">
              {isNl ? 'Nieuw account koppelen' : 'Connect New Account'}
            </h2>
          </div>

          <form
            className="grid grid-cols-1 sm:grid-cols-2 gap-3"
            onSubmit={async e => {
              e.preventDefault()
              setConnectError('')
              setNotice('')
              setConsentNeeded(false)
              setConnecting(true)
              const payload = {
                platform: connectPlatform,
                external_display_name: connectName.trim() || (connectPlatform === 'EMAIL' ? 'Founder Email' : 'MicroMentor Profile'),
                external_account_email: connectEmail.trim() || undefined,
                permission_level: 'DRAFT_ONLY',
              }
              if (accessToken.trim()) {
                payload.access_token = accessToken.trim()
              }
              if (connectPlatform === 'EMAIL' && smtpHost.trim()) {
                payload.smtp_host = smtpHost.trim()
                payload.smtp_port = Number(smtpPort) || 587
              }
              const res = await apiService.post('/v1/connections', payload)
              setConnecting(false)
              if (res?.success) {
                const isActive = Boolean(res?.data?.connection?.is_active)
                setConnectName('')
                setConnectEmail('')
                setSmtpHost('')
                setAccessToken('')
                setNotice(
                  isActive
                    ? (isNl ? 'Account gekoppeld en actief in veilige draft-modus.' : 'Account connected and active in safe draft mode.')
                    : (isNl ? 'Koppeling opgeslagen met status PENDING. Voeg een app-wachtwoord of token toe om te activeren.' : 'Connection saved as PENDING. Provide an app password or token to activate it.')
                )
                await loadConnections(1)
                return
              }
              if (res?.status === 403 || res?.data?.consent_required?.includes('ACCOUNT_CONNECTION')) {
                setConsentNeeded(true)
                setConnectError(
                  isNl
                    ? 'Expliciete toestemming voor accountkoppeling (ACCOUNT_CONNECTION) is vereist voordat we mogen opslaan.'
                    : 'Explicit ACCOUNT_CONNECTION consent is required before saving this connection.'
                )
                return
              }
              setConnectError(res?.error || res?.data?.error || (isNl ? 'Koppeling mislukt.' : 'Could not connect account.'))
            }}
          >
            <div>
              <label htmlFor="connect-platform" className="block text-xs font-semibold text-foreground mb-1">
                {isNl ? 'Kanaal' : 'Platform'}
              </label>
              <select
                id="connect-platform"
                value={connectPlatform}
                onChange={e => setConnectPlatform(e.target.value)}
                className="w-full min-h-[42px] rounded-lg border border-border bg-background px-3 text-sm text-foreground"
              >
                <option value="EMAIL">{isNl ? 'E-mail (Draft & Outreach)' : 'Email (Draft & Outreach)'}</option>
                <option value="MICROMENTOR">MicroMentor</option>
              </select>
            </div>

            <div>
              <label htmlFor="connect-display-name" className="block text-xs font-semibold text-foreground mb-1">
                {isNl ? 'Weergavenaam' : 'Display name'}
              </label>
              <input
                id="connect-display-name"
                type="text"
                required
                value={connectName}
                onChange={e => setConnectName(e.target.value)}
                placeholder={isNl ? 'Bijv. Werk-e-mail of Mentorprofiel' : 'e.g. Work Email or Mentor Profile'}
                className="w-full min-h-[42px] rounded-lg border border-border bg-background px-3 text-sm text-foreground"
              />
            </div>

            <div>
              <label htmlFor="connect-email" className="block text-xs font-semibold text-foreground mb-1">
                {isNl ? 'E-mailadres (optioneel)' : 'Account email (optional)'}
              </label>
              <input
                id="connect-email"
                type="email"
                value={connectEmail}
                onChange={e => setConnectEmail(e.target.value)}
                placeholder="founder@example.com"
                className="w-full min-h-[42px] rounded-lg border border-border bg-background px-3 text-sm text-foreground"
              />
            </div>

            <div>
              <label htmlFor="connect-access-token" className="block text-xs font-semibold text-foreground mb-1">
                {isNl ? 'App-wachtwoord / token (om direct te activeren)' : 'App password / token (to activate immediately)'}
              </label>
              <input
                id="connect-access-token"
                type="password"
                value={accessToken}
                onChange={e => setAccessToken(e.target.value)}
                placeholder={isNl ? 'Laat leeg voor alleen PENDING-registratie' : 'Leave blank for PENDING registration'}
                className="w-full min-h-[42px] rounded-lg border border-border bg-background px-3 text-sm text-foreground"
              />
            </div>

            {connectPlatform === 'EMAIL' && (
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-2">
                  <label htmlFor="connect-smtp-host" className="block text-xs font-semibold text-foreground mb-1">
                    {isNl ? 'SMTP-host (optioneel)' : 'SMTP host (optional)'}
                  </label>
                  <input
                    id="connect-smtp-host"
                    type="text"
                    value={smtpHost}
                    onChange={e => setSmtpHost(e.target.value)}
                    placeholder="smtp.example.com"
                    className="w-full min-h-[42px] rounded-lg border border-border bg-background px-3 text-sm text-foreground"
                  />
                </div>
                <div>
                  <label htmlFor="connect-smtp-port" className="block text-xs font-semibold text-foreground mb-1">
                    {isNl ? 'Poort' : 'Port'}
                  </label>
                  <input
                    id="connect-smtp-port"
                    type="number"
                    value={smtpPort}
                    onChange={e => setSmtpPort(e.target.value)}
                    className="w-full min-h-[42px] rounded-lg border border-border bg-background px-3 text-sm text-foreground"
                  />
                </div>
              </div>
            )}

            <div className="sm:col-span-2 flex flex-wrap items-center gap-3 pt-1">
              <button
                type="submit"
                disabled={connecting}
                data-testid="submit-connect-account"
                className="min-h-11 inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50"
              >
                {connecting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Link2 className="h-4 w-4" aria-hidden="true" />}
                <span>{isNl ? 'Koppeling opslaan' : 'Save connection'}</span>
              </button>

              {consentNeeded && (
                <button
                  type="button"
                  disabled={connecting}
                  data-testid="grant-account-consent-btn"
                  className="min-h-11 inline-flex items-center gap-2 rounded-lg border border-amber-500/50 bg-amber-500/15 px-4 py-2 text-sm font-semibold text-amber-800 dark:text-amber-300"
                  onClick={async () => {
                    setConnecting(true)
                    setConnectError('')
                    const grantRes = await apiService.post('/v1/consent/grant', {
                      categories: ['ACCOUNT_CONNECTION'],
                      source: 'connected_accounts_ui',
                    })
                    if (!grantRes?.success) {
                      setConnecting(false)
                      setConnectError(grantRes?.error || (isNl ? 'Toestemming opslaan mislukt.' : 'Consent grant failed.'))
                      return
                    }
                    const retryPayload = {
                      platform: connectPlatform,
                      external_display_name: connectName.trim() || (connectPlatform === 'EMAIL' ? 'Founder Email' : 'MicroMentor Profile'),
                      external_account_email: connectEmail.trim() || undefined,
                      permission_level: 'DRAFT_ONLY',
                    }
                    if (accessToken.trim()) {
                      retryPayload.access_token = accessToken.trim()
                    }
                    if (connectPlatform === 'EMAIL' && smtpHost.trim()) {
                      retryPayload.smtp_host = smtpHost.trim()
                      retryPayload.smtp_port = Number(smtpPort) || 587
                    }
                    const retryRes = await apiService.post('/v1/connections', retryPayload)
                    setConnecting(false)
                    if (retryRes?.success) {
                      const isActive = Boolean(retryRes?.data?.connection?.is_active)
                      setConsentNeeded(false)
                      setConnectName('')
                      setConnectEmail('')
                      setSmtpHost('')
                      setAccessToken('')
                      setNotice(
                        isActive
                          ? (isNl ? 'Toestemming verleend en account actief gekoppeld.' : 'Consent granted and account connected.')
                          : (isNl ? 'Toestemming verleend; koppeling opgeslagen als PENDING (voeg token toe om te activeren).' : 'Consent granted; connection saved as PENDING (add token to activate).')
                      )
                      await loadConnections(1)
                    } else {
                      setConnectError(retryRes?.error || retryRes?.data?.error || (isNl ? 'Koppelen mislukt.' : 'Connect failed.'))
                    }
                  }}
                >
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  <span>{isNl ? 'Toestemming geven & koppelen' : 'Grant consent & connect'}</span>
                </button>
              )}
            </div>

            {connectError && (
              <p className="sm:col-span-2 text-xs text-rose-600 dark:text-rose-300" role="alert">
                {connectError}
              </p>
            )}
          </form>
        </section>
      </div>
    </div>
  )
}
