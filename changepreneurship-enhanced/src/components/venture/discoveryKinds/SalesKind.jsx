import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import SalesReview from '../SalesReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { SALES_COPY, SALES_LABELS, SALES_ISSUES, SALES_SECTIONS, SALES_ENUMS } from '../../../lib/salesCopy'

const descriptor = {
  kind: 'sales', copy: SALES_COPY, labels: SALES_LABELS,
  enums: SALES_ENUMS, defaults: Object.fromEntries(Object.keys(SALES_ENUMS).map(key => [key, 'unknown'])),
  sections: { nl: SALES_SECTIONS },
  optionalId: section => `sales-${section}-details`,
  optionalCopy: section => section === 'record_and_scope' ? 'formatDetails' : 'processDetails',
}
const issueLabels = { ...COMMON_ISSUES, ...SALES_ISSUES }
export default function SalesKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <SalesReview review={review} locale={locale} issueLabels={issueLabels} />
}

