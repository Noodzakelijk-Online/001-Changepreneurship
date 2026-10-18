import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import CustomerSuccessReview from '../CustomerSuccessReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { CUSTOMER_SUCCESS_COPY, CUSTOMER_SUCCESS_LABELS, CUSTOMER_SUCCESS_ISSUES, CUSTOMER_SUCCESS_SECTIONS, CUSTOMER_SUCCESS_SECTIONS_EN, CUSTOMER_SUCCESS_ENUMS } from '../../../lib/customerSuccessCopy'

const descriptor = {
  kind: 'customer_success', copy: CUSTOMER_SUCCESS_COPY, labels: CUSTOMER_SUCCESS_LABELS,
  enums: CUSTOMER_SUCCESS_ENUMS, defaults: Object.fromEntries(Object.keys(CUSTOMER_SUCCESS_ENUMS).map(key => [key, 'unknown'])),
  sections: { nl: CUSTOMER_SUCCESS_SECTIONS, en: CUSTOMER_SUCCESS_SECTIONS_EN },
  optionalId: section => `customer-success-${section}-details`,
  optionalCopy: section => section === 'record_and_scope' ? 'acceptanceDetails' : section === 'onboarding_and_adoption' ? 'setupDetails' : 'relationshipDetails',
}
const issueLabels = { ...COMMON_ISSUES, ...CUSTOMER_SUCCESS_ISSUES }
export default function CustomerSuccessKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <CustomerSuccessReview review={review} locale={locale} issueLabels={issueLabels} />
}

