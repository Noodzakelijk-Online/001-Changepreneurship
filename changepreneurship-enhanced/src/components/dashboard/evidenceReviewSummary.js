export function getEvidenceReviewSummary(missingEvidence, staleEvidence) {
  const missingCount = Array.isArray(missingEvidence) ? missingEvidence.length : 0
  const staleCount = Array.isArray(staleEvidence) ? staleEvidence.length : 0

  return {
    missingCount,
    staleCount,
    total: missingCount + staleCount,
  }
}
