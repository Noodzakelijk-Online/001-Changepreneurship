/** Shared guided layout. Phase authority and persistence remain owned by callers. */

import React, { useState, useEffect, useRef } from 'react'
import { AlertCircle, BookOpen, Calculator, CheckCircle, ArrowRight, ArrowLeft, Info, Loader2, PenLine, Sparkles, Check, ChevronDown, Cloud, ListChecks, ArrowUp, ArrowDown, Plus, X } from 'lucide-react'
import { Slider } from '@/components/ui/slider.jsx'
import { Textarea } from '@/components/ui/textarea.jsx'
import { useRetryCooldown } from '@/hooks/useRetryCooldown.js'
import { useI18n } from '../../contexts/I18nContext.jsx'
import apiService from '../../services/api.js'
import { isAssessmentQuestionComplete } from './assessmentResponseCompletion.js'
import { assessmentQuestionPresentation, assessmentSectionTitle } from './assessmentPresentation.js'
import { resolveQuestionDependencies } from './journeyDependencyGraph.js'
import AnswerCoachPanel from './AnswerCoachPanel.jsx'
import SmartQuestionNavigator from './SmartQuestionNavigator.jsx'
import { summarizeAnswerPreview } from './smartQuestionNavigatorState.js'

import { adjacentSectionPosition, guidedAdvanceState, normalizeRanking, moveRankingItem, resolveQuestionIndex, sectionAnswerSummary, visibleQuestions } from './guidedNavigation.js'
import './guidedAssessment.css'

const EMPTY_RESPONSE = Object.freeze({})

// ─── Question type renderers ───────────────────────────────────────────────────

const MultipleChoiceInput = ({ question, response, onResponse }) => (
  <div className="space-y-3">
    {question.options.map((option) => {
      const selected = response === option.value
      return (
        <button
          key={option.value}
          type="button"
          onClick={() => onResponse(option.value)}
          aria-pressed={selected}
          className={`w-full flex items-center gap-4 p-4 rounded-xl border text-left transition-all duration-150 ${
            selected
              ? 'border-teal-600 bg-teal-50 text-slate-900'
              : 'border-slate-200 bg-white text-slate-700 hover:border-teal-600'
          }`}
        >
          <div className={`w-4 h-4 rounded-full flex-shrink-0 border-2 flex items-center justify-center transition-colors ${
            selected ? 'border-teal-700 bg-teal-700' : 'border-slate-400'
          }`}>
            {selected && <div className="w-1.5 h-1.5 rounded-full bg-white"></div>}
          </div>
          <div>
            <div className="text-sm font-medium leading-snug">{option.label}</div>
            {option.description && (
              <div className={`text-xs mt-0.5 ${selected ? 'text-teal-800' : 'text-slate-500'}`}>
                {option.description}
              </div>
            )}
          </div>
        </button>
      )
    })}
  </div>
)

const ScaleInput = ({ question, response, onResponse }) => {
  const { t, locale } = useI18n()
  const min = question.scaleRange?.min ?? 1
  const max = question.scaleRange?.max ?? 10
  const answered = response !== null && response !== undefined && response !== '' && Number.isFinite(Number(response))
  const numValue = answered ? Number(response) : min
  return (
    <div className="space-y-6">
      <div className="flex justify-between text-xs text-slate-600 uppercase tracking-wider">
        <span>{question.scaleLabels?.min || t('assessment.shell.low')}</span>
        <span>{question.scaleLabels?.max || t('assessment.shell.high')}</span>
      </div>
      <Slider
        value={[numValue]}
        onValueChange={(value) => onResponse(value[0])}
        min={min} max={max} step={1}
        aria-label={`${question.question} (${min} to ${max})`}
        className="cp-guided-slider w-full"
      />
      <div className="flex items-center justify-center gap-3">
        <div className="px-4 py-1.5 rounded-full bg-slate-50 border border-slate-200 text-sm font-semibold text-slate-900">
          {answered ? `${numValue} / ${max}` : (locale === 'nl' ? 'Kies een waarde' : 'Choose a value')}
        </div>
        {!answered && <button type="button" className="cp-guided-text-button" onClick={() => onResponse(min)}>{locale === 'nl' ? `Kies ${min}` : `Choose ${min}`}</button>}
      </div>
    </div>
  )
}

const TextareaInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  return (
    <Textarea
      key={`${question.id}-textarea`}
      aria-label={question.question}
      value={response || ''}
      onChange={(e) => onResponse(e.target.value)}
      placeholder={question.placeholder || t('assessment.shell.enterResponse')}
      rows={5}
      className="w-full cp-guided-input"
    />
  )
}

const FinancialModelInput = ({ response, onResponse }) => {
  const value = response || {}
  const fields = [
    ['starting_cash_available', 'Starting cash available to the venture (€)'],
    ['year_1_revenue', 'Year 1 projected revenue (€)'],
    ['year_1_costs', 'Year 1 projected costs (€)'],
    ['year_2_revenue', 'Year 2 projected revenue (€)'],
    ['year_2_costs', 'Year 2 projected costs (€)'],
    ['year_3_revenue', 'Year 3 projected revenue (€)'],
    ['year_3_costs', 'Year 3 projected costs (€)'],
  ]

  return (
    <div className="space-y-3">
      <p className="text-xs leading-relaxed text-slate-500">
        Optional, venture-level estimates. Enter amounts in euros; results are planning estimates, not accounting or investment advice.
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        {fields.map(([key, label]) => (
          <label key={key} className="space-y-1 text-xs text-slate-400">
            <span>{label}</span>
            <input
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={value[key] ?? ''}
              onChange={(event) => onResponse({ ...value, [key]: event.target.value })}
              className="w-full rounded-lg border border-gray-800 bg-black/50 px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-500/60"
            />
          </label>
        ))}
      </div>
    </div>
  )
}

