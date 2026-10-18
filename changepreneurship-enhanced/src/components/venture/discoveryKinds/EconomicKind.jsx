import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import EconomicArrangementReview from '../EconomicArrangementReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { ECONOMIC_COPY, ECONOMIC_LABELS, ECONOMIC_ISSUES, ECONOMIC_SECTIONS, ECONOMIC_MODES } from '../../../lib/economicCopy'

const descriptor = {
  kind: 'economic', copy: ECONOMIC_COPY, labels: ECONOMIC_LABELS,
  enums: { pricing_mode: ECONOMIC_MODES }, defaults: { pricing_mode: 'unknown' },
  sections: { nl: ECONOMIC_SECTIONS },
  optionalId: section => `economic-${section}-details`,
  optionalCopy: section => section === 'pricing_and_usage' ? 'optionalUsage' : 'optionalAdjustments',
}
const issueLabels = { ...COMMON_ISSUES, ...ECONOMIC_ISSUES }
export default function EconomicKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <EconomicArrangementReview review={review} locale={locale} issueLabels={issueLabels} />
}

