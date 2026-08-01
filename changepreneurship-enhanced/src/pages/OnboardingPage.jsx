/**
 * OnboardingPage — First-session guided experience for new users.
 *
 * CEO doc Section 3.1: "The first user experience must create real clarity
 * and one concrete next action."
 *
 * Flow:
 *   Step 1 — Welcome: Promise + Warning (filter out wrong-fit users)
 *   Step 2 — Starting point: "Where are you?" routing question
 *   Step 3 — AI co-founder intro + 5 foundation questions
 *   Step 4 — Readiness snapshot: stage, main risk, next step, initial cautions
 *
 * Completion stored in localStorage (cp_onboarding_v1_done).
 * After completion → /dashboard
 */
import React, { useState } from 'react';
import { useNavigate } from 'react-router';
import {
  ArrowRight, AlertTriangle, CheckCircle2, Brain,
  Lightbulb, TrendingUp, Users, DollarSign, Clock,
  Target, Shield, Rocket, ChevronRight,
} from 'lucide-react';
import { useAssessment } from '../contexts/AssessmentContext.jsx';
import { useI18n } from '../contexts/I18nContext.jsx';
import apiService from '../services/api.js';
import { evaluateFoundationAnswers } from './onboardingClassification.js';

// ─── Constants ───────────────────────────────────────────────────────────────

const ONBOARDING_KEY = 'cp_onboarding_v1_done';

const STARTING_POINTS = [
  { id: 'vague_idea',            icon: Lightbulb,  labelKey: 'onboarding.starting.vagueIdea.label', descKey: 'onboarding.starting.vagueIdea.desc', targetSlug: 'self-discovery-assessment' },
  { id: 'clear_idea',            icon: Target,     labelKey: 'onboarding.starting.clearIdea.label', descKey: 'onboarding.starting.clearIdea.desc', targetSlug: 'idea-discovery-assessment' },
  { id: 'side_hustle',           icon: TrendingUp, labelKey: 'onboarding.starting.sideHustle.label', descKey: 'onboarding.starting.sideHustle.desc', targetSlug: 'market-research' },
  { id: 'no_idea',               icon: Brain,      labelKey: 'onboarding.starting.noIdea.label', descKey: 'onboarding.starting.noIdea.desc', targetSlug: 'self-discovery-assessment' },
  { id: 'impact',                icon: Users,      labelKey: 'onboarding.starting.impact.label', descKey: 'onboarding.starting.impact.desc', targetSlug: 'self-discovery-assessment' },
  { id: 'returning',             icon: Shield,     labelKey: 'onboarding.starting.returning.label', descKey: 'onboarding.starting.returning.desc', targetSlug: 'self-discovery-assessment' },
  // P5-3: additional starting points
  { id: 'team_venture',          icon: Users,      labelKey: 'onboarding.starting.team.label', descKey: 'onboarding.starting.team.desc', targetSlug: 'self-discovery-assessment' },
  { id: 'regulated_high_risk',   icon: Shield,     labelKey: 'onboarding.starting.regulated.label', descKey: 'onboarding.starting.regulated.desc', targetSlug: 'self-discovery-assessment' },
  { id: 'restart_after_failure', icon: Rocket,     labelKey: 'onboarding.starting.restart.label', descKey: 'onboarding.starting.restart.desc', targetSlug: 'self-discovery-assessment' },
];

