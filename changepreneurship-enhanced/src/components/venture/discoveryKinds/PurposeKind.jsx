import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { PURPOSE_COPY, PURPOSE_ISSUES, PURPOSE_LABELS, PURPOSE_SECTIONS } from '../../../lib/purposeCopy.js'

const descriptor = {
  kind: 'purpose_direction',
  copy: PURPOSE_COPY,
  labels: PURPOSE_LABELS,
  enums: {},
  defaults: {},
  sections: PURPOSE_SECTIONS,
  optionalId: section => `venture-purpose-${section}-details`,
  optionalCopy: language => PURPOSE_COPY[language].optional,
}

const issueLabels = { ...COMMON_ISSUES, ...PURPOSE_ISSUES }

export default function PurposeKind(props) {
  return <DiscoveryRegisterShell {...props} descriptor={descriptor} />
}

export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  const language = locale === 'nl' ? 'nl' : 'en'
  const isDutch = language === 'nl'
  if (!review || !Array.isArray(review.items)) return null
  return <section className="cp-discovery-review" data-testid="discovery-review">
    <h3>{isDutch ? 'Richting in samenhang' : 'Direction in context'}</h3>
    <p>{PURPOSE_COPY[language].disclaimer}</p>
    {review.items.map(row => <details key={row.id}>
      <summary>{row.title || (isDutch ? 'Naamloze richting' : 'Untitled direction')}</summary>
      <p>{PURPOSE_COPY[language].next}</p>
      {Array.isArray(row.issues) && row.issues.length > 0 && <ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[isDutch ? 1 : 0] || (isDutch ? 'Beoordeling nodig' : 'Review needed')}</li>)}</ul>}
      {Object.entries(row.field_errors || {}).map(([key]) => <p key={key}>{PURPOSE_LABELS[key]?.[isDutch ? 1 : 0] || key}: {isDutch ? 'Voeg deze informatie toe of licht toe waarom die niet van toepassing is.' : 'Add this detail or explain why it does not apply.'}</p>)}
    </details>)}
  </section>
}
