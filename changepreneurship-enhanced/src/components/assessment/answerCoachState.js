/**
 * Pure client-side clarity estimator for instant, zero-latency draft feedback
 * before calling POST /api/v1/assessment/answer-coach.
 */

const VAGUE_TERMS = [
  'everyone', 'anybody', 'anyone', 'people', 'users', 'businesses', 'companies',
  'something', 'platform', 'solution', 'better', 'nice', 'good',
  'iedereen', 'mensen', 'bedrijven', 'gebruikers', 'iets', 'beter', 'goed', 'oplossing',
]

const SPECIFICITY_MARKERS = [
  'because', 'omdat', 'zodat', 'when', 'wanneer', 'hours', 'uur', 'uren',
  'week', 'month', 'maand', 'euro', 'eur', '€', '$', '%',
  'instead of', 'in plaats van', 'manual', 'handmatig', 'without', 'zonder',
  'save', 'bespaar', 'clinic', 'praktijk', 'freelanc', 'zzp', 'shop', 'winkel',
]

export function hasMeaningfulDraft(text) {
  return String(text || '').trim().length > 0
}

export function evaluateLocalDraftClarity(draftText = '', _questionId = '', locale = 'en') {
  const nl = String(locale || 'en').toLowerCase().startsWith('nl')
  const clean = String(draftText || '').trim()
  const lowered = clean.toLowerCase()
  const words = clean ? clean.split(/\s+/).filter(Boolean) : []
  const wordCount = words.length

  const hasSpecifics = SPECIFICITY_MARKERS.some(marker => lowered.includes(marker))
  const hasVague = VAGUE_TERMS.some(term => new RegExp(`\\b${term}\\b`, 'i').test(lowered))

  if (wordCount === 0) {
    return {
      score: 0,
      level: 'stuck',
      label: nl ? 'Nog leeg · hulp beschikbaar' : 'Empty · help ready',
      tone: 'neutral',
      hint: nl
        ? 'Weet je even niet hoe te beginnen? Klik op "Ik loop vast" voor 3 korte hulpvragen.'
        : 'Not sure where to start? Click "Help me clarify" for 3 quick prompts.',
    }
  }

  let score = wordCount < 6 ? 25 : wordCount < 14 ? 48 : wordCount < 28 ? 68 : 78
  if (hasSpecifics) score += 16
  if (hasVague && !hasSpecifics) score -= 18
  score = Math.max(5, Math.min(100, score))

  if (score < 45) {
    return {
      score,
      level: 'stuck',
      label: nl ? 'Nog wat vaag' : 'Still a bit broad',
      tone: 'warn',
      hint: nl
        ? 'Noem één concrete doelgroep, situatie of effect — of laat de coach meeschrijven.'
        : 'Name one specific person, situation, or outcome — or use the coach below.',
    }
  }
  if (score < 72) {
    return {
      score,
      level: 'needs_focus',
      label: nl ? 'Op goede weg' : 'Getting clearer',
      tone: 'info',
      hint: nl
        ? 'Goed vertrekpunt. Met 1 extra detail (wie of welk meetbaar effect) wordt dit ijzersterk.'
        : 'Good base. Adding one specific detail (who or measurable impact) makes it crisp.',
    }
  }
  return {
    score,
    level: 'clear_and_specific',
    label: nl ? 'Helder & concreet' : 'Clear & specific',
    tone: 'good',
    hint: nl
      ? 'Je antwoord bevat al duidelijke houvast.'
      : 'Your answer already gives concrete, actionable detail.',
  }
}
