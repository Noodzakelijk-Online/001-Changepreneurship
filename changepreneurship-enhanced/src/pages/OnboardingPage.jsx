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
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight, AlertTriangle, CheckCircle2, Brain,
  Lightbulb, TrendingUp, Users, DollarSign, Clock,
  Target, Shield, Rocket, ChevronRight,
} from 'lucide-react';
import { useAssessment } from '../contexts/AssessmentContext.jsx';
import apiService from '../services/api.js';

// ─── Constants ───────────────────────────────────────────────────────────────

const ONBOARDING_KEY = 'cp_onboarding_v1_done';

const STARTING_POINTS = [
  { id: 'vague_idea',            icon: Lightbulb,  label: 'I have a rough idea',             desc: 'Something I want to explore but haven\'t fully defined yet',       targetSlug: 'self-discovery-assessment' },
  { id: 'clear_idea',            icon: Target,     label: 'I have a clear concept',           desc: 'I know the problem and have a solution in mind',                   targetSlug: 'idea-discovery-assessment' },
  { id: 'side_hustle',           icon: TrendingUp, label: 'I already have something going',   desc: 'Early traction, a few customers, or revenue',                      targetSlug: 'market-research' },
  { id: 'no_idea',               icon: Brain,      label: 'No specific idea yet',             desc: 'I want to be entrepreneurial but don\'t know what to build',       targetSlug: 'self-discovery-assessment' },
  { id: 'impact',                icon: Users,      label: 'Social / civic / mission',         desc: 'Non-profit, cooperative, community project, or social enterprise', targetSlug: 'self-discovery-assessment' },
  { id: 'returning',             icon: Shield,     label: 'I\'ve tried before',               desc: 'Returning from a previous failed or paused venture',               targetSlug: 'self-discovery-assessment' },
  // P5-3: additional starting points
  { id: 'team_venture',          icon: Users,      label: 'Team venture',                     desc: 'Two or more co-founders starting together',                        targetSlug: 'self-discovery-assessment' },
  { id: 'regulated_high_risk',   icon: Shield,     label: 'High-risk or regulated domain',    desc: 'Health, finance, legal, pharma, crypto, or other regulated space',  targetSlug: 'self-discovery-assessment' },
  { id: 'restart_after_failure', icon: Rocket,     label: 'Restarting after a failure',       desc: 'A previous venture ended — starting fresh with experience',         targetSlug: 'self-discovery-assessment' },
];

const FOUNDATION_QUESTIONS = [
  {
    id: 'q_problem',
    question: 'In one sentence — what problem are you trying to solve?',
    placeholder: 'e.g. Small business owners waste hours on invoicing that could be automated...',
    hint: 'If you don\'t know yet, write what frustrates you most.',
  },
  {
    id: 'q_who',
    question: 'Who specifically has this problem?',
    placeholder: 'e.g. Freelancers with 5-20 clients who are not accountants...',
    hint: 'The more specific, the better. Avoid "everyone" or "all businesses".',
  },
  {
    id: 'q_evidence',
    question: 'What proof do you have that this problem is real and painful?',
    placeholder: 'e.g. I\'ve heard this complaint from 3 colleagues, or I spent 6 hours last month on this...',
    hint: 'Personal experience counts. Zero evidence is also an honest answer.',
  },
  {
    id: 'q_runway',
    question: 'How many months could you cover your basic living costs without new income?',
    placeholder: 'e.g. 3 months, 12 months, currently employed so indefinitely...',
    hint: 'Be honest — this affects what you should do next.',
  },
  {
    id: 'q_time',
    question: 'How many hours per week can you realistically dedicate to this right now?',
    placeholder: 'e.g. 5 hours on weekends, 20 hours as a side project, full-time...',
    hint: 'Not what you wish — what is actually available this week.',
  },
  // P5-3: additional high-signal questions
  {
    id: 'q_fear',
    question: 'What is your biggest fear or risk with this venture?',
    placeholder: 'e.g. Wasting 2 years and not getting any customers, or competitors already exist...',
    hint: 'Honest answers here help the platform route you to the right support.',
  },
  {
    id: 'q_regulatory',
    question: 'Is your idea in a regulated or legally sensitive domain?',
    placeholder: 'e.g. Healthcare, finance, food, children, data privacy, crypto, weapons...',
    hint: 'If yes, special guidance applies. Leave blank if not applicable.',
  },
];

