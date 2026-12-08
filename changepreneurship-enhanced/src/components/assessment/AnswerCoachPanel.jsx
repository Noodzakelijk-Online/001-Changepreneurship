import React, { useEffect, useRef, useState } from 'react'
import { Check, HelpCircle, Loader2, RotateCcw, Sparkles, Wand2 } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import apiService from '../../services/api.js'
import { evaluateLocalDraftClarity, hasMeaningfulDraft } from './answerCoachState.js'

export default function AnswerCoachPanel({
  phaseId = 'self_discovery',
  questionId,
  questionText = '',
  value = '',
  onApply,
  disabled = false,
}) {
  const { locale } = useI18n()
  const nl = locale === 'nl'
  const clarity = evaluateLocalDraftClarity(value, questionId, locale)

  const [clarifierOpen, setClarifierOpen] = useState(false)
  const [coachData, setCoachData] = useState(null)
  const [clarifierInputs, setClarifierInputs] = useState({})
  const [loadingMode, setLoadingMode] = useState(null)
  const [coachError, setCoachError] = useState(null)
  const [undoStack, setUndoStack] = useState([])
  const lastQidRef = useRef(questionId)

  useEffect(() => {
    if (lastQidRef.current !== questionId) {
      lastQidRef.current = questionId
      setClarifierOpen(false)
      setCoachData(null)
      setClarifierInputs({})
      setCoachError(null)
      setUndoStack([])
    }
  }, [questionId])

  const runCoach = async (mode, extraClarifiers = null) => {
    if (disabled || loadingMode) return
    setLoadingMode(mode)
    setCoachError(null)
    try {
      const res = await apiService.coachAssessmentAnswer({
        phase_id: phaseId,
        question_id: questionId,
        question_text: questionText,
        draft_text: String(value || ''),
        locale: nl ? 'nl' : 'en',
        mode,
        clarifier_answers: extraClarifiers || clarifierInputs,
      })
      if (!res?.success || !res.data) {
        setCoachError(
          res?.error || (
            nl
              ? 'De schrijfcoach is even niet bereikbaar. Je kunt je antwoord wel gewoon blijven typen.'
              : 'The answer coach could not respond right now. You can keep typing normally.'
          )
        )
        return
      }
      const payload = res.data
      setCoachData(payload)
      if (mode === 'clarify') setClarifierOpen(true)
    } catch {
      setCoachError(
        nl
          ? 'De schrijfcoach is even niet bereikbaar. Je kunt je antwoord wel gewoon blijven typen.'
          : 'The answer coach could not respond right now. You can keep typing normally.'
      )
    } finally {
      setLoadingMode(null)
    }
  }

  const handleToggleClarify = async () => {
    if (clarifierOpen) {
      setClarifierOpen(false)
      return
    }
    setClarifierOpen(true)
    if (!coachData) {
      await runCoach('analyze')
    }
  }

  const handleChipClick = (promptId, chipText) => {
    setClarifierInputs(prev => {
      const existing = String(prev[promptId] || '').trim()
      if (!existing) return { ...prev, [promptId]: chipText }
      if (existing.toLowerCase().includes(chipText.toLowerCase())) return prev
      return { ...prev, [promptId]: `${existing}, ${chipText}` }
    })
  }

  const handleUseSuggestion = suggestionText => {
    if (!onApply || !suggestionText) return
    setUndoStack(prev => [...prev, String(value || '')])
    onApply(suggestionText)
  }

  const handleUndo = () => {
    if (!onApply || undoStack.length === 0) return
    const previousText = undoStack[undoStack.length - 1]
    setUndoStack(prev => prev.slice(0, -1))
    onApply(previousText)
  }

  const prompts = coachData?.clarifier_prompts || []
  const suggestions = coachData?.suggestions || []
  const canPolish = hasMeaningfulDraft(value)

  return (
    <div className="cp-answer-coach" data-testid={`answer-coach-${questionId}`}>
      <div className="cp-answer-coach-bar">
        <div className="cp-answer-coach-status">
          <span className={`cp-coach-pill cp-coach-pill-${clarity.tone}`} data-testid="answer-coach-clarity-pill">
            <Sparkles size={12} aria-hidden="true" />
            <span>{clarity.label}</span>
          </span>
          <span className="cp-coach-hint">{clarity.hint}</span>
        </div>

        <div className="cp-answer-coach-actions">
          <button
            type="button"
            className="cp-coach-btn"
            data-testid="answer-coach-clarify-btn"
            disabled={disabled || Boolean(loadingMode)}
            onClick={handleToggleClarify}
          >
            {loadingMode === 'analyze'
              ? <Loader2 size={14} className="animate-spin" aria-hidden="true" />
              : <HelpCircle size={14} aria-hidden="true" />}
            <span>
              {clarifierOpen
                ? (nl ? 'Verberg hulpvragen' : 'Hide prompts')
                : (nl ? 'Ik loop vast — help me verduidelijken' : 'Help me clarify')}
            </span>
          </button>

          {canPolish && (
            <button
              type="button"
              className="cp-coach-btn cp-coach-btn-accent"
              data-testid="answer-coach-polish-btn"
              disabled={disabled || Boolean(loadingMode)}
              onClick={() => runCoach('polish')}
            >
              {loadingMode === 'polish'
                ? <Loader2 size={14} className="animate-spin" aria-hidden="true" />
                : <Wand2 size={14} aria-hidden="true" />}
              <span>{nl ? 'Maak antwoord duidelijker' : 'Sharpen my answer'}</span>
            </button>
          )}

          {undoStack.length > 0 && (
            <button
              type="button"
              className="cp-coach-btn"
              data-testid="answer-coach-undo-btn"
              disabled={disabled}
              onClick={handleUndo}
            >
              <RotateCcw size={13} aria-hidden="true" />
              <span>{nl ? 'Ongedaan maken' : 'Undo'}</span>
            </button>
          )}
        </div>
      </div>

      {coachError && (
        <p role="status" className="cp-coach-error">{coachError}</p>
      )}

      {clarifierOpen && (
        <div className="cp-coach-drawer" data-testid="answer-coach-clarifier-drawer">
          <p className="cp-coach-drawer-intro">
            {nl
              ? 'Beantwoord 1–3 korte steekwoorden (of klik een voorbeeld). De engine zet dit samen tot een helder voorstel voor jouw goedkeuring:'
              : 'Drop quick keywords into 1–3 short prompts (or tap a starter chip) and turn them into a clear draft you approve:'}
          </p>
          <div className="cp-coach-prompts-grid">
            {prompts.map(prompt => (
              <div key={prompt.id} className="cp-coach-prompt-card">
                <label htmlFor={`coach-${questionId}-${prompt.id}`}>
                  {nl ? prompt.label_nl : prompt.label_en}
                </label>
                <input
                  id={`coach-${questionId}-${prompt.id}`}
                  type="text"
                  className="cp-guided-input cp-coach-mini-input"
                  value={clarifierInputs[prompt.id] || ''}
                  placeholder={nl ? prompt.placeholder_nl : prompt.placeholder_en}
                  onChange={e => setClarifierInputs(prev => ({ ...prev, [prompt.id]: e.target.value }))}
                />
                <div className="cp-coach-chips">
                  {(nl ? prompt.example_chips_nl : prompt.example_chips_en).map(chip => (
                    <button
                      key={chip}
                      type="button"
                      className="cp-coach-chip"
                      onClick={() => handleChipClick(prompt.id, chip)}
                    >
                      + {chip}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <div className="cp-coach-drawer-footer">
            <button
              type="button"
              className="cp-guided-button cp-guided-button-primary cp-coach-synthesize-btn"
              data-testid="answer-coach-synthesize-btn"
              disabled={disabled || Boolean(loadingMode)}
              onClick={() => runCoach('clarify', clarifierInputs)}
            >
              {loadingMode === 'clarify'
                ? <Loader2 size={15} className="animate-spin" aria-hidden="true" />
                : <Sparkles size={15} aria-hidden="true" />}
              <span>{nl ? 'Stel helder antwoord samen' : 'Build clear answer'}</span>
            </button>
          </div>
        </div>
      )}

      {suggestions.length > 0 && (
        <div className="cp-coach-suggestions" data-testid="answer-coach-suggestions">
          <div className="cp-coach-suggestions-header">
            <strong>{nl ? 'Voorgestelde formuleringen' : 'Suggested formulations'}</strong>
            <small>
              {nl
                ? 'Wordt pas overgenomen als jij op Gebruik klikt — verzint nooit feiten.'
                : 'Applied only if you click Use — never invents evidence.'}
            </small>
          </div>
          {coachData?.missing_pieces?.length > 0 && (
            <ul className="cp-coach-missing-list">
              {coachData.missing_pieces.map(item => <li key={item}>{item}</li>)}
            </ul>
          )}
          <div className="cp-coach-suggestion-cards">
            {suggestions.map(sugg => (
              <div key={sugg.id} className="cp-coach-suggestion-card">
                <div className="cp-coach-suggestion-top">
                  <span className="cp-coach-suggestion-label">
                    {nl ? sugg.label_nl : sugg.label_en}
                  </span>
                  <button
                    type="button"
                    className="cp-coach-apply-btn"
                    data-testid={`answer-coach-apply-${sugg.id}`}
                    disabled={disabled}
                    onClick={() => handleUseSuggestion(sugg.text)}
                  >
                    <Check size={14} aria-hidden="true" />
                    <span>{nl ? 'Gebruik dit voorstel' : 'Use this suggestion'}</span>
                  </button>
                </div>
                <p className="cp-coach-suggestion-text">{sugg.text}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
