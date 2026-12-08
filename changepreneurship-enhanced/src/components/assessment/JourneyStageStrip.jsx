import { useEffect, useState } from 'react'
import { ArrowLeft, Check, Lock } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { displayText } from '../../lib/experienceNavigation.js'
import { journeyStages, presentJourneyStage, presentStepZeroStage } from '../../lib/journeyPresentation.js'
import apiService from '../../services/api.js'

export default function JourneyStageStrip({ selected, gates, onSelect, onBack }) {
  const { locale } = useI18n()
  const [step0State, setStep0State] = useState(null)

  useEffect(() => {
    let active = true
    apiService.getStep0FounderFit()
      .then(res => {
        if (!active || !res?.success || !res.data) return
        setStep0State(res.data)
      })
      .catch(() => {})
    const onUpdated = event => {
      if (event?.detail) setStep0State(event.detail)
    }
    window.addEventListener('cp:step0-updated', onUpdated)
    return () => {
      active = false
      window.removeEventListener('cp:step0-updated', onUpdated)
    }
  }, [])

  const step0 = presentStepZeroStage(step0State, locale)

  return <div className="cp-stage-strip-wrap">
    <button className="cp-text-action" type="button" onClick={onBack}><ArrowLeft size={17} />{displayText(locale, 'Terug naar mijn route', 'Back to my journey')}</button>
    <nav className="cp-stage-strip" aria-label={displayText(locale, 'Stappen in je route', 'Journey stages')}>
      <button
        type="button"
        data-testid="journey-stage-step-0"
        onClick={() => onSelect(step0.id)}
        aria-current={selected === step0.id ? 'step' : undefined}
        title={step0.title + ' · ' + step0.statusLabel}
        aria-label={step0.title + ' · ' + step0.statusLabel}
      >
        <span className={'cp-stage-number cp-stage-' + (selected === step0.id ? 'active' : step0.state)}>
          {step0.state === 'validated' ? <Check size={17} aria-hidden="true" /> : 0}
        </span>
        <span className="cp-strip-label">{step0.title}</span>
      </button>
      {journeyStages.map((stage, index) => {
        const item = presentJourneyStage(stage, gates, locale)
        return <button key={stage.id} type="button" onClick={() => onSelect(stage.id)} aria-current={selected === stage.id ? 'step' : undefined} title={item.title + ' · ' + item.statusLabel} aria-label={item.title + ' · ' + item.statusLabel}>
          <span className={'cp-stage-number cp-stage-' + (selected === stage.id ? 'active' : item.state)}>{item.state === 'validated' ? <Check size={17} aria-hidden="true" /> : index + 1}</span>
          <span className="cp-strip-label">{item.state === 'locked' && <Lock size={11} aria-hidden="true" />}{item.title}</span>
        </button>
      })}
    </nav>
  </div>
}
