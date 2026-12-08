import React from 'react'
import { Link } from 'react-router'
import { ArrowUpRight } from 'lucide-react'
import { buildTelemetryHeroMetrics } from './telemetryMatrixState.js'

export default function TelemetryOverviewStrip({
  founderMatrix,
  enablementHealth,
  venture,
  deliverables,
}) {
  const metrics = buildTelemetryHeroMetrics({
    founderMatrix,
    enablementHealth,
    venture,
    deliverables,
  })

  return (
    <section aria-label="Venture telemetry summary" className="mb-6 grid grid-cols-2 lg:grid-cols-5 gap-3">
      {metrics.map(item => {
        const cardInner = (
          <div className="cp-telemetry-card cp-kpi-tile rounded-xl p-3.5 h-full flex flex-col justify-between gap-1.5 hover:border-primary/50 transition-colors">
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

        if (item.to.startsWith('#')) {
          return (
            <a key={item.id} href={item.to} className="block focus-visible:outline-none">
              {cardInner}
            </a>
          )
        }
        return (
          <Link key={item.id} to={item.to} className="block focus-visible:outline-none">
            {cardInner}
          </Link>
        )
      })}
    </section>
  )
}
