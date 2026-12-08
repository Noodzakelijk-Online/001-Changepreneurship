import React, { useState } from 'react';
import { AlertTriangle, ArrowRight, Compass, Loader2, Rocket, ShieldCheck } from 'lucide-react';
import apiService from '../services/api';
import { trackFunnelEvent } from '../lib/funnelTelemetry.js';

const STORAGE_KEY = 'cp_presignup_snapshot_v1';

const STARTING_POINT_OPTIONS = [
  { value: 'vague_idea', nl: 'Pril / vaag idee', en: 'Early / vague idea' },
  { value: 'clear_idea', nl: 'Concreet idee', en: 'Clear concept' },
  { value: 'side_hustle', nl: 'Side-hustle naast werk', en: 'Side-hustle alongside job' },
  { value: 'regulated_high_risk', nl: 'Zorg, fintech of gereguleerd', en: 'Regulated (healthtech / fintech)' },
];

const EVIDENCE_OPTIONS = [
  { value: 'none', nl: 'Nog geen bewijs (alleen aannames)', en: 'No evidence yet (assumptions only)' },
  { value: 'personalExperience', nl: 'Eigen ervaring', en: 'Personal experience' },
  { value: 'customerConversations', nl: '3+ klantgesprekken gevoerd', en: '3+ customer interviews done' },
  { value: 'validated', nl: 'Betalende pilot / LOI aanwezig', en: 'Paid pilot or LOI secured' },
];

const RUNWAY_OPTIONS = [
  { value: 'none', nl: 'Nog geen buffer berekend', en: 'No cash buffer calculated' },
  { value: 'underThreeMonths', nl: 'Minder dan 3 maanden buffer', en: 'Under 3 months runway' },
  { value: 'threeToSixMonths', nl: '3–6 maanden buffer', en: '3–6 months runway' },
  { value: 'sixPlusMonths', nl: '6+ maanden financiële ruimte', en: '6+ months runway' },
];

const TIME_OPTIONS = [
  { value: 'underFiveHours', nl: 'Minder dan 5 uur per week', en: 'Under 5 hours / week' },
  { value: 'fiveToFifteenHours', nl: '5–15 uur per week', en: '5–15 hours / week' },
  { value: 'fifteenPlusHours', nl: '15+ uur per week', en: '15+ hours / week' },
];

