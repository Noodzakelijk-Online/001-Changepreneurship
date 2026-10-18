import { ChevronDown } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { profilePresentation } from './assessmentPresentation.js'

/** Optional explanation only. Safety and evidence banners remain separate. */
export default function AdaptiveProfileDisclosure({ profileType, confidence }) {
  const { locale } = useI18n()
  if (!profileType) return null
  const nl = locale === 'nl'
  const profile = profilePresentation(profileType, confidence, locale)
  return <details className="cp-guidance-disclosure">
    <summary><ChevronDown size={17} aria-hidden="true" />{nl ? 'Over je begeleiding' : 'About your guidance'}</summary>
    <div>
      <p>{nl ? 'We stemmen de vragen af op je antwoorden. De onderstaande automatische indeling is voorlopig; het is geen oordeel over jou of een voorspelling van succes.' : 'We tailor questions to your answers. The automatic category below is provisional; it is not a judgment of you or a prediction of success.'}</p>
      <p><strong>{nl ? 'Huidige indeling: ' : 'Current category: '}</strong>{profile.label}</p>
      {profile.score !== null && <p>{nl ? 'Indicatieve matchscore: ' : 'Indicative match score: '}{profile.score}%<small>{nl ? 'Een score uit de begeleidingsregels, geen statistisch gevalideerde zekerheid.' : 'A score from the guidance rules, not statistically validated certainty.'}</small></p>}
    </div>
  </details>
}
