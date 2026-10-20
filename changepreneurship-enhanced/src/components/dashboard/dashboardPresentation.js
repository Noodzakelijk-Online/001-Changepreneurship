import { phaseNumberToId } from '../../lib/assessmentPhases.js'
import { displayText } from '../../lib/experienceNavigation.js'
import { journeyStages } from '../../lib/journeyPresentation.js'

const phaseActionLabels = {
  CONTINUE_PHASE: ['Ga verder met stap', 'Continue phase'],
  START_PHASE: ['Begin met stap', 'Start phase'],
  VALIDATE_PHASE: ['Onderbouw stap', 'Validate phase'],
}

const actionLabels = {
  RESOLVE_BLOCKER: ['Pak eerst de blokkade aan', 'Resolve the blocker first'],
  ADD_DIRECT_EVIDENCE: ['Voeg direct klantbewijs toe', 'Add direct customer evidence'],
  ADD_EVIDENCE: ['Voeg bewijs toe', 'Add evidence'],
}

const warningActivities = {
  DO_NOT_CONTACT_INVESTORS_YET: 'investor_pitch',
  DO_NOT_BUILD_PRODUCT_YET: 'product_build',
  DO_NOT_SPEND_ON_BRANDING_YET: 'branding_spend',
  DO_NOT_BUILD_COMPLEX_TECH_YET: 'complex_tech_build',
  DO_NOT_HIRE_TEAM_YET: 'team_hiring',
  DO_NOT_LAUNCH_YET: 'public_launch',
  DO_NOT_TREAT_AI_AS_VALIDATION: 'phase_gate_unlock',
  FOUNDER_SPEND_GATE_REQUIRED: 'paid_build_or_agency_spend',
  FOUNDER_NO_CODE_FIRST: 'custom_software_build',
  FOUNDER_COMPLIANCE_REVIEW_REQUIRED: 'regulated_external_commitment',
  GET_PROFESSIONAL_ADVICE_FIRST: 'regulated_build_or_launch',
}

const activityLabels = {
  investor_pitch: ['Investeerders benaderen', 'Investor outreach'],
  product_build: ['Een product bouwen', 'Building a product'],
  branding_spend: ['Geld aan branding besteden', 'Branding spend'],
  complex_tech_build: ['Complexe technologie bouwen', 'Complex technology build'],
  team_hiring: ['Mensen aannemen', 'Hiring a team'],
  public_launch: ['Publiek lanceren', 'Public launch'],
  phase_gate_unlock: ['AI als bewijs gebruiken', 'Treating AI as validation'],
  paid_build_or_agency_spend: ['Betaald bouwen of bureaus inschakelen', 'Paid builds or agency work'],
  custom_software_build: ['Maatwerksoftware bouwen', 'Custom software development'],
  regulated_external_commitment: ['Toezeggingen in een gereguleerde sector', 'Regulated-sector commitments'],
  regulated_build_or_launch: ['Bouwen of lanceren in een gereguleerde sector', 'Building or launching in a regulated sector'],
  hiring: ['Mensen aannemen', 'Hiring'],
  scaling: ['Opschalen', 'Scaling'],
}

const ownValue = (values, key) => typeof key === 'string' && Object.hasOwn(values, key) ? values[key] : null
const firstText = (...values) => values.find(value => typeof value === 'string' && value.trim())

/** Display only: canonical identity chooses copy, never routing or permission. */
export function dashboardNextActionLabel(action, locale = 'en') {
  const type = action?.type || action?.action_type
  const phaseLabel = ownValue(phaseActionLabels, type)
  if (phaseLabel) {
    // Match resolveActionPath's phase identity precedence; do not invent a
    // different phase when an explicit but unknown phase_id is supplied.
    const phaseId = action.phase_id || phaseNumberToId(action.phase)
    const stageIndex = journeyStages.findIndex(stage => stage.id === phaseId)
    if (stageIndex !== -1) {
      const stage = journeyStages[stageIndex]
      return `${displayText(locale, ...phaseLabel)} ${stageIndex + 1}: ${displayText(locale, stage.nl, stage.en)}`
    }
  }
  const label = ownValue(actionLabels, type)
  if (label) return displayText(locale, ...label)
  // Unknown/custom actions may contain founder-authored copy. Preserve it;
  // never infer a translation by matching or replacing words in that text.
  return firstText(action?.message, action?.title) || displayText(locale,
    'Je venture heeft nog geen bevestigde volgende stap.',
    'Your venture has no confirmed next step yet.',
  )
}

export function dashboardWarningLabel(warning, locale = 'en') {
  const activity = ownValue(warningActivities, warning?.code) || warning?.activity
  const label = ownValue(activityLabels, activity)
  if (label) return displayText(locale, ...label)
  // Reasons, clearance conditions, severity and referral URLs are deliberately
  // outside this presentation helper and stay exactly as the server supplied.
  return firstText(warning?.activity, warning?.title, warning?.code)
    || displayText(locale, 'Aandachtspunt', 'Caution')
}
