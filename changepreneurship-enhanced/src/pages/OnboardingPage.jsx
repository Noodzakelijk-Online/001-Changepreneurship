/** First-session intake: editable local answers, review, then confirmed server save. */
import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import {
  ArrowLeft, ArrowRight, ArrowUpRight, AlertTriangle, Check, CheckCircle2, Brain,
  Lightbulb, TrendingUp, Users, Cloud, ChevronDown, Loader2,
  Target, Shield, Rocket,
} from 'lucide-react';
import { useAssessment } from '../contexts/AssessmentContext.jsx';
import { useAuth } from '../contexts/AuthContext.jsx';
import { useI18n } from '../contexts/I18nContext.jsx';
import apiService from '../services/api.js';
import { evaluateFoundationAnswers } from './onboardingClassification.js';
import { onboardingAnswerLabel, onboardingAnswersComplete, onboardingFallbackPath } from './onboardingGuidedState.js';
import UnsavedDraftGuard from '../components/layout/UnsavedDraftGuard.jsx';
import { trackFunnelEvent } from '../lib/funnelTelemetry.js';
import './onboardingGuided.css';

// ─── Constants ───────────────────────────────────────────────────────────────

const ONBOARDING_KEY = 'cp_onboarding_v1_done';
const PRESIGNUP_SNAPSHOT_KEY = 'cp_presignup_snapshot_v1';

