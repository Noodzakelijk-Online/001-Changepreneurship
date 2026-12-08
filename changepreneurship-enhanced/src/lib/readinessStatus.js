export const READINESS_STATUS_LABELS = Object.freeze([
  'Strong',
  'Adequate',
  'Watch',
  'Soft Block',
  'Hard Block',
  'Hard Stop',
])

const READINESS_STATUS_STYLES = Object.freeze([
  'bg-emerald-500/10 border-emerald-500/25 text-emerald-800',
  'bg-sky-500/10 border-sky-500/25 text-sky-800',
  'bg-amber-500/10 border-amber-500/25 text-amber-800',
  'bg-orange-500/10 border-orange-500/25 text-orange-800',
  'bg-rose-500/10 border-rose-500/25 text-rose-800',
  'bg-red-700/15 border-red-700/30 text-red-900',
])

export const READINESS_STATUS_LEGEND = Object.freeze(
  READINESS_STATUS_LABELS.map((label, level) => Object.freeze({
    level,
    label,
    className: READINESS_STATUS_STYLES[level],
  })),
)

export function readinessStatusLabel(level) {
  return Number.isInteger(level) && level >= 0 && level < READINESS_STATUS_LABELS.length
    ? READINESS_STATUS_LABELS[level]
    : 'Unknown'
}
