import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import MarketingReview from '../MarketingReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { MARKETING_COPY, MARKETING_LABELS, MARKETING_ISSUES, MARKETING_SECTIONS, MARKETING_ENUMS } from '../../../lib/marketingCopy'

const descriptor = {
  kind: 'marketing', copy: MARKETING_COPY, labels: MARKETING_LABELS,
  enums: MARKETING_ENUMS, defaults: Object.fromEntries(Object.keys(MARKETING_ENUMS).map(key => [key, 'unknown'])),
  sections: { nl: MARKETING_SECTIONS },
  optionalId: section => `marketing-${section}-details`,
  optionalCopy: section => section === 'audience_and_objective' ? 'audienceDetails' : 'channelDetails',
}
const issueLabels = { ...COMMON_ISSUES, ...MARKETING_ISSUES }
export default function MarketingKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <MarketingReview review={review} locale={locale} issueLabels={issueLabels} />
}

