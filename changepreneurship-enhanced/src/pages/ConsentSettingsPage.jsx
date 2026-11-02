/** GDPR choices and independent, observation-only execution status. */
import React, { useState, useEffect, useRef } from 'react'
import apiService from '../services/api'
import { Shield, CheckCircle2, XCircle, Loader2 } from 'lucide-react'
import { useI18n } from '../contexts/I18nContext'
import { useAuth } from '../contexts/AuthContext'
import { Link } from 'react-router'
import { CONSENT_CATEGORIES, createConsentSettingsController } from './consentSettingsState.js'
import { privacyExecutionMessageKey } from './privacyExecutionStatus.js'

function ConsentSettings({ ownerId }) {
  const { t } = useI18n()
  const [state, setState] = useState(null)
  const controller = useRef(null)
  useEffect(() => {
    const instance = createConsentSettingsController(apiService, ownerId, setState)
    controller.current = instance
    void instance.load()
    return () => { instance.dispose(); controller.current = null }
  }, [ownerId])
  const loading = !state || state.phase === 'loading'
  const ready = state?.phase === 'ready'
  const notice = state?.notice
  const message = notice?.key === 'consent.saved'
    ? t(notice.key, { category: t(`${notice.category}.label`), state: t(notice.granted ? 'consent.granted' : 'consent.revoked') })
    : notice ? t(notice.key) : ''

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="max-w-2xl mx-auto px-4 py-10 space-y-6">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-primary/10 border border-primary/20 p-2.5"><Shield aria-hidden="true" className="h-5 w-5 text-primary" /></div>
          <div>
            <h1 className="text-xl font-bold">{t('consent.title')}</h1>
            <p className="text-sm text-muted-foreground">{t('consent.subtitle')}</p>
          </div>
        </div>
        <div role="status" aria-live="polite" aria-atomic="true">
          {message ? <p className="text-sm rounded-lg border border-border bg-muted px-3 py-2">{message}</p> : null}
        </div>
        {loading ? <p role="status" className="flex items-center gap-2 text-muted-foreground"><Loader2 aria-hidden="true" className="h-5 w-5 animate-spin" />{t('consent.loading')}</p> : null}
        {state?.phase === 'unavailable' ? (
          <section className="rounded-xl border border-border p-4 space-y-3" aria-labelledby="consent-status-unavailable">
            <h2 id="consent-status-unavailable" className="font-semibold">{t('consent.unavailable.title')}</h2>
            <p className="text-sm text-muted-foreground">{t('consent.unavailable.description')}</p>
            <button type="button" onClick={() => { void controller.current?.load() }} className="rounded-lg border border-border px-3 py-2 text-sm focus-visible:ring-2 focus-visible:ring-primary">{t('consent.refresh')}</button>
          </section>
        ) : null}
        {ready ? (
          <>
            <section className="rounded-xl border border-primary/30 bg-primary/5 p-4 space-y-2" aria-labelledby="privacy-execution-title">
              <h2 id="privacy-execution-title" className="font-semibold">{t('privacy.execution.title')}</h2>
              <p role="status" className="text-sm">{t(privacyExecutionMessageKey(state.execution))}</p>
              <p className="text-xs text-muted-foreground">{t('privacy.execution.limits')}</p>
              <button type="button" disabled={Boolean(state.pendingCategory)} onClick={() => { void controller.current?.load() }} className="rounded-lg border border-border px-3 py-2 text-sm disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-primary">{t('consent.refresh')}</button>
            </section>
            <div className="space-y-2" aria-busy={Boolean(state.pendingCategory)}>
              {CONSENT_CATEGORIES.map(cat => {
                const granted = state.consent[cat.key]
                return (
                  <div key={cat.key} className="flex flex-wrap items-start gap-3 rounded-xl border border-border bg-muted p-4">
                    <div className="flex-1 min-w-48">
                      <div className="flex flex-wrap items-center gap-2 mb-0.5">
                        <p id={`consent-${cat.key}`} className="text-sm font-medium">{t(`${cat.label}.label`)}</p>
                        {cat.required ? <span className="text-xs text-muted-foreground border border-border px-1.5 py-0.5 rounded-full">{t('consent.required')}</span> : null}
                      </div>
                      <p className="text-xs text-muted-foreground">{t(`${cat.label}.desc`)}</p>
                      {cat.notice ? <p className="mt-2 text-xs text-muted-foreground">{t(`${cat.label}.notice`)}</p> : null}
                      {cat.key === 'LONGITUDINAL_OUTCOME_FOLLOWUP' ? <Link to="/outcome-follow-up" className="mt-2 inline-flex text-xs font-medium text-primary underline underline-offset-2">{t('consent.followup.startLink')}</Link> : null}
                    </div>
                    <button type="button" aria-describedby={`consent-${cat.key}`}
                      aria-label={t(granted ? 'consent.withdrawAction' : 'consent.grantAction', { category: t(`${cat.label}.label`) })}
                      onClick={() => { void controller.current?.toggle(cat.key) }} disabled={cat.required || Boolean(state.pendingCategory)}
                      className="shrink-0 flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-border bg-background disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-primary">
                      {state.pendingCategory === cat.key ? <Loader2 aria-hidden="true" className="h-3 w-3 animate-spin" />
                        : granted ? <CheckCircle2 aria-hidden="true" className="h-3 w-3" /> : <XCircle aria-hidden="true" className="h-3 w-3" />}
                      {t(granted ? 'consent.granted' : 'consent.revoked')}
                    </button>
                  </div>
                )
              })}
            </div>
          </>
        ) : null}
      </div>
    </div>
  )
}

export default function ConsentSettingsPage() {
  const { user } = useAuth()
  const generation = apiService.captureSession().generation
  return <ConsentSettings key={`${user?.id}:${generation}`} ownerId={user?.id} />
}
