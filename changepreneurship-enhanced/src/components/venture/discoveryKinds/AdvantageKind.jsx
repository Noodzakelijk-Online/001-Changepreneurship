import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import AdvantageReview from '../AdvantageReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { ADVANTAGE_LABELS, ADVANTAGE_ISSUES } from '../../../lib/advantageCopy'

const ADVANTAGE_COPY = {
  "en": {
    "title": "Competitive advantage and defensibility",
    "add": "Add advantage claim",
    "sources": "Sources for this advantage claim",
    "intro": "Examine one claimed advantage at a time. Start with who benefits and which alternative you compare with, then describe how the benefit might arise and what could undermine it.",
    "disclaimer": "These are declared advantages, not verified superiority or legal rights. Access to assets, data, intellectual property or regulatory permissions remains unverified. More participants or switching friction do not by themselves demonstrate a durable benefit. Proposed actions are not evidence or automatic instructions.",
    "comparisonDetails": "Comparison details and observed differences",
    "mechanismDetails": "Other possible ways the benefit could arise"
  },
  "nl": {
    "title": "Concurrentievoordeel en verdedigbaarheid",
    "add": "Voordeelclaim toevoegen",
    "sources": "Bronnen voor deze voordeelclaim",
    "intro": "Onderzoek één verondersteld voordeel tegelijk. Begin met wie baat heeft en met welk alternatief je vergelijkt; beschrijf daarna hoe het voordeel kan ontstaan en wat het kan ondermijnen.",
    "disclaimer": "Dit zijn veronderstelde voordelen, geen geverifieerde superioriteit of juridische rechten. Toegang tot middelen, gegevens, intellectuele eigendom of vergunningen blijft onbevestigd. Meer deelnemers of overstapdrempels tonen op zichzelf geen duurzaam voordeel aan. Voorgestelde acties zijn geen bewijs of automatische opdrachten.",
    "comparisonDetails": "Vergelijkingsdetails en waargenomen verschillen",
    "mechanismDetails": "Andere mogelijke manieren waarop het voordeel ontstaat"
  }
}
const ADVANTAGE_SECTIONS = {
  "benefit_and_comparison": "Voordeel en vergelijking",
  "assets_and_ability": "Middelen en het vermogen om ze te benutten",
  "advantage_mechanisms": "Hoe het voordeel zou kunnen ontstaan",
  "durability_and_dependencies": "Houdbaarheid en afhankelijkheden",
  "actions_and_observations": "Voorgestelde acties en waarnemingen"
}
const descriptor = {
  kind: 'advantage', copy: ADVANTAGE_COPY, labels: ADVANTAGE_LABELS,
  enums: {}, defaults: {},
  sections: { nl: ADVANTAGE_SECTIONS },
  optionalId: section => section === 'benefit_and_comparison' ? 'advantage-comparison-details' : 'advantage-other-mechanisms',
  optionalCopy: section => section === 'benefit_and_comparison' ? 'comparisonDetails' : 'mechanismDetails',
}
const issueLabels = { ...COMMON_ISSUES, ...ADVANTAGE_ISSUES }
export default function AdvantageKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <AdvantageReview review={review} locale={locale} issueLabels={issueLabels} />
}