// ─── Simple risk calculator ───────────────────────────────────────────────────

function calcSnapshot(startingPoint, answers) {
  const runway     = (answers.q_runway     || '').toLowerCase();
  const time       = (answers.q_time       || '').toLowerCase();
  const evidence   = (answers.q_evidence   || '').toLowerCase();
  const problem    = answers.q_problem     || '';
  const who        = answers.q_who         || '';
  const regulatory = (answers.q_regulatory || '').toLowerCase();

  const hasRunway   = !['0', 'none', 'nothing', 'zero', 'no money', 'broke'].some(w => runway.includes(w));
  const hasTime     = !['0', 'no time', 'none', 'not available'].some(w => time.includes(w));
  const hasEvidence = !['none', 'no proof', 'zero', 'nothing'].some(w => evidence.includes(w)) && evidence.length > 10;
  const hasProblem  = problem.length > 20;
  const hasWho      = who.length > 15 && !who.toLowerCase().includes('everyone');

  // P5-3: regulated detection
  const REGULATED_KW = ['health', 'medical', 'pharma', 'finance', 'bank', 'insurance', 'legal', 'crypto', 'child', 'school', 'gdpr', 'fda', 'hipaa', 'weapon', 'gambling', 'cannabis'];
  const combinedText = [problem, who, regulatory].join(' ').toLowerCase();
  const isRegulated = startingPoint === 'regulated_high_risk' || REGULATED_KW.some(k => combinedText.includes(k));

  let stage = 'Rough Idea Stage';
  if (startingPoint === 'side_hustle') stage = 'Early Traction Stage';
  else if (startingPoint === 'clear_idea' && hasEvidence) stage = 'Concept Validation Stage';
  else if (startingPoint === 'no_idea') stage = 'Idea Discovery Stage';
  else if (startingPoint === 'regulated_high_risk') stage = 'High-Risk / Regulated Stage';
  else if (startingPoint === 'team_venture') stage = 'Team Venture Stage';
  else if (startingPoint === 'restart_after_failure') stage = 'Restart Stage (prior experience)';

  const risks = [];
  if (isRegulated)  risks.push('Regulated domain — legal/compliance review required before any public action');
  if (!hasRunway)   risks.push('Financial runway is limited — avoid spending money before first validation');
  if (!hasTime)     risks.push('Time availability is very limited — set a minimum weekly commitment');
  if (!hasEvidence) risks.push('No market evidence yet — building before validation is the #1 cause of failure');
  if (!hasProblem)  risks.push('Problem is not clearly defined — first step is problem articulation');
  if (!hasWho)      risks.push('Target user is too broad — "everyone" is not a customer segment');

  const mainRisk = risks[0] || 'Move to Phase 1 to identify your specific readiness gaps';

  let nextStep = 'Complete Phase 1: Self Discovery to understand your founder readiness and get a personalised route';
  if (isRegulated) nextStep = 'Get legal/compliance guidance first, then begin Phase 1: Self Discovery';
  else if (startingPoint === 'side_hustle') nextStep = 'Complete Phase 3: Market Research to validate what\'s working and why';
  else if (startingPoint === 'no_idea') nextStep = 'Complete Phase 1: Self Discovery to find which type of venture fits you';
  else if (!hasEvidence) nextStep = 'Before building: talk to 5 potential customers about the problem (Phase 3 validation)';

  const cautions = [];
  if (isRegulated)  cautions.push('Regulated domain needs legal/compliance review before public action');
  if (!hasRunway)   cautions.push('Limited runway means validation should happen before meaningful spend');
  if (!hasEvidence) cautions.push('No market evidence yet — use customer discovery before product work');
  cautions.push('The canonical do-not-do list will be calculated after your Venture State is created');

  return { stage, mainRisk, nextStep, cautions: cautions.slice(0, 3), risks, isRegulated };
}

