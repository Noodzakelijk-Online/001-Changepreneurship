/**
 * ConsentSettingsPage — GDPR consent management
 */
import React, { useState, useEffect } from 'react'
import apiService from '../services/api'
import { Shield, CheckCircle2, XCircle, Loader2 } from 'lucide-react'

const CATEGORIES = [
  { key: 'ASSESSMENT_DATA',   label: 'Assessment Data',     desc: 'Required to save your assessment responses',  required: true },
  { key: 'AI_PROCESSING',     label: 'AI Processing',       desc: 'Allows AI to analyse your data for insights',  required: false },
  { key: 'BENCHMARK_SHARING', label: 'Benchmark Sharing',   desc: 'Contribute anonymised data to cohort benchmarks', required: false },
  { key: 'EXTERNAL_OUTREACH', label: 'External Outreach',   desc: 'Allow the platform to draft outreach on your behalf', required: false },
  { key: 'ACCOUNT_CONNECTION',label: 'Account Connections', desc: 'Connect external platforms (email, MicroMentor)', required: false },
  { key: 'SENSITIVE_DATA',    label: 'Sensitive Data',      desc: 'Store sensitive health/financial context for better routing', required: false },
]

export default function ConsentSettingsPage() {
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
      body: JSON.stringify({ categories: [key] }),
    })
    setSaving('')
    if (res.success) {
      setStatus(prev => ({ ...prev, [key]: !currentlyGranted }))
      setMsg(`${key.replace(/_/g, ' ')} ${!currentlyGranted ? 'granted' : 'revoked'}.`)
    }
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="max-w-xl mx-auto px-4 py-10 space-y-6">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-primary/10 border border-primary/20 p-2.5">
            <Shield className="h-5 w-5 text-primary" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-foreground">Privacy & Consent</h1>
            <p className="text-sm text-muted-foreground">Control how your data is used</p>
          </div>
        </div>

        {msg && <p className="text-xs text-emerald-700 bg-emerald-500/10 border border-emerald-500/20 px-3 py-2 rounded-lg">{msg}</p>}

        {loading ? (
          <div className="flex items-center gap-2 text-muted-foreground"><Loader2 className="h-5 w-5 animate-spin" /></div>
        ) : (
          <div className="space-y-2">
            {CATEGORIES.map(cat => {
              const granted = status[cat.key] === true || status[cat.key] === 'GRANTED'
              return (
                <div key={cat.key} className="flex items-start gap-3 rounded-xl border border-border bg-muted p-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      <p className="text-sm font-medium text-foreground">{cat.label}</p>
                      {cat.required && <span className="text-xs text-muted-foreground bg-muted border border-border px-1.5 py-0.5 rounded-full">Required</span>}
                    </div>
                    <p className="text-xs text-muted-foreground">{cat.desc}</p>
                  </div>
                  <button
                    onClick={() => toggle(cat.key, granted)}
                    disabled={cat.required || saving === cat.key}
                    className={`shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors disabled:opacity-40 ${
                      granted
                        ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700 hover:bg-red-500/10 hover:border-red-500/20 hover:text-red-700'
                        : 'bg-muted border-border text-muted-foreground hover:bg-primary/10 hover:border-primary/20 hover:text-primary'
                    }`}
                  >
                    {saving === cat.key
                      ? <Loader2 className="h-3 w-3 animate-spin" />
                      : granted ? <><CheckCircle2 className="h-3 w-3" /> Granted</>
                      : <><XCircle className="h-3 w-3" /> Revoked</>}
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