const FOUNDATION_QUESTIONS = [
  {
    id: 'q_problem',
    questionKey: 'onboarding.question.problem.question', placeholderKey: 'onboarding.question.problem.placeholder', hintKey: 'onboarding.question.problem.hint',
  },
  {
    id: 'q_who',
    questionKey: 'onboarding.question.who.question', placeholderKey: 'onboarding.question.who.placeholder', hintKey: 'onboarding.question.who.hint',
  },
  {
    id: 'q_evidence',
    type: 'select',
    questionKey: 'onboarding.question.evidence.question', hintKey: 'onboarding.question.evidence.hint',
    options: [
      { value: 'none', labelKey: 'onboarding.question.evidence.option.none' },
      { value: 'personalExperience', labelKey: 'onboarding.question.evidence.option.personal' },
      { value: 'customerConversations', labelKey: 'onboarding.question.evidence.option.conversations' },
      { value: 'validated', labelKey: 'onboarding.question.evidence.option.validated' },
    ],
  },
  {
    id: 'q_runway',
    type: 'select',
    questionKey: 'onboarding.question.runway.question', hintKey: 'onboarding.question.runway.hint',
    options: [
      { value: 'none', labelKey: 'onboarding.question.runway.option.none' },
      { value: 'underThreeMonths', labelKey: 'onboarding.question.runway.option.underThree' },
      { value: 'threeToSixMonths', labelKey: 'onboarding.question.runway.option.threeToSix' },
      { value: 'sixPlusMonths', labelKey: 'onboarding.question.runway.option.sixPlus' },
    ],
  },
  {
    id: 'q_time',
    type: 'select',
    questionKey: 'onboarding.question.time.question', hintKey: 'onboarding.question.time.hint',
    options: [
      { value: 'none', labelKey: 'onboarding.question.time.option.none' },
      { value: 'underFiveHours', labelKey: 'onboarding.question.time.option.underFive' },
      { value: 'fiveToFifteenHours', labelKey: 'onboarding.question.time.option.fiveToFifteen' },
      { value: 'fifteenPlusHours', labelKey: 'onboarding.question.time.option.fifteenPlus' },
    ],
  },
  // P5-3: additional high-signal questions
  {
    id: 'q_fear',
    questionKey: 'onboarding.question.fear.question', placeholderKey: 'onboarding.question.fear.placeholder', hintKey: 'onboarding.question.fear.hint',
  },
  {
    id: 'q_regulatory',
    type: 'select',
    questionKey: 'onboarding.question.regulatory.question', hintKey: 'onboarding.question.regulatory.hint',
    options: [
      { value: 'no', labelKey: 'onboarding.question.regulatory.option.no' },
      { value: 'unsure', labelKey: 'onboarding.question.regulatory.option.unsure' },
      { value: 'yes', labelKey: 'onboarding.question.regulatory.option.yes' },
    ],
  },
];

// ─── Simple risk calculator ───────────────────────────────────────────────────

function calcSnapshot(startingPoint, answers, t) {
  const { hasRunway, hasTime, hasEvidence, hasProblem, hasWho, isRegulated } =
    evaluateFoundationAnswers(startingPoint, answers);

  let stage = t('onboarding.snapshot.stage.rough');
  if (startingPoint === 'side_hustle') stage = t('onboarding.snapshot.stage.traction');
  else if (startingPoint === 'clear_idea' && hasEvidence) stage = t('onboarding.snapshot.stage.validation');
  else if (startingPoint === 'no_idea') stage = t('onboarding.snapshot.stage.discovery');
  else if (startingPoint === 'regulated_high_risk') stage = t('onboarding.snapshot.stage.regulated');
  else if (startingPoint === 'team_venture') stage = t('onboarding.snapshot.stage.team');
  else if (startingPoint === 'restart_after_failure') stage = t('onboarding.snapshot.stage.restart');

  const risks = [];
  if (isRegulated)  risks.push(t('onboarding.snapshot.risk.regulated'));
  if (!hasRunway)   risks.push(t('onboarding.snapshot.risk.runway'));
  if (!hasTime)     risks.push(t('onboarding.snapshot.risk.time'));
  if (!hasEvidence) risks.push(t('onboarding.snapshot.risk.evidence'));
  if (!hasProblem)  risks.push(t('onboarding.snapshot.risk.problem'));
  if (!hasWho)      risks.push(t('onboarding.snapshot.risk.who'));

  const mainRisk = risks[0] || t('onboarding.snapshot.risk.default');

  let nextStep = t('onboarding.snapshot.next.default');
  if (isRegulated) nextStep = t('onboarding.snapshot.next.regulated');
  else if (startingPoint === 'side_hustle') nextStep = t('onboarding.snapshot.next.traction');
  else if (startingPoint === 'no_idea') nextStep = t('onboarding.snapshot.next.discovery');
  else if (!hasEvidence) nextStep = t('onboarding.snapshot.next.evidence');

  const cautions = [];
  if (isRegulated)  cautions.push(t('onboarding.snapshot.caution.regulated'));
  if (!hasRunway)   cautions.push(t('onboarding.snapshot.caution.runway'));
  if (!hasEvidence) cautions.push(t('onboarding.snapshot.caution.evidence'));
  cautions.push(t('onboarding.snapshot.caution.canonical'));

  return { stage, mainRisk, nextStep, cautions: cautions.slice(0, 3), risks, isRegulated };
}

