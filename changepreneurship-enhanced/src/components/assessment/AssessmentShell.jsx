/**
 * AssessmentShell — shared dark-theme layout for all 7 assessment stages.
 * Wraps any assessment with:
 *  - Top horizontal stage progress bars
 *  - One-question-at-a-time navigation within each section
 *  - Bottom nav bar (autosave indicator + Next button)
 *  - Dark design matching the landing page mockup
 *
 * Props:
 *  - phaseName       string    e.g. "Self Discovery Assessment"
 *  - phaseNumber     number    1-7
 *  - sections        array     [{ id, title, icon, questions[] }]
 *  - currentSection  string    currently active section id
 *  - onSectionChange fn(id)    called when user clicks a section tab
 *  - responses       object    { [sectionId]: { [questionId]: value } }
 *  - onResponse      fn(sectionId, questionId, answer)
 *  - sectionProgress object    { [sectionId]: 0-100 }
 *  - onNext          fn()      called on last question of last section
 *  - nextLabel       string    e.g. "Next Phase"
 *  - children        ReactNode optional extra content (e.g. results panel)
 */

import React, { useState, useEffect } from 'react'
import { AlertCircle, CheckCircle, ArrowRight, ArrowLeft, Info, Loader2, PenLine, Sparkles } from 'lucide-react'
import { Slider } from '@/components/ui/slider.jsx'
import { Textarea } from '@/components/ui/textarea.jsx'
import DragDropRanking from '@/components/ui/drag-drop-ranking.jsx'
import { useRetryCooldown } from '@/hooks/useRetryCooldown.js'
import { useI18n } from '../../contexts/I18nContext.jsx'
import {
  areRequiredAssessmentResponsesComplete,
  isAssessmentQuestionComplete,
  isAssessmentSaveBlocking,
} from './assessmentResponseCompletion.js'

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
          className={`w-full flex items-center gap-4 p-4 rounded-xl border text-left transition-all duration-150 ${
            selected
              ? 'border-cyan-500/60 bg-cyan-500/8 text-white shadow-sm shadow-cyan-500/10'
              : 'border-gray-800 bg-black/30 text-gray-400 hover:border-gray-700 hover:text-gray-300'
          }`}
        >
          <div className={`w-4 h-4 rounded-full flex-shrink-0 border-2 flex items-center justify-center transition-colors ${
            selected ? 'border-cyan-500 bg-cyan-500' : 'border-gray-600'
          }`}>
            {selected && <div className="w-1.5 h-1.5 rounded-full bg-white"></div>}
          </div>
          <div>
            <div className="text-sm font-medium leading-snug">{option.label}</div>
            {option.description && (
              <div className={`text-xs mt-0.5 ${selected ? 'text-cyan-300/70' : 'text-gray-600'}`}>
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
  const { t } = useI18n()
  const min = question.scaleRange?.min || 1
  const max = question.scaleRange?.max || 10
  const numValue = typeof response === 'number' ? response : parseInt(response) || min
  return (
    <div className="space-y-6">
      <div className="flex justify-between text-xs text-gray-500 uppercase tracking-wider">
        <span>{question.scaleLabels?.min || t('assessment.shell.low')}</span>
        <span>{question.scaleLabels?.max || t('assessment.shell.high')}</span>
      </div>
      <Slider
        key={`${question.id}-${numValue}`}
        value={[numValue]}
        onValueChange={(value) => onResponse(value[0])}
        min={min} max={max} step={1}
        aria-label={`${question.question} (${min} to ${max})`}
        className="w-full [&_.slider-track]:bg-gray-800 [&_.slider-range]:bg-gradient-to-r [&_.slider-range]:from-cyan-500 [&_.slider-range]:to-purple-500"
      />
      <div className="flex items-center justify-center">
        <div className="px-4 py-1.5 rounded-full bg-gray-900 border border-gray-800 text-sm font-semibold text-white">
          {numValue} / {max}
        </div>
      </div>
    </div>
  )
}

const TextareaInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  return (
    <Textarea
      key={`${question.id}-textarea`}
      value={response || ''}
      onChange={(e) => onResponse(e.target.value)}
      placeholder={question.placeholder || t('assessment.shell.enterResponse')}
      rows={5}
      className="w-full bg-black/50 border-gray-800 rounded-xl text-white placeholder-gray-600 focus:border-cyan-500/60 focus:ring-1 focus:ring-cyan-500/30 resize-none"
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
  const min = question.scaleRange?.min || 1
  const max = question.scaleRange?.max || 10
  const value = response || {}
  return (
    <div className="space-y-6">
      {question.areas.map((area) => (
        <div key={area}>
          <div className="flex justify-between items-center mb-2">
            <span className="text-sm font-medium text-gray-300">{area}</span>
            <span className="text-xs text-gray-500">{value[area] ?? min}/{max}</span>
          </div>
          <Slider
            value={[value[area] ?? min]}
            onValueChange={(v) => onResponse({ ...value, [area]: v[0] })}
            min={min} max={max} step={1}
            aria-label={`${question.question}: ${area} (${min} to ${max})`}
            className="w-full"
          />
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
          className={`w-full flex items-center gap-4 p-4 rounded-xl border text-left transition-all duration-150 ${
            selected
              ? 'border-cyan-500/60 bg-cyan-500/8 text-white'
              : 'border-gray-800 bg-black/30 text-gray-400 hover:border-gray-700 hover:text-gray-300'
          }`}
        >
          <div className={`w-4 h-4 rounded-full flex-shrink-0 border-2 flex items-center justify-center ${
            selected ? 'border-cyan-500 bg-cyan-500' : 'border-gray-600'
          }`}>
            {selected && <div className="w-1.5 h-1.5 rounded-full bg-white"></div>}
          </div>
          <span className="text-sm font-medium">{label}</span>
        </button>
      )
    })}
  </div>
)

const RankingInput = ({ question, response, onResponse }) => (
  <DragDropRanking
    options={question.options}
    value={response || []}
    onChange={onResponse}
    maxRankings={question.maxRankings}
  />
)

// Single-line text input — for type: 'text'
const TextInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  return (
    <input
      type="text"
      value={response || ''}
      onChange={(e) => onResponse(e.target.value)}
      placeholder={question.placeholder || t('assessment.shell.typeAnswer')}
      className="w-full bg-black/50 border border-gray-800 rounded-xl px-4 py-3 text-white placeholder-gray-600 focus:border-cyan-500/60 focus:ring-1 focus:ring-cyan-500/30 outline-none text-sm"
    />
  )
}

