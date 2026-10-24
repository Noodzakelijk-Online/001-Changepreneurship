import { journeyStages } from '../../lib/journeyPresentation.js'

// Counts describe canonical phase validations, never a success probability.
// Missing/invalid snapshots are unknown, not zero and not legacy form completion.
export function getDashboardProgressSummary(summary, loaded) {
  if (!loaded || summary?.total !== journeyStages.length) return null
  const counts = [summary.validated_complete_count, summary.draft_complete_count, summary.stale_count]
  if (counts.some(count => !Number.isInteger(count) || count < 0 || count > summary.total)) return null
  if (counts.reduce((sum, count) => sum + count, 0) > summary.total) return null
  const [validated, draft, stale] = counts
  return { total: summary.total, validated, draft, stale, percent: Math.round(validated / summary.total * 100) }
}
