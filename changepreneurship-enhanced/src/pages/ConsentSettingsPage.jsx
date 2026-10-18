/**
 * ConsentSettingsPage — GDPR consent management
 */
import React, { useState, useEffect } from 'react'
import apiService from '../services/api'
import { Shield, CheckCircle2, XCircle, Loader2 } from 'lucide-react'
import { useI18n } from '../contexts/I18nContext'
import { Link } from 'react-router'

const CATEGORIES = [
  { key: 'ASSESSMENT_DATA', label: 'consent.assessment', required: true },
  { key: 'AI_PROCESSING', label: 'consent.ai', required: false },
  { key: 'BENCHMARK_SHARING', label: 'consent.benchmark', required: false },
  { key: 'EXTERNAL_OUTREACH', label: 'consent.outreach', required: false },
  { key: 'ACCOUNT_CONNECTION', label: 'consent.connections', required: false },
  { key: 'SENSITIVE_DATA', label: 'consent.sensitive', required: false },
  { key: 'LONGITUDINAL_OUTCOME_FOLLOWUP', label: 'consent.followup', required: false, notice: true },
  { key: 'OUTCOME_INSOLVENCY_REPORTING', label: 'consent.insolvency', required: false, notice: true },
  { key: 'OUTCOME_AGGREGATE_SHARING', label: 'consent.aggregate', required: false, notice: true },
]

export default function ConsentSettingsPage() {
  const { t } = useI18n()
  const [status, setStatus]   = useState({})
  const [loading, setLoading] = useState(true)
  const [saving, setSaving]   = useState('')
  const [msg, setMsg]         = useState('')

  useEffect(() => {
    apiService.request('/v1/consent/status').then(res => {
      if (res.success) setStatus(res.data?.consent || res.data || {})
    }).catch(() => {}).finally(() => setLoading(false))
  }, [])

  async function toggle(key, currentlyGranted) {
    if (key === 'ASSESSMENT_DATA') return // Cannot revoke
    setSaving(key); setMsg('')
    const endpoint = currentlyGranted ? '/v1/consent/revoke' : '/v1/consent/grant'
    const res = await apiService.request(endpoint, {
      method: 'POST',
      body: JSON.stringify({
        categories: [key],
        ...(key === 'OUTCOME_INSOLVENCY_REPORTING' ? { consent_text_version: 'insolvency-v1' } : {}),
      }),
    })
    setSaving('')
    if (res.success) {
      setStatus(prev => ({ ...prev, [key]: !currentlyGranted }))
      setMsg(t('consent.saved', {
        category: t(`${CATEGORIES.find((category) => category.key === key)?.label}.label`),
        state: t(!currentlyGranted ? 'consent.granted' : 'consent.revoked'),
      }))
    } else {
      setMsg(t('consent.saveFailed'))
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-xl mx-auto px-4 py-10 space-y-6">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-blue-500/10 border border-blue-500/20 p-2.5">
            <Shield className="h-5 w-5 text-blue-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">{t('consent.title')}</h1>
            <p className="text-sm text-slate-500">{t('consent.subtitle')}</p>
          </div>
        </div>

        {msg && <p className="text-xs text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-3 py-2 rounded-lg">{msg}</p>}

        {loading ? (
          <div className="flex items-center gap-2 text-slate-600"><Loader2 className="h-5 w-5 animate-spin" /></div>
        ) : (
          <div className="space-y-2">
            {CATEGORIES.map(cat => {
              const categoryStatus = status[cat.key]
              const granted = categoryStatus === true || categoryStatus === 'GRANTED' || categoryStatus?.granted === true
              return (
                <div key={cat.key} className="flex items-start gap-3 rounded-xl border border-white/8 bg-white/[0.03] p-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                    <p className="text-sm font-medium text-white">{t(`${cat.label}.label`)}</p>
                      {cat.required && <span className="text-[10px] text-slate-600 bg-white/5 border border-white/8 px-1.5 py-0.5 rounded-full">{t('consent.required')}</span>}
                    </div>
                    <p className="text-xs text-slate-500">{t(`${cat.label}.desc`)}</p>
                    {cat.notice && <p className="mt-2 text-xs text-amber-300/80">{t(`${cat.label}.notice`)}</p>}
                    {cat.key === 'LONGITUDINAL_OUTCOME_FOLLOWUP' && <Link to="/outcome-follow-up" className="mt-2 inline-flex text-xs font-medium text-cyan-300 underline underline-offset-2 hover:text-cyan-200">{t('consent.followup.startLink')}</Link>}
                  </div>
                  <button
                    onClick={() => toggle(cat.key, granted)}
                    disabled={cat.required || saving === cat.key}
                    className={`shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors disabled:opacity-40 ${
                      granted
                        ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400 hover:bg-red-500/10 hover:border-red-500/20 hover:text-red-400'
                        : 'bg-white/5 border-white/10 text-slate-500 hover:bg-indigo-500/10 hover:border-indigo-500/20 hover:text-indigo-400'
                    }`}
                  >
                    {saving === cat.key
                      ? <Loader2 className="h-3 w-3 animate-spin" />
                      : granted ? <><CheckCircle2 className="h-3 w-3" /> {t('consent.granted')}</>
                      : <><XCircle className="h-3 w-3" /> {t('consent.revoked')}</>}
                  </button>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
