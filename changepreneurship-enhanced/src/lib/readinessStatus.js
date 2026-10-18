export const READINESS_STATUS_LABELS = Object.freeze([
  'Strong',
  'Adequate',
  'Watch',
  'Soft Block',
  'Hard Block',
  'Hard Stop',
])

const READINESS_STATUS_STYLES = Object.freeze([
  'bg-emerald-500/10 border-emerald-500/20 text-emerald-300',
  'bg-sky-500/10 border-sky-500/20 text-sky-300',
  'bg-yellow-500/10 border-yellow-500/20 text-yellow-300',
  'bg-orange-500/10 border-orange-500/20 text-orange-300',
  'bg-red-500/10 border-red-500/20 text-red-300',
  'bg-red-700/15 border-red-700/30 text-red-200',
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
