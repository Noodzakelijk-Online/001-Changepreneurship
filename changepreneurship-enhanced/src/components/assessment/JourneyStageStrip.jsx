import { ArrowLeft, Check, Lock } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { displayText } from '../../lib/experienceNavigation.js'
import { journeyStages, presentJourneyStage } from '../../lib/journeyPresentation.js'

export default function JourneyStageStrip({ selected, gates, onSelect, onBack }) {
  const { locale } = useI18n()
  const selectedIndex = journeyStages.findIndex(stage => stage.id === selected)
  const current = selectedIndex >= 0 ? presentJourneyStage(journeyStages[selectedIndex], gates, locale) : null
  return <div className="cp-stage-strip-wrap">
    <div className="cp-assessment-heading">
      <div><p className="cp-eyebrow">ASSESSMENT {String(selectedIndex + 1).padStart(2, '0')} / 07</p><h1>{current?.title}</h1><p>{current?.outcome}</p></div>
      <div className="cp-assessment-heading-actions"><span className="cp-assessment-state" data-state={current?.state}>{current?.statusLabel}</span><button className="cp-text-action" type="button" onClick={onBack}><ArrowLeft size={17} aria-hidden="true" />{displayText(locale, 'Alle assessments', 'All assessments')}</button></div>
    </div>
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
