import React from 'react'
import { Link } from 'react-router'
import { ArrowUpRight, CheckCircle2, Lock } from 'lucide-react'
import { displayText } from '../../lib/experienceNavigation.js'
import { buildDashboardTelemetryTiles, buildPhasePipelineSlots } from './dashboardTelemetryState.js'

export default function DashboardTelemetryStrip({
  progressSummary,
  evidenceReview,
  ventureStateLoaded,
  blockers,
  runwayData,
  enablementHealth,
  locale = 'en',
}) {
  const tiles = buildDashboardTelemetryTiles({
    progressSummary,
    evidenceReview,
    ventureStateLoaded,
    blockers,
    runwayData,
    enablementHealth,
    locale,
  })

  return (
    <section
      aria-label={displayText(locale, 'Venture telemetrie-overzicht', 'Venture command telemetry')}
      className="mb-6 grid grid-cols-2 lg:grid-cols-4 gap-3"
    >
      {tiles.map(item => {
        const inner = (
          <div className="cp-telemetry-card cp-kpi-tile rounded-xl p-3.5 h-full flex flex-col justify-between gap-1.5 transition-colors">
            <div className="cp-kpi-accent" style={{ backgroundColor: item.accentHex }} />
            <div className="flex items-center justify-between gap-1.5">
              <span className="text-[11px] font-mono uppercase tracking-wider text-muted-foreground">
                {item.eyebrow}
              </span>
              <ArrowUpRight className="h-3 w-3 text-muted-foreground shrink-0" aria-hidden="true" />
            </div>
            <div className="text-lg font-extrabold tracking-tight text-foreground leading-tight">
              {item.value}
            </div>
            <div className="text-[11px] font-medium leading-snug" style={{ color: item.accentHex }}>
              {item.sublabel}
            </div>
          </div>
        )

        if (item.to.includes('#')) {
          return (
            <a key={item.id} href={item.to} className="block focus-visible:outline-none">
              {inner}
            </a>
          )
        }
        return (
          <Link key={item.id} to={item.to} className="block focus-visible:outline-none">
            {inner}
          </Link>
        )
      })}
    </section>
  )
}

const SLOT_STYLE = Object.freeze({
  VALIDATED: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-700',
  DRAFT: 'border-amber-500/35 bg-amber-500/10 text-amber-800',
  ACTIVE: 'border-primary/45 bg-primary/10 text-primary',
  OPEN: 'border-border bg-muted/40 text-foreground',
  LOCKED: 'border-border/70 bg-muted/20 text-muted-foreground opacity-75',
  UNKNOWN: 'border-border/70 bg-muted/20 text-muted-foreground',
})

export function PhasePipelineStrip({ phaseGates, locale = 'en' }) {
  const slots = buildPhasePipelineSlots(phaseGates, locale)

  return (
    <div className="my-3 grid grid-cols-2 sm:grid-cols-4 gap-2" aria-label={displayText(locale, 'Zeven stappen pijplijn', 'Seven-stage pipeline')}>
      {slots.map(slot => {
        const cls = SLOT_STYLE[slot.status] || SLOT_STYLE.UNKNOWN
        const content = (
          <div className={`rounded-lg border px-2.5 py-2 space-y-1 transition-colors ${cls}`}>
            <div className="flex items-center justify-between gap-1 text-[10px] font-mono font-bold">
              <span>{slot.code}</span>
              {slot.status === 'VALIDATED' && <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />}
              {slot.status === 'LOCKED' && <Lock className="h-3 w-3 shrink-0" aria-hidden="true" />}
            </div>
            <div className="text-xs font-semibold truncate">{slot.label}</div>
            <div className="text-[10px] font-medium truncate opacity-90">{slot.statusLabel}</div>
          </div>
        )

        if (slot.status === 'LOCKED' || slot.status === 'UNKNOWN') {
          return <div key={slot.id}>{content}</div>
        }
        return (
          <Link key={slot.id} to={slot.path} className="block hover:opacity-90">
            {content}
          </Link>
        )
      })}
    </div>
  )
}