export default function PreSignupSnapshotWidget({ locale = 'en', onContinueToRegister }) {
  const isNl = locale === 'nl';
  const [startingPoint, setStartingPoint] = useState('vague_idea');
  const [answers, setAnswers] = useState({
    q_problem: '',
    q_who: '',
    q_evidence: 'none',
    q_runway: 'underThreeMonths',
    q_time: 'fiveToFifteenHours',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [preview, setPreview] = useState(null);

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    if (!answers.q_problem.trim() || !answers.q_who.trim()) {
      setError(
        isNl
          ? 'Beschrijf kort welk probleem je oplost en voor wie.'
          : 'Briefly describe the problem you solve and who experiences it.'
      );
      return;
    }
    setLoading(true);
    try {
      const response = await apiService.post('/v1/public/onboarding-preview', {
        starting_point: startingPoint,
        answers,
      });
      if (!response.success || !response.data?.preview) {
        setError(response.error || (isNl ? 'Preview kon niet worden berekend.' : 'Could not compute preview.'));
        return;
      }
      setPreview(response.data.preview);
      trackFunnelEvent('snapshot_preview_completed', locale);
    } catch {
      setError(isNl ? 'Netwerkfout tijdens stresstest.' : 'Network error during stress-test.');
    } finally {
      setLoading(false);
    }
  }

  function handleSaveAndSignup() {
    if (!preview) return;
    try {
      sessionStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ starting_point: startingPoint, answers, preview })
      );
    } catch {
      // Ignore storage failures in restricted browser environments.
    }
    onContinueToRegister?.();
  }

  return (
    <section
      id="venture-stress-test"
      aria-labelledby="presignup-widget-heading"
      className="border-t border-white/10 bg-[#050b16] py-20 text-slate-100"
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="mb-10 max-w-3xl">
          <div className="mb-3 inline-flex items-center gap-2 rounded-lg border border-cyan-300/25 bg-cyan-300/10 px-3 py-1.5 text-xs font-medium text-cyan-100">
            <Compass className="h-4 w-4" aria-hidden="true" />
            {isNl ? '60-seconden stresstest — geen account vereist' : '60-second stress-test — no account required'}
          </div>
          <h2 id="presignup-widget-heading" className="text-3xl font-bold tracking-tight text-white sm:text-4xl">
            {isNl
              ? 'Test eerst je grootste opstartrisico voordat je een account maakt.'
              : 'Diagnose your biggest startup risk before you even sign up.'}
          </h2>
          <p className="mt-3 text-base leading-7 text-slate-300">
            {isNl
              ? 'Vul 5 korte contextvragen in. Onze regel-engine toont direct je grootste risico, wat je nu nog niet moet bouwen en je beste startpunt — voor 0 credits.'
              : 'Answer 5 quick context prompts. Our rule engine surfaces your #1 risk, what NOT to build yet, and your recommended starting phase — at 0 credit cost.'}
          </p>
        </div>

        <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr]">
          <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-white/10 bg-[#0a1324] p-6">
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block text-xs font-semibold text-slate-200">
                {isNl ? 'Huidig vertrekpunt' : 'Current starting point'}
                <select
                  value={startingPoint}
                  onChange={(e) => setStartingPoint(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  {STARTING_POINT_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{isNl ? opt.nl : opt.en}</option>
                  ))}
                </select>
              </label>
              <label className="block text-xs font-semibold text-slate-200">
                {isNl ? 'Bewijs tot nu toe' : 'Evidence gathered so far'}
                <select
                  value={answers.q_evidence}
                  onChange={(e) => setAnswers((prev) => ({ ...prev, q_evidence: e.target.value }))}
                  className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  {EVIDENCE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{isNl ? opt.nl : opt.en}</option>
                  ))}
                </select>
              </label>
            </div>

            <label className="block text-xs font-semibold text-slate-200">
              {isNl ? 'Welk concreet probleem los je op?' : 'What concrete problem are you solving?'}
              <textarea
                rows={2}
                value={answers.q_problem}
                onChange={(e) => setAnswers((prev) => ({ ...prev, q_problem: e.target.value }))}
                placeholder={isNl ? 'Bijv. Huisartsen verliezen 6 uur/week aan handmatige declaraties' : 'e.g. Independent clinics lose 6 hours/week reconciling claims'}
                className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white placeholder:text-slate-500"
              />
            </label>

            <label className="block text-xs font-semibold text-slate-200">
              {isNl ? 'Wie ervaart dit probleem het hardst?' : 'Who experiences this problem most urgently?'}
              <input
                type="text"
                value={answers.q_who}
                onChange={(e) => setAnswers((prev) => ({ ...prev, q_who: e.target.value }))}
                placeholder={isNl ? 'Bijv. Praktijkmanagers bij tandarts- en huisartsenpraktijken (NL)' : 'e.g. Clinic managers with 3–15 staff in Europe'}
                className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white placeholder:text-slate-500"
              />
            </label>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block text-xs font-semibold text-slate-200">
                {isNl ? 'Persoonlijke runway' : 'Personal cash runway'}
                <select
                  value={answers.q_runway}
                  onChange={(e) => setAnswers((prev) => ({ ...prev, q_runway: e.target.value }))}
                  className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  {RUNWAY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{isNl ? opt.nl : opt.en}</option>
                  ))}
                </select>
              </label>
              <label className="block text-xs font-semibold text-slate-200">
                {isNl ? 'Beschikbare uren / week' : 'Weekly founder capacity'}
                <select
                  value={answers.q_time}
                  onChange={(e) => setAnswers((prev) => ({ ...prev, q_time: e.target.value }))}
                  className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  {TIME_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{isNl ? opt.nl : opt.en}</option>
                  ))}
                </select>
              </label>
            </div>

            {error && <p role="alert" className="text-xs font-medium text-rose-300">{error}</p>}

            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-400 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-60"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Rocket className="h-4 w-4" aria-hidden="true" />}
              {isNl ? 'Bereken mijn 60-seconden snapshot' : 'Run 60-second venture snapshot'}
            </button>
          </form>

          <div className="flex flex-col justify-between rounded-2xl border border-white/10 bg-[#08101f] p-6">
            {preview ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
                  <span className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
                    {isNl ? 'Jouw indicatieve snapshot' : 'Your indicative snapshot'}
                  </span>
                  <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2.5 py-0.5 text-xs font-semibold text-emerald-200">
                    {isNl ? `Aanbevolen fase: ${preview.recommended_phase}` : `Recommended Phase ${preview.recommended_phase}`}
                  </span>
                </div>

                {preview.regulatory_flag && (
                  <div className="rounded-lg border border-amber-400/30 bg-amber-400/10 p-3 text-xs text-amber-100">
                    {isNl
                      ? 'Regulatoire drempel gedetecteerd — controleer compliance voordat je live bouwt.'
                      : 'Regulated domain signal detected — verify compliance rules before building.'}
                  </div>
                )}

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                    {isNl ? 'Venture-stadium' : 'Venture stage'}
                  </h3>
                  <p className="mt-1 text-sm font-medium text-white">{preview.stage}</p>
                </div>

                <div className="rounded-xl border border-rose-400/25 bg-rose-400/10 p-3.5">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-rose-200">
                    <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                    {isNl ? 'Grootste huidige risico' : 'Biggest current risk'}
                  </div>
                  <p className="mt-1 text-sm text-rose-50">{preview.biggest_risk}</p>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-300">
                    {isNl ? 'Eerstvolgende concrete stap' : 'Concrete next step'}
                  </h3>
                  <p className="mt-1 text-sm text-slate-200">{preview.next_step}</p>
                </div>

                {preview.ai_execution_plan && (
                  <div className="rounded-xl border border-cyan-400/25 bg-cyan-400/10 p-3.5">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-cyan-200">
                      {isNl ? 'Wat AI direct voorbereidt' : 'AI prepares next'}
                    </h3>
                    <p className="mt-1 text-xs leading-5 text-slate-100">{preview.ai_execution_plan}</p>
                  </div>
                )}

                {preview.founder_direction_needed && (
                  <div className="rounded-xl border border-emerald-400/25 bg-emerald-400/10 p-3.5">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-200">
                      {isNl ? 'Jouw koers op hoofdlijnen' : 'Your top-level direction'}
                    </h3>
                    <p className="mt-1 text-xs leading-5 text-slate-100">{preview.founder_direction_needed}</p>
                  </div>
                )}

                {Array.isArray(preview.do_not_do_yet) && preview.do_not_do_yet.length > 0 && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      {isNl ? 'Wat je NU nog NIET moet doen' : 'What NOT to do yet'}
                    </h3>
                    <ul className="mt-1.5 space-y-1 text-xs text-slate-300">
                      {preview.do_not_do_yet.slice(0, 3).map((item) => (
                        <li key={item}>• {item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <button
                  type="button"
                  onClick={handleSaveAndSignup}
                  className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-lg border border-cyan-300/40 bg-cyan-300/15 px-4 py-2.5 text-sm font-semibold text-cyan-100 hover:bg-cyan-300/25"
                >
                  {isNl ? 'Bewaar snapshot & start met 15 gratis credits' : 'Save snapshot & unlock 15 verified credits'}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
            ) : (
              <div className="flex h-full flex-col justify-center space-y-4 py-4">
                <ShieldCheck className="h-9 w-9 text-cyan-300" aria-hidden="true" />
                <h3 className="text-lg font-semibold text-white">
                  {isNl ? 'AI-uitvoeringsengine — gestuurd op jouw koers op hoofdlijnen.' : 'AI execution engine — steered by your top-level direction.'}
                </h3>
                <p className="text-sm leading-6 text-slate-300">
                  {isNl
                    ? 'Zodra je de stresstest invult, bereidt de engine je route voor en neemt je keuzes direct mee naar je onboarding na registratie.'
                    : 'Submit the form on the left to see what AI will prepare for your venture. When you register afterwards, your direction carries straight into onboarding automatically.'}
                </p>
                <ul className="space-y-2 text-xs text-slate-400">
                  <li>• {isNl ? 'Aannames zonder klantbewijs blijven duidelijk gelabeld als hypothese.' : 'Assumptions without customer evidence stay strictly labeled as hypotheses.'}</li>
                  <li>• {isNl ? 'Gereguleerde sectoren (zorg, finance) krijgen expliciete compliance-checks.' : 'Regulated sectors (healthtech, fintech) trigger explicit review gates.'}</li>
                </ul>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