const STARTING_POINTS = [
  { id: 'vague_idea',            icon: Lightbulb,  labelKey: 'onboarding.starting.vagueIdea.label', descKey: 'onboarding.starting.vagueIdea.desc' },
  { id: 'clear_idea',            icon: Target,     labelKey: 'onboarding.starting.clearIdea.label', descKey: 'onboarding.starting.clearIdea.desc' },
  { id: 'side_hustle',           icon: TrendingUp, labelKey: 'onboarding.starting.sideHustle.label', descKey: 'onboarding.starting.sideHustle.desc' },
  { id: 'no_idea',               icon: Brain,      labelKey: 'onboarding.starting.noIdea.label', descKey: 'onboarding.starting.noIdea.desc' },
  { id: 'impact',                icon: Users,      labelKey: 'onboarding.starting.impact.label', descKey: 'onboarding.starting.impact.desc' },
  { id: 'returning',             icon: Shield,     labelKey: 'onboarding.starting.returning.label', descKey: 'onboarding.starting.returning.desc' },
  // P5-3: additional starting points
  { id: 'team_venture',          icon: Users,      labelKey: 'onboarding.starting.team.label', descKey: 'onboarding.starting.team.desc' },
  { id: 'regulated_high_risk',   icon: Shield,     labelKey: 'onboarding.starting.regulated.label', descKey: 'onboarding.starting.regulated.desc' },
  { id: 'restart_after_failure', icon: Rocket,     labelKey: 'onboarding.starting.restart.label', descKey: 'onboarding.starting.restart.desc' },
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


// The historical local marker is a convenience only. The app's backend gate
// remains authoritative; it is set here only after the API confirms the intake.
export function markOnboardingDone() {
  try { localStorage.setItem(ONBOARDING_KEY, '1'); } catch (_) {}
}

export function isOnboardingDone() {
  try { return !!localStorage.getItem(ONBOARDING_KEY); } catch (_) { return true; }
}

export default function OnboardingPage() {
  const navigate = useNavigate();
  const { setStartingPoint } = useAssessment();
  const { logout } = useAuth();
  const { t, locale, setLocale } = useI18n();
  const nl = locale === 'nl';
  const [step, setStep] = useState(0);
  const [startingPoint, setLocalStartingPoint] = useState(null);
  const [answers, setAnswers] = useState({});
  const [presignupHydrated, setPresignupHydrated] = useState(false);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [saveError, setSaveError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const headingRef = useRef(null);
  const previousView = useRef(null);
  const savedRef = useRef(false);
  const question = FOUNDATION_QUESTIONS[questionIndex];
  const answer = answers[question.id] || '';
  const allAnswered = onboardingAnswersComplete(FOUNDATION_QUESTIONS, answers);
  const hasDraft = Boolean(startingPoint || Object.keys(answers).length);
  const snapshot = step === 3 ? calcSnapshot(startingPoint, answers, t) : null;
  const starting = STARTING_POINTS.find(item => item.id === startingPoint);
  const stepLabels = nl
    ? ['Kennismaken', 'Vertrekpunt', 'Jouw situatie', 'Overzicht']
    : ['Welcome', 'Starting point', 'Your situation', 'Review'];

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(PRESIGNUP_SNAPSHOT_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        if (typeof parsed.starting_point === 'string' && parsed.starting_point) {
          setLocalStartingPoint(parsed.starting_point);
        }
        if (parsed.answers && typeof parsed.answers === 'object') {
          setAnswers(parsed.answers);
          setStep(2);
        } else if (parsed.starting_point) {
          setStep(1);
        }
        setPresignupHydrated(true);
      }
    } catch {
      // Ignore storage access errors in restricted environments.
    }
  }, []);

  useEffect(() => {
    const heading = headingRef.current;
    if (!heading) return;
    heading.focus({ preventScroll: true });
    if (previousView.current) {
      const bounds = heading.getBoundingClientRect();
      if (bounds.top < 40 || bounds.bottom > window.innerHeight) heading.scrollIntoView({ block: 'start', behavior: 'instant' });
    }
    previousView.current = { step, questionIndex };
  }, [step, questionIndex]);

  useEffect(() => {
    if (!hasDraft) return undefined;
    const warnBeforeLeaving = event => {
      if (savedRef.current) return;
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', warnBeforeLeaving);
    return () => window.removeEventListener('beforeunload', warnBeforeLeaving);
  }, [hasDraft]);

  const visitStep = target => {
    if (saving || target < 0 || target > 3) return;
    if (target === 2 && !startingPoint) return;
    if (target === 3 && (!startingPoint || !allAnswered)) return;
    setSaveError(null);
    setStep(target);
  };
  const handleBack = () => {
    if (step === 2 && questionIndex > 0) setQuestionIndex(index => index - 1);
    else if (step === 3) { setQuestionIndex(FOUNDATION_QUESTIONS.length - 1); visitStep(2); }
    else visitStep(step - 1);
  };
  const handleNext = () => {
    if (saving) return;
    if (step === 0) visitStep(1);
    else if (step === 1 && startingPoint) visitStep(2);
    else if (step === 2 && answer.trim()) {
      if (questionIndex < FOUNDATION_QUESTIONS.length - 1) setQuestionIndex(index => index + 1);
      else visitStep(3);
    }
  };
  const editAnswer = index => {
    setQuestionIndex(index);
    visitStep(2);
  };

  async function handleSignOut() {
    if (saving || signingOut) return;
    if (hasDraft && !savedRef.current && !window.confirm(nl
      ? 'Je antwoorden zijn nog niet opgeslagen. Wil je uitloggen en dit concept verlaten?'
      : 'Your answers have not been saved. Sign out and leave this draft?')) return;
    setSigningOut(true);
    try {
      const result = await logout();
      if (result?.stale) return;
      navigate('/login', { replace: true });
    } finally {
      setSigningOut(false);
    }
  }

  async function handleFinish() {
    if (saving || !starting || !allAnswered) return;
    setSaveError(null);
    setSaving(true);
    try {
      const requestSession = apiService.captureSession();
      const headers = apiService.getHeaders(requestSession);
      if (!headers.Authorization || !headers.Authorization.startsWith('Bearer ')) {
        setSaveError(t('onboarding.error.sessionExpired'));
        return;
      }
      const response = await fetch(`${apiService.getApiBaseUrl()}/v1/onboarding/intake`, {
        method: 'POST',
        headers,
        credentials: 'include',
        body: JSON.stringify({ starting_point: startingPoint, answers }),
      });
      const result = await apiService.handleResponse(response, requestSession);
      if (!result.success) {
        setSaveError(result.error || t('onboarding.error.save'));
        return;
      }
      // No local success or navigation until the owner-scoped server save succeeds.
      savedRef.current = true;
      markOnboardingDone();
      trackFunnelEvent('onboarding_completed', locale);
      try { sessionStorage.removeItem(PRESIGNUP_SNAPSHOT_KEY); } catch (_) {}
      setStartingPoint(startingPoint);
      navigate(result.data?.first_action_path || onboardingFallbackPath(startingPoint), { replace: true });
    } catch (_error) {
      setSaveError(t('onboarding.error.network'));
    } finally {
      setSaving(false);
    }
  }

  const nextDisabled = saving || (step === 1 && !startingPoint) || (step === 2 && !answer.trim()) || (step === 3 && !allAnswered);
  return (
    <div className="cp-onboarding">
      <UnsavedDraftGuard when={() => hasDraft && !savedRef.current} busy={saving} />
      <header className="cp-onboarding-header">
        <a className="cp-onboarding-brand" href="/" aria-label="Changepreneurship"><span><ArrowUpRight size={23} aria-hidden="true" /></span><div><strong>Changepreneurship</strong><small>Venture-building simplified.</small></div></a>
        <div className="cp-onboarding-header-actions"><label className="cp-onboarding-language"><span className="sr-only">{nl ? 'Taal' : 'Language'}</span><select value={locale} onChange={event => setLocale(event.target.value)}><option value="nl">NL</option><option value="en">EN</option></select></label><button type="button" className="cp-onboarding-button cp-onboarding-secondary" disabled={saving || signingOut} onClick={handleSignOut}>{signingOut ? (nl ? 'Uitloggen…' : 'Signing out…') : (nl ? 'Uitloggen' : 'Sign out')}</button></div>
      </header>
      <div className="cp-onboarding-flow">
        <nav className="cp-onboarding-progress" aria-label={nl ? 'Kennismaking: vier stappen' : 'Introduction: four steps'}>
          <p>{nl ? 'Stap ' : 'Step '}{step + 1}{nl ? ' van 4' : ' of 4'}</p>
          <ol>{stepLabels.map((label, index) => <li key={label} data-state={index === step ? 'current' : index < step ? 'past' : 'future'}><button type="button" disabled={saving || (index > step && !(index === 2 && startingPoint) && !(index === 3 && allAnswered && startingPoint))} onClick={() => visitStep(index)} aria-current={index === step ? 'step' : undefined}><span className="cp-onboarding-step-number">{index < step ? <Check size={16} aria-hidden="true" /> : index + 1}</span><span>{label}</span></button></li>)}</ol>
        </nav>
        <main className={'cp-onboarding-content' + (step === 0 ? ' cp-onboarding-welcome' : '')}>
          {presignupHydrated && (
            <div className="mb-4 rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-900 dark:text-cyan-100">
              {t('onboarding.presignupHydrated')}
            </div>
          )}
          {step === 0 && <>
            <h1 ref={headingRef} tabIndex={-1}>{t('onboarding.welcome.title')}</h1>
            <p className="cp-onboarding-lead">{t('onboarding.welcome.description')}</p>
            <div className="cp-onboarding-promise"><CheckCircle2 size={23} aria-hidden="true" /><div><h2>{t('onboarding.welcome.promiseTitle')}</h2><p>{t('onboarding.welcome.promise')}</p></div></div>
            <div className="cp-onboarding-caution"><AlertTriangle size={23} aria-hidden="true" /><div><h2>{t('onboarding.welcome.warningTitle')}</h2><p>{t('onboarding.welcome.warning')}</p></div></div>
            <p className="cp-onboarding-duration">{t('onboarding.welcome.duration')}</p>
          </>}
          {step === 1 && <>
            <h1 ref={headingRef} tabIndex={-1}>{t('onboarding.starting.title')}</h1>
            <p className="cp-onboarding-lead">{t('onboarding.starting.description')}</p>
            <fieldset className="cp-onboarding-starting-points"><legend className="sr-only">{t('onboarding.starting.title')}</legend>{STARTING_POINTS.map(item => {
              const Icon = item.icon;
              return <label key={item.id} className="cp-onboarding-starting-point" data-selected={startingPoint === item.id}><input type="radio" name="starting-point" value={item.id} checked={startingPoint === item.id} onChange={() => setLocalStartingPoint(item.id)} /><Icon size={21} strokeWidth={1.8} aria-hidden="true" /><span><strong>{t(item.labelKey)}</strong><small>{t(item.descKey)}</small></span></label>;
            })}</fieldset>
          </>}
          {step === 2 && <>
            <p className="cp-onboarding-question-number">{nl ? 'Vraag ' : 'Question '}{questionIndex + 1}{nl ? ' van ' : ' of '}{FOUNDATION_QUESTIONS.length}</p>
            <h1 ref={headingRef} tabIndex={-1} id="onboarding-question">{t(question.questionKey)}</h1>
            <p className="cp-onboarding-lead">{nl ? 'Begin met wat je vandaag weet. Je kunt je antwoord later aanpassen.' : 'Start with what you know today. You can edit your answer later.'}</p>
            {question.type === 'select' ? <select className="cp-onboarding-input" aria-labelledby="onboarding-question" value={answer} onChange={event => setAnswers(previous => ({ ...previous, [question.id]: event.target.value }))}><option value="">{t('onboarding.questions.chooseOption')}</option>{question.options.map(option => <option key={option.value} value={option.value}>{t(option.labelKey)}</option>)}</select> : <textarea className="cp-onboarding-input" aria-labelledby="onboarding-question" rows={4} value={answer} placeholder={t(question.placeholderKey)} onChange={event => setAnswers(previous => ({ ...previous, [question.id]: event.target.value }))} />}
            <details className="cp-onboarding-help" key={question.id}><summary><ChevronDown size={18} aria-hidden="true" />{nl ? 'Waarom vragen we dit?' : 'Why do we ask this?'}</summary><p>{t(question.hintKey)}</p>{questionIndex === 0 && <p>{t('onboarding.questions.intro')}</p>}</details>
          </>}
          {step === 3 && <>
            <h1 ref={headingRef} tabIndex={-1}>{nl ? 'Jouw vertrekpunt, in beeld.' : 'Your starting point, at a glance.'}</h1>
            <p className="cp-onboarding-lead">{nl ? 'Controleer je antwoorden voordat je verdergaat. Dit is een eerste indicatie op basis van wat je hebt ingevuld, geen gevalideerd oordeel.' : 'Check your answers before continuing. This is an initial indication based on what you entered, not a validated assessment.'}</p>
            {snapshot.isRegulated && <div className="cp-onboarding-caution"><Shield size={22} aria-hidden="true" /><div><h2>{t('onboarding.snapshot.regulatedTitle')}</h2><p>{t('onboarding.snapshot.regulated')}</p></div></div>}
            <div className="cp-onboarding-snapshot">
              <div><h2>{t('onboarding.snapshot.startingPoint')}</h2><p>{snapshot.stage}</p><small>{t(starting.labelKey)}</small><button type="button" className="cp-onboarding-edit" disabled={saving} onClick={() => visitStep(1)}>{nl ? 'Wijzigen' : 'Edit'}</button></div>
              <div><h2>{t('onboarding.snapshot.mainRisk')}</h2><p>{snapshot.mainRisk}</p>{snapshot.risks.length > 1 && <ul>{snapshot.risks.slice(1).map(risk => <li key={risk}>{risk}</li>)}</ul>}</div>
            </div>
            <div className="cp-onboarding-next-step"><Rocket size={24} aria-hidden="true" /><div><h2>{t('onboarding.snapshot.nextStep')}</h2><p>{snapshot.nextStep}</p></div></div>
            <div className="cp-onboarding-review"><h2>{nl ? 'Je antwoorden' : 'Your answers'}</h2><dl>{FOUNDATION_QUESTIONS.map((item, index) => <div key={item.id}><dt>{t(item.questionKey)}</dt><dd>{onboardingAnswerLabel(item, answers[item.id], t)}</dd><button type="button" className="cp-onboarding-edit" disabled={saving} onClick={() => editAnswer(index)} aria-label={(nl ? 'Wijzig: ' : 'Edit: ') + t(item.questionKey)}>{nl ? 'Wijzigen' : 'Edit'}</button></div>)}</dl></div>
            {snapshot.cautions.length > 0 && <div className="cp-onboarding-caution"><AlertTriangle size={22} aria-hidden="true" /><div><h2>{t('onboarding.snapshot.cautions')}</h2><ul>{snapshot.cautions.map(caution => <li key={caution}>{caution}</li>)}</ul></div></div>}
          </>}
          {saveError && <div role="alert" className="cp-onboarding-error"><AlertTriangle size={20} aria-hidden="true" /><p>{saveError}</p></div>}
          <footer className="cp-onboarding-footer">
            <div className="cp-onboarding-save-status"><Cloud size={23} aria-hidden="true" /><p role="status">{saving ? t('onboarding.saving') : (nl ? 'Je antwoorden worden na je controle opgeslagen.' : 'Your answers will be saved after your review.')}</p></div>
            <div className="cp-onboarding-actions">{step > 0 && <button type="button" className="cp-onboarding-button cp-onboarding-secondary" disabled={saving} onClick={handleBack}><ArrowLeft size={18} aria-hidden="true" />{t('common.previous')}</button>}<button type="button" className="cp-onboarding-button cp-onboarding-primary" disabled={nextDisabled} onClick={step === 3 ? handleFinish : handleNext} aria-busy={saving}>{saving ? t('onboarding.saving') : step === 0 ? t('onboarding.welcome.start') : step === 1 ? t('onboarding.continue') : step === 2 ? (questionIndex === FOUNDATION_QUESTIONS.length - 1 ? (nl ? 'Bekijk mijn overzicht' : 'Review my answers') : t('assessment.shell.nextQuestion')) : (saveError ? (nl ? 'Opnieuw opslaan' : 'Retry saving') : (nl ? 'Opslaan en verder' : 'Save and continue'))}{saving ? <Loader2 size={18} className="animate-spin" aria-hidden="true" /> : <ArrowRight size={18} aria-hidden="true" />}</button></div>
          </footer>
        </main>
      </div>
    </div>
  );
}