// ─── Step components ─────────────────────────────────────────────────────────

function StepWelcome({ onNext }) {
  const { t } = useI18n();
  return (
    <div className="max-w-2xl mx-auto text-center">
      {/* Brand mark */}
      <div className="flex justify-center mb-8">
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white font-bold text-2xl shadow-xl shadow-indigo-500/20">
          C
        </div>
      </div>

      <h1 className="text-3xl font-bold text-white mb-4">{t('onboarding.welcome.title')}</h1>
      <p className="text-slate-400 text-lg leading-relaxed mb-10 max-w-xl mx-auto">
        {t('onboarding.welcome.description')}
      </p>

      {/* Promise */}
      <div className="bg-indigo-500/5 border border-indigo-500/20 rounded-2xl p-6 mb-4 text-left">
        <div className="flex items-start gap-3">
          <CheckCircle2 className="h-5 w-5 text-indigo-400 mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-white mb-1">{t('onboarding.welcome.promiseTitle')}</p>
            <p className="text-sm text-slate-400 leading-relaxed">
              {t('onboarding.welcome.promise')}
            </p>
          </div>
        </div>
      </div>

      {/* Warning */}
      <div className="bg-yellow-500/5 border border-yellow-500/20 rounded-2xl p-6 mb-10 text-left">
        <div className="flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-yellow-400 mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-white mb-1">{t('onboarding.welcome.warningTitle')}</p>
            <p className="text-sm text-slate-400 leading-relaxed">
              {t('onboarding.welcome.warning')}
            </p>
          </div>
        </div>
      </div>

      <button
        onClick={onNext}
        className="inline-flex items-center gap-2 px-8 py-3.5 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold text-base hover:opacity-90 transition-opacity shadow-lg shadow-indigo-500/20"
      >
        {t('onboarding.welcome.start')}
        <ArrowRight className="h-5 w-5" />
      </button>

      <p className="text-xs text-slate-600 mt-4">{t('onboarding.welcome.duration')}</p>
    </div>
  );
}