// ─── Step components ─────────────────────────────────────────────────────────

function StepWelcome({ onNext }) {
  return (
    <div className="max-w-2xl mx-auto text-center">
      {/* Brand mark */}
      <div className="flex justify-center mb-8">
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white font-bold text-2xl shadow-xl shadow-indigo-500/20">
          C
        </div>
      </div>

      <h1 className="text-3xl font-bold text-white mb-4">Welcome to Changepreneurship</h1>
      <p className="text-slate-400 text-lg leading-relaxed mb-10 max-w-xl mx-auto">
        This is a guided venture-building system. It will help you test your readiness,
        validate your idea, build the right foundations, and avoid preventable mistakes.
      </p>

      {/* Promise */}
      <div className="bg-indigo-500/5 border border-indigo-500/20 rounded-2xl p-6 mb-4 text-left">
        <div className="flex items-start gap-3">
          <CheckCircle2 className="h-5 w-5 text-indigo-400 mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-white mb-1">What this platform will do</p>
            <p className="text-sm text-slate-400 leading-relaxed">
              Give you a first personalised view of where you stand, what risks exist,
              and one concrete next step — based on honest assessment, not wishful thinking.
            </p>
          </div>
        </div>
      </div>

      {/* Warning */}
      <div className="bg-yellow-500/5 border border-yellow-500/20 rounded-2xl p-6 mb-10 text-left">
        <div className="flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-yellow-400 mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-white mb-1">Important — read before continuing</p>
            <p className="text-sm text-slate-400 leading-relaxed">
              This platform will <strong className="text-slate-300">not always tell you to move forward</strong>.
              If your finances, time, evidence, or idea clarity are not strong enough yet,
              it will tell you to pause, prepare, validate, or change direction first.
              That is not failure — it is the point.
            </p>
          </div>
        </div>
      </div>

      <button
        onClick={onNext}
        className="inline-flex items-center gap-2 px-8 py-3.5 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold text-base hover:opacity-90 transition-opacity shadow-lg shadow-indigo-500/20"
      >
        I understand — let's begin
        <ArrowRight className="h-5 w-5" />
      </button>

      <p className="text-xs text-slate-600 mt-4">Takes about 5–10 minutes</p>
    </div>
  );
}

