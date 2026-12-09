import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Edit3,
  FileText,
  Layers,
  Loader2,
  Lock,
  RefreshCw,
  RotateCcw,
  Scale,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import apiService from '../../services/api.js';
import { useI18n } from '../../contexts/I18nContext.jsx';
import { reviewAiUsageQuote } from '../../lib/aiUsageQuote.js';

const COPY = {
  en: {
    badge: 'Agentic Build Mode',
    title: 'Build My Launch Package',
    subtitle:
      'Synthesize 5 editable launch pillars grounded in your Venture Brain & deterministic math reality-checks (max 6 steps).',
    scopeNote:
      'Pre-launch scope only (019-FAB boundary): stops cleanly before ongoing daily bookkeeping, VAT filings, or operational invoicing.',
    trackLabel: 'Track',
    trackCommercial: 'Commercial Company',
    trackStichting: 'Dutch Stichting / ANBI',
    instructionsLabel: 'Optional focus instructions for this build',
    instructionsPlaceholder:
      'e.g., Focus on Dutch municipal pilot outreach and conservative Year-1 burn assumptions.',
    startAiBuild: 'Preview 2.5x AI Build Quote',
    buildingQuote: 'Calculating 2.5x quote…',
    runningBuild: 'Synthesizing launch package…',
    runFallback: 'Build with 0-credit Deterministic Templates',
    runningFallback: 'Assembling deterministic templates…',
    openRealityCheck: 'Open Reality-Check Drawer',
    realityBlocking: 'blocking math checks',
    realityWarnings: 'warnings',
    realityOk: 'Math checks aligned',
    consentTitle: 'Consent required before synthesis',
    consentAction: 'Grant consent and continue',
    consentGranting: 'Granting consent…',
    quoteTitle: 'Approve 2.5x Prepaid Usage Cap',
    quoteRefundNote:
      'Only completed steps are settled at actual provider token cost × 2.5. Unused credits are refunded automatically.',
    maxCredits: 'Max debit cap (credits)',
    maxPrice: 'Max debit cap (EUR)',
    availableBalance: 'Available wallet balance',
    monthlyCapRemaining: 'Monthly cap remaining',
    approveAndRun: 'Approve Cap & Build Package',
    cancelQuote: 'Cancel',
    capBlocked:
      'This build exceeds your configured per-action spending cap. Review billing limits or use the 0-credit deterministic templates.',
    insufficientCredits: 'Insufficient prepaid credits for AI synthesis.',
    goToBilling: 'Review Credits & Limits',
    stepsTitle: 'Bounded Synthesis Progress (<= 6 steps)',
    provenanceDraft: 'STATUS: DRAFT (does not unlock phases)',
    provenanceModel: 'PROVENANCE: MODEL_INFERENCE',
    provenanceTemplate: 'PROVENANCE: TEMPLATE',
    guardrailsPassed: 'ai_guardrails: passed',
    guardrailsBlocked: 'ai_guardrails: blocked',
    acceptSection: 'Accept draft',
    acceptedSection: 'Accepted (Draft)',
    editSection: 'Edit',
    saveSection: 'Save changes (0 credits)',
    cancelEdit: 'Cancel',
    regenerateSection: 'Regenerate pillar',
    rollbackJob: 'Rollback entire build',
    rollingBack: 'Rolling back…',
    rolledBackNotice: 'This build was rolled back to the pre-build PostgreSQL snapshot.',
    pollStatus: 'Refresh job status',
    openAssumptions: 'Open assumptions requiring real-world evidence',
    nextValidation: 'Next validation step',
    partialNotice:
      'Partial synthesis completed: only completed steps were settled at 2.5x and unused credits were refunded.',
    costSettled: 'Settled credits',
    costRefunded: 'Refunded reserve',
    noJobYet:
      'Run either a 2.5x metered AI synthesis (with pre-flight cap approval) or the 0-credit deterministic template builder.',
  },
  nl: {
    badge: 'Agentic Build Mode',
    title: 'Bouw Mijn Lanceerpakket',
    subtitle:
      'Stel 5 bewerkbare lanceerpijlers op vanuit je Venture Brain en deterministische rekencontroles (max 6 stappen).',
    scopeNote:
      'Alleen pre-launch scope (019-FAB grens): stopt vóór doorlopende dagelijkse boekhouding, btw-aangiften of operationele facturatie.',
    trackLabel: 'Track',
    trackCommercial: 'Commerciële Onderneming',
    trackStichting: 'Nederlandse Stichting / ANBI',
    instructionsLabel: 'Optionele focusinstructies voor deze build',
    instructionsPlaceholder:
      'Bijv. focus op gemeentelijke pilot-acquisitie en voorzichtige jaar-1 burn-aannames.',
    startAiBuild: 'Bekijk 2,5x AI-buildofferte',
    buildingQuote: 'Offerte (2,5x) berekenen…',
    runningBuild: 'Lanceerpakket wordt opgebouwd…',
    runFallback: 'Bouw met 0-credit Deterministische Sjablonen',
    runningFallback: 'Deterministische sjablonen opbouwen…',
    openRealityCheck: 'Open Rekencheck Drawer',
    realityBlocking: 'blokkerende rekenchecks',
    realityWarnings: 'waarschuwingen',
    realityOk: 'Cijfers kloppen',
    consentTitle: 'Toestemming vereist voor synthese',
    consentAction: 'Geef toestemming en ga door',
    consentGranting: 'Toestemming opslaan…',
    quoteTitle: 'Keur 2,5x Prepaid Gebruiksplafond Goed',
    quoteRefundNote:
      'Alleen voltooide stappen worden afgerekend tegen werkelijke tokenkosten × 2,5. Ongebruikte credits worden automatisch teruggestort.',
    maxCredits: 'Max afschrijving (credits)',
    maxPrice: 'Max afschrijving (EUR)',
    availableBalance: 'Beschikbaar saldo',
    monthlyCapRemaining: 'Resterend maandplafond',
    approveAndRun: 'Keur Plafond Goed & Bouw',
    cancelQuote: 'Annuleren',
    capBlocked:
      'Deze build overschrijdt je ingestelde limiet per actie. Pas je limieten aan of gebruik de 0-credit deterministische sjablonen.',
    insufficientCredits: 'Onvoldoende prepaid credits voor AI-synthese.',
    goToBilling: 'Bekijk Credits & Limieten',
    stepsTitle: 'Begrensde Synthesevoortgang (<= 6 stappen)',
    provenanceDraft: 'STATUS: DRAFT (ontgrendelt geen fasen)',
    provenanceModel: 'HERKOMST: MODEL_INFERENCE',
    provenanceTemplate: 'HERKOMST: TEMPLATE',
    guardrailsPassed: 'ai_guardrails: geslaagd',
    guardrailsBlocked: 'ai_guardrails: geblokkeerd',
    acceptSection: 'Accepteer concept',
    acceptedSection: 'Geaccepteerd (Concept)',
    editSection: 'Bewerken',
    saveSection: 'Wijzigingen opslaan (0 credits)',
    cancelEdit: 'Annuleren',
    regenerateSection: 'Genereer pijler opnieuw',
    rollbackJob: 'Draai volledige build terug',
    rollingBack: 'Terugdraaien…',
    rolledBackNotice: 'Deze build is teruggedraaid naar de PostgreSQL-snapshot van vóór de build.',
    pollStatus: 'Ververs jobstatus',
    openAssumptions: 'Open aannames die praktijkbewijs vereisen',
    nextValidation: 'Volgende validatiestap',
    partialNotice:
      'Gedeeltelijke synthese voltooid: alleen voltooide stappen zijn afgerekend tegen 2,5x en ongebruikte credits zijn teruggestort.',
    costSettled: 'Afgerekende credits',
    costRefunded: 'Teruggestorte reservering',
    noJobYet:
      'Start een 2,5x AI-synthese (met vooraf goedgekeurd plafond) of kies de 0-credit deterministische sjabloonbouwer.',
  },
};