const RiskRegisterInput = ({ response, onResponse }) => {
  const risks = Array.isArray(response) ? response : []
  const updateRisk = (index, key, nextValue) => onResponse(
    risks.map((risk, itemIndex) => itemIndex === index
      ? { ...risk, [key]: nextValue }
      : risk),
  )
  const fieldClass = 'w-full rounded-lg border border-gray-800 bg-black/50 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500/60'

  return (
    <div className="space-y-3">
      <p className="text-xs leading-relaxed text-slate-500">Capture specific venture risks, rate likelihood and impact from 1–5, and note a mitigation.</p>
      {risks.map((risk, index) => (
        <fieldset key={`risk-${index}`} className="grid gap-3 rounded-xl border border-white/10 bg-white/[0.02] p-3 sm:grid-cols-2">
          <legend className="px-1 text-xs font-medium text-slate-300">Risk {index + 1}</legend>
          <label className="space-y-1 text-xs text-slate-400 sm:col-span-2">
            <span>Risk</span>
            <input className={fieldClass} value={risk.risk || ''} onChange={(event) => updateRisk(index, 'risk', event.target.value)} />
          </label>
          <label className="space-y-1 text-xs text-slate-400">
            <span>Likelihood (1–5)</span>
            <input className={fieldClass} type="number" min="1" max="5" step="1" value={risk.likelihood ?? ''} onChange={(event) => updateRisk(index, 'likelihood', event.target.value)} />
          </label>
          <label className="space-y-1 text-xs text-slate-400">
            <span>Impact (1–5)</span>
            <input className={fieldClass} type="number" min="1" max="5" step="1" value={risk.impact ?? ''} onChange={(event) => updateRisk(index, 'impact', event.target.value)} />
          </label>
          <label className="space-y-1 text-xs text-slate-400 sm:col-span-2">
            <span>Mitigation or next step</span>
            <input className={fieldClass} value={risk.mitigation || ''} onChange={(event) => updateRisk(index, 'mitigation', event.target.value)} />
          </label>
          <button type="button" onClick={() => onResponse(risks.filter((_, itemIndex) => itemIndex !== index))} className="justify-self-start text-xs text-red-300 hover:text-red-200">Remove risk</button>
        </fieldset>
      ))}
      {risks.length < 10 && (
        <button type="button" onClick={() => onResponse([...risks, { risk: '', likelihood: '', impact: '', mitigation: '' }])} className="rounded-lg border border-cyan-500/20 bg-cyan-500/5 px-3 py-2 text-xs font-medium text-cyan-300 hover:bg-cyan-500/10">
          Add a risk
        </button>
      )}
    </div>
  )
}

const MultipleScaleInput = ({ question, response, onResponse }) => {
  const value = response || {}
  return (
    <div className="space-y-6">
      {question.areas.map((area) => (
        <div key={area}>
          <div className="flex justify-between items-center mb-2">
            <span className="text-sm font-medium text-slate-700">{area}</span>
          </div>
          <ScaleInput question={{ ...question, question: `${question.question}: ${area}` }} response={value[area]} onResponse={next => onResponse({ ...value, [area]: next })} />
        </div>
      ))}
    </div>
  )
}

const SelectInput = ({ question, response, onResponse }) => (
  <div className="space-y-3">
    {question.options.map((option) => {
      const val = typeof option === 'string' ? option : option.value
      const label = typeof option === 'string' ? option : option.label
      const selected = response === val
      return (
        <button
          key={val}
          type="button"
          onClick={() => onResponse(val)}
          aria-pressed={selected}
          className={`w-full flex items-center gap-4 p-4 rounded-xl border text-left transition-all duration-150 ${
            selected
              ? 'border-teal-600 bg-teal-50 text-slate-900'
              : 'border-slate-200 bg-white text-slate-700 hover:border-teal-600'
          }`}
        >
          <div className={`w-4 h-4 rounded-full flex-shrink-0 border-2 flex items-center justify-center ${
            selected ? 'border-teal-700 bg-teal-700' : 'border-slate-400'
          }`}>
            {selected && <div className="w-1.5 h-1.5 rounded-full bg-white"></div>}
          </div>
          <span className="text-sm font-medium">{label}</span>
        </button>
      )
    })}
  </div>
)

