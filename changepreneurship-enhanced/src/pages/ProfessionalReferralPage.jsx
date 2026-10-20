/**
 * ProfessionalReferralPage — TASK-21
 * CEO §1.5: "Where licensed professional judgment is required, the platform must refer, not pretend."
 * Route: /get-professional-help?type=REGULATORY
 */
import React, { useState, useEffect, useRef } from 'react'
import { useSearchParams, Link } from 'react-router'
import {
  ShieldAlert, CheckCircle2, HelpCircle, ArrowRight, RefreshCw,
} from 'lucide-react'
import apiService from '../services/api'
import { useAuth } from '../contexts/AuthContext'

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
  const { user } = useAuth()
  return <ProfessionalReferralContent key={`${user?.id}:${referralType}`} referralType={referralType} />
}

function ProfessionalReferralContent({ referralType }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [done, setDone] = useState(false)
  const [markingDone, setMarkingDone] = useState(false)
  const [error, setError] = useState(null)
  const busyRef = useRef(false)
  const live = useRef(true)

  useEffect(() => {
    live.current = true
    return () => { live.current = false }
  }, [])

  const loadGuidance = async () => {
      if (busyRef.current) return
      busyRef.current = true
      setLoading(true); setError(null)
      try {
        const res = await apiService.request('/v1/actions/request-referral', {
          method: 'POST',
          body: JSON.stringify({ referral_type: referralType }),
        })
        if (!live.current) return
        if (res.success) setData(res.data)
        else setError(res.error || 'Guidance could not be prepared. Please try again.')
      } catch { if (live.current) setError('Guidance could not be prepared. Please try again.') }
      finally { busyRef.current = false; if (live.current) setLoading(false) }
  }

  const handleMarkDone = async () => {
    if (busyRef.current || done) return
    busyRef.current = true
    setMarkingDone(true)
    setError(null)
    try {
      // Create PROFESSIONAL_ADVICE evidence entry
      const res = await apiService.request('/v1/evidence/ledger', {
        method: 'POST',
        body: JSON.stringify({
          entry_type: 'PROFESSIONAL_ADVICE',
          strength: 'DIRECT',
          description: `Spoke with a ${TYPE_LABELS[referralType] || referralType} professional.`,
          source_label: referralType,
        }),
      })
      if (!live.current) return
      if (res.success) setDone(true)
      else setError(res.error || 'Your evidence was not recorded. Please try again.')
    } catch { if (live.current) setError('Your evidence was not recorded. Please try again.') }
    finally { busyRef.current = false; if (live.current) setMarkingDone(false) }
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="max-w-2xl mx-auto px-4 py-10 space-y-8">
        {/* Header */}
        <div>
          <div className="flex items-center gap-2 mb-3">
            <ShieldAlert className="h-5 w-5 text-amber-800" />
            <p className="text-xs font-semibold text-amber-800 uppercase tracking-wider">
              Professional advice required
            </p>
          </div>
          <h1 className="text-xl font-bold text-foreground">
            Get {TYPE_LABELS[referralType] || referralType} before proceeding
          </h1>
          <p className="text-sm text-muted-foreground mt-2 leading-relaxed">
            This platform can identify risks and guide your thinking — but it cannot replace
            licensed professional judgment. In this area, you need a qualified expert.
          </p>
        </div>

        {!data && !loading && <section className="cp-panel p-5"><h2 className="text-lg font-semibold">Prepare for a professional conversation</h2><p className="mt-2 text-sm text-muted-foreground">Create a private action with questions and search guidance. This does not contact or book a professional.</p><button type="button" className="cp-action mt-4" onClick={loadGuidance} disabled={markingDone}>Prepare guidance</button></section>}
        {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
        {loading && (
          <div role="status" className="flex items-center gap-2 text-muted-foreground text-sm">
            <RefreshCw className="h-4 w-4 animate-spin" />
            Loading guidance…
          </div>
        )}

        {/* How to find the right professional */}
        {data?.search_instructions && (
          <section className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">
            <h2 className="text-sm font-semibold text-amber-800 mb-2">How to find the right professional</h2>
            <p className="text-sm text-foreground leading-relaxed">{data.search_instructions}</p>
          </section>
        )}

        {/* Questions to ask */}
        {data?.questions_to_ask?.length > 0 && (
          <section className="rounded-xl border border-border bg-muted p-5">
            <div className="flex items-center gap-2 mb-3">
              <HelpCircle className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold text-foreground">Questions to ask the professional</h2>
            </div>
            <ul className="space-y-2">
              {data.questions_to_ask.map((q, i) => (
                <li key={i} className="flex gap-2 text-sm text-foreground">
                  <span className="text-primary shrink-0 mt-0.5">{i + 1}.</span>
                  {q}
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* Mark as done */}
        {!done ? (
          <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-5">
            <p className="text-sm text-foreground mb-3">
              Once you've spoken with a professional, mark it done. This creates a{' '}
              <span className="text-emerald-700 font-medium">Professional Advice</span> evidence
              entry. Readiness requirements are re-evaluated separately; recording a conversation does not automatically clear a blocker.
            </p>
            <button
              onClick={handleMarkDone}
              disabled={markingDone || loading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/25 text-sm text-emerald-700 hover:bg-emerald-500/25 transition-colors disabled:opacity-50"
            >
              {markingDone ? <RefreshCw className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
              I have spoken with a professional
            </button>
          </div>
        ) : (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-5 flex items-center gap-3">
            <CheckCircle2 className="h-5 w-5 text-emerald-700 shrink-0" />
            <div>
              <p className="text-sm font-semibold text-emerald-700">Evidence recorded</p>
              <p className="text-xs text-muted-foreground mt-0.5">Professional advice entry added to your evidence ledger.</p>
            </div>
          </div>
        )}

        {/* Navigation */}
        <div className="flex flex-wrap gap-3 pt-2">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-muted border border-border text-sm text-muted-foreground hover:bg-muted transition-colors"
          >
            Back to dashboard
          </Link>
          {done && (
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-primary/15 border border-primary/25 text-sm text-primary hover:bg-primary/25 transition-colors"
            >
              Continue journey <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}