function StepStartingPoint({ onNext }) {
  const [selected, setSelected] = useState(null);

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-center mb-10">
        <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-3">Step 1 of 3</p>
        <h2 className="text-2xl font-bold text-white mb-3">Where are you starting from?</h2>
        <p className="text-slate-400 text-sm max-w-md mx-auto">
          This helps the platform route you correctly. You can change it later.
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
                  <p className={`text-sm font-semibold ${active ? 'text-white' : 'text-slate-300'}`}>{sp.label}</p>
                  <p className="text-xs text-slate-500 mt-0.5 leading-snug">{sp.desc}</p>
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
          Continue
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

function StepFoundationQuestions({ startingPoint: _startingPoint, onNext }) {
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
        <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-3">Step 2 of 3 — Foundation Check</p>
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
        <p className="text-xs text-slate-500 mb-1">Question {current + 1} of {FOUNDATION_QUESTIONS.length}</p>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 mb-4">
        {/* AI voice intro on first question */}
        {current === 0 && (
          <div className="flex items-start gap-3 mb-6 pb-5 border-b border-slate-800">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-xs font-bold shrink-0">
              AI
            </div>
            <p className="text-sm text-slate-400 leading-relaxed">
              I'm going to ask you five foundation questions. Answer honestly — I will use your answers to give you
              a real picture of where you stand. I won't tell you what you want to hear. I will tell you what's true.
            </p>
          </div>
        )}

        <h3 className="text-base font-semibold text-white mb-2">{q.question}</h3>
        <p className="text-xs text-slate-500 mb-4">{q.hint}</p>
        <textarea
          value={value}
          onChange={e => setAnswers(prev => ({ ...prev, [q.id]: e.target.value }))}
          placeholder={q.placeholder}
          rows={3}
          className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500/50 resize-none"
        />
      </div>

      <div className="flex justify-end">
        <button
          onClick={handleNext}
          disabled={!value.trim()}
          className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold text-sm hover:opacity-90 transition-opacity disabled:opacity-30 disabled:cursor-not-allowed"
        >
          {isLast ? 'Show my snapshot' : 'Next question'}
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

function StepSnapshot({ startingPoint, answers, onFinish }) {
  const snap = calcSnapshot(startingPoint, answers);
  const sp   = STARTING_POINTS.find(s => s.id === startingPoint);

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-center mb-8">
        <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-3">Step 3 of 3 — Your Initial Snapshot</p>
        <h2 className="text-2xl font-bold text-white mb-2">Here is where you stand</h2>
        <p className="text-slate-400 text-sm">Based on your answers. This is not a final assessment — it is your starting point.</p>
      </div>

      <div className="space-y-4 mb-8">

        {/* Regulatory caution — always first if applicable (P5-3) */}
        {snap.isRegulated && (
          <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4">
            <div className="flex items-start gap-2">
              <Shield className="h-4 w-4 text-red-400 mt-0.5 shrink-0" />
              <div>
                <p className="text-xs font-bold text-red-400 uppercase tracking-widest mb-1">Regulated / High-Risk Domain</p>
                <p className="text-sm text-red-300">
                  Your venture appears to be in a regulated or legally sensitive space. Legal and compliance
                  review is required before any public action, fundraising, or product launch.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Stage */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-1">Current starting point</p>
          <p className="text-white font-semibold">{snap.stage}</p>
          {sp && <p className="text-xs text-slate-500 mt-1">{sp.label}: {sp.desc}</p>}
        </div>

        {/* Main risk */}
        <div className="bg-red-500/5 border border-red-500/15 rounded-xl p-4">
          <div className="flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 text-red-400 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-bold text-red-400 uppercase tracking-widest mb-1">Main risk detected</p>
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
              <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-1">Recommended next step</p>
              <p className="text-sm text-slate-300">{snap.nextStep}</p>
            </div>
          </div>
        </div>

        {/* Initial cautions; canonical do-not-do comes from Venture State after save */}
        {snap.cautions.length > 0 && (
          <div className="bg-yellow-500/5 border border-yellow-500/15 rounded-xl p-4">
            <p className="text-xs font-bold text-yellow-400 uppercase tracking-widest mb-2">Initial cautions</p>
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
          This is your starting point. The platform will guide you through each phase and update this picture
          as your answers and evidence evolve. Your next step is to begin Phase 1.
        </p>
      </div>

      <button
        onClick={onFinish}
        className="w-full flex items-center justify-center gap-2 px-6 py-4 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold hover:opacity-90 transition-opacity shadow-lg shadow-indigo-500/20"
      >
        Start Phase 1: Self Discovery
        <ArrowRight className="h-5 w-5" />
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
      const headers = apiService.getHeaders();
      if (!headers.Authorization || !headers.Authorization.startsWith('Bearer ')) {
        setSaveError('Session expired. Please log in again.');
        setSaving(false);
        return;
      }

      const response = await fetch('/api/v1/onboarding/intake', {
        method: 'POST',
        headers,
        credentials: 'include',
        body: JSON.stringify({ starting_point: startingPoint, answers }),
      })
      const result = await apiService.handleResponse(response);
      if (!result.success) {
        setSaveError(result.error || 'Failed to save onboarding. Please try again.');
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
      setSaveError('Network error — could not save onboarding. Please check your connection and try again.');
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