export default function AgenticBuildWorkspace({
  entityTrack: propTrack = null,
  onOpenRealityCheck = null,
  onRealityChecksUpdated = null,
}) {
  const { locale } = useI18n();
  const isNl = locale === 'nl';
  const copy = isNl ? COPY.nl : COPY.en;

  const [entityTrack, setEntityTrack] = useState(
    String(propTrack || 'COMMERCIAL').toUpperCase() === 'STICHTING' ? 'STICHTING' : 'COMMERCIAL',
  );
  const [instructions, setInstructions] = useState('');
  const [job, setJob] = useState(null);
  const [quote, setQuote] = useState(null);
  const [pendingParams, setPendingParams] = useState(null);
  const [busyMode, setBusyMode] = useState(null); // 'quote' | 'ai' | 'deterministic' | 'rollback' | 'save' | null
  const [errorState, setErrorState] = useState(null);
  const [consentRequired, setConsentRequired] = useState(null);
  const [grantingConsent, setGrantingConsent] = useState(false);
  const [editingPillarId, setEditingPillarId] = useState(null);
  const [editSummary, setEditSummary] = useState('');
  const [editSections, setEditSections] = useState([]);
  const pollTimerRef = useRef(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (pollTimerRef.current) clearTimeout(pollTimerRef.current);
    };
  }, []);

  const syncRealityChecks = useCallback(
    (nextJob) => {
      if (nextJob?.reality_checks && typeof onRealityChecksUpdated === 'function') {
        onRealityChecksUpdated(nextJob.reality_checks);
      }
    },
    [onRealityChecksUpdated],
  );

  const pollJob = useCallback(
    async (jobId) => {
      if (!jobId) return;
      const res = await apiService.get(`/ai/agentic-build/${jobId}`, { skipCache: true });
      if (!mountedRef.current) return;
      if (res.success && res.data?.job) {
        setJob(res.data.job);
        syncRealityChecks(res.data.job);
        if (['QUEUED', 'RUNNING'].includes(res.data.job.status)) {
          pollTimerRef.current = setTimeout(() => {
            pollJob(jobId);
          }, 1500);
        }
      }
    },
    [syncRealityChecks],
  );

  const runBuildRequest = useCallback(
    async ({
      mode = 'ai_synthesis',
      pillars = null,
      approved = false,
      approvalToken = null,
    } = {}) => {
      setErrorState(null);
      setConsentRequired(null);
      setBusyMode(mode === 'deterministic_template' ? 'deterministic' : approved ? 'ai' : 'quote');
      const payload = {
        mode,
        entity_track: entityTrack,
        ...(instructions.trim() ? { instructions: instructions.trim() } : {}),
        ...(Array.isArray(pillars) && pillars.length ? { pillars } : {}),
        ...(approved && approvalToken ? { approved: true, approval_token: approvalToken } : {}),
      };
      try {
        const res = await apiService.post('/ai/agentic-build', payload);
        if (!mountedRef.current) return;

        if (res.success && res.data?.job) {
          setQuote(null);
          setPendingParams(null);
          setJob(res.data.job);
          syncRealityChecks(res.data.job);
          if (['QUEUED', 'RUNNING'].includes(res.data.job.status) && res.data.job.job_id) {
            pollJob(res.data.job.job_id);
          }
          return;
        }

        if (res.status === 428 && res.data?.approval_required) {
          setQuote(res.data.quote || null);
          setPendingParams({ mode, pillars });
          return;
        }

        if (res.consentRequired) {
          setConsentRequired(
            Array.isArray(res.consentRequired) ? res.consentRequired : [res.consentRequired],
          );
          setPendingParams({ mode, pillars });
          return;
        }

        if (res.status === 402 && res.requiresCredits) {
          setErrorState({ requiresCredits: true, message: copy.insufficientCredits });
          return;
        }

        if (res.data?.error_code === 'PER_ACTION_SPENDING_CAP_BLOCKED') {
          setQuote(null);
          setErrorState({ capBlocked: true, message: copy.capBlocked });
          return;
        }

        setErrorState({
          message: res.error || res.data?.error || 'Agentic build failed.',
        });
      } finally {
        if (mountedRef.current) setBusyMode(null);
      }
    },
    [copy.capBlocked, copy.insufficientCredits, entityTrack, instructions, pollJob, syncRealityChecks],
  );

  const grantConsentAndRetry = async () => {
    if (!consentRequired?.length) return;
    setGrantingConsent(true);
    setErrorState(null);
    try {
      const res = await apiService.post('/v1/consent/grant', { categories: consentRequired });
      if (!mountedRef.current) return;
      if (res.success) {
        const nextParams = pendingParams || { mode: 'ai_synthesis', pillars: null };
        setConsentRequired(null);
        await runBuildRequest(nextParams);
      } else {
        setErrorState({ message: res.error || 'Could not save consent.' });
      }
    } finally {
      if (mountedRef.current) setGrantingConsent(false);
    }
  };

  const handleSavePillar = async (pillarId, { sections, summary, accepted } = {}) => {
    if (!job?.job_id) return;
    setBusyMode('save');
    setErrorState(null);
    try {
      const res = await apiService.post('/ai/agentic-build', {
        action: 'update_pillar',
        job_id: job.job_id,
        pillar_id: pillarId,
        ...(sections !== undefined ? { sections } : {}),
        ...(summary !== undefined ? { summary } : {}),
        ...(typeof accepted === 'boolean' ? { accepted } : {}),
      });
      if (!mountedRef.current) return;
      if (res.success && res.data?.job) {
        setJob(res.data.job);
        setEditingPillarId(null);
      } else {
        setErrorState({ message: res.error || 'Could not save pillar draft.' });
      }
    } finally {
      if (mountedRef.current) setBusyMode(null);
    }
  };

  const handleRollback = async () => {
    if (!job?.job_id) return;
    setBusyMode('rollback');
    setErrorState(null);
    try {
      const res = await apiService.post(`/ai/agentic-build/${job.job_id}/rollback`, {});
      if (!mountedRef.current) return;
      if (res.success && res.data?.job) {
        setJob(res.data.job);
      } else {
        setErrorState({ message: res.error || 'Could not roll back build job.' });
      }
    } finally {
      if (mountedRef.current) setBusyMode(null);
    }
  };

  const reviewedQuote = quote ? reviewAiUsageQuote(quote, locale) : null;
  const canApproveQuote = Boolean(
    reviewedQuote?.valid
      && quote?.sufficient_credits === true
      && quote?.within_monthly_cap === true
      && quote?.blocked_by_per_action_cap === false,
  );
  const rc = job?.reality_checks || null;
  const rcBlocking = rc?.blocking_count ?? 0;
  const rcWarnings = rc?.warning_count ?? 0;

  return (
    <section
      className="rounded-xl border border-border bg-card p-5 space-y-5"
      data-testid="agentic-build-workspace"
    >
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-0.5 rounded-full bg-primary/10 text-primary border border-primary/25">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              {copy.badge}
            </span>
            <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full border border-border bg-muted text-muted-foreground">
              {copy.provenanceDraft}
            </span>
          </div>
          <h2 className="text-lg font-bold text-foreground">{copy.title}</h2>
          <p className="text-xs text-muted-foreground max-w-2xl">{copy.subtitle}</p>
          <p className="text-[11px] text-muted-foreground">{copy.scopeNote}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {typeof onOpenRealityCheck === 'function' && (
            <button
              type="button"
              onClick={() => onOpenRealityCheck(rc)}
              data-testid="agentic-build-open-reality-check"
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-2 text-xs font-semibold text-foreground hover:bg-muted"
            >
              <Scale className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>{copy.openRealityCheck}</span>
              {rc && (
                <span
                  className={`ml-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold ${
                    rcBlocking > 0
                      ? 'bg-red-500/15 text-red-700'
                      : rcWarnings > 0
                        ? 'bg-amber-500/15 text-amber-800'
                        : 'bg-emerald-500/15 text-emerald-700'
                  }`}
                >
                  {rcBlocking > 0
                    ? `${rcBlocking} ${copy.realityBlocking}`
                    : rcWarnings > 0
                      ? `${rcWarnings} ${copy.realityWarnings}`
                      : copy.realityOk}
                </span>
              )}
            </button>
          )}
        </div>
      </div>

      {/* Controls */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 rounded-xl border border-border bg-background/60 p-4">
        <div className="space-y-1.5">
          <span className="text-xs font-semibold text-foreground">{copy.trackLabel}</span>
          <div className="flex rounded-lg border border-border bg-background p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setEntityTrack('COMMERCIAL')}
              className={`flex-1 px-2.5 py-1.5 rounded-md font-medium ${
                entityTrack === 'COMMERCIAL' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'
              }`}
            >
              {copy.trackCommercial}
            </button>
            <button
              type="button"
              onClick={() => setEntityTrack('STICHTING')}
              className={`flex-1 px-2.5 py-1.5 rounded-md font-medium ${
                entityTrack === 'STICHTING' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'
              }`}
            >
              {copy.trackStichting}
            </button>
          </div>
        </div>

        <label className="md:col-span-2 space-y-1.5 block">
          <span className="text-xs font-semibold text-foreground">{copy.instructionsLabel}</span>
          <input
            type="text"
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            placeholder={copy.instructionsPlaceholder}
            maxLength={500}
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs text-foreground"
          />
        </label>

        <div className="md:col-span-3 flex flex-wrap items-center gap-2.5 pt-1">
          <button
            type="button"
            disabled={Boolean(busyMode)}
            onClick={() => runBuildRequest({ mode: 'ai_synthesis' })}
            data-testid="agentic-build-quote-btn"
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-60"
          >
            {busyMode === 'quote' || busyMode === 'ai' ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>
              {busyMode === 'quote'
                ? copy.buildingQuote
                : busyMode === 'ai'
                  ? copy.runningBuild
                  : copy.startAiBuild}
            </span>
          </button>

          <button
            type="button"
            disabled={Boolean(busyMode)}
            onClick={() => runBuildRequest({ mode: 'deterministic_template' })}
            data-testid="agentic-build-fallback-btn"
            className="inline-flex items-center gap-2 rounded-lg border border-border bg-background px-4 py-2 text-xs font-semibold text-foreground hover:bg-muted disabled:opacity-60"
          >
            {busyMode === 'deterministic' ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Layers className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
            )}
            <span>{busyMode === 'deterministic' ? copy.runningFallback : copy.runFallback}</span>
          </button>
        </div>
      </div>

      {/* Consent Gate */}
      {consentRequired && (
        <div
          className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-4 space-y-2.5 text-xs"
          data-testid="agentic-build-consent-prompt"
        >
          <div className="flex items-center gap-2 font-bold text-foreground">
            <Lock className="h-4 w-4 text-amber-700" aria-hidden="true" />
            <span>{copy.consentTitle}: {consentRequired.join(', ')}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={grantingConsent}
              onClick={grantConsentAndRetry}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3 py-1.5 font-semibold text-primary-foreground"
            >
              {grantingConsent ? copy.consentGranting : copy.consentAction}
            </button>
            <button
              type="button"
              onClick={() => runBuildRequest({ mode: 'deterministic_template' })}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-1.5 font-semibold text-foreground"
            >
              {copy.runFallback}
            </button>
          </div>
        </div>
      )}

      {/* 2.5x Pre-Execution Cost & Max Debit Cap Approval */}
      {quote && (
        <div
          className="rounded-xl border border-primary/35 bg-primary/5 p-4 space-y-3"
          data-testid="agentic-build-cost-approval"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-foreground">{copy.quoteTitle}</h3>
            <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-primary/15 text-primary">
              {quote.markup_multiplier}x token billing
            </span>
          </div>
          <p className="text-xs text-muted-foreground">{copy.quoteRefundNote}</p>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
            <div className="rounded-lg border border-border bg-background p-2.5">
              <p className="text-[11px] text-muted-foreground">{copy.maxCredits}</p>
              <p className="font-bold text-foreground">{reviewedQuote?.maximumCredits ?? '—'}</p>
            </div>
            <div className="rounded-lg border border-border bg-background p-2.5">
              <p className="text-[11px] text-muted-foreground">{copy.maxPrice}</p>
              <p className="font-bold text-foreground">€{reviewedQuote?.maximumPrice ?? '—'}</p>
            </div>
            <div className="rounded-lg border border-border bg-background p-2.5">
              <p className="text-[11px] text-muted-foreground">{copy.availableBalance}</p>
              <p className="font-bold text-foreground">{reviewedQuote?.availableCredits ?? '—'}</p>
            </div>
            <div className="rounded-lg border border-border bg-background p-2.5">
              <p className="text-[11px] text-muted-foreground">{copy.monthlyCapRemaining}</p>
              <p className="font-bold text-foreground">
                {quote.monthly_cap === null ? '∞' : reviewedQuote?.monthlyRemaining ?? '—'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              disabled={!canApproveQuote || Boolean(busyMode)}
              onClick={() =>
                runBuildRequest({
                  ...(pendingParams || { mode: 'ai_synthesis' }),
                  approved: true,
                  approvalToken: quote.approval_token,
                })
              }
              data-testid="agentic-build-approve-btn"
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50"
            >
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{copy.approveAndRun}</span>
            </button>
            <button
              type="button"
              onClick={() => runBuildRequest({ mode: 'deterministic_template' })}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-2 text-xs font-semibold text-foreground"
            >
              {copy.runFallback}
            </button>
            <button
              type="button"
              onClick={() => setQuote(null)}
              className="text-xs font-medium text-muted-foreground hover:underline px-2 py-1"
            >
              {copy.cancelQuote}
            </button>
            {(!quote.sufficient_credits || !quote.within_monthly_cap) && (
              <Link to="/billing" className="text-xs font-semibold text-primary hover:underline ml-auto">
                {copy.goToBilling}
              </Link>
            )}
          </div>
        </div>
      )}

      {/* Error Notice */}
      {errorState && (
        <div
          role="alert"
          className="rounded-xl border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-700 flex flex-wrap items-center justify-between gap-2"
        >
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorState.message}</span>
          </div>
          <div className="flex items-center gap-3">
            {(errorState.requiresCredits || errorState.capBlocked) && (
              <Link to="/billing" className="font-semibold underline">
                {copy.goToBilling}
              </Link>
            )}
            <button
              type="button"
              onClick={() => runBuildRequest({ mode: 'deterministic_template' })}
              className="font-semibold underline"
            >
              {copy.runFallback}
            </button>
          </div>
        </div>
      )}

      {/* Active Build Job Output */}
      {!job ? (
        <div className="rounded-xl border border-dashed border-border p-4 text-xs text-muted-foreground flex items-center gap-2">
          <FileText className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{copy.noJobYet}</span>
        </div>
      ) : (
        <div className="space-y-4" data-testid="agentic-build-job-result">
          {/* Job Summary & Rollback Header */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-background p-3.5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono font-bold text-foreground">{job.job_id}</span>
              <span className="px-2 py-0.5 rounded-full border border-border bg-muted font-semibold">
                {job.status}
              </span>
              <span className="px-2 py-0.5 rounded-full border border-primary/25 bg-primary/10 text-primary font-semibold">
                {job.provenance === 'TEMPLATE' ? copy.provenanceTemplate : copy.provenanceModel}
              </span>
              <span className="px-2 py-0.5 rounded-full border border-amber-500/35 bg-amber-500/10 text-amber-800 font-semibold">
                {copy.provenanceDraft}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {job.cost_summary && (
                <span className="text-muted-foreground">
                  {copy.costSettled}: <strong>{job.cost_summary.settled_credits ?? 0}</strong> ·{' '}
                  {copy.costRefunded}: <strong>{job.cost_summary.refunded_credits ?? 0}</strong>
                </span>
              )}
              <button
                type="button"
                onClick={() => pollJob(job.job_id)}
                className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-1.5 font-medium text-foreground hover:bg-muted"
              >
                <RefreshCw className="h-3 w-3" aria-hidden="true" />
                <span>{copy.pollStatus}</span>
              </button>
              {job.rollback_available && (
                <button
                  type="button"
                  disabled={busyMode === 'rollback'}
                  onClick={handleRollback}
                  data-testid="agentic-build-rollback-btn"
                  className="inline-flex items-center gap-1 rounded-lg border border-red-500/35 bg-red-500/10 px-2.5 py-1.5 font-semibold text-red-700 hover:bg-red-500/15"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  <span>{busyMode === 'rollback' ? copy.rollingBack : copy.rollbackJob}</span>
                </button>
              )}
            </div>
          </div>

          {job.status === 'ROLLED_BACK' && (
            <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-xs font-medium text-amber-800">
              {copy.rolledBackNotice}
            </div>
          )}

          {job.status === 'PARTIAL' && (
            <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-xs font-medium text-amber-800">
              {copy.partialNotice}
            </div>
          )}

          {/* Bounded Step Progress */}
          {Array.isArray(job.steps) && job.steps.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                {copy.stepsTitle}
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {job.steps.map((st) => (
                  <div
                    key={`${st.step}-${st.pillar_id}`}
                    className="rounded-lg border border-border bg-background/75 px-3 py-2 text-xs flex items-center justify-between gap-2"
                  >
                    <span className="truncate font-medium text-foreground">
                      {st.step}. {st.label}
                    </span>
                    <span
                      className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full shrink-0 ${
                        st.status === 'COMPLETED'
                          ? 'bg-emerald-500/15 text-emerald-700'
                          : 'bg-red-500/15 text-red-700'
                      }`}
                    >
                      {st.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 5 Editable Launch Pillars */}
          <div className="space-y-3">
            {(job.pillars || []).map((pillar) => {
              const isEditing = editingPillarId === pillar.pillar_id;
              const guardrailsPassed = pillar.ai_guardrails?.passed !== false;
              return (
                <article
                  key={pillar.pillar_id}
                  data-testid={`agentic-pillar-${pillar.pillar_id}`}
                  className="rounded-xl border border-border bg-background p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <h3 className="text-sm font-bold text-foreground">
                          {isNl ? pillar.title_nl || pillar.title : pillar.title}
                        </h3>
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full border border-border bg-muted text-foreground">
                          {pillar.status}
                        </span>
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full border border-primary/25 bg-primary/10 text-primary">
                          {pillar.provenance}
                        </span>
                        <span
                          className={`inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full ${
                            guardrailsPassed
                              ? 'bg-emerald-500/15 text-emerald-700'
                              : 'bg-red-500/15 text-red-700'
                          }`}
                        >
                          <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                          {guardrailsPassed ? copy.guardrailsPassed : copy.guardrailsBlocked}
                        </span>
                      </div>
                      <p className="text-xs text-muted-foreground">{pillar.summary}</p>
                    </div>

                    {job.status !== 'ROLLED_BACK' && (
                      <div className="flex flex-wrap items-center gap-1.5 text-xs">
                        <button
                          type="button"
                          disabled={Boolean(busyMode)}
                          onClick={() =>
                            handleSavePillar(pillar.pillar_id, {
                              accepted: !pillar.accepted_by_user,
                            })
                          }
                          className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 font-semibold ${
                            pillar.accepted_by_user
                              ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-700'
                              : 'border-border bg-card text-foreground'
                          }`}
                        >
                          <Check className="h-3 w-3" aria-hidden="true" />
                          <span>{pillar.accepted_by_user ? copy.acceptedSection : copy.acceptSection}</span>
                        </button>
                        <button
                          type="button"
                          disabled={Boolean(busyMode)}
                          onClick={() => {
                            setEditingPillarId(pillar.pillar_id);
                            setEditSummary(pillar.summary || '');
                            setEditSections(
                              (pillar.sections || []).map((s) => ({ ...s })),
                            );
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-border bg-card px-2.5 py-1 font-medium text-foreground hover:bg-muted"
                        >
                          <Edit3 className="h-3 w-3" aria-hidden="true" />
                          <span>{copy.editSection}</span>
                        </button>
                        <button
                          type="button"
                          disabled={Boolean(busyMode)}
                          onClick={() =>
                            runBuildRequest({
                              mode: job.mode || 'ai_synthesis',
                              pillars: [pillar.pillar_id],
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-border bg-card px-2.5 py-1 font-medium text-foreground hover:bg-muted"
                        >
                          <RefreshCw className="h-3 w-3" aria-hidden="true" />
                          <span>{copy.regenerateSection}</span>
                        </button>
                      </div>
                    )}
                  </div>

                  {isEditing ? (
                    <div className="space-y-3 rounded-lg border border-primary/25 bg-primary/5 p-3 text-xs">
                      <textarea
                        rows={2}
                        value={editSummary}
                        onChange={(e) => setEditSummary(e.target.value)}
                        className="w-full rounded-lg border border-border bg-background p-2 text-foreground"
                      />
                      {editSections.map((sec, idx) => (
                        <div key={sec.id || idx} className="space-y-1">
                          <input
                            type="text"
                            value={sec.heading}
                            onChange={(e) => {
                              const next = [...editSections];
                              next[idx] = { ...next[idx], heading: e.target.value };
                              setEditSections(next);
                            }}
                            className="w-full rounded-lg border border-border bg-background px-2.5 py-1 font-semibold text-foreground"
                          />
                          <textarea
                            rows={3}
                            value={sec.body}
                            onChange={(e) => {
                              const next = [...editSections];
                              next[idx] = { ...next[idx], body: e.target.value };
                              setEditSections(next);
                            }}
                            className="w-full rounded-lg border border-border bg-background p-2 text-foreground"
                          />
                        </div>
                      ))}
                      <div className="flex gap-2">
                        <button
                          type="button"
                          disabled={busyMode === 'save'}
                          onClick={() =>
                            handleSavePillar(pillar.pillar_id, {
                              summary: editSummary,
                              sections: editSections,
                            })
                          }
                          className="rounded-lg bg-primary px-3 py-1.5 font-semibold text-primary-foreground"
                        >
                          {copy.saveSection}
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingPillarId(null)}
                          className="rounded-lg border border-border bg-background px-3 py-1.5 font-medium text-foreground"
                        >
                          {copy.cancelEdit}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                      {(pillar.sections || []).map((sec) => (
                        <div
                          key={sec.id}
                          className="rounded-lg border border-border/80 bg-card/60 p-3 text-xs space-y-1"
                        >
                          <p className="font-semibold text-foreground">{sec.heading}</p>
                          <p className="text-muted-foreground leading-relaxed">{sec.body}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  {(pillar.open_assumptions?.length > 0 || pillar.next_validation_action) && (
                    <div className="rounded-lg border border-border/70 bg-muted/40 p-2.5 text-xs space-y-1">
                      {pillar.open_assumptions?.length > 0 && (
                        <div>
                          <span className="font-semibold text-foreground">{copy.openAssumptions}: </span>
                          <span className="text-muted-foreground">
                            {pillar.open_assumptions.join(' · ')}
                          </span>
                        </div>
                      )}
                      {pillar.next_validation_action && (
                        <div>
                          <span className="font-semibold text-foreground">{copy.nextValidation}: </span>
                          <span className="text-muted-foreground">{pillar.next_validation_action}</span>
                        </div>
                      )}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