const RankingInput = ({ question, response, onResponse }) => {
  const { locale } = useI18n()
  const nl = locale === 'nl'
  const rankings = normalizeRanking(question.options, response)
  const available = question.options.filter(option => !rankings.some(item => item.value === option.value))
  const limitReached = Boolean(question.maxRankings && rankings.length >= question.maxRankings)
  const emit = next => onResponse(next.map((item, index) => ({ ...item, rank: index + 1 })))
  return <div className="cp-guided-ranking">
    <p className="cp-guided-muted">{nl ? 'Voeg opties toe in volgorde van belang. Gebruik de pijlen om de volgorde te wijzigen.' : 'Add options in order of importance. Use the arrows to reorder.'}</p>
    <p className="cp-guided-field-label">{nl ? 'Jouw volgorde' : 'Your ranking'}: {rankings.length}{question.maxRankings ? '/' + question.maxRankings : ''}</p>
    <ol className="cp-guided-ranking-list">{rankings.map((item, index) => <li key={item.value}><span className="cp-guided-ranking-number">{index + 1}</span><span className="cp-guided-ranking-label">{item.label}</span><div className="cp-guided-ranking-actions">
      <button type="button" disabled={index === 0} aria-label={(nl ? 'Omhoog: ' : 'Move up: ') + item.label} onClick={() => emit(moveRankingItem(rankings, index, index - 1))}><ArrowUp size={18} /></button>
      <button type="button" disabled={index === rankings.length - 1} aria-label={(nl ? 'Omlaag: ' : 'Move down: ') + item.label} onClick={() => emit(moveRankingItem(rankings, index, index + 1))}><ArrowDown size={18} /></button>
      <button type="button" aria-label={(nl ? 'Verwijderen: ' : 'Remove: ') + item.label} onClick={() => emit(rankings.filter(ranked => ranked.value !== item.value))}><X size={18} /></button>
    </div></li>)}</ol>
    {!rankings.length && <p className="cp-guided-muted">{nl ? 'Voeg hieronder je eerste keuze toe.' : 'Add your first choice below.'}</p>}
    {available.length > 0 && <div className="cp-guided-ranking-available">{available.map(option => <button key={option.value} type="button" disabled={limitReached} onClick={() => emit([...rankings, option])}><Plus size={18} aria-hidden="true" />{option.label}</button>)}</div>}
    {limitReached && <p role="status" className="cp-guided-muted">{nl ? 'Maximum bereikt. Verwijder een optie om een andere te kiezen.' : 'Maximum reached. Remove an option to choose another.'}</p>}
  </div>
}

// Single-line text input — for type: 'text'
const TextInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  return (
    <input
      type="text"
      aria-label={question.question}
      value={response || ''}
      onChange={(e) => onResponse(e.target.value)}
      placeholder={question.placeholder || t('assessment.shell.typeAnswer')}
      className="w-full cp-guided-input"
    />
  )
}

// Matrix input — labelled row cards keep every 1–5 rating reachable on mobile.
// question.rows = [{id, label}], question.columns = [{id, label}]
// response = { [rowId]: { [colId]: number } }
const MatrixInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  const value = response || {}
  const setValue = (rowId, colId, num) => {
    onResponse({ ...value, [rowId]: { ...(value[rowId] || {}), [colId]: num } })
  }
  return (
    <div className="cp-guided-matrix">
      <p className="cp-guided-muted">{t('assessment.shell.scaleHelp')}</p>
      {question.rows.map(row => (
        <fieldset key={row.id} className="cp-guided-matrix-row">
          <legend>{row.label}</legend>
          <div className="cp-guided-matrix-columns">
            {question.columns.map(col => {
              const current = value[row.id]?.[col.id]
              return <div key={col.id} className="cp-guided-matrix-rating" role="group" aria-label={col.label}>
                <p>{col.label}</p>
                <div>{[1, 2, 3, 4, 5].map(n => (
                  <button key={n} type="button" onClick={() => setValue(row.id, col.id, n)} aria-label={`${row.label}, ${col.label}: ${n} of 5`} aria-pressed={current === n}>{n}</button>
                ))}</div>
              </div>
            })}
          </div>
        </fieldset>
      ))}
    </div>
  )
}

// Categorised textareas — for resource-planning, stakeholder-map etc.
// question.categories = [{ id, label, description?, placeholder? }]
const CategorizedTextsInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  const value = response || {}
  return (
    <div className="space-y-5">
      {question.categories.map((cat) => (
        <div key={cat.id}>
          <div className="mb-1.5">
            <span className="text-sm font-semibold text-slate-800">{cat.label}</span>
            {cat.description && (
              <span className="block text-xs text-slate-600 mt-0.5">{cat.description}</span>
            )}
          </div>
          <Textarea
            aria-label={cat.label}
            value={value[cat.id] || ''}
            onChange={(e) => onResponse({ ...value, [cat.id]: e.target.value })}
            placeholder={cat.placeholder || t('assessment.shell.enterDetails')}
            rows={2}
            className="w-full cp-guided-input text-sm"
          />
        </div>
      ))}
    </div>
  )
}

// Multi-entry cards — for customer-segments, competitor-analysis etc.
// question.maxSegments | question.maxCompetitors = N
const MultiEntryInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  const max = question.maxSegments || question.maxCompetitors || 3
  const isSegments = !!question.maxSegments
  const label = t(isSegments ? 'assessment.shell.segment' : 'assessment.shell.competitor')
  const entries = Array.isArray(response) && response.length === max
    ? response
    : Array.from({ length: max }, (_, i) => (response?.[i] || { title: '', description: '' }))

  const updateEntry = (index, field, val) => {
    const next = entries.map((e, i) => i === index ? { ...e, [field]: val } : e)
    onResponse(next)
  }

  return (
    <div className="space-y-4">
      {entries.map((entry, i) => (
        <div key={i} className="cp-guided-entry space-y-2.5">
          <div className="flex items-center gap-2 mb-1">
            <div className="w-6 h-6 rounded-lg bg-teal-50 border border-teal-200 flex items-center justify-center text-xs font-bold text-teal-700">
              {i + 1}
            </div>
            <span className="text-xs uppercase tracking-wide text-slate-600 font-medium">{label} {i + 1}</span>
          </div>
          <input
            type="text"
            aria-label={label + ' ' + (i + 1) + ': ' + t(isSegments ? 'assessment.shell.segmentName' : 'assessment.shell.competitorName')}
            value={entry.title || ''}
            onChange={(e) => updateEntry(i, 'title', e.target.value)}
            placeholder={t(isSegments ? 'assessment.shell.segmentName' : 'assessment.shell.competitorName')}
            className="w-full cp-guided-input"
          />
          <Textarea
            aria-label={label + ' ' + (i + 1) + ': ' + t(isSegments ? 'assessment.shell.segmentDescription' : 'assessment.shell.competitorDescription')}
            value={entry.description || ''}
            onChange={(e) => updateEntry(i, 'description', e.target.value)}
            placeholder={isSegments
              ? t('assessment.shell.segmentDescription')
              : t('assessment.shell.competitorDescription')}
            rows={2}
            className="w-full cp-guided-input text-sm"
          />
        </div>
      ))}
    </div>
  )
}

