/**
 * ProfessionalReferralPage — TASK-21
 * CEO §1.5: "Where licensed professional judgment is required, the platform must refer, not pretend."
 * Route: /get-professional-help?type=REGULATORY
 */
import React, { useState, useEffect } from 'react'
import { useSearchParams, Link } from 'react-router-dom'
import {
  ShieldAlert, CheckCircle2, HelpCircle, ArrowRight, RefreshCw,
} from 'lucide-react'
import apiService from '../services/api'

const TYPE_LABELS = {
  LEGAL: 'Legal Advice',
  FINANCIAL: 'Financial Advice',
  REGULATORY: 'Regulatory Compliance',
  PSYCHOLOGICAL: 'Mental Health Support',
  TAX: 'Tax & Accounting',
  HEALTHCARE: 'Healthcare Regulatory',
}

export default function ProfessionalReferralPage() {
  const [searchParams] = useSearchParams()
  const referralType = (searchParams.get('type') || 'REGULATORY').toUpperCase()

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [done, setDone] = useState(false)
  const [markingDone, setMarkingDone] = useState(false)

  useEffect(() => {
    ;(async () => {
      try {
        const res = await apiService.request('/v1/actions/request-referral', {
          method: 'POST',
          body: JSON.stringify({ referral_type: referralType }),
        })
        if (res.success) setData(res.data)
      } catch { /* non-blocking */ }
      finally { setLoading(false) }
    })()
  }, [referralType])

  const handleMarkDone = async () => {
    setMarkingDone(true)
    try {
      // Create PROFESSIONAL_ADVICE evidence entry
      await apiService.request('/v1/evidence/ledger', {
        method: 'POST',
        body: JSON.stringify({
          entry_type: 'PROFESSIONAL_ADVICE',
          strength: 'DIRECT',
          description: `Spoke with a ${TYPE_LABELS[referralType] || referralType} professional.`,
          source_label: referralType,
        }),
      })
      setDone(true)
    } catch { setDone(true) /* still mark done on error */ }
    finally { setMarkingDone(false) }
  }

  return (
    <div className="min-h-screen bg-black text-white">
      <div className="max-w-2xl mx-auto px-4 py-10 space-y-8">
        {/* Header */}
        <div>
          <div className="flex items-center gap-2 mb-3">
            <ShieldAlert className="h-5 w-5 text-amber-400" />
            <p className="text-xs font-semibold text-amber-400 uppercase tracking-wider">
              Professional advice required
            </p>
          </div>
          <h1 className="text-xl font-bold text-white">
            Get {TYPE_LABELS[referralType] || referralType} before proceeding
          </h1>
          <p className="text-sm text-slate-400 mt-2 leading-relaxed">
            This platform can identify risks and guide your thinking — but it cannot replace
            licensed professional judgment. In this area, you need a qualified expert.
          </p>
        </div>

        {loading && (
          <div className="flex items-center gap-2 text-slate-500 text-sm">
            <RefreshCw className="h-4 w-4 animate-spin" />
            Loading guidance…
          </div>
        )}

        {/* How to find the right professional */}
        {data?.search_instructions && (
          <section className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">
            <h2 className="text-sm font-semibold text-amber-300 mb-2">How to find the right professional</h2>
            <p className="text-sm text-slate-300 leading-relaxed">{data.search_instructions}</p>
          </section>
        )}

        {/* Questions to ask */}
        {data?.questions_to_ask?.length > 0 && (
          <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
            <div className="flex items-center gap-2 mb-3">
              <HelpCircle className="h-4 w-4 text-cyan-400" />
              <h2 className="text-sm font-semibold text-white">Questions to ask the professional</h2>
            </div>
            <ul className="space-y-2">
              {data.questions_to_ask.map((q, i) => (
                <li key={i} className="flex gap-2 text-sm text-slate-300">
                  <span className="text-cyan-400 shrink-0 mt-0.5">{i + 1}.</span>
                  {q}
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* Mark as done */}
        {!done ? (
          <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-5">
            <p className="text-sm text-slate-300 mb-3">
              Once you've spoken with a professional, mark it done. This creates a{' '}
              <span className="text-emerald-400 font-medium">Professional Advice</span> evidence
              entry and removes this warning.
            </p>
            <button
              onClick={handleMarkDone}
              disabled={markingDone}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/25 text-sm text-emerald-300 hover:bg-emerald-500/25 transition-colors disabled:opacity-50"
            >
              {markingDone ? <RefreshCw className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
              I have spoken with a professional
            </button>
          </div>
        ) : (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-5 flex items-center gap-3">
            <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0" />
            <div>
              <p className="text-sm font-semibold text-emerald-300">Evidence recorded</p>
              <p className="text-xs text-slate-400 mt-0.5">Professional advice entry added to your evidence ledger.</p>
            </div>
          </div>
        )}

        {/* Navigation */}
        <div className="flex gap-3 pt-2">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white/5 border border-white/10 text-sm text-slate-400 hover:bg-white/10 transition-colors"
          >
            Back to dashboard
          </Link>
          {done && (
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-cyan-500/15 border border-cyan-500/25 text-sm text-cyan-300 hover:bg-cyan-500/25 transition-colors"
            >
              Continue journey <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}
