import React from 'react'
import { GitFork } from 'lucide-react'
import { buildReadinessSankeyData } from './telemetryMatrixState.js'

export default function ReadinessSankeyPanel({
  dimensions,
  selectedLevel,
  onSelectLevel,
}) {
  const sankey = buildReadinessSankeyData(dimensions)
  const visibleTiers = sankey.tiers.filter(t => t.count > 0 || t.level <= 4)

  return (
    <div className="cp-telemetry-card rounded-xl p-4 space-y-3 h-full flex flex-col justify-between">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-[11px] font-mono uppercase tracking-wider text-primary flex items-center gap-1.5">
              <GitFork className="h-3.5 w-3.5" aria-hidden="true" />
              Readiness Sankey Flow
            </p>
            <h3 className="text-sm font-semibold text-foreground mt-0.5">
              Click any status tier to filter dimensions
            </h3>
          </div>
          {selectedLevel !== null && (
            <button
              type="button"
              onClick={() => onSelectLevel(null)}
              className="text-xs font-semibold text-primary hover:underline shrink-0"
            >
              Show all
            </button>
          )}
        </div>

        <svg
          viewBox="0 0 390 258"
          role="img"
          aria-label="Readiness flow from venture pillars to canonical status tiers"
          className="w-full h-auto select-none"
        >
          {sankey.pillars.map((pillar, idx) => {
            const y = 20 + idx * 78
            const strokePalette = ['#38bdf8', '#818cf8', '#f43f5e'][idx]
            return (
              <g key={pillar.key}>
                <rect
                  x="6"
                  y={y}
                  width="116"
                  height="52"
                  rx="8"
                  fill={strokePalette}
                  fillOpacity="0.12"
                  stroke={strokePalette}
                  strokeOpacity="0.55"
                />
                <text
                  x="64"
                  y={y + 23}
                  textAnchor="middle"
                  className="fill-foreground"
                  fontSize="11"
                  fontWeight="700"
                >
                  {pillar.label}
                </text>
                <text
                  x="64"
                  y={y + 39}
                  textAnchor="middle"
                  className="fill-muted-foreground"
                  fontSize="10"
                >
                  {pillar.subtitle}
                </text>
              </g>
            )
          })}

          {sankey.edges.map(edge => {
            const tierIdx = visibleTiers.findIndex(t => t.level === edge.level)
            if (tierIdx === -1) return null
            const srcY = 46 + edge.pillarIndex * 78
            const dstY = 26 + tierIdx * 40
            const active = selectedLevel === null || selectedLevel === edge.level
            return (
              <path
                key={`${edge.pillarIndex}-${edge.level}`}
                d={`M122,${srcY} C192,${srcY} 198,${dstY} 262,${dstY}`}
                fill="none"
                stroke={edge.accentHex}
                strokeWidth={Math.max(2, Math.min(8, edge.count * 3))}
                strokeOpacity={active ? 0.65 : 0.14}
              />
            )
          })}

          {visibleTiers.map((tier, idx) => {
            const y = 10 + idx * 40
            const isSelected = selectedLevel === tier.level
            return (
              <g
                key={tier.level}
                className="cursor-pointer"
                onClick={() => onSelectLevel(isSelected ? null : tier.level)}
              >
                <rect
                  x="262"
                  y={y}
                  width="122"
                  height="32"
                  rx="7"
                  fill={tier.accentHex}
                  fillOpacity={isSelected ? 0.30 : 0.12}
                  stroke={tier.accentHex}
                  strokeWidth={isSelected ? 2 : 1}
                  strokeOpacity={isSelected ? 0.95 : 0.55}
                />
                <text
                  x="273"
                  y={y + 20}
                  className="fill-foreground"
                  fontSize="11"
                  fontWeight="700"
                >
                  {tier.level}: {tier.label}
                </text>
                <text
                  x="374"
                  y={y + 20}
                  textAnchor="end"
                  fill={tier.accentHex}
                  fontSize="11"
                  fontWeight="700"
                >
                  {tier.count}
                </text>
              </g>
            )
          })}
        </svg>
      </div>

      <div className="cp-telemetry-subcard rounded-lg px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>{sankey.assessedTotal} active dimensions mapped</span>
        <span>{sankey.unassessedCount} pending Phases 3–4</span>
      </div>
    </div>
  )
}
