import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { FOUNDER_READINESS_COPY, FOUNDER_READINESS_ISSUES, FOUNDER_READINESS_LABELS, FOUNDER_READINESS_SECTIONS } from '../../../lib/founderReadinessCopy.js'

const descriptor = {
  kind: 'build_capacity',
  copy: FOUNDER_READINESS_COPY,
  labels: FOUNDER_READINESS_LABELS,
  enums: {},
  defaults: {},
  sections: FOUNDER_READINESS_SECTIONS,
  optionalId: section => `founder-readiness-${section}-details`,
  optionalCopy: language => FOUNDER_READINESS_COPY[language].optional,
}

const issueLabels = { ...COMMON_ISSUES, ...FOUNDER_READINESS_ISSUES }

export default function FounderReadinessKind(props) {
  return <DiscoveryRegisterShell {...props} descriptor={descriptor} />
}

export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  const language = locale === 'nl' ? 'nl' : 'en'
  const isDutch = language === 'nl'
  if (!review || !Array.isArray(review.items)) return null
  return <section className="cp-discovery-review" data-testid="discovery-review">
    <h3>{isDutch ? 'Capaciteit voor de volgende stap' : 'Capacity for the next step'}</h3>
    <p>{FOUNDER_READINESS_COPY[language].disclaimer}</p>
    {review.items.map(row => <details key={row.id}>
      <summary>{row.title || (isDutch ? 'Naamloos capaciteitsplan' : 'Untitled capacity plan')}</summary>
      <p>{FOUNDER_READINESS_COPY[language].next}</p>
      {Array.isArray(row.issues) && row.issues.length > 0 && <ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[isDutch ? 1 : 0] || (isDutch ? 'Beoordeling nodig' : 'Review needed')}</li>)}</ul>}
      {Object.entries(row.field_errors || {}).map(([key]) => <p key={key}>{FOUNDER_READINESS_LABELS[key]?.[isDutch ? 1 : 0] || key}: {isDutch ? 'Voeg deze informatie toe of licht toe waarom die niet van toepassing is.' : 'Add this detail or explain why it does not apply.'}</p>)}
    </details>)}
  </section>
}
