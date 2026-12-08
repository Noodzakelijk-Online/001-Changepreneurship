import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ArrowRight, Check, Lock, Compass, Layers, FileCheck2 } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { useVentureState } from '../../contexts/VentureStateContext.jsx'
import { journeyStages, nextJourneyStage, presentJourneyStage, presentStepZeroStage, validatedJourneyCount } from '../../lib/journeyPresentation.js'
import { displayText } from '../../lib/experienceNavigation.js'
import { phaseIdToSlug, resolveActionPath } from '../../lib/assessmentPhases.js'
import { dashboardNextActionLabel } from '../dashboard/dashboardPresentation.js'
import apiService from '../../services/api.js'

export function JourneyRoadmap({ gates, onSelect, compact = false }) {
  const { locale } = useI18n()
  const current = nextJourneyStage(gates)
  const [step0Data, setStep0Data] = useState(null)

  useEffect(() => {
    let active = true
    apiService.getStep0FounderFit()
      .then(res => { if (active && res?.success && res.data) setStep0Data(res.data) })
      .catch(() => {})
    const onUpdated = event => { if (event?.detail) setStep0Data(event.detail) }
    window.addEventListener('cp:step0-updated', onUpdated)
    return () => {
      active = false
      window.removeEventListener('cp:step0-updated', onUpdated)
    }
  }, [])

  const step0 = presentStepZeroStage(step0Data, locale)
  const step0Content = <>
    <span className={'cp-stage-number cp-stage-' + step0.state} aria-hidden="true">{step0.state === 'validated' ? <Check size={18} /> : 0}</span>
    <span className="cp-stage-copy"><strong>{step0.title}</strong>{!compact && <span className="cp-stage-outcome">{step0.outcome}</span>}<small>{step0.statusLabel}</small></span>
    <ArrowRight aria-hidden="true" size={17} />
  </>

  return <ol className={'cp-journey-roadmap' + (compact ? ' cp-roadmap-compact' : '')}>
    <li key={step0.id} data-testid="roadmap-step-0" data-stage-state={step0.state}>
      {onSelect ? <button type="button" title={step0.title} onClick={() => onSelect(step0.id)}>{step0Content}</button>
        : <Link title={step0.title} to={'/assessment/' + step0.slug}>{step0Content}</Link>}
    </li>
    {journeyStages.map((stage, index) => {
      const item = presentJourneyStage(stage, gates, locale)
      const content = <>
        <span className={'cp-stage-number cp-stage-' + item.state} aria-hidden="true">{item.state === 'validated' ? <Check size={18} /> : index + 1}</span>
        <span className="cp-stage-copy"><strong>{item.title}</strong>{!compact && <span className="cp-stage-outcome">{item.outcome}</span>}<small>{item.statusLabel}</small></span>
        {item.state === 'locked' ? <Lock aria-hidden="true" size={16} /> : <ArrowRight aria-hidden="true" size={17} />}
      </>
      const title = item.reason || (item.state === 'locked' ? displayText(locale, 'Bekijk wat nodig is om verder te gaan', 'See what is needed to continue') : item.title)
      return <li key={item.id} data-stage-state={item.state} aria-current={current?.id === item.id ? 'step' : undefined}>
        {onSelect ? <button type="button" title={title} onClick={() => onSelect(item.id)}>{content}</button>
          : <Link title={title} to={'/assessment/' + phaseIdToSlug(item.id)}>{content}</Link>}
      </li>
    })}
  </ol>
}

export default function JourneyOverview({ onSelect, notice }) {
  const { locale } = useI18n()
  const { phaseGates, nextAction, gatesLoading, refresh } = useVentureState()
  const count = validatedJourneyCount(phaseGates)
  const next = nextJourneyStage(phaseGates)
  const route = resolveActionPath(nextAction, null)
  const loaded = Object.keys(phaseGates).length > 0
  return <div className="cp-page cp-journey-page">
    {notice}
    <header className="cp-page-heading"><div><h1>{displayText(locale, 'Bouw je venture, stap voor stap.', 'Build your venture, step by step.')}</h1><p>{displayText(locale, 'Je hoeft niet alles tegelijk te weten. Begin bij de stap die nu past.', 'You do not need every answer at once. Start with the step that fits now.')}</p></div></header>
    <div className="cp-journey-layout">
      <section className="cp-panel cp-route-panel" aria-labelledby="journey-route-title">
        <div className="cp-section-heading"><h2 id="journey-route-title">{displayText(locale, 'Jouw route', 'Your journey')}</h2><span>{count}/7 {displayText(locale, 'onderbouwd', 'validated')}</span></div>
        <JourneyRoadmap gates={phaseGates} onSelect={onSelect} />
      </section>
      <aside className="cp-journey-aside">
        <section className="cp-next-step">
          <p className="cp-next-label">{displayText(locale, 'Je volgende stap', 'Your next step')}</p>
          <h2>{nextAction ? dashboardNextActionLabel(nextAction, locale) : (next ? displayText(locale, next.nl, next.en) : displayText(locale, 'Neem je voortgang door', 'Review your progress'))}</h2>
          <p>{displayText(locale, 'Antwoorden geven richting. Bewijs helpt je onderbouwd verder.', 'Your answers give direction. Evidence helps you move forward with confidence.')}</p>
          {route ? <Link to={route} className="cp-action cp-action-on-navy">{displayText(locale, 'Ga naar de volgende stap', 'Go to the next step')}<ArrowRight size={18} /></Link>
            : next && <button type="button" className="cp-action cp-action-on-navy" onClick={() => onSelect(next.id)}>{displayText(locale, 'Verder met mijn route', 'Continue my journey')}<ArrowRight size={18} /></button>}
        </section>
        {!loaded && <div className="cp-status-note" role="status"><p>{gatesLoading ? displayText(locale, 'We controleren je voortgang…', 'Checking your progress…') : displayText(locale, 'Je voortgang kon nog niet worden gecontroleerd. Je vertrekpunt blijft bereikbaar; latere stappen wachten op bevestiging.', 'Your progress could not be verified yet. Your starting point remains available; later steps wait for confirmation.')}</p>{!gatesLoading && <button className="cp-text-action" type="button" onClick={refresh}>{displayText(locale, 'Opnieuw proberen', 'Try again')}</button>}</div>}
        <section className="cp-principles"><h2>{displayText(locale, 'Zo werkt jouw route', 'How your journey works')}</h2><p><Compass size={21} />{displayText(locale, 'Eén gerichte vraag tegelijk.', 'One focused question at a time.')}</p><p><Layers size={21} />{displayText(locale, 'Je antwoorden voeden je componenten.', 'Your answers inform your components.')}</p><p><FileCheck2 size={21} />{displayText(locale, 'Een concept is nog geen gevalideerd resultaat.', 'A draft is not a validated result.')}</p></section>
        <Link className="cp-text-action" to="/venture-builder">{displayText(locale, 'Bekijk je componenten', 'Explore your components')}<ArrowRight size={17} /></Link>
      </aside>
    </div>
  </div>
}
