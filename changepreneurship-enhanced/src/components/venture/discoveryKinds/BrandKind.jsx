import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import BrandReview from '../BrandReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { BRAND_COPY, BRAND_LABELS, BRAND_ISSUES, BRAND_SECTIONS, BRAND_KINDS, BRAND_PERMISSIONS, BRAND_WATCH_STATES } from '../../../lib/brandCopy'

const descriptor = {
  kind: 'brand', copy: BRAND_COPY, labels: BRAND_LABELS,
  enums: { record_kind: BRAND_KINDS, permission_status: BRAND_PERMISSIONS, watch_state: BRAND_WATCH_STATES }, defaults: { record_kind: 'identity', permission_status: 'unknown', watch_state: 'unknown' },
  sections: { nl: BRAND_SECTIONS },
  optionalId: section => `brand-${section}-details`,
  optionalCopy: section => section === 'identity_and_audience' ? 'identityDetails' : 'reputationDetails',
}
const issueLabels = { ...COMMON_ISSUES, ...BRAND_ISSUES }
export default function BrandKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <BrandReview review={review} locale={locale} issueLabels={issueLabels} />
}

