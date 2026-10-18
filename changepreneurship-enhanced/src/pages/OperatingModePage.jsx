/**
 * OperatingModePage — Sprint P5
 * ==============================
 * Handles all 5 post-journey operating modes:
 *   /mode/continue  /mode/pivot  /mode/pause  /mode/stop  /mode/scale
 *
 * Each mode has: description, focus areas, recommended actions, evidence gaps.
 */
import React, { useState, useEffect } from 'react'
import { Link, useParams, Navigate } from 'react-router'
import apiService from '../services/api'
import { useVentureState } from '../contexts/VentureStateContext'
import {
  Rocket, RefreshCw, PauseCircle, XCircle, TrendingUp,
  Target, CheckCircle2, ArrowRight, Loader2, Zap,
  AlertTriangle, BookOpen, GraduationCap, ClipboardList,
} from 'lucide-react'

const VALID_MODES = ['continue', 'pivot', 'pause', 'stop', 'scale', 'optimization', 'monitoring']

const MODE_ICONS = {
  continue:     Rocket,
  pivot:        RefreshCw,
  pause:        PauseCircle,
  stop:         XCircle,
  scale:        TrendingUp,
  optimization: Zap,
  monitoring:   Target,
}

const MODE_COLORS = {
  continue:     { border: 'border-primary/25',  bg: 'bg-primary/5',  icon: 'text-primary',  badge: 'bg-primary/10 border-primary/20 text-primary' },
  pivot:        { border: 'border-primary/25',  bg: 'bg-primary/5',  icon: 'text-primary',  badge: 'bg-primary/10 border-primary/20 text-primary' },
  pause:        { border: 'border-border/25',   bg: 'bg-muted/5',   icon: 'text-muted-foreground',   badge: 'bg-muted/10 border-border/20 text-foreground' },
  stop:         { border: 'border-red-500/25',     bg: 'bg-red-500/5',     icon: 'text-red-700',     badge: 'bg-red-500/10 border-red-500/20 text-red-700' },
  scale:        { border: 'border-emerald-500/25', bg: 'bg-emerald-500/5', icon: 'text-emerald-700', badge: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700' },
  optimization: { border: 'border-yellow-500/25',  bg: 'bg-yellow-500/5',  icon: 'text-amber-800',  badge: 'bg-yellow-500/10 border-yellow-500/20 text-amber-800' },
  monitoring:   { border: 'border-sky-500/25',     bg: 'bg-sky-500/5',     icon: 'text-sky-400',     badge: 'bg-sky-500/10 border-sky-500/20 text-sky-300' },
}

export default function OperatingModePage() {
  const { mode } = useParams()
  const [modeData, setModeData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState('')
  const { nextAction, blockers, missingEvidence } = useVentureState()

  const validMode = VALID_MODES.includes(mode)

  useEffect(() => {
    if (!validMode) return
    setLoading(true)
    apiService.get(`/v1/venture/mode/${mode}`).then(res => {
      setLoading(false)
      if (res.success) setModeData(res.data)
      else setErr('Could not load mode data.')
    })
  }, [mode, validMode])

  if (!validMode) return <Navigate to="/dashboard" replace />

  const IconComp = MODE_ICONS[mode] || Rocket
  const colors = MODE_COLORS[mode] || MODE_COLORS.continue

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="max-w-2xl mx-auto px-4 py-10">

        {/* Header */}
        <div className="flex items-center gap-3 mb-8">
          <Link to="/dashboard" className="text-muted-foreground hover:text-foreground transition-colors text-xs">
            ← Dashboard
          </Link>
          <span className="text-muted-foreground">·</span>
          <Link to="/graduation" className="text-muted-foreground hover:text-foreground transition-colors text-xs">
            Graduation
          </Link>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 py-16 justify-center text-muted-foreground">
            <Loader2 className="h-5 w-5 animate-spin" />
            <span className="text-sm">Loading mode...</span>
          </div>
        ) : err ? (
          <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-700">{err}</div>
        ) : modeData && (
          <>
            {/* Mode hero */}
            <div className={`rounded-xl border ${colors.border} ${colors.bg} p-6 mb-6`}>
              <div className="flex items-start gap-4">
                <div className={`rounded-xl p-3 ${colors.bg} border ${colors.border}`}>
                  <IconComp className={`h-5 w-5 ${colors.icon}`} />
                </div>
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <h1 className="text-lg font-bold text-foreground">{modeData.title}</h1>
                    <span className={`text-xs font-bold px-2 py-0.5 rounded-full border uppercase ${colors.badge}`}>
                      {mode}
                    </span>
                  </div>
                  <p className="text-sm text-muted-foreground leading-relaxed">{modeData.description}</p>
                </div>
              </div>
            </div>

            {/* Active blocker alert */}
            {blockers?.some(b => b.type === 'HARD_BLOCK') && (
              <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 mb-6">
                <div className="flex items-center gap-2 mb-1">
                  <AlertTriangle className="h-3.5 w-3.5 text-red-700" />
                  <span className="text-xs font-bold text-red-700">Active blocker — resolve before proceeding</span>
                </div>
                <p className="text-xs text-muted-foreground">{blockers.find(b => b.type === 'HARD_BLOCK')?.message}</p>
                <Link to="/action-center" className="text-xs text-red-700 hover:text-red-700 flex items-center gap-1 mt-2">
                  Go to Action Center <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
            )}

            {/* Recommended next action from venture state */}
            {nextAction && (
              <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4 mb-6">
                <div className="flex items-center gap-2 mb-1">
                  <Zap className="h-3.5 w-3.5 text-emerald-700" />
                  <span className="text-xs font-bold text-emerald-700">Recommended action right now</span>
                </div>
                <p className="text-sm text-foreground mb-2">{nextAction.message}</p>
                {nextAction.url && (
                  <Link to={nextAction.url}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/30 text-xs text-emerald-700 hover:bg-emerald-500/30 transition-colors">
                    Start <ArrowRight className="h-3 w-3" />
                  </Link>
                )}
              </div>
            )}

            {/* Focus areas */}
            <div className="rounded-xl border border-border bg-muted p-5 mb-6">
              <div className="flex items-center gap-2 mb-4">
                <Target className="h-4 w-4 text-primary" />
                <span className="text-sm font-semibold text-foreground">Focus Areas</span>
              </div>
              <div className="space-y-3">
                {(modeData.focus_areas || []).map((area, i) => (
                  <div key={i} className="flex items-start gap-3">
                    <span className="text-xs font-bold text-muted-foreground mt-0.5 shrink-0 w-5">{i + 1}.</span>
                    <p className="text-sm text-foreground leading-relaxed">{area}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Recommended actions */}
            <div className="rounded-xl border border-border bg-muted p-5 mb-6">
              <div className="flex items-center gap-2 mb-4">
                <ClipboardList className="h-4 w-4 text-primary" />
                <span className="text-sm font-semibold text-foreground">Mode Actions</span>
              </div>
              <div className="space-y-2">
                {(modeData.recommended_actions || []).map((action, i) => (
                  <Link key={i} to={action.url}
                    className="flex items-center justify-between p-3 rounded-lg border border-border bg-muted hover:bg-muted transition-colors group">
                    <span className="text-sm text-foreground">{action.message}</span>
                    <ArrowRight className="h-3.5 w-3.5 text-muted-foreground group-hover:text-foreground transition-colors" />
                  </Link>
                ))}
              </div>
            </div>

            {/* Evidence gaps */}
            {missingEvidence?.length > 0 && (
              <div className="rounded-xl border border-amber-500/15 bg-amber-500/5 p-4 mb-6">
                <div className="flex items-center gap-2 mb-3">
                  <BookOpen className="h-4 w-4 text-amber-800" />
                  <span className="text-xs font-bold text-amber-800">Evidence gaps to address</span>
                  <Link to="/evidence-ledger" className="ml-auto text-xs text-amber-800 hover:text-amber-800 flex items-center gap-1">
                    Ledger <ArrowRight className="h-3 w-3" />
                  </Link>
                </div>
                {missingEvidence.slice(0, 3).map((item, i) => (
                  <div key={i} className="text-xs text-muted-foreground mb-1 flex items-start gap-2">
                    <AlertTriangle className="h-3 w-3 text-amber-800 mt-0.5 shrink-0" />
                    {item.message}
                  </div>
                ))}
              </div>
            )}

            {/* Mode switcher */}
            <div className="rounded-xl border border-border bg-muted p-4">
              <p className="text-xs text-muted-foreground mb-3">Switch operating mode</p>
              <div className="flex flex-wrap gap-2">
                {VALID_MODES.filter(m => m !== mode).map(m => (
                  <Link key={m} to={`/mode/${m}`}
                    className="px-3 py-1.5 rounded-lg border border-border text-xs text-muted-foreground hover:bg-muted hover:text-foreground transition-colors capitalize">
                    {m}
                  </Link>
                ))}
                <Link to="/graduation"
                  className="flex items-center gap-1 px-3 py-1.5 rounded-lg border border-amber-500/20 text-xs text-amber-800 hover:bg-amber-500/10 transition-colors">
                  <GraduationCap className="h-3 w-3" /> Graduation
                </Link>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
