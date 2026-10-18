import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import ChannelsReview from '../ChannelsReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { CHANNELS_COPY, CHANNELS_LABELS, CHANNELS_ISSUES, CHANNELS_SECTIONS, CHANNELS_ENUMS } from '../../../lib/channelsCopy'

const descriptor = {
  kind: 'channels', copy: CHANNELS_COPY, labels: CHANNELS_LABELS,
  enums: CHANNELS_ENUMS, defaults: Object.fromEntries(Object.keys(CHANNELS_ENUMS).map(key => [key, 'unknown'])),
  sections: { nl: CHANNELS_SECTIONS },
  optionalId: section => `channels-${section}-details`,
  optionalCopy: section => section === 'route_and_audience' ? 'routeDetails' : 'partnerDetails',
}
const issueLabels = { ...COMMON_ISSUES, ...CHANNELS_ISSUES }
export default function ChannelsKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <ChannelsReview review={review} locale={locale} issueLabels={issueLabels} />
}