// Render any question type
const QuestionInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  switch (question.type) {
    case 'multiple-choice':    return <MultipleChoiceInput question={question} response={response} onResponse={onResponse} />
    case 'scale':              return <ScaleInput question={question} response={response} onResponse={onResponse} />
    case 'text':               return <TextInput question={question} response={response} onResponse={onResponse} />
    case 'textarea':           return <TextareaInput question={question} response={response} onResponse={onResponse} />
    case 'financial-model':    return <FinancialModelInput response={response} onResponse={onResponse} />
    case 'risk-register':      return <RiskRegisterInput response={response} onResponse={onResponse} />
    case 'multiple-scale':     return <MultipleScaleInput question={question} response={response} onResponse={onResponse} />
    case 'select':             return <SelectInput question={question} response={response} onResponse={onResponse} />
    case 'ranking':            return <RankingInput question={question} response={response} onResponse={onResponse} />
    case 'matrix':             return <MatrixInput question={question} response={response} onResponse={onResponse} />
    case 'resource-planning':
    case 'stakeholder-map':    return <CategorizedTextsInput question={question} response={response} onResponse={onResponse} />
    case 'customer-segments':
    case 'competitor-analysis':return <MultiEntryInput question={question} response={response} onResponse={onResponse} />
    default:
      return <p className="text-slate-600 text-sm">{t('assessment.shell.unsupportedType', { type: question.type })}</p>
  }
}

const SaveStatus = ({ saveState, onRetrySave }) => {
  const { t } = useI18n()
  const status = saveState?.status || 'idle'
  const cooldownSeconds = useRetryCooldown(
    saveState?.rateLimited ? saveState.retryAt : null,
  )
  if (status === 'error') {
    if (saveState?.rateLimited) {
      const coolingDown = cooldownSeconds > 0
      return (
        <div className="flex min-w-0 flex-col items-start gap-1.5 text-xs text-amber-900">
          <span role="status" aria-live="polite" aria-atomic="true" className="sr-only">
            {t(coolingDown
              ? 'assessment.save.rateLimited'
              : 'assessment.save.rateLimitReady')}
          </span>
          <span aria-hidden="true" className="flex min-w-0 items-center gap-2">
            <AlertCircle className="h-3.5 w-3.5 shrink-0 text-amber-800" />
            {t(coolingDown
              ? 'assessment.save.rateLimited'
              : 'assessment.save.rateLimitReady')}
          </span>
          {coolingDown && (
            <span className="text-amber-800">
              {t('assessment.save.rateLimitNoManualAction')}
            </span>
          )}
          <button
            type="button"
            onClick={onRetrySave}
            disabled={coolingDown}
            aria-label={coolingDown ? t('assessment.save.rateLimited') : undefined}
            className="font-medium text-amber-900 underline underline-offset-2 hover:text-teal-700 disabled:cursor-not-allowed disabled:no-underline disabled:opacity-60"
          >
            {coolingDown
              ? t('assessment.save.retryIn', { seconds: cooldownSeconds })
              : t('assessment.save.retry')}
          </button>
        </div>
      )
    }
    return (
      <div role="status" aria-live="polite" className="flex min-w-0 flex-wrap items-center gap-2 text-xs text-amber-900">
        <AlertCircle className="h-3.5 w-3.5 text-amber-800" />
        <span>{t('assessment.save.error')}</span>
        <button type="button" onClick={onRetrySave} className="font-medium text-amber-900 underline underline-offset-2 hover:text-teal-700">
          {t('assessment.save.retry')}
        </button>
      </div>
    )
  }
  if (status === 'saving') {
    return <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-teal-700"><Loader2 className="h-3.5 w-3.5 animate-spin" />{t('assessment.save.saving')}</div>
  }
  if (status === 'saved') {
    return <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-teal-700"><CheckCircle className="h-3.5 w-3.5" />{t('assessment.save.saved')}</div>
  }
  if (status === 'local') {
    return <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-slate-600"><AlertCircle className="h-3.5 w-3.5" />{t('assessment.save.local')}</div>
  }
  return <div className="text-xs text-slate-500">{t('assessment.save.idle')}</div>
}


// ─── Guided shell: caller-owned phase access and persistence ──────────────────

