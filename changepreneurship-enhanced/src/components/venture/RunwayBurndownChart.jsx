import React, { useId, useState } from 'react'
import { TrendingDown } from 'lucide-react'
import { ENABLEMENT_STATUS_BADGE_STYLES } from './enablementPulseState.js'
import { computeRunwayBurndown } from './runwayBurndownState.js'

const W = 880
const H = 148
const PAD_L = 34
const PAD_R = 16
const PAD_T = 14
const PAD_B = 22

export default function RunwayBurndownChart({ runway, compact = false }) {
  const [burnOffset, setBurnOffset] = useState(0)
  const gradientId = useId()

  const sim = computeRunwayBurndown({
    effectiveMonths: runway?.effective_months,
    reemploymentMonths: runway?.reemployment_months ?? 3,
    incomeStable: Boolean(runway?.income_stable),
    burnOffsetMonths: burnOffset,
  })

  if (!sim.available) return null

  const maxY = Math.max(12, Math.ceil(sim.effectiveMonths / 3) * 3)
  const plotW = W - PAD_L - PAD_R
  const plotH = H - PAD_T - PAD_B
  const xForMonth = m => PAD_L + (m / 12) * plotW
  const yForMonths = val => PAD_T + plotH - (Math.min(maxY, Math.max(0, val)) / maxY) * plotH

  const polylinePoints = sim.points
    .map(p => `${xForMonth(p.month).toFixed(1)},${yForMonths(p.remaining).toFixed(1)}`)
    .join(' ')
  const areaPolygon = `${xForMonth(0).toFixed(1)},${yForMonths(0).toFixed(1)} ${polylinePoints} ${xForMonth(12).toFixed(1)},${yForMonths(0).toFixed(1)}`

  const scrubX = xForMonth(sim.burnOffsetMonths)
  const scrubY = yForMonths(sim.projectedEffective)
  const softFloorVal = sim.incomeStable ? 0 : sim.reemploymentMonths + 1
  const softFloorY = yForMonths(softFloorVal)
  const hardFloorY = yForMonths(1)

  const badgeCls = ENABLEMENT_STATUS_BADGE_STYLES[sim.projectedStatus] || ENABLEMENT_STATUS_BADGE_STYLES.Unknown
  const dotColor = sim.projectedStatus === 'Hard Block'
    ? '#f43f5e'
    : sim.projectedStatus === 'Soft Block'
      ? '#fb923c'
      : sim.projectedStatus === 'Watch'
        ? '#f59e0b'
        : '#38bdf8'

  return (
    <section
      aria-label="Runway burn-down simulator"
      className={`${compact ? 'cp-telemetry-subcard rounded-xl p-3.5' : 'cp-telemetry-card rounded-2xl p-5'} space-y-3`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-[11px] font-mono uppercase tracking-wider text-primary flex items-center gap-1.5">
            <TrendingDown className="h-3.5 w-3.5" aria-hidden="true" />
            Runway Burn-Down &amp; Parachute Floor
          </p>
          <p className="text-xs text-muted-foreground mt-0.5">
            What-if burn projection (read-only · never modifies financial records or mixes currencies)
          </p>
        </div>
        <span className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${badgeCls}`}>
          +{sim.burnOffsetMonths}m: {sim.projectedStatus} · {sim.projectedSafeWindow}m safe
        </span>
      </div>

      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono text-muted-foreground">
          <span>
            Elapsed without new income: <strong className="text-foreground">+{sim.burnOffsetMonths}m</strong>
          </span>
          <span>
            Projected effective: <strong className="text-foreground">{sim.projectedEffective}m</strong>
            {!sim.incomeStable && (
              <> · Safe window: <strong className="text-primary">{sim.projectedSafeWindow}m</strong></>
            )}
          </span>
        </div>

        <input
          type="range"
          min="0"
          max="12"
          step="1"
          value={sim.burnOffsetMonths}
          onChange={e => setBurnOffset(Number(e.target.value))}
          aria-label="Simulate months without new income"
          className="w-full accent-primary cursor-pointer"
        />

        <svg
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label="Twelve-month runway burn-down curve with re-employment parachute and hard block thresholds"
          className="w-full h-auto max-h-44 select-none overflow-visible"
        >
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.28" />
              <stop offset="100%" stopColor="#38bdf8" stopOpacity="0.02" />
            </linearGradient>
          </defs>

          {[0, Math.round(maxY / 2), maxY].map(tick => {
            const y = yForMonths(tick)
            return (
              <g key={tick}>
                <line x1={PAD_L} y1={y} x2={W - PAD_R} y2={y} className="stroke-border" strokeOpacity="0.5" strokeDasharray="3 4" />
                <text x={PAD_L - 6} y={y + 3} textAnchor="end" className="fill-muted-foreground text-[10px] font-mono">
                  {tick}m
                </text>
              </g>
            )
          })}

          {!sim.incomeStable && softFloorVal <= maxY && (
            <g>
              <line x1={PAD_L} y1={softFloorY} x2={W - PAD_R} y2={softFloorY} stroke="#f59e0b" strokeDasharray="5 4" strokeOpacity="0.8" />
              <text x={W - PAD_R - 4} y={Math.max(PAD_T + 10, softFloorY - 5)} textAnchor="end" fill="#f59e0b" fontSize="10" fontWeight="600">
                Soft Block ({softFloorVal}m = {sim.reemploymentMonths}m parachute + 1m)
              </text>
            </g>
          )}

          {!sim.incomeStable && (
            <g>
              <line x1={PAD_L} y1={hardFloorY} x2={W - PAD_R} y2={hardFloorY} stroke="#f43f5e" strokeDasharray="4 4" strokeOpacity="0.75" />
              <text x={W - PAD_R - 4} y={Math.max(PAD_T + 10, hardFloorY - 4)} textAnchor="end" fill="#f43f5e" fontSize="10" fontWeight="600">
                1m Hard Block
              </text>
            </g>
          )}

          <polygon points={areaPolygon} fill={`url(#${gradientId})`} />
          <polyline points={polylinePoints} fill="none" stroke="#38bdf8" strokeWidth="2.5" strokeLinejoin="round" />

          <line x1={scrubX} y1={PAD_T} x2={scrubX} y2={H - PAD_B} stroke={dotColor} strokeWidth="1.5" strokeDasharray="3 3" />
          <circle cx={scrubX} cy={scrubY} r="5.5" fill={dotColor} stroke="#060a13" strokeWidth="2" />

          {[0, 3, 6, 9, 12].map(m => (
            <text key={m} x={xForMonth(m)} y={H - 4} textAnchor="middle" className="fill-muted-foreground text-[10px] font-mono">
              +{m}m
            </text>
          ))}
        </svg>
      </div>

      <div className="grid grid-cols-3 gap-2.5 text-xs">
        <div className="cp-telemetry-subcard rounded-lg px-3 py-2">
          <div className="text-[11px] font-mono text-muted-foreground">CURRENT EFF.</div>
          <div className="font-bold text-foreground mt-0.5">{sim.effectiveMonths}m</div>
        </div>
        <div className="cp-telemetry-subcard rounded-lg px-3 py-2">
          <div className="text-[11px] font-mono text-muted-foreground">PARACHUTE RESERVE</div>
          <div className="font-bold text-foreground mt-0.5">{sim.incomeStable ? 'Stable income' : `${sim.reemploymentMonths}m`}</div>
        </div>
        <div className="cp-telemetry-subcard rounded-lg px-3 py-2">
          <div className="text-[11px] font-mono text-muted-foreground">DRIFT TO SOFT BLOCK</div>
          <div className="font-bold text-foreground mt-0.5">
            {sim.incomeStable ? 'Protected' : `${sim.monthsUntilSoftBlock}m`}
          </div>
        </div>
      </div>
    </section>
  )
}
