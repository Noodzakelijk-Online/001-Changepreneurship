import { ArrowLeft, Check, Lock } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { displayText } from '../../lib/experienceNavigation.js'
import { journeyStages, presentJourneyStage } from '../../lib/journeyPresentation.js'

export default function JourneyStageStrip({ selected, gates, onSelect, onBack }) {
  const { locale } = useI18n()
  return <div className="cp-stage-strip-wrap">
    <button className="cp-text-action" type="button" onClick={onBack}><ArrowLeft size={17} />{displayText(locale, 'Terug naar mijn route', 'Back to my journey')}</button>
    <nav className="cp-stage-strip" aria-label={displayText(locale, 'Stappen in je route', 'Journey stages')}>
      {journeyStages.map((stage,index) => {
        const item = presentJourneyStage(stage,gates,locale)
        return <button key={stage.id} type="button" onClick={() => onSelect(stage.id)} aria-current={selected === stage.id ? 'step' : undefined} title={item.title + ' · ' + item.statusLabel} aria-label={item.title + ' · ' + item.statusLabel}>
          <span className={'cp-stage-number cp-stage-' + (selected === stage.id ? 'active' : item.state)}>{item.state === 'validated' ? <Check size={17} aria-hidden="true" /> : index + 1}</span>
          <span className="cp-strip-label">{item.state === 'locked' && <Lock size={11} aria-hidden="true" />}{item.title}</span>
        </button>
      })}
    </nav>
  </div>
}
