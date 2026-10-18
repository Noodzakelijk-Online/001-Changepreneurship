import { useI18n } from '../../contexts/I18nContext'
import LoadedModule from './LoadedModule'
import { getDiscoveryResource } from './discoveryKinds'
import './VentureDiscovery.css'
// Keep shared CSS outside both lazy JS graphs so a failed primary CSS shim
// cannot poison the separately namespaced module-recovery path.
import './ValueStreamsReview.css'
import './OperationsReview.css'
import './SupplyChainReview.css'
import './QualityManagementReview.css'

// Parent retains raw drafts and save/version ownership while code is pending.
export default function VentureDiscovery(props) {
  const kind = props.input?.register_type
  return <LoadedModule key={kind} resource={getDiscoveryResource(kind)} testId={`discovery-module-${kind || 'unknown'}`}>
    {module => <module.default {...props} />}
  </LoadedModule>
}

export function DiscoveryReview({ review, expectedKind }) {
  const { locale } = useI18n()
  if (!review) return null
  const kind = expectedKind === undefined ? review.kind : expectedKind
  if (kind !== review.kind || !getDiscoveryResource(kind)) return <p role="alert">{locale === 'nl' ? 'Deze beoordeling past niet bij het geselecteerde onderdeel. Je concept blijft bewaard.' : 'This review does not match the selected section. Your draft is preserved.'}</p>
  return <LoadedModule key={kind} resource={getDiscoveryResource(kind)} testId={`discovery-review-module-${kind}`}>
    {module => <module.DiscoveryReview review={review} />}
  </LoadedModule>
}
