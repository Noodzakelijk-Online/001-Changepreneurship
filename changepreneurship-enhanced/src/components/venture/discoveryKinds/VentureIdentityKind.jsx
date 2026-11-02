import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { VENTURE_IDENTITY_COPY, VENTURE_IDENTITY_ISSUES, VENTURE_IDENTITY_LABELS, VENTURE_IDENTITY_SECTIONS } from '../../../lib/ventureIdentityCopy.js'

const descriptor = {
  kind: 'venture_identity',
  copy: VENTURE_IDENTITY_COPY,
  labels: VENTURE_IDENTITY_LABELS,
  enums: {},
  defaults: {},
  sections: VENTURE_IDENTITY_SECTIONS,
  optionalId: section => `venture-identity-${section}-details`,
  optionalCopy: () => 'optional',
}

const issueLabels = { ...COMMON_ISSUES, ...VENTURE_IDENTITY_ISSUES }

export default function VentureIdentityKind(props) {
  return <DiscoveryRegisterShell {...props} descriptor={descriptor} />
}

export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  const isDutch = locale === 'nl'
  if (!review || !Array.isArray(review.items)) return null
  return <section className="cp-discovery-review" data-testid="discovery-review">
    <h3>{isDutch ? 'Beoordeling van de venturebeschrijving' : 'Venture description review'}</h3>
    <p>{VENTURE_IDENTITY_COPY[isDutch ? 'nl' : 'en'].disclaimer}</p>
    {review.items.map(row => <details key={row.id}>
      <summary>{row.title || (isDutch ? 'Naamloze venture' : 'Untitled venture')}</summary>
      {row.venture_identity_review && <ul>
        <li>{isDutch ? 'Scope binnen de venture beschreven' : 'Included scope described'}: {row.venture_identity_review.included_scope_declared ? (isDutch ? 'Ja' : 'Yes') : (isDutch ? 'Nog niet' : 'Not yet')}</li>
        <li>{isDutch ? 'Scope buiten de venture beschreven' : 'Excluded scope described'}: {row.venture_identity_review.excluded_scope_declared ? (isDutch ? 'Ja' : 'Yes') : (isDutch ? 'Nog niet' : 'Not yet')}</li>
        <li>{isDutch ? 'Juridische status geverifieerd' : 'Legal status verified'}: {isDutch ? 'Nee' : 'No'}</li>
        <li>{isDutch ? 'Lancering geautoriseerd' : 'Launch authorized'}: {isDutch ? 'Nee' : 'No'}</li>
      </ul>}
      <p><strong>{isDutch ? 'Volgende stap' : 'Next step'}:</strong> {isDutch
        ? 'Beschrijf de venture en wat erbinnen valt; de buitengrens en geografische context kun je later aanvullen.'
        : 'Describe the venture and what it includes; its outer boundary and geographic context can be added over time.'}</p>
      {Array.isArray(row.issues) && row.issues.length > 0 && <ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[isDutch ? 1 : 0] || (isDutch ? 'Beoordeling nodig' : 'Review needed')}</li>)}</ul>}
      {Object.entries(row.field_errors || {}).map(([key]) => <p key={key}>{VENTURE_IDENTITY_LABELS[key]?.[isDutch ? 1 : 0] || key}: {isDutch ? 'Voeg deze informatie toe of licht toe waarom die niet van toepassing is.' : 'Add this detail or explain why it does not apply.'}</p>)}
    </details>)}
  </section>
}
