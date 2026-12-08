import React, { useEffect, useState } from 'react'
import { ArrowRight, CheckCircle2, Compass, Loader2, ShieldAlert, Sparkles } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import apiService from '../../services/api.js'
import AnswerCoachPanel from './AnswerCoachPanel.jsx'
import './guidedAssessment.css'
import './phase1Guided.css'

const RATINGS = [1, 2, 3, 4, 5]

const TIER_STYLES = {
  READY_TO_BUILD: {
    badgeNl: 'Klaar om te bouwen',
    badgeEn: 'Ready to build',
    tone: 'ready',
  },
  BUILD_WITH_GUARDRAILS: {
    badgeNl: 'Bouwen met vangrails',
    badgeEn: 'Build with guardrails',
    tone: 'guardrails',
  },
  STRENGTHEN_FOUNDATION_FIRST: {
    badgeNl: 'Eerst persoonlijke basis versterken',
    badgeEn: 'Strengthen foundation first',
    tone: 'strengthen',
  },
}

export default function FounderReadinessStep0({ onContinueToStep1 }) {
  const { locale } = useI18n()
  const nl = locale === 'nl'

  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [data, setData] = useState(null)
  const [answers, setAnswers] = useState({})
  const [reflection, setReflection] = useState('')
  const [editing, setEditing] = useState(false)

  useEffect(() => {
    let active = true
    const load = async () => {
      setLoading(true)
      setError(null)
      try {
        const res = await apiService.getStep0FounderFit()
        if (!active) return
        if (!res?.success || !res.data) {
          setError(res?.error || (nl ? 'Stap 0 kon nog niet geladen worden.' : 'Step 0 could not be loaded yet.'))
          return
        }
        const payload = res.data
        setData(payload)
        setAnswers(payload?.answers || {})
        setReflection(payload?.reflection || '')
        setEditing(!payload?.completed)
      } catch {
        if (!active) return
        setError(nl ? 'Stap 0 kon nog niet geladen worden.' : 'Step 0 could not be loaded yet.')
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => { active = false }
  }, [nl])

  const dimensions = data?.dimensions || []
  const answeredCount = dimensions.filter(d => Number.isInteger(answers[d.id])).length
  const allAnswered = dimensions.length > 0 && answeredCount === dimensions.length

  const handleSave = async event => {
    event.preventDefault()
    if (!allAnswered || saving) return
    setSaving(true)
    setError(null)
    try {
      const res = await apiService.saveStep0FounderFit({ answers, reflection })
      if (!res?.success || !res.data) {
        setError(res?.error || (nl ? 'Opslaan mislukt. Controleer je invoer.' : 'Could not save Step 0. Please review your entries.'))
        return
      }
      const saved = res.data
      setData(saved)
      setEditing(false)
      window.dispatchEvent(new CustomEvent('cp:step0-updated', { detail: saved }))
    } catch (err) {
      setError(err?.message || (nl ? 'Opslaan mislukt. Controleer je invoer.' : 'Could not save Step 0. Please review your entries.'))
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <section className="cp-guided-assessment cp-step0" aria-label={nl ? 'Stap 0 · Ondernemersprofiel' : 'Step 0 · Founder readiness'}>
        <div className="cp-step0-card cp-step0-loading" role="status">
          <Loader2 size={20} className="animate-spin" aria-hidden="true" />
          <span>{nl ? 'Stap 0 laden…' : 'Loading Step 0…'}</span>
        </div>
      </section>
    )
  }

  const showResult = Boolean(data?.completed) && !editing
  const tierMeta = TIER_STYLES[data?.tier] || TIER_STYLES.BUILD_WITH_GUARDRAILS

  return (
    <section
      className="cp-guided-assessment cp-step0"
      data-testid="founder-readiness-step0"
      aria-label={nl ? 'Stap 0 · Ben jij klaar om ondernemer te zijn?' : 'Step 0 · Founder readiness'}
    >
      <div className="cp-step0-card">
        <header className="cp-step0-header">
          <div className="cp-step0-eyebrow">
            <Compass size={16} aria-hidden="true" />
            <span>{nl ? 'Stap 0 · Persoonlijk Ondernemerscheck' : 'Step 0 · Entrepreneurial Readiness'}</span>
          </div>
          <h1>
            {nl
              ? 'Ben je op dit moment in staat om een onderneming te dragen?'
              : 'Are you personally ready to carry a venture right now?'}
          </h1>
          <p className="cp-step0-lead">
            {nl
              ? 'Voordat je plannen maakt over het idee of de markt, toetsen we eerlijk of ondernemerschap (onzekerheid, verkoop, eigenaarschap en mentale ruimte) nu bij jouw situatie past.'
              : 'Before shaping the idea or market, take an honest look at whether entrepreneurship (uncertainty, customer outreach, self-discipline, and bandwidth) fits you right now.'}
          </p>
        </header>

        {error && (
          <div role="alert" className="cp-phase1-error">
            <ShieldAlert size={18} aria-hidden="true" />
            <p>{error}</p>
          </div>
        )}

        {showResult ? (
          <div className="cp-step0-result" data-testid="step0-result-card">
            <div className={`cp-step0-result-banner tone-${tierMeta.tone}`}>
              <div className="cp-step0-score-ring">
                <strong>{data.score}%</strong>
                <span>{nl ? tierMeta.badgeNl : tierMeta.badgeEn}</span>
              </div>
              <div>
                <h2>{nl ? data.headline_nl : data.headline_en}</h2>
                <p>{nl ? data.summary_nl : data.summary_en}</p>
              </div>
            </div>

            <div className="cp-step0-insights-grid">
              <div className="cp-step0-insight-box">
                <h3>
                  <CheckCircle2 size={16} aria-hidden="true" />
                  <span>{nl ? 'Sterke draagvlakpunten' : 'Strongest readiness traits'}</span>
                </h3>
                {data.strongest_traits?.length > 0 ? (
                  <ul>
                    {data.strongest_traits.map(tr => (
                      <li key={tr.id}>
                        <span>{nl ? tr.title_nl : tr.title_en}</span>
                        <strong>{tr.score}/5</strong>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="cp-step0-muted">
                    {nl
                      ? 'Nog geen dimensies >= 4/5 — begin klein en bouw ritme op.'
                      : 'No dimensions rated >= 4/5 yet — lean experimentation builds momentum safely.'}
                  </p>
                )}
              </div>

              <div className="cp-step0-insight-box">
                <h3>
                  <Sparkles size={16} aria-hidden="true" />
                  <span>{nl ? 'Aandachtspunten & aanpak' : 'Growth areas & guardrails'}</span>
                </h3>
                <ul>
                  {(nl ? data.recommendations_nl : data.recommendations_en).map(rec => (
                    <li key={rec}>{rec}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="cp-step0-footer">
              <button
                type="button"
                className="cp-guided-button cp-guided-button-secondary"
                data-testid="step0-edit-btn"
                onClick={() => setEditing(true)}
              >
                {nl ? 'Antwoorden aanpassen' : 'Edit answers'}
              </button>
              <button
                type="button"
                className="cp-guided-button cp-guided-button-primary"
                data-testid="step0-continue-step1-btn"
                onClick={() => onContinueToStep1?.()}
              >
                <span>{nl ? 'Doorgaan naar Stap 1: Jouw vertrekpunt' : 'Continue to Step 1: Your starting point'}</span>
                <ArrowRight size={17} aria-hidden="true" />
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSave} className="cp-step0-form">
            <div className="cp-step0-progress-row">
              <span>{answeredCount}/{dimensions.length} {nl ? 'dimensies ingevuld' : 'dimensions answered'}</span>
              <span className="cp-step0-scale-legend">
                {nl ? '1 = nog erg lastig · 5 = stevig onder controle' : '1 = very challenging · 5 = solidly in place'}
              </span>
            </div>

            <div className="cp-step0-dimensions">
              {dimensions.map((dim, idx) => {
                const selected = answers[dim.id]
                return (
                  <fieldset key={dim.id} className="cp-step0-dim-card">
                    <legend>
                      <span className="cp-step0-dim-num">{idx + 1}</span>
                      <span>{nl ? dim.title_nl : dim.title_en}</span>
                    </legend>
                    <p className="cp-step0-dim-q">{nl ? dim.question_nl : dim.question_en}</p>
                    <div className="cp-step0-dim-anchors">
                      <span>1: {nl ? dim.low_nl : dim.low_en}</span>
                      <span>5: {nl ? dim.high_nl : dim.high_en}</span>
                    </div>
                    <div className="cp-step0-ratings" role="group" aria-label={nl ? dim.title_nl : dim.title_en}>
                      {RATINGS.map(val => (
                        <button
                          key={val}
                          type="button"
                          data-testid={`step0-${dim.id}-${val}`}
                          aria-pressed={selected === val}
                          className={`cp-step0-rate-btn ${selected === val ? 'is-selected' : ''}`}
                          onClick={() => setAnswers(prev => ({ ...prev, [dim.id]: val }))}
                        >
                          {val}
                        </button>
                      ))}
                    </div>
                  </fieldset>
                )
              })}
            </div>

            <div className="cp-step0-reflection">
              <label htmlFor="step0-reflection" className="cp-guided-field-label">
                {nl
                  ? 'Optioneel: Wat maakt je grootste twijfel of kracht als persoon?'
                  : 'Optional: What is your biggest personal doubt or strength as a founder?'}
              </label>
              <textarea
                id="step0-reflection"
                rows={3}
                maxLength={280}
                className="cp-guided-input"
                placeholder={
                  nl
                    ? 'Bijv. Ik durf technisch te bouwen, maar vind onbekenden bellen nog spannend...'
                    : 'E.g. I have strong execution discipline, but hesitate to reach out to strangers...'
                }
                value={reflection}
                onChange={e => setReflection(e.target.value)}
              />
              <AnswerCoachPanel
                phaseId="step0_founder_fit"
                questionId="entrepreneur_reflection"
                questionText={nl ? 'Persoonlijke reflectie ondernemersprofiel' : 'Personal entrepreneurial readiness reflection'}
                value={reflection}
                onApply={nextText => setReflection(String(nextText || '').slice(0, 280))}
              />
            </div>

            <div className="cp-step0-footer">
              {data?.completed && (
                <button
                  type="button"
                  className="cp-guided-button cp-guided-button-secondary"
                  onClick={() => setEditing(false)}
                >
                  {nl ? 'Terug naar uitslag' : 'Back to result'}
                </button>
              )}
              <button
                type="submit"
                className="cp-guided-button cp-guided-button-primary"
                data-testid="step0-save-btn"
                disabled={!allAnswered || saving}
              >
                {saving
                  ? <><Loader2 size={16} className="animate-spin" aria-hidden="true" /><span>{nl ? 'Opslaan…' : 'Saving…'}</span></>
                  : <><span>{nl ? 'Stap 0 opslaan & profiel bekijken' : 'Save Step 0 & view readiness'}</span><ArrowRight size={17} aria-hidden="true" /></>}
              </button>
            </div>
          </form>
        )}
      </div>
    </section>
  )
}