function StepStartingPoint({ onNext }) {
  const { t } = useI18n();
  const [selected, setSelected] = useState(null);

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-center mb-10">
        <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-3">{t('onboarding.starting.step')}</p>
        <h2 className="text-2xl font-bold text-white mb-3">{t('onboarding.starting.title')}</h2>
        <p className="text-slate-400 text-sm max-w-md mx-auto">
          {t('onboarding.starting.description')}
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-8">
        {STARTING_POINTS.map(sp => {
          const Icon = sp.icon;
          const active = selected === sp.id;
          return (
            <button
              key={sp.id}
              type="button"
              onClick={() => setSelected(sp.id)}
              className={`text-left rounded-xl border p-4 transition-all ${
                active
                  ? 'border-indigo-500/50 bg-indigo-500/10'
                  : 'border-slate-800 bg-slate-900/50 hover:border-slate-600'
              }`}
            >
              <div className="flex items-start gap-3">
                <div className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${active ? 'bg-indigo-500/20' : 'bg-slate-800'}`}>
                  <Icon className={`h-5 w-5 ${active ? 'text-indigo-400' : 'text-slate-500'}`} />
                </div>
                <div>
                  <p className={`text-sm font-semibold ${active ? 'text-white' : 'text-slate-300'}`}>{t(sp.labelKey)}</p>
                  <p className="text-xs text-slate-500 mt-0.5 leading-snug">{t(sp.descKey)}</p>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      <div className="flex justify-end">
        <button
          onClick={() => selected && onNext(selected)}
          disabled={!selected}
          className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold text-sm hover:opacity-90 transition-opacity disabled:opacity-30 disabled:cursor-not-allowed"
        >
          {t('onboarding.continue')}
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

function StepFoundationQuestions({ startingPoint: _startingPoint, onNext }) {
  const { t } = useI18n();
  const [answers, setAnswers] = useState({});
  const [current, setCurrent] = useState(0);
  const q = FOUNDATION_QUESTIONS[current];
  const isLast = current === FOUNDATION_QUESTIONS.length - 1;
  const value = answers[q.id] || '';

  function handleNext() {
    if (!value.trim()) return;
    if (isLast) {
      onNext({ ...answers, [q.id]: value });
    } else {
      setAnswers(prev => ({ ...prev, [q.id]: value }));
      setCurrent(c => c + 1);
    }
  }

  return (
    <div className="max-w-xl mx-auto">
      <div className="text-center mb-8">
        <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-3">{t('onboarding.questions.step')}</p>
        <div className="flex justify-center gap-1.5 mb-6">
          {FOUNDATION_QUESTIONS.map((_, i) => (
            <div
              key={i}
              className={`h-1.5 rounded-full transition-all ${
                i < current ? 'w-8 bg-indigo-500' :
                i === current ? 'w-8 bg-indigo-400' :
                'w-4 bg-slate-700'
              }`}
            />
          ))}
        </div>
        <p className="text-xs text-slate-500 mb-1">{t('onboarding.questions.question')} {current + 1} {t('onboarding.questions.of')} {FOUNDATION_QUESTIONS.length}</p>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 mb-4">
        {/* AI voice intro on first question */}
        {current === 0 && (
          <div className="flex items-start gap-3 mb-6 pb-5 border-b border-slate-800">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-xs font-bold shrink-0">
              AI
            </div>
            <p className="text-sm text-slate-400 leading-relaxed">
              {t('onboarding.questions.intro')}
            </p>
          </div>
        )}

        <h3 className="text-base font-semibold text-white mb-2">{t(q.questionKey)}</h3>
        <p className="text-xs text-slate-500 mb-4">{t(q.hintKey)}</p>
        {q.type === 'select' ? (
          <select
            value={value}
            onChange={e => setAnswers(prev => ({ ...prev, [q.id]: e.target.value }))}
            aria-label={t(q.questionKey)}
            className="w-full rounded-xl border border-slate-700 bg-slate-800 px-4 py-3 text-sm text-slate-200 focus:border-indigo-500/50 focus:outline-none"
          >
            <option value="">{t('onboarding.questions.chooseOption')}</option>
            {q.options.map(option => (
              <option key={option.value} value={option.value}>{t(option.labelKey)}</option>
            ))}
          </select>
        ) : (
          <textarea
            value={value}
            onChange={e => setAnswers(prev => ({ ...prev, [q.id]: e.target.value }))}
            placeholder={t(q.placeholderKey)}
            rows={3}
            className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500/50 resize-none"
          />
        )}
      </div>

      <div className="flex justify-end">
        <button
          onClick={handleNext}
          disabled={!value.trim()}
          className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold text-sm hover:opacity-90 transition-opacity disabled:opacity-30 disabled:cursor-not-allowed"
        >
          {isLast ? t('onboarding.questions.snapshot') : t('onboarding.questions.next')}
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

function StepSnapshot({ startingPoint, answers, onFinish, saving }) {
  const { t } = useI18n();
  const snap = calcSnapshot(startingPoint, answers, t);
  const sp   = STARTING_POINTS.find(s => s.id === startingPoint);

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-center mb-8">
        <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-3">{t('onboarding.snapshot.step')}</p>
        <h2 className="text-2xl font-bold text-white mb-2">{t('onboarding.snapshot.title')}</h2>
        <p className="text-slate-400 text-sm">{t('onboarding.snapshot.description')}</p>
      </div>

      <div className="space-y-4 mb-8">

        {/* Regulatory caution — always first if applicable (P5-3) */}
        {snap.isRegulated && (
          <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4">
            <div className="flex items-start gap-2">
              <Shield className="h-4 w-4 text-red-400 mt-0.5 shrink-0" />
              <div>
                <p className="text-xs font-bold text-red-400 uppercase tracking-widest mb-1">{t('onboarding.snapshot.regulatedTitle')}</p>
                <p className="text-sm text-red-300">
                  {t('onboarding.snapshot.regulated')}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Stage */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-1">{t('onboarding.snapshot.startingPoint')}</p>
          <p className="text-white font-semibold">{snap.stage}</p>
          {sp && <p className="text-xs text-slate-500 mt-1">{t(sp.labelKey)}: {t(sp.descKey)}</p>}
        </div>

        {/* Main risk */}
        <div className="bg-red-500/5 border border-red-500/15 rounded-xl p-4">
          <div className="flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 text-red-400 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-bold text-red-400 uppercase tracking-widest mb-1">{t('onboarding.snapshot.mainRisk')}</p>
              <p className="text-sm text-slate-300">{snap.mainRisk}</p>
              {snap.risks.length > 1 && (
                <ul className="mt-2 space-y-1">
                  {snap.risks.slice(1).map((r, i) => (
                    <li key={i} className="text-xs text-slate-500 flex items-start gap-1.5">
                      <span className="text-red-500 mt-0.5">•</span> {r}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>

        {/* Recommended next step */}
        <div className="bg-indigo-500/5 border border-indigo-500/20 rounded-xl p-4">
          <div className="flex items-start gap-2">
            <Rocket className="h-4 w-4 text-indigo-400 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-1">{t('onboarding.snapshot.nextStep')}</p>
              <p className="text-sm text-slate-300">{snap.nextStep}</p>
            </div>
          </div>
        </div>

        {/* Initial cautions; canonical do-not-do comes from Venture State after save */}
        {snap.cautions.length > 0 && (
          <div className="bg-yellow-500/5 border border-yellow-500/15 rounded-xl p-4">
            <p className="text-xs font-bold text-yellow-400 uppercase tracking-widest mb-2">{t('onboarding.snapshot.cautions')}</p>
            <ul className="space-y-1">
              {snap.cautions.map((d, i) => (
                <li key={i} className="text-xs text-slate-400 flex items-start gap-1.5">
                  <span className="text-yellow-500 mt-0.5">✗</span> {d}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* AI sign-off */}
      <div className="flex items-start gap-3 bg-slate-900 border border-slate-800 rounded-xl p-4 mb-6">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-xs font-bold shrink-0">
          AI
        </div>
        <p className="text-sm text-slate-400 leading-relaxed">
          {t('onboarding.snapshot.signoff')}
        </p>
      </div>

      <button
        onClick={onFinish}
        disabled={saving}
        className="w-full flex items-center justify-center gap-2 px-6 py-4 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold hover:opacity-90 transition-opacity shadow-lg shadow-indigo-500/20"
      >
        {saving ? t('onboarding.saving') : t('onboarding.snapshot.startPhase')}
        {saving ? <span aria-hidden="true" className="h-5 w-5 animate-spin rounded-full border-2 border-white/30 border-t-white" /> : <ArrowRight className="h-5 w-5" />}
      </button>
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export function markOnboardingDone() {
  try { localStorage.setItem(ONBOARDING_KEY, '1'); } catch (_) {}
}

export function isOnboardingDone() {
  try { return !!localStorage.getItem(ONBOARDING_KEY); } catch (_) { return true; }
}

export default function OnboardingPage() {
  const navigate = useNavigate();
  const { setStartingPoint } = useAssessment();
  const { t } = useI18n();
  const [step, setStep]                   = useState(0); // 0 welcome, 1 start, 2 questions, 3 snapshot
  const [startingPoint, setLocalStartingPoint] = useState(null);
  const [answers, setAnswers]             = useState({});
  const [saveError, setSaveError]         = useState(null);
  const [saving, setSaving]               = useState(false);

  async function handleFinish() {
    setSaveError(null);
    setSaving(true);

    // P1-1: Backend save is required — not optional. Do not navigate if it fails.
    try {
      const requestSession = apiService.captureSession();
      const headers = apiService.getHeaders(requestSession);
      if (!headers.Authorization || !headers.Authorization.startsWith('Bearer ')) {
        setSaveError(t('onboarding.error.sessionExpired'));
        setSaving(false);
        return;
      }

      const response = await fetch(`${apiService.getApiBaseUrl()}/v1/onboarding/intake`, {
        method: 'POST',
        headers,
        credentials: 'include',
        body: JSON.stringify({ starting_point: startingPoint, answers }),
      })
      const result = await apiService.handleResponse(response, requestSession);
      if (!result.success) {
        setSaveError(result.error || t('onboarding.error.save'));
        setSaving(false);
        return;
      }
      // Use backend-computed first_action_path if provided; fall back to client-side slug
      const backendPath = result.data?.first_action_path;
      if (backendPath) {
        markOnboardingDone();
        if (startingPoint) setStartingPoint(startingPoint);
        setSaving(false);
        navigate(backendPath, { replace: true });
        return;
      }
    } catch (_err) {
      setSaveError(t('onboarding.error.network'));
      setSaving(false);
      return;
    }

    // Only mark done after confirmed backend save
    markOnboardingDone();
    // Persist starting point in AssessmentContext for adaptive routing
    if (startingPoint) {
      setStartingPoint(startingPoint);
    }

    setSaving(false);
    const sp = STARTING_POINTS.find(s => s.id === startingPoint);
    const slug = sp?.targetSlug || 'self-discovery-assessment';
    navigate(`/assessment/${slug}`, { replace: true });
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] flex flex-col">
      {/* Progress indicator */}
      {step > 0 && (
        <div className="w-full h-0.5 bg-slate-800">
          <div
            className="h-full bg-gradient-to-r from-indigo-500 to-purple-600 transition-all duration-500"
            style={{ width: `${(step / 3) * 100}%` }}
          />
        </div>
      )}

      <div className="flex-1 flex items-center justify-center px-6 py-16">
        {step === 0 && (
          <StepWelcome onNext={() => setStep(1)} />
        )}
        {step === 1 && (
          <StepStartingPoint onNext={sp => { setLocalStartingPoint(sp); setStep(2); }} />
        )}
        {step === 2 && (
          <StepFoundationQuestions
            startingPoint={startingPoint}
            onNext={ans => { setAnswers(ans); setStep(3); }}
          />
        )}
        {step === 3 && (
          <>
            {saveError && (
              <div className="mb-4 rounded-lg bg-red-500/10 border border-red-500/20 px-4 py-3 text-sm text-red-400">
                {saveError}
              </div>
            )}
            <StepSnapshot
              startingPoint={startingPoint}
              answers={answers}
              onFinish={handleFinish}
              saving={saving}
            />
          </>
        )}
      </div>
    </div>
  );
}