const AssessmentShell = ({
  phaseName, phaseNumber, sections, currentSection, onSectionChange,
  responses, onResponse, saveState, onRetrySave, sectionProgress: _sectionProgress,
  onNext, nextLabel = 'Next Phase', canAdvance = true,
  advanceBlockedMessage = null, requireCompleteResponses = false,
  children, isCompletedPhase = false, skippedQuestions = [],
  headerExtra = null, processedSections = null,
  journeyContext = null, allAssessmentData = null,
}) => {
  const { t, locale } = useI18n()
  const nl = locale === 'nl'
  const [position, setPosition] = useState({ sectionId: currentSection, index: 0 })
  const [isAdvancing, setIsAdvancing] = useState(false)
  const [advanceError, setAdvanceError] = useState(null)
  const [acknowledgedStaleNodes, setAcknowledgedStaleNodes] = useState({})
  const [furthestBySection, setFurthestBySection] = useState({})
  const prePopApplied = useRef(new Set())
  const headingRef = useRef(null)
  const previousQuestion = useRef(null)
  const effectiveSections = processedSections || sections
  const section = effectiveSections.find(item => item.id === currentSection)
  const questions = visibleQuestions(section, skippedQuestions)
  const questionIndex = resolveQuestionIndex(position, currentSection, questions.length)
  const currentQ = questions[questionIndex]
  const displayQuestion = assessmentQuestionPresentation(phaseNumber, currentQ, locale)
  const sectionResponse = responses[currentSection] || EMPTY_RESPONSE
  const currentResponse = currentQ ? sectionResponse[currentQ.id] : undefined
  const isResultsSection = Boolean(section) && !section.questions?.length
  const isSkippedSection = !questions.length && Boolean(section?.questions?.length)
  const dependencyMeta = currentQ
    ? resolveQuestionDependencies({
        phaseNumber,
        questionId: currentQ.id,
        currentPhaseResponses: responses,
        allAssessmentData: allAssessmentData || {},
        journeyContext,
        locale,
      })
    : null
  const activeStaleInfo = Boolean(dependencyMeta?.staleInfo?.is_stale ?? dependencyMeta?.staleInfo?.isStale) && !acknowledgedStaleNodes[dependencyMeta?.canonicalNodeId]
    ? dependencyMeta.staleInfo
    : null
  const hasBridgeContent = Boolean(
    dependencyMeta && (
      dependencyMeta.upstreamItems.length > 0 ||
      dependencyMeta.quickPickOptions.length > 0 ||
      dependencyMeta.consistencyWarnings.length > 0 ||
      dependencyMeta.liveConversionMetric ||
      activeStaleInfo ||
      (dependencyMeta.computedFormulas && dependencyMeta.computedFormulas.length > 0) ||
      (dependencyMeta.matchedChapters && dependencyMeta.matchedChapters.length > 0) ||
      (dependencyMeta.suggestedDraft && !isAssessmentQuestionComplete(currentQ, currentResponse))
    )
  )
  const handleAcknowledgeStale = async () => {
    const nid = dependencyMeta?.canonicalNodeId
    if (!nid) return
    setAcknowledgedStaleNodes(prev => ({ ...prev, [nid]: true }))
    try {
      await apiService.acknowledgeStaleNode(nid)
    } catch {
      // Keep non-blocking local acknowledgement if offline/mock
    }
  }

  const sectionIdx = effectiveSections.findIndex(item => item.id === currentSection)
  const isLastQuestion = questionIndex === questions.length - 1
  const isLastSection = sectionIdx === effectiveSections.length - 1
  const { requiredResponsesComplete, finalAction, canContinue } = guidedAdvanceState({
    question: currentQ, response: currentResponse, isSkippedSection,
    isResultsSection, isLastQuestion, isLastSection, canAdvance,
    requireCompleteResponses, sections: effectiveSections, responses, skippedQuestions, saveState,
  })
  const isFirstQ = questionIndex === 0 && sectionIdx === 0
  const resultsBlockedMessage = !canAdvance
    ? (advanceBlockedMessage || t('assessment.shell.resultRequired'))
    : !requiredResponsesComplete
      ? t('assessment.shell.completeRequiredResponses')
      : saveState?.status === 'error' ? t('assessment.save.error') : t('assessment.save.saving')
  const localizedNextLabel = {
    'Next Phase': t('assessment.shell.nextPhase'),
    'Next Phase: Market Research': t('assessment.shell.nextMarketResearch'),
    'Next Phase: Business Pillars': t('assessment.shell.nextBusinessPillars'),
    'Next Phase: Product Concept Testing': t('assessment.shell.nextProductConcept'),
    'Next Phase: Business Development': t('assessment.shell.nextBusinessDevelopment'),
    'Next Phase: Business Prototype Testing': t('assessment.shell.nextPrototypeTesting'),
    'Complete Assessment': t('assessment.shell.completeAssessment'),
  }[nextLabel] || nextLabel

  useEffect(() => {
    const heading = headingRef.current
    if (!heading) return
    heading.focus({ preventScroll: true })
    if (previousQuestion.current) {
      const bounds = heading.getBoundingClientRect()
      if (bounds.top < 100 || bounds.bottom > window.innerHeight) heading.scrollIntoView({ block: 'start', behavior: 'instant' })
    }
    previousQuestion.current = { sectionId: currentSection, questionId: currentQ?.id }
  }, [currentSection, currentQ?.id])

  // Apply suggested defaults once, without replacing an entered answer.
  useEffect(() => {
    if (!currentQ?.prePopulated) return
    const key = currentSection + '.' + currentQ.id
    if (prePopApplied.current.has(key)) return
    const existing = sectionResponse[currentQ.id]
    if (existing !== undefined && existing !== '' && !(Array.isArray(existing) && !existing.length)) return
    prePopApplied.current.add(key)
    onResponse(currentSection, currentQ.id, currentQ.prePopulated)
  }, [currentQ, currentSection, sectionResponse, onResponse])

  const currentFurthestIndex = Math.max(questionIndex, furthestBySection[currentSection] || 0)

  const goToPosition = next => {
    if (!next || isAdvancing) return
    setAdvanceError(null)
    setFurthestBySection(prev => ({
      ...prev,
      [next.sectionId]: Math.max(prev[next.sectionId] || 0, next.index || 0),
    }))
    setPosition(next)
    if (next.sectionId !== currentSection) onSectionChange(next.sectionId)
  }
  const handlePrev = () => {
    goToPosition(questionIndex > 0
      ? { sectionId: currentSection, index: questionIndex - 1 }
      : adjacentSectionPosition(effectiveSections, currentSection, -1, skippedQuestions))
  }
  const handleNext = async () => {
    if (!canContinue || isAdvancing) return
    setAdvanceError(null)
    if (!finalAction) {
      goToPosition(!isSkippedSection && !isLastQuestion
        ? { sectionId: currentSection, index: questionIndex + 1 }
        : adjacentSectionPosition(effectiveSections, currentSection, 1, skippedQuestions))
      return
    }
    setIsAdvancing(true)
    try { await onNext?.() }
    catch { setAdvanceError(nl ? 'Deze stap kon niet worden afgerond. Je antwoorden blijven staan; probeer het opnieuw.' : 'This step could not be completed. Your answers remain here; please retry.') }
    finally { setIsAdvancing(false) }
  }

  return (
    <section className="cp-guided-assessment" aria-label={phaseName} data-phase={phaseNumber}>
      {isCompletedPhase && <div className="cp-guided-notice"><PenLine size={18} aria-hidden="true" /><p><strong>{t('assessment.shell.reviewMode')}</strong> — {t('assessment.shell.reviewDescription')}</p></div>}
      {headerExtra && <div className="cp-guided-header-extra">{headerExtra}</div>}
      <div className="cp-guided-workspace">
        <nav className="cp-guided-section-rail" aria-label={nl ? 'Onderdelen van deze stap' : 'Sections in this step'}>
          <p className="cp-guided-rail-heading">{nl ? 'In deze stap' : 'In this step'}</p>
          {effectiveSections.map(item => {
            const summary = sectionAnswerSummary(item, responses[item.id], skippedQuestions)
            const SectionIcon = item.icon || ListChecks
            return <button type="button" key={item.id} className="cp-guided-section-button" aria-current={item.id === currentSection ? 'step' : undefined} disabled={isAdvancing} onClick={() => goToPosition({ sectionId: item.id, index: 0 })}>
              <SectionIcon size={19} strokeWidth={1.8} aria-hidden="true" />
              <span><strong>{assessmentSectionTitle(phaseNumber, item, locale)}</strong>{item.questions?.length > 0 && <small>{summary.answered}/{summary.count} {nl ? 'beantwoord' : 'answered'}</small>}</span>
              {summary.count > 0 && summary.answered === summary.count && <Check size={16} aria-label={nl ? 'Antwoorden ingevuld' : 'Answers entered'} />}
            </button>
          })}
        </nav>
        <div className="cp-guided-section-mobile">
          <label htmlFor={'phase-' + phaseNumber + '-section'}>{nl ? 'Onderdeel' : 'Section'}</label>
          <select id={'phase-' + phaseNumber + '-section'} value={currentSection} disabled={isAdvancing} onChange={event => goToPosition({ sectionId: event.target.value, index: 0 })}>{effectiveSections.map(item => <option key={item.id} value={item.id}>{assessmentSectionTitle(phaseNumber, item, locale)}</option>)}</select>
        </div>
        <div className="cp-guided-question-area">
          {isResultsSection ? <>
            <h2 className="cp-guided-question-heading" ref={headingRef} tabIndex={-1}>{nl ? 'Bekijk je antwoorden' : 'Review your answers'}</h2>
            {children ? <div className="cp-guided-results">{children}</div> : <>
              <p className="cp-guided-intro">{nl ? 'Controleer wat je hebt ingevuld. Een ingevuld antwoord is nog geen gevalideerd resultaat.' : 'Check what you have entered. An answered question is not yet a validated result.'}</p>
              <ul className="cp-guided-review-list">{effectiveSections.filter(item => item.questions?.length).map(item => {
                const summary = sectionAnswerSummary(item, responses[item.id], skippedQuestions)
                return <li key={item.id}><span>{assessmentSectionTitle(phaseNumber, item, locale)}</span><span>{summary.answered}/{summary.count}</span><button type="button" className="cp-guided-text-button" onClick={() => goToPosition({ sectionId: item.id, index: 0 })}>{nl ? 'Bekijken' : 'Review'}</button></li>
              })}</ul>
            </>}
          </> : isSkippedSection ? <>
            <Info size={28} className="cp-guided-teal" aria-hidden="true" /><h2 className="cp-guided-question-heading" ref={headingRef} tabIndex={-1}>{t('assessment.shell.skippedSectionTitle')}</h2><p className="cp-guided-intro">{t('assessment.shell.skippedSectionBody')}</p>
          </> : currentQ ? <>
            <div className="cp-guided-question-meta"><span>{nl ? 'Vraag ' + (questionIndex + 1) + ' van ' + questions.length : 'Question ' + (questionIndex + 1) + ' of ' + questions.length}</span><span>{currentQ.required === false ? (nl ? 'Optioneel' : 'Optional') : (nl ? 'Verplicht' : 'Required')}</span></div>
            <h2 className="cp-guided-question-heading" ref={headingRef} tabIndex={-1}>{displayQuestion.question}</h2>
            <p className="cp-guided-intro">{nl ? 'Begin met wat je vandaag weet. Je kunt je antwoord later aanpassen.' : 'Start with what you know today. You can edit your answer later.'}</p>
            {currentQ.prePopulated && <p className="cp-guided-prefilled"><Sparkles size={16} aria-hidden="true" />{t('assessment.shell.preFilled')}</p>}
            {hasBridgeContent && (
              <aside className="cp-guided-upstream-bridge" aria-label={nl ? 'Eerder vastgelegde invoer' : 'Upstream context bridge'}>
                {activeStaleInfo && (
                  <div className="cp-guided-stale-alert" data-testid="question-stale-banner" role="status">
                    <span>{nl ? activeStaleInfo.reason_nl : activeStaleInfo.reason_en}</span>
                    <button
                      type="button"
                      className="cp-guided-text-button"
                      data-testid="acknowledge-stale-question-btn"
                      onClick={handleAcknowledgeStale}
                    >
                      {nl ? 'Markeer als herzien' : 'Mark as reviewed'}
                    </button>
                  </div>
                )}
                {dependencyMeta.upstreamItems.length > 0 && (
                  <div className="cp-guided-upstream-list">
                    <p className="cp-guided-bridge-title">{nl ? 'Gebruikt jouw eerdere antwoorden' : 'Carried from your earlier answers'}</p>
                    <ul>
                      {dependencyMeta.upstreamItems.map(item => (
                        <li key={item.id}>
                          <span className="cp-guided-bridge-badge">{item.phaseCode}</span>
                          <span className="cp-guided-bridge-label">{item.label}:</span>{' '}
                          <span className="cp-guided-bridge-value">{item.value}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {dependencyMeta.computedFormulas?.length > 0 && (
                  <div data-testid="question-computed-formulas" className="space-y-1.5">
                    <p className="cp-guided-bridge-title flex items-center gap-1">
                      <Calculator size={13} aria-hidden="true" />
                      <span>{nl ? 'Live Berekende Formules uit Jouw Cijfers' : 'Live Derived Book Formulas'}</span>
                    </p>
                    <div className="cp-guided-formula-grid">
                      {dependencyMeta.computedFormulas.slice(0, 3).map(fx => (
                        <div key={fx.id} className="cp-guided-formula-card">
                          <div className="font-semibold">{nl ? fx.title_nl : fx.title_en}</div>
                          <div className="font-mono text-xs mt-0.5 text-teal-700 dark:text-teal-300">
                            {nl ? fx.result_display_nl : fx.result_display_en}
                          </div>
                          {(fx.recommendation_nl || fx.recommendation_en) && (
                            <div className="text-[11px] opacity-80 mt-0.5">
                              {nl ? fx.recommendation_nl : fx.recommendation_en}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                {dependencyMeta.quickPickOptions.length > 0 && (
                  <div className="cp-guided-quickpicks">
                    <p className="cp-guided-bridge-title">{nl ? 'Kies uit jouw gedefinieerde segmenten' : 'Quick-pick from your segments'}</p>
                    <div className="cp-guided-quickpick-row">
                      {dependencyMeta.quickPickOptions.map(opt => (
                        <button
                          key={opt.id}
                          type="button"
                          className="cp-guided-quickpick"
                          onClick={() => onResponse(currentSection, currentQ.id, opt.value)}
                        >
                          <Plus size={14} aria-hidden="true" />
                          <span>{opt.label}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {dependencyMeta.suggestedDraft && !isAssessmentQuestionComplete(currentQ, currentResponse) && (
                  <div className="cp-guided-draft-action">
                    <button
                      type="button"
                      className="cp-guided-text-button"
                      onClick={() => onResponse(currentSection, currentQ.id, dependencyMeta.suggestedDraft)}
                    >
                      <Sparkles size={14} aria-hidden="true" />
                      {nl ? 'Gebruik vorig antwoord als startconcept' : 'Use previous answer as starting draft'}
                    </button>
                  </div>
                )}
                {dependencyMeta.liveConversionMetric && (
                  <p className="cp-guided-conversion-metric" role="status">{dependencyMeta.liveConversionMetric}</p>
                )}
                {dependencyMeta.consistencyWarnings.map((warn, idx) => (
                  <div key={idx} className="cp-guided-consistency-alert" role="status">
                    <AlertCircle size={15} aria-hidden="true" />
                    <span>{warn}</span>
                  </div>
                ))}
                {dependencyMeta.matchedChapters?.length > 0 && (
                  <details className="cp-guided-knowledge-drawer" data-testid="question-knowledge-drawer">
                    <summary className="flex items-center gap-1.5">
                      <BookOpen size={14} aria-hidden="true" />
                      <span>
                        {nl
                          ? `Relevante Boekkennis: ${dependencyMeta.matchedChapters[0].title_nl}`
                          : `Book Playbook Match: ${dependencyMeta.matchedChapters[0].title_en}`}
                      </span>
                    </summary>
                    <div className="mt-2 space-y-2">
                      {dependencyMeta.matchedChapters[0].primary_procedure && (
                        <div>
                          <div className="font-semibold">
                            {nl
                              ? dependencyMeta.matchedChapters[0].primary_procedure.title_nl
                              : dependencyMeta.matchedChapters[0].primary_procedure.title_en}
                          </div>
                          <ol className="list-decimal pl-4 mt-1 space-y-0.5 text-[11px]">
                            {(nl
                              ? dependencyMeta.matchedChapters[0].primary_procedure.steps_nl
                              : dependencyMeta.matchedChapters[0].primary_procedure.steps_en
                            ).map(step => (
                              <li key={step}>{step.replace(/^\d+\.\s*/, '')}</li>
                            ))}
                          </ol>
                        </div>
                      )}
                      {dependencyMeta.matchedChapters[0].primary_matrix && (
                        <div className="overflow-x-auto">
                          <div className="font-semibold mb-1">
                            {nl
                              ? dependencyMeta.matchedChapters[0].primary_matrix.title_nl
                              : dependencyMeta.matchedChapters[0].primary_matrix.title_en}
                          </div>
                          <table className="w-full text-[11px] border-collapse">
                            <thead>
                              <tr>
                                {(nl
                                  ? dependencyMeta.matchedChapters[0].primary_matrix.columns_nl
                                  : dependencyMeta.matchedChapters[0].primary_matrix.columns_en
                                ).map(col => (
                                  <th key={col} className="text-left p-1 border-b border-slate-300 dark:border-slate-700">{col}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {((nl
                                ? dependencyMeta.matchedChapters[0].primary_matrix.rows_nl
                                : dependencyMeta.matchedChapters[0].primary_matrix.rows_en) || []
                              ).slice(0, 4).map((row, rIdx) => (
                                <tr key={rIdx}>
                                  {row.map((cell, cIdx) => (
                                    <td key={cIdx} className="p-1 border-b border-slate-200 dark:border-slate-800">{cell}</td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  </details>
                )}
              </aside>
            )}
            <div className="cp-guided-question-input" key={currentQ.id}>
              <QuestionInput question={displayQuestion} response={currentResponse} onResponse={answer => onResponse(currentSection, currentQ.id, answer)} />
              {(currentQ.type === 'textarea' || currentQ.type === 'text') && (
                <AnswerCoachPanel
                  phaseId={`phase_${phaseNumber}`}
                  questionId={currentQ.id}
                  questionText={displayQuestion.question}
                  value={currentResponse || ''}
                  disabled={isAdvancing}
                  onApply={nextText => onResponse(currentSection, currentQ.id, nextText)}
                />
              )}
            </div>
            {(displayQuestion.description || displayQuestion.helpText) && <details className="cp-guided-help" key={currentQ.id + '-help'}><summary><ChevronDown size={18} aria-hidden="true" />{nl ? 'Waarom vragen we dit?' : 'Why do we ask this?'}</summary><p>{displayQuestion.description || displayQuestion.helpText}</p>{displayQuestion.description && displayQuestion.helpText && displayQuestion.description !== displayQuestion.helpText && <p>{displayQuestion.helpText}</p>}</details>}
            <SmartQuestionNavigator
              items={questions.map((question, index) => ({
                id: question.id,
                index,
                title: assessmentQuestionPresentation(phaseNumber, question, locale).question,
                answered: isAssessmentQuestionComplete(question, sectionResponse[question.id]),
                locked: false,
                preview: summarizeAnswerPreview(sectionResponse[question.id], locale),
              }))}
              currentIndex={questionIndex}
              furthestIndex={currentFurthestIndex}
              disabled={isAdvancing}
              onSelectIndex={index => goToPosition({ sectionId: currentSection, index })}
            />
          </> : <p role="status">{nl ? 'Dit onderdeel is nog niet beschikbaar. Kies een onderdeel uit het overzicht.' : 'This section is not available yet. Choose a section from the overview.'}</p>}
        </div>
        <footer className="cp-guided-footer">
          <div className="cp-guided-save-area">
            <div className="cp-guided-save"><Cloud size={24} aria-hidden="true" /><div><strong>{nl ? 'Opslagstatus' : 'Save status'}</strong><SaveStatus saveState={saveState} onRetrySave={onRetrySave} /></div></div>
            {!canContinue && section && <p id={'phase-' + phaseNumber + '-advance-status'} className="cp-guided-blocked" role="status">{finalAction ? resultsBlockedMessage : t('assessment.shell.answerRequired')}</p>}
            {advanceError && <p role="alert" className="cp-guided-blocked">{advanceError}</p>}
          </div>
          <div className="cp-guided-navigation">
            <button className="cp-guided-button cp-guided-button-secondary" type="button" onClick={handlePrev} disabled={isFirstQ || isAdvancing}><ArrowLeft size={18} aria-hidden="true" />{t('common.previous')}</button>
            <button className="cp-guided-button cp-guided-button-primary" type="button" onClick={handleNext} disabled={!section || !canContinue || isAdvancing} aria-busy={isAdvancing} aria-describedby={!canContinue ? 'phase-' + phaseNumber + '-advance-status' : undefined}>{finalAction ? localizedNextLabel : isLastQuestion || isSkippedSection ? t('assessment.shell.nextSection') : t('assessment.shell.nextQuestion')}{isAdvancing ? <Loader2 size={18} className="animate-spin" aria-hidden="true" /> : <ArrowRight size={18} aria-hidden="true" />}</button>
          </div>
        </footer>
      </div>
    </section>
  )
}

export default AssessmentShell