// Matrix input — rows × columns, each cell rated 1–5
// question.rows = [{id, label}], question.columns = [{id, label}]
// response = { [rowId]: { [colId]: number } }
const MatrixInput = ({ question, response, onResponse }) => {
  const { t } = useI18n()
  const value = response || {}
  const setValue = (rowId, colId, num) => {
    onResponse({ ...value, [rowId]: { ...(value[rowId] || {}), [colId]: num } })
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr>
            <th scope="col" className="text-left py-2 pr-4 text-xs text-gray-500 font-medium min-w-[160px]"></th>
            {question.columns.map((col) => (
              <th scope="col" key={col.id} className="text-center py-2 px-2 text-xs text-gray-400 font-medium whitespace-nowrap">
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {question.rows.map((row, ri) => (
            <tr key={row.id} className={ri % 2 === 0 ? 'bg-white/[0.02]' : ''}>
              <th scope="row" className="py-3 pr-4 text-left text-xs text-gray-300 font-medium">{row.label}</th>
              {question.columns.map((col) => {
                const current = value[row.id]?.[col.id]
                return (
                  <td key={col.id} className="py-3 px-2 text-center">
                    <div className="flex items-center justify-center gap-1">
                      {[1, 2, 3, 4, 5].map((n) => (
                        <button
                          key={n}
                          type="button"
                          onClick={() => setValue(row.id, col.id, n)}
                          aria-label={`${row.label}, ${col.label}: ${n} of 5`}
                          aria-pressed={current === n}
                          className={`w-7 h-7 rounded-lg text-xs font-semibold transition-all ${
                            current === n
                              ? 'bg-cyan-500 text-white shadow-sm shadow-cyan-500/40'
                              : 'bg-gray-800 text-gray-500 hover:bg-gray-700 hover:text-gray-300'
                          }`}
                        >
                          {n}
                        </button>
                      ))}
                    </div>
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-gray-600 mt-3">{t('assessment.shell.scaleHelp')}</p>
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
            <span className="text-sm font-semibold text-gray-200">{cat.label}</span>
            {cat.description && (
              <span className="block text-xs text-gray-500 mt-0.5">{cat.description}</span>
            )}
          </div>
          <Textarea
            value={value[cat.id] || ''}
            onChange={(e) => onResponse({ ...value, [cat.id]: e.target.value })}
            placeholder={cat.placeholder || t('assessment.shell.enterDetails')}
            rows={2}
            className="w-full bg-black/50 border-gray-800 rounded-xl text-white placeholder-gray-600 focus:border-cyan-500/60 focus:ring-1 focus:ring-cyan-500/30 resize-none text-sm"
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
        <div key={i} className="bg-gray-900/60 border border-gray-800 rounded-xl p-4 space-y-2.5">
          <div className="flex items-center gap-2 mb-1">
            <div className="w-6 h-6 rounded-lg bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-xs font-bold text-cyan-400">
              {i + 1}
            </div>
            <span className="text-xs uppercase tracking-wide text-gray-500 font-medium">{label} {i + 1}</span>
          </div>
          <input
            type="text"
            value={entry.title || ''}
            onChange={(e) => updateEntry(i, 'title', e.target.value)}
            placeholder={t(isSegments ? 'assessment.shell.segmentName' : 'assessment.shell.competitorName')}
            className="w-full bg-black/50 border border-gray-800 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:border-cyan-500/60 outline-none"
          />
          <Textarea
            value={entry.description || ''}
            onChange={(e) => updateEntry(i, 'description', e.target.value)}
            placeholder={isSegments
              ? t('assessment.shell.segmentDescription')
              : t('assessment.shell.competitorDescription')}
            rows={2}
            className="w-full bg-black/50 border-gray-800 rounded-xl text-white placeholder-gray-600 focus:border-cyan-500/60 focus:ring-1 focus:ring-cyan-500/30 resize-none text-sm"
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
      return <p className="text-gray-500 text-sm">{t('assessment.shell.unsupportedType', { type: question.type })}</p>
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
        <div className="flex min-w-0 flex-col items-start gap-1.5 text-xs text-amber-300">
          <span role="status" aria-live="polite" aria-atomic="true" className="sr-only">
            {t(coolingDown
              ? 'assessment.save.rateLimited'
              : 'assessment.save.rateLimitReady')}
          </span>
          <span aria-hidden="true" className="flex min-w-0 items-center gap-2">
            <AlertCircle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
            {t(coolingDown
              ? 'assessment.save.rateLimited'
              : 'assessment.save.rateLimitReady')}
          </span>
          {coolingDown && (
            <span className="text-amber-200/80">
              {t('assessment.save.rateLimitNoManualAction')}
            </span>
          )}
          <button
            type="button"
            onClick={onRetrySave}
            disabled={coolingDown}
            aria-label={coolingDown ? t('assessment.save.rateLimited') : undefined}
            className="font-medium text-amber-200 underline underline-offset-2 hover:text-white disabled:cursor-not-allowed disabled:no-underline disabled:opacity-60"
          >
            {coolingDown
              ? t('assessment.save.retryIn', { seconds: cooldownSeconds })
              : t('assessment.save.retry')}
          </button>
        </div>
      )
    }
    return (
      <div role="status" aria-live="polite" className="flex min-w-0 flex-wrap items-center gap-2 text-xs text-amber-300">
        <AlertCircle className="h-3.5 w-3.5 text-amber-400" />
        <span>{t('assessment.save.error')}</span>
        <button type="button" onClick={onRetrySave} className="font-medium text-amber-200 underline underline-offset-2 hover:text-white">
          {t('assessment.save.retry')}
        </button>
      </div>
    )
  }
  if (status === 'saving') {
    return <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-cyan-300"><Loader2 className="h-3.5 w-3.5 animate-spin" />{t('assessment.save.saving')}</div>
  }
  if (status === 'saved') {
    return <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-emerald-400"><CheckCircle className="h-3.5 w-3.5" />{t('assessment.save.saved')}</div>
  }
  if (status === 'local') {
    return <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-gray-400"><AlertCircle className="h-3.5 w-3.5" />{t('assessment.save.local')}</div>
  }
  return <div className="text-xs text-gray-600">{t('assessment.save.idle')}</div>
}

// ─── Main Shell ───────────────────────────────────────────────────────────────

const AssessmentShell = ({
  phaseName,
  phaseNumber,
  sections,
  currentSection,
  onSectionChange,
  responses,
  onResponse,
  saveState,
  onRetrySave,
  sectionProgress,
  onNext,
  nextLabel = 'Next Phase',
  canAdvance = true,
  advanceBlockedMessage = null,
  requireCompleteResponses = false,
  children,
  isCompletedPhase = false,
  skippedQuestions = [],    // A-3: array of question IDs to skip
  headerExtra = null,       // A-2: e.g. ProfileDetectionBadge
  processedSections = null, // A-4: pre-processed sections with reordered + pre-populated questions
}) => {
  const { t } = useI18n()
  const [questionIndex, setQuestionIndex] = useState(0)
  const [prePopApplied, setPrePopApplied] = useState({})
  const [isAdvancing, setIsAdvancing] = useState(false)

  // Reset question index when section changes
  useEffect(() => {
    setQuestionIndex(0)
  }, [currentSection])

  // Use processedSections if provided (A-4), else fall back to raw sections with skip filter (A-3)
  const effectiveSections = processedSections || sections

  const section = effectiveSections.find(s => s.id === currentSection)
  // A-3: filter out skipped questions (no-op if processedSections already handles this)
  const questions = (section?.questions || []).filter(q => !skippedQuestions.includes(q.id))
  const isResultsSection = !questions.length && !(section?.questions?.length)
  const isSkippedSection = !questions.length && Boolean(section?.questions?.length)
  const currentQ = questions[questionIndex]
  const sectionResponse = responses[currentSection] || {}
  const currentResponse = currentQ ? sectionResponse[currentQ.id] : undefined
  const hasResponse = isAssessmentQuestionComplete(currentQ, currentResponse)
  const currentQuestionCanAdvance = isSkippedSection
    || currentQ?.required === false
    || hasResponse
  const requiredResponsesComplete = !requireCompleteResponses
    || areRequiredAssessmentResponsesComplete({
      sections: effectiveSections,
      responses,
      skippedQuestions,
    })
  const saveBlocksCompletion = requireCompleteResponses
    && isAssessmentSaveBlocking(saveState)
  const resultsCanAdvance = canAdvance
    && requiredResponsesComplete
    && !saveBlocksCompletion
  const totalSections = effectiveSections.filter(s => s.questions?.length > 0).length
  const sectionIdx = effectiveSections.findIndex(s => s.id === currentSection)

  // A-5: auto-apply pre-populated values once per question
  useEffect(() => {
    if (!currentQ || !currentQ.prePopulated) return
    const key = `${currentSection}.${currentQ.id}`
    if (prePopApplied[key]) return
    const existing = sectionResponse[currentQ.id]
    if (existing !== undefined && existing !== '' && !(Array.isArray(existing) && !existing.length)) return
    setPrePopApplied(prev => ({ ...prev, [key]: true }))
    onResponse(currentSection, currentQ.id, currentQ.prePopulated)
  }, [currentQ, currentSection]) // eslint-disable-line react-hooks/exhaustive-deps

  const isLastQuestion = questionIndex === questions.length - 1
  const isLastSection = sectionIdx === effectiveSections.length - 1 || (sectionIdx === effectiveSections.length - 2 && isResultsSection)

  const handleNext = () => {
    if (isSkippedSection) {
      const nextSectionIdx = sectionIdx + 1
      if (nextSectionIdx < effectiveSections.length) {
        onSectionChange(effectiveSections[nextSectionIdx].id)
      } else {
        onNext?.()
      }
      return
    }
    if (!isResultsSection && !currentQuestionCanAdvance) return
    if (!isResultsSection && !isLastQuestion) {
      setQuestionIndex(i => i + 1)
    } else {
      // Move to next section or fire onNext
      const nextSectionIdx = sectionIdx + 1
      if (nextSectionIdx < effectiveSections.length) {
        onSectionChange(effectiveSections[nextSectionIdx].id)
      } else {
        onNext?.()
      }
    }
  }

  const handlePrev = () => {
    if (questionIndex > 0) {
      setQuestionIndex(i => i - 1)
    } else {
      const prevSectionIdx = sectionIdx - 1
      if (prevSectionIdx >= 0) {
        const prevSection = effectiveSections[prevSectionIdx]
        onSectionChange(prevSection.id)
        const prevQCount = prevSection.questions?.length || 0
        setQuestionIndex(Math.max(0, prevQCount - 1))
      }
    }
  }

  const handleResultsAdvance = async () => {
    if (!resultsCanAdvance || isAdvancing) return
    setIsAdvancing(true)
    try {
      await onNext?.()
    } finally {
      setIsAdvancing(false)
    }
  }

  const isFirstQ = questionIndex === 0 && sectionIdx === 0
  const resultsBlockedMessage = !canAdvance
    ? (advanceBlockedMessage || t('assessment.shell.resultRequired'))
    : !requiredResponsesComplete
      ? t('assessment.shell.completeRequiredResponses')
      : saveState?.status === 'error'
        ? t('assessment.save.error')
        : t('assessment.save.saving')
  const localizedPhaseName = {
    'Idea Discovery': t('assessment.phase.ideaDiscovery.title'),
    'Market Research': t('assessment.phase.marketResearch.title'),
    'Business Pillars': t('assessment.phase.businessPillars.title'),
    'Product Concept Testing': t('assessment.phase.productConcept.title'),
    'Business Development': t('assessment.phase.businessDevelopment.title'),
    'Business Prototype Testing': t('assessment.phase.prototypeTesting.title'),
  }[phaseName] || phaseName
  const localizedNextLabel = {
    'Next Phase': t('assessment.shell.nextPhase'),
    'Next Phase: Market Research': t('assessment.shell.nextMarketResearch'),
    'Next Phase: Business Pillars': t('assessment.shell.nextBusinessPillars'),
    'Next Phase: Product Concept Testing': t('assessment.shell.nextProductConcept'),
    'Next Phase: Business Development': t('assessment.shell.nextBusinessDevelopment'),
    'Next Phase: Business Prototype Testing': t('assessment.shell.nextPrototypeTesting'),
    'Complete Assessment': t('assessment.shell.completeAssessment'),
  }[nextLabel] || nextLabel

  return (
    <div className="min-h-screen bg-gray-950 text-white flex flex-col">

      {/* ── Completed-phase review banner ── */}
      {isCompletedPhase && (
        <div className="flex items-center gap-3 px-5 py-2.5 bg-emerald-950/60 border-b border-emerald-500/20">
          <PenLine className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
          <p className="text-xs text-emerald-300 flex-1">
            <strong>{t('assessment.shell.reviewMode')}</strong> — {t('assessment.shell.reviewDescription')}
          </p>
          <Info className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
        </div>
      )}

      {/* ── Header extra (e.g. profile detection badge) ── */}
      {headerExtra && (
        <div className="px-5 py-2 border-b border-gray-800/60 flex items-center gap-3">
          {headerExtra}
        </div>
      )}

      {/* ── Section sub-track ── */}
      <div className="bg-black/40 border-b border-gray-800/50 px-4 py-0">
        <div className="max-w-5xl mx-auto flex items-stretch overflow-x-auto">
          {effectiveSections.filter(s => s.questions?.length > 0).map((s) => {
            const isActive = s.id === currentSection
            const progress = sectionProgress[s.id] || 0
            const isComplete = progress >= 100
            const sQCount = s.questions?.length || 0

            return (
              <button
                key={s.id}
                type="button"
                onClick={() => onSectionChange(s.id)}
                className={`group relative flex flex-col items-start flex-shrink-0 px-3 pt-3 pb-0 transition-all ${
                  isActive ? 'opacity-100' : 'opacity-60 hover:opacity-90'
                }`}
                style={{ minWidth: 72 }}
              >
                {/* Section label + check */}
                <div className="flex items-center gap-1.5 mb-2">
                  {isComplete ? (
                    <CheckCircle className="h-3 w-3 text-emerald-400 flex-shrink-0" />
                  ) : (
                    <div className={`h-2 w-2 rounded-full flex-shrink-0 transition-colors ${
                      isActive ? 'bg-cyan-500' : 'bg-gray-700'
                    }`} />
                  )}
                  <span className={`text-[10px] font-medium whitespace-nowrap transition-colors leading-tight ${
                    isComplete ? 'text-emerald-400/70' :
                    isActive ? 'text-cyan-400' :
                    'text-gray-600 group-hover:text-gray-400'
                  }`}>
                    {s.title}
                  </span>
                </div>

                {/* Question dots */}
                <div className="flex items-center gap-0.5 mb-2.5">
                  {Array.from({ length: sQCount }).map((_, qi) => {
                    const qId = s.questions[qi]?.id
                    const isAnswered = qId !== undefined &&
                      (responses[s.id] || {})[qId] !== undefined &&
                      (responses[s.id] || {})[qId] !== '' &&
                      !(Array.isArray((responses[s.id] || {})[qId]) && (responses[s.id] || {})[qId].length === 0)
                    const isCurrent = isActive && qi === questionIndex
                    return (
                      <div
                        key={qi}
                        className={`rounded-full transition-all duration-200 ${
                          isCurrent
                            ? 'w-3 h-3 bg-cyan-500 shadow-sm shadow-cyan-500/60 ring-2 ring-cyan-500/25'
                            : isAnswered
                            ? 'w-2 h-2 bg-emerald-500/80'
                            : 'w-1.5 h-1.5 bg-gray-700'
                        }`}
                      />
                    )
                  })}
                </div>

                {/* Bottom fill bar (active = fill to current Q; complete = full; else = by progress) */}
                <div className="w-full h-0.5 rounded-t-full overflow-hidden bg-gray-800/50">
                  <div
                    className={`h-full rounded-t-full transition-all duration-400 ${
                      isComplete ? 'bg-emerald-500/60' :
                      isActive ? 'bg-gradient-to-r from-cyan-500 to-cyan-400' :
                      'bg-transparent'
                    }`}
                    style={{
                      width: isComplete
                        ? '100%'
                        : isActive
                        ? `${Math.max(4, ((questionIndex + 1) / Math.max(sQCount, 1)) * 100)}%`
                        : `${progress}%`
                    }}
                  />
                </div>
              </button>
            )
          })}
        </div>
      </div>

      {/* ── Content ── */}
      <div className="flex-1 flex flex-col max-w-3xl mx-auto w-full px-6 py-10">
        {isResultsSection ? (
          // Results / completion panel
          <div className="flex-1 flex flex-col">
            {children ? (
              <div className="flex-1">{children}</div>
            ) : (
              // No custom results — show phase-complete summary
              <div className="flex-1 flex flex-col items-center justify-center gap-6 py-16">
                <div className="w-16 h-16 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-center">
                  <CheckCircle className="h-8 w-8 text-emerald-400" />
                </div>
                <div className="text-center">
                  <h2 className="text-xl font-bold text-white mb-2">{t('assessment.shell.phaseComplete', { phase: phaseNumber })}</h2>
                  <p className="text-gray-500 text-sm max-w-xs">
                    {t(totalSections === 1 ? 'assessment.shell.summaryOne' : 'assessment.shell.summaryMany', {
                      count: totalSections,
                      phase: localizedPhaseName,
                      saveSuffix: saveState?.status === 'saved' ? t('assessment.shell.savedSuffix') : '',
                    })}
                  </p>
                </div>
                <div className="flex flex-wrap gap-3 justify-center">
                  {effectiveSections.filter(s => s.questions?.length > 0).map(s => (
                    <div key={s.id} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/5 border border-emerald-500/15 text-emerald-400 text-xs font-medium">
                      <CheckCircle className="h-3 w-3" />
                      {s.title}
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div className="mt-8 flex flex-col gap-3 pb-4 sm:flex-row sm:items-center sm:justify-end">
              <div className="space-y-2 sm:mr-auto">
                <SaveStatus saveState={saveState} onRetrySave={onRetrySave} />
                {!resultsCanAdvance && (
                  <p
                    id={`phase-${phaseNumber}-advance-status`}
                    role="status"
                    className="max-w-sm text-xs text-amber-300"
                  >
                    {resultsBlockedMessage}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={handleResultsAdvance}
                disabled={!resultsCanAdvance || isAdvancing}
                aria-busy={isAdvancing}
                aria-describedby={!resultsCanAdvance ? `phase-${phaseNumber}-advance-status` : undefined}
                className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-500 px-8 py-3 font-semibold text-white shadow-lg shadow-cyan-500/20 transition-all hover:from-cyan-400 hover:to-purple-400 disabled:cursor-not-allowed disabled:from-gray-800 disabled:to-gray-800 disabled:text-gray-500 disabled:shadow-none"
              >
                {localizedNextLabel}
                {isAdvancing
                  ? <Loader2 className="h-4 w-4 animate-spin" />
                  : <ArrowRight className="h-4 w-4" />}
              </button>
            </div>
          </div>
        ) : isSkippedSection ? (
          <div className="flex flex-1 flex-col">
            <div className="flex flex-1 flex-col items-center justify-center gap-4 py-16 text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-indigo-500/25 bg-indigo-500/10">
                <Info className="h-7 w-7 text-indigo-300" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-white">
                  {t('assessment.shell.skippedSectionTitle')}
                </h2>
                <p className="mt-2 max-w-md text-sm text-gray-400">
                  {t('assessment.shell.skippedSectionBody')}
                </p>
              </div>
            </div>
            <div className="mt-10 flex items-center justify-between border-t border-gray-800/50 pt-6">
              <button
                type="button"
                onClick={handlePrev}
                disabled={isFirstQ}
                className="flex items-center gap-2 text-sm text-gray-500 transition-colors hover:text-gray-300 disabled:cursor-not-allowed disabled:opacity-30"
              >
                <ArrowLeft className="h-4 w-4" />
                {t('common.previous')}
              </button>
              <button
                type="button"
                onClick={handleNext}
                className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-500 px-6 py-2.5 text-sm font-semibold text-white shadow-lg shadow-cyan-500/20 transition-all hover:from-cyan-400 hover:to-purple-400"
              >
                {sectionIdx < effectiveSections.length - 1
                  ? t('assessment.shell.nextSection')
                  : localizedNextLabel}
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        ) : currentQ ? (
          <>
            {/* ── Question progress rail ── */}
            <div className="mb-10">
              {/* Stage badge row */}
              <div className="flex items-center gap-3 mb-5">
                <div className="px-3 py-1 rounded-lg bg-cyan-500/10 border border-cyan-500/25 text-cyan-400 text-xs uppercase tracking-wide font-semibold">
                  {t('assessment.shell.stage', { phase: phaseNumber, name: localizedPhaseName })}
                </div>
                <span className="text-gray-600 text-xs">
                  {questionIndex + 1} / {questions.length}
                </span>
                {skippedQuestions.length > 0 && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-400">
                    {t('assessment.shell.skipped', { count: skippedQuestions.length })}
                  </span>
                )}
                <div className="flex-1 h-px bg-gray-800/60" />
                <span className="text-xs text-gray-600">
                  {t('assessment.shell.percentComplete', { percent: Math.round(((questionIndex + (hasResponse ? 1 : 0)) / questions.length) * 100) })}
                </span>
              </div>

              {/* Connected node rail */}
              <div className="relative flex items-center">
                {/* Background track line */}
                <div className="absolute left-0 right-0 top-1/2 -translate-y-1/2 h-px bg-gray-800 z-0" />

                {/* Filled progress line */}
                <div
                  className="absolute left-0 top-1/2 -translate-y-1/2 h-px bg-gradient-to-r from-emerald-500/70 to-cyan-500 z-0 transition-all duration-500"
                  style={{
                    width: questions.length > 1
                      ? `${(questionIndex / (questions.length - 1)) * 100}%`
                      : '0%'
                  }}
                />

                {/* Nodes */}
                <div className="relative z-10 flex items-center justify-between w-full">
                  {questions.map((q, qi) => {
                    const qResp = sectionResponse[q.id]
                    const isAnswered = qResp !== undefined && qResp !== '' &&
                      !(Array.isArray(qResp) && qResp.length === 0)
                    const isCurrent = qi === questionIndex

                    return (
                      <button
                        key={q.id}
                        type="button"
                        onClick={() => setQuestionIndex(qi)}
                        title={t('assessment.shell.questionNumber', { number: qi + 1 })}
                        className="flex flex-col items-center gap-1.5 group"
                      >
                        {/* Node circle */}
                        <div className={`relative flex items-center justify-center rounded-full transition-all duration-200 ${
                          isCurrent
                            ? 'w-9 h-9 bg-gradient-to-br from-cyan-500 to-purple-500 shadow-lg shadow-cyan-500/40 ring-4 ring-cyan-500/20'
                            : isAnswered
                            ? 'w-7 h-7 bg-emerald-500/20 border-2 border-emerald-500/60 hover:border-emerald-400'
                            : 'w-7 h-7 bg-gray-900 border-2 border-gray-700 hover:border-gray-500'
                        }`}>
                          {isAnswered && !isCurrent ? (
                            <CheckCircle className="h-3.5 w-3.5 text-emerald-400" />
                          ) : (
                            <span className={`text-xs font-bold ${isCurrent ? 'text-white' : 'text-gray-500 group-hover:text-gray-300'}`}>
                              {qi + 1}
                            </span>
                          )}
                        </div>
                      </button>
                    )
                  })}
                </div>
              </div>
            </div>

            {/* Question */}
            <div className="flex-1">
              <h2 className="text-2xl font-bold text-white mb-2 leading-snug">
                {currentQ.question}
              </h2>
              {currentQ.prePopulated && (
                <div className="flex items-center gap-1.5 mb-2 text-[11px] text-indigo-400/80">
                  <Sparkles className="h-3 w-3" />
                  <span>{t('assessment.shell.preFilled')}</span>
                </div>
              )}
              {(currentQ.description || currentQ.helpText) && (
                <p className="text-gray-500 text-sm mb-8">
                  {currentQ.description || currentQ.helpText}
                </p>
              )}
              {!currentQ.description && !currentQ.helpText && !currentQ.prePopulated && (
                <div className="mb-8" />
              )}
              {currentQ.prePopulated && !currentQ.description && !currentQ.helpText && (
                <div className="mb-6" />
              )}

              <QuestionInput
                question={currentQ}
                response={currentResponse}
                onResponse={(answer) => onResponse(currentSection, currentQ.id, answer)}
              />
            </div>

            {/* Bottom nav */}
            <div className="mt-10 flex flex-col gap-3 border-t border-gray-800/50 pt-6 sm:flex-row sm:items-center sm:justify-between">
              <button
                type="button"
                onClick={handlePrev}
                disabled={isFirstQ}
                className="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-300 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
              >
                <ArrowLeft className="h-4 w-4" />
                {t('common.previous')}
              </button>

              <div className="min-w-0 space-y-2">
                <SaveStatus saveState={saveState} onRetrySave={onRetrySave} />
                {!currentQuestionCanAdvance && (
                  <p
                    id={`phase-${phaseNumber}-question-required`}
                    role="status"
                    className="text-xs text-amber-300"
                  >
                    {t('assessment.shell.answerRequired')}
                  </p>
                )}
              </div>

              <button
                type="button"
                onClick={handleNext}
                disabled={!currentQuestionCanAdvance}
                aria-describedby={!currentQuestionCanAdvance ? `phase-${phaseNumber}-question-required` : undefined}
                className={`flex items-center gap-2 px-6 py-2.5 rounded-xl font-semibold text-sm transition-all shadow-lg ${
                  currentQuestionCanAdvance
                    ? 'bg-gradient-to-r from-cyan-500 to-purple-500 hover:from-cyan-400 hover:to-purple-400 text-white shadow-cyan-500/20'
                    : 'bg-gray-800 text-gray-500 cursor-not-allowed shadow-none'
                }`}
              >
                {isLastQuestion && isLastSection ? localizedNextLabel : isLastQuestion ? t('assessment.shell.nextSection') : t('assessment.shell.nextQuestion')}
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </>
        ) : null}
      </div>
    </div>
  )
}

export default AssessmentShell
