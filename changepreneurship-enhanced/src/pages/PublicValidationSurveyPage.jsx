import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router';
import { ArrowUpRight, CheckCircle2, Loader2, ShieldCheck } from 'lucide-react';
import apiService from '../services/api';
import { useI18n } from '../contexts/I18nContext.jsx';

const FREQUENCIES = [
  { value: 'daily', en: 'Daily', nl: 'Dagelijks' },
  { value: 'weekly', en: 'Weekly', nl: 'Wekelijks' },
  { value: 'monthly', en: 'Monthly', nl: 'Maandelijks' },
  { value: 'rarely', en: 'Rarely', nl: 'Zelden' },
  { value: 'never', en: 'Never', nl: 'Nooit' },
];

export default function PublicValidationSurveyPage() {
  const { slug } = useParams();
  const { locale } = useI18n();
  const isNl = locale === 'nl';

  const [survey, setSurvey] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  const [painSeverity, setPainSeverity] = useState(4);
  const [problemFrequency, setProblemFrequency] = useState('weekly');
  const [currentWorkaround, setCurrentWorkaround] = useState('');
  const [openFeedback, setOpenFeedback] = useState('');
  const [wouldTrySolution, setWouldTrySolution] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiService
      .get(`/v1/public/validation-surveys/${encodeURIComponent(slug || '')}`)
      .then((res) => {
        if (!active) return;
        if (res.success && res.data?.survey) {
          setSurvey(res.data.survey);
          setNotFound(false);
        } else {
          setNotFound(true);
        }
      })
      .catch(() => {
        if (active) setNotFound(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [slug]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    if (openFeedback.trim().length < 5) {
      setError(
        isNl
          ? 'Geef kort aan wat je nu het lastigst vindt (minimaal 5 tekens).'
          : 'Please share a brief note on what is hardest today (at least 5 characters).'
      );
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiService.post(`/v1/public/validation-surveys/${encodeURIComponent(slug || '')}/respond`, {
        pain_severity: Number(painSeverity),
        problem_frequency: problemFrequency,
        current_workaround: currentWorkaround.trim() || undefined,
        open_feedback: openFeedback.trim(),
        would_try_solution: Boolean(wouldTrySolution),
      });
      if (res.success) {
        setSubmitted(true);
      } else {
        setError(res.error || (isNl ? 'Opslaan mislukt.' : 'Could not submit response.'));
      }
    } catch {
      setError(isNl ? 'Netwerkfout tijdens verzenden.' : 'Network error submitting feedback.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#060b16] px-4 py-12 text-slate-100">
      <div className="mx-auto max-w-xl">
        <div className="mb-8 flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-2 text-sm font-semibold text-white">
            <ArrowUpRight className="h-5 w-5 text-cyan-300" aria-hidden="true" />
            Changepreneurship
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-400/10 px-3 py-1 text-xs text-emerald-200">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            {isNl ? 'Anoniem onderzoek (geen e-mail vereist)' : 'Anonymous discovery (no email collected)'}
          </span>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#0b1325] p-6 shadow-2xl">
          {loading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-300">
              <Loader2 className="mr-2 h-5 w-5 animate-spin text-cyan-300" aria-hidden="true" />
              {isNl ? 'Vragenlijst laden…' : 'Loading validation prompt…'}
            </div>
          ) : notFound || !survey ? (
            <div className="space-y-4 py-6 text-center">
              <h1 className="text-xl font-bold text-white">
                {isNl ? 'Validatielink niet actief' : 'Validation link unavailable'}
              </h1>
              <p className="text-sm text-slate-300">
                {isNl
                  ? 'Deze feedbacklink is verlopen of gepauzeerd door de oprichter.'
                  : 'This discovery survey link is paused or no longer available.'}
              </p>
              <Link to="/" className="inline-block rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950">
                {isNl ? 'Bekijk Changepreneurship' : 'Explore Changepreneurship'}
              </Link>
            </div>
          ) : submitted ? (
            <div className="space-y-4 py-6 text-center">
              <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-300" aria-hidden="true" />
              <h1 className="text-xl font-bold text-white">
                {isNl ? 'Bedankt voor je eerlijke feedback!' : 'Thank you for sharing your perspective!'}
              </h1>
              <p className="text-sm leading-6 text-slate-300">
                {isNl
                  ? 'Jouw antwoord helpt direct bepalen of dit probleem echt opgelost moet worden — zonder giswerk.'
                  : 'Your input directly helps test whether this problem merits building a solution — evidence over guesswork.'}
              </p>
              <Link to="/" className="inline-block rounded-lg border border-white/15 bg-white/5 px-4 py-2 text-xs font-medium text-cyan-200 hover:bg-white/10">
                {isNl ? 'Test zelf een startup-idee →' : 'Stress-test your own startup idea →'}
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
                  {survey.target_segment || (isNl ? 'Klantvalidatie' : 'Customer problem validation')}
                </p>
                <h1 className="mt-1 text-2xl font-bold text-white">{survey.title}</h1>
                <p className="mt-2 rounded-xl border border-white/10 bg-white/[0.03] p-4 text-sm leading-6 text-slate-200">
                  {survey.problem_prompt}
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-200">
                  {isNl ? `Hoe groot is deze pijn voor jou? (${painSeverity}/5)` : `How painful is this problem for you? (${painSeverity}/5)`}
                </label>
                <div className="mt-2 flex gap-2">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button
                      key={n}
                      type="button"
                      onClick={() => setPainSeverity(n)}
                      className={`flex-1 rounded-lg border py-2 text-sm font-bold transition ${
                        painSeverity === n
                          ? 'border-cyan-400 bg-cyan-400/20 text-white'
                          : 'border-white/10 bg-slate-950 text-slate-400 hover:text-white'
                      }`}
                    >
                      {n}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label htmlFor="survey-frequency" className="block text-xs font-semibold text-slate-200">
                  {isNl ? 'Hoe vaak loop je hier tegenaan?' : 'How often does this occur?'}
                </label>
                <select
                  id="survey-frequency"
                  value={problemFrequency}
                  onChange={(e) => setProblemFrequency(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  {FREQUENCIES.map((opt) => (
                    <option key={opt.value} value={opt.value}>{isNl ? opt.nl : opt.en}</option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="survey-workaround" className="block text-xs font-semibold text-slate-200">
                  {isNl ? 'Hoe los je dit vandaag op? (optioneel)' : 'How do you work around this today? (optional)'}
                </label>
                <input
                  id="survey-workaround"
                  type="text"
                  maxLength={500}
                  value={currentWorkaround}
                  onChange={(e) => setCurrentWorkaround(e.target.value)}
                  placeholder={isNl ? 'Bijv. Excel, handmatig mailen, extern bureau...' : 'e.g. Spreadsheets, manual emails, external tool...'}
                  className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white placeholder:text-slate-500"
                />
              </div>

              <div>
                <label htmlFor="survey-feedback" className="block text-xs font-semibold text-slate-200">
                  {isNl ? 'Wat is het meest frustrerend of tijdrovend?' : 'What is the single hardest or most costly part?'} *
                </label>
                <textarea
                  id="survey-feedback"
                  rows={3}
                  required
                  maxLength={1500}
                  value={openFeedback}
                  onChange={(e) => setOpenFeedback(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white placeholder:text-slate-500"
                />
              </div>

              <label className="flex items-center gap-2.5 text-xs text-slate-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={wouldTrySolution}
                  onChange={(e) => setWouldTrySolution(e.target.checked)}
                  className="h-4 w-4 rounded border-white/25 bg-slate-950 accent-cyan-400"
                />
                <span>
                  {isNl
                    ? 'Ik zou een betere oplossing testen als die minimaal 50% tijd/kosten bespaart.'
                    : 'I would test a focused solution if it reliably removed this bottleneck.'}
                </span>
              </label>

              {error && <p role="alert" className="text-xs font-medium text-rose-300">{error}</p>}

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-lg bg-cyan-400 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-60"
              >
                {submitting ? (isNl ? 'Versturen…' : 'Submitting…') : (isNl ? 'Verstuur anonieme feedback' : 'Submit anonymous feedback')}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
