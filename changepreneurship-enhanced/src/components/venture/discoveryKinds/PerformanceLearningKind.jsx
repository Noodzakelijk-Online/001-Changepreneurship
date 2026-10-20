import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import PerformanceLearningReview from '../PerformanceLearningReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { PERFORMANCE_COPY, PERFORMANCE_LABELS, PERFORMANCE_SECTIONS, PERFORMANCE_SECTIONS_NL } from '../../../lib/performanceLearningCopy.js'

const descriptor = {
  kind:'performance_learning', copy:PERFORMANCE_COPY, labels:PERFORMANCE_LABELS, enums:{}, defaults:{},
  sections:{ en:PERFORMANCE_SECTIONS, nl:PERFORMANCE_SECTIONS_NL },
  optionalId:section => `performance-learning-${section}-details`, optionalCopy:() => 'scopeDetails',
}
const issueLabels = { ...COMMON_ISSUES,
  performance_decision_question_missing:['State the question this measure is meant to inform.','Beschrijf de vraag waarop deze maatstaf antwoord moet geven.'],
  performance_definition_missing:['Describe what counts as an observation.','Beschrijf wat als waarneming telt.'],
  performance_report_incomplete:['Complete the reported observation with its measure, definition, source, date and interpretation.','Vul de gemelde waarneming aan met maatstaf, definitie, bron, datum en interpretatie.'],
  performance_report_needs_evidence:['Link current sources for this reported observation.','Koppel actuele bronnen aan deze gemelde waarneming.'],
  performance_observation_future:['A reported observation cannot be dated in the future.','Een gemelde waarneming kan niet in de toekomst liggen.'],
  performance_review_due:['Review this measure and its assumptions.','Beoordeel deze maatstaf en de aannames opnieuw.'],
  performance_review_before_observation:['The review date cannot precede the reported observation.','De beoordelingsdatum kan niet vóór de gemelde waarneming liggen.'],
}
export default function PerformanceLearningKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <PerformanceLearningReview review={review} locale={locale} issueLabels={issueLabels} />
}
