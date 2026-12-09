/**
 * Optional, explicitly requested AI advisory report. Provider-backed requests
 * remain subject to server consent, pricing, prepaid-credit and session checks.
 * Report estimates are not verified evidence or authorization to advance.
 */
import React, { useEffect, useRef, useState, useCallback } from "react";
import { Link, useNavigate } from "react-router";
import {
  ArrowLeft,
  Brain,
  CheckCircle2,
  Sparkles,
  AlertTriangle,
  Lock,
  RefreshCw,
  Loader2,
  Scale,
} from "lucide-react";
import {
  Chart,
  Filler,
  Legend,
  LineElement,
  PointElement,
  RadarController,
  RadialLinearScale,
  Tooltip,
} from "chart.js";
import { Button } from "@/components/ui/button.jsx";
import { useAuth } from "@/contexts/AuthContext.jsx";
import { useRetryCooldown } from "@/hooks/useRetryCooldown.js";
import apiService from "@/services/api.js";
import { sanitizeInsightHtml } from "@/lib/sanitize.js";
import {
  createRetryDeadline,
  persistRetryDeadline,
  readRetryDeadline,
} from "@/utils/retryCooldown.js";
import { useI18n } from '@/contexts/I18nContext.jsx';
import { useTheme } from '@/contexts/ThemeContext.jsx';
import { reviewAiUsageQuote } from '@/lib/aiUsageQuote.js';
import { createInsightsRequestGate } from './insightsExecutionState.js';
import RealityCheckDrawer from '@/components/venture/RealityCheckDrawer.jsx';
import "./AIInsightsPage.css";

Chart.register(RadarController, RadialLinearScale, PointElement, LineElement, Filler, Tooltip, Legend);

const AI_INSIGHTS_RETRY_STORAGE_PREFIX = 'changepreneurship_ai_insights_retry_at';

// ---------------------------------------------------------------------------
// Dimension labels only; every report value comes from the backend
// ---------------------------------------------------------------------------
const ENT_LABELS = [
  "Motivation", "Personality", "Values", "Self-Awareness",
  "Life Support", "Resources", "Passion", "Skills",
  "Vision", "Leadership", "Team Building", "Culture",
];
const VEN_LABELS = [
  "Market Demand", "Problem-Solution Fit", "Business Model", "Strategic Thinking",
  "Positioning", "Customer Validation", "Competitive Analysis", "Market Sizing",
];
const ENT_LABEL_KEYS = [
  "motivation", "personality", "values", "selfAwareness",
  "lifeSupport", "resources", "passion", "skills",
  "vision", "leadership", "teamBuilding", "culture",
];
const VEN_LABEL_KEYS = [
  "marketDemand", "problemSolutionFit", "businessModel", "strategicThinking",
  "positioning", "customerValidation", "competitiveAnalysis", "marketSizing",
];

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
// Same score thresholds as before, with CSS variables adapting between Obsidian Navy and Light Mode.
const scoreColorCss = score => score >= 80 ? 'var(--ai-good, #23745d)' : score >= 65 ? 'var(--ai-warning, #8a5713)' : 'var(--ai-risk, #ad3f35)';
const scoreClass = (s) => {
  if (s >= 80) return "green";
  if (s >= 65) return "orange";
  return "red";
};
const radarVals = (radarObj, labels) =>
  labels.map((l) => (radarObj && radarObj[l] != null ? radarObj[l] : 0));

const buildRadarOptions = (isObsidian) => ({
  responsive: true,
  plugins: { legend: { display: false } },
  scales: {
    r: {
      grid: { color: isObsidian ? "rgba(96, 165, 250, 0.20)" : "#dce5e9" },
      angleLines: { color: isObsidian ? "rgba(96, 165, 250, 0.20)" : "#dce5e9" },
      pointLabels: { color: isObsidian ? "#cbd5e1" : "#536775", font: { size: 13, family: 'Segoe UI, system-ui, sans-serif' } },
      ticks: { display: false },
      suggestedMin: 0,
      suggestedMax: 100,
    },
  },
});

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

const MiniBar = ({ label, value, colorClass = "orange" }) => (
  <div className="ai7-mini-row">
    <span>{label}</span>
    <div className="ai7-mini-track">
      <div className={`ai7-fill-${colorClass}`} style={{ width: `${value}%` }} />
    </div>
    <strong style={{ color: scoreColorCss(value) }}>{value}</strong>
  </div>
);

const PhaseCard = ({ card, accent }) => (
  <div className="exp-card" style={{ borderColor: `${accent}20` }}>
    <div className="ec-top">
      <h4>{card.name}</h4>
      <span className={`ec-score ${scoreClass(card.score)}`}>{card.score}</span>
    </div>
    <div className="ec-bar">
      <div className="ec-fill" style={{ width: `${card.score}%`, background: scoreColorCss(card.score) }} />
    </div>
    <div className="ec-desc">{card.description}</div>
    {card.subs?.length > 0 && (
      <div className="ec-subs">
        {card.subs.map((s) => <MiniBar key={s.name} label={s.name} value={s.score} />)}
      </div>
    )}
  </div>
);

const ConnCard = ({ item, type }) => {
  const { t } = useI18n();
  const isPot = type === "potential";
  const leftLabel  = t(isPot ? 'insights.yourStrength' : 'insights.entrepreneur');
  const rightLabel = t(isPot ? 'insights.ventureGap' : 'insights.venture');
  const leftDim    = isPot ? item.strength_dim  : item.ent_dim;
  const leftScore  = isPot ? item.strength_score : item.ent_score;
  const rightDim   = isPot ? item.gap_dim   : item.ven_dim;
  const rightScore = isPot ? item.gap_score  : item.ven_score;
  return (
    <div className={`conn-card ${type === "potential" ? "potential" : type}`}>
      <div className="cc-row">
        <div className="cc-side">
          <div className="cc-tag orange">{leftLabel}</div>
          <div className="cc-dim">{leftDim}</div>
          <div className={`cc-score-val ${scoreClass(+leftScore || 0)}`}>{leftScore}</div>
        </div>
        <div className="cc-mid">
          <div className={`cc-connector ${type}`} />
          <div className={`cc-badge ${type}`}>{item.relation}</div>
        </div>
        <div className="cc-side" style={{ textAlign: "right" }}>
          <div className="cc-tag blue">{rightLabel}</div>
          <div className="cc-dim">{rightDim}</div>
          <div className={`cc-score-val ${typeof rightScore === "number" ? scoreClass(rightScore) : "orange"}`}>
            {rightScore}
          </div>
        </div>
      </div>
      <div className="cc-insight" dangerouslySetInnerHTML={{ __html: sanitizeInsightHtml(item.insight) }} />
      {type === "risk" && item.action && (
        <div className="cc-action risk-btn"><AlertTriangle aria-hidden="true" />{item.action}</div>
      )}
    </div>
  );
};

const LoadingState = ({ preparingQuote = false }) => {
  const { t } = useI18n();
  return (
    <div className="ai7-page">
    <div className="ai7-bg" />
    <div className="ai7-container" style={{
      display: "flex", flexDirection: "column", alignItems: "center",
      justifyContent: "center", minHeight: "60vh", gap: 16
    }}>
      <Loader2 className="animate-spin" style={{ width: 40, height: 40, color: "var(--ai-accent, #087f75)" }} />
      <h2 style={{ color: "var(--ai-ink, #15313c)", fontSize: 20, fontWeight: 700 }}>
        {t(preparingQuote ? 'insights.loading.quoteTitle' : 'insights.loading.title')}
      </h2>
      <p style={{ color: "var(--ai-muted, #536775)", fontSize: 13, textAlign: "center", maxWidth: 420 }}>
        {t(preparingQuote ? 'insights.loading.quoteDescription' : 'insights.loading.description')}<br />
        {!preparingQuote && t('insights.loading.duration')}
      </p>
    </div>
    </div>
  );
};

const ConsentRequiredState = ({ onGrant, granting, error, sensitiveRequired }) => {
  const { t } = useI18n();
  const errorMessage = error?.message || (error?.fallbackKey ? t(error.fallbackKey) : '');
  return (
    <div className="ai7-page">
    <div className="ai7-bg" />
    <div className="ai7-container" style={{
      display: "flex", flexDirection: "column", alignItems: "center",
      justifyContent: "center", minHeight: "60vh", gap: 16
    }}>
      <Lock style={{ width: 40, height: 40, color: "var(--ai-venture, #245a72)" }} />
      <h2 style={{ color: "var(--ai-ink, #15313c)", fontSize: 20, fontWeight: 700 }}>
        {t(sensitiveRequired ? 'insights.consent.sensitiveTitle' : 'insights.consent.title')}
      </h2>
      <p style={{ color: "var(--ai-muted, #536775)", fontSize: 13, textAlign: "center", maxWidth: 420 }}>
        {t(sensitiveRequired ? 'insights.consent.sensitiveDescription' : 'insights.consent.description')}
      </p>
      {errorMessage && (
        <div
          role="alert"
          className="flex max-w-md items-start gap-2 rounded-lg border border-red-400/25 bg-red-500/10 px-3 py-2 text-sm text-red-700"
        >
          <AlertTriangle aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      <Button aria-busy={granting} className="min-h-11" onClick={onGrant} disabled={granting} style={{ display: "flex", gap: 8 }}>
        {granting ? <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" /> : <Sparkles aria-hidden="true" className="h-4 w-4" />}
        {t(granting
          ? sensitiveRequired
            ? 'insights.consent.enablingSensitive'
            : 'insights.consent.enabling'
          : sensitiveRequired
            ? 'insights.consent.enableSensitive'
            : 'insights.consent.enable')}
      </Button>
      <Button asChild className="min-h-11" variant="ghost" style={{ color: "var(--ai-muted, #536775)" }}>
        <Link to="/consent-settings">
          {t('insights.consent.manage')}
        </Link>
      </Button>
    </div>
    </div>
  );
};

const ErrorState = ({
  message,
  onRetry,
  rateLimited = false,
  retryAt = null,
  requiresCredits = false,
  requiresBillingSettings = false,
  billingUrl = '/billing',
  executionBlock = null,
}) => {
  const { t } = useI18n();
  const cooldownSeconds = useRetryCooldown(rateLimited ? retryAt : null);
  const coolingDown = rateLimited && cooldownSeconds > 0;
  const statusMessage = executionBlock
    ? t(executionBlock.messageKey)
    : requiresCredits
    ? t('insights.error.creditsRequired')
    : rateLimited
      ? t(coolingDown
          ? 'insights.error.rateLimited'
          : 'insights.error.rateLimitReady')
      : (message || t('insights.error.unexpected'));
  return (
    <div className="ai7-page">
    <div className="ai7-bg" />
    <div className="ai7-container ai7-state">
      <span role="status" aria-live="polite" aria-atomic="true" className="sr-only">
        {statusMessage}
      </span>
      <AlertTriangle aria-hidden="true" style={{ width: 40, height: 40, color: "var(--ai-risk, #ad3f35)" }} />
      <h2 style={{ color: "var(--ai-ink, #15313c)", fontSize: 20, fontWeight: 700 }}>
        {t(executionBlock ? executionBlock.titleKey : requiresCredits
          ? 'insights.error.creditsTitle'
          : rateLimited
            ? 'insights.error.rateLimitTitle'
            : 'insights.error.title')}
      </h2>
      <p style={{ color: "var(--ai-muted, #536775)", fontSize: 13, textAlign: "center", maxWidth: 420 }}>
        {statusMessage}
      </p>
      {rateLimited && (
        <p style={{ color: "var(--ai-muted, #536775)", fontSize: 13, textAlign: "center", maxWidth: 420 }}>
          {t('insights.error.rateLimitNoManualAction')}
        </p>
      )}
      {executionBlock ? (
        <>
          <p style={{ color: 'var(--ai-muted, #536775)', fontSize: 13, textAlign: 'center', maxWidth: 420 }}>
            {t('insights.execution.reviewGuidance')}
          </p>
          <Button asChild className="min-h-11">
            <Link to="/consent-settings">{t('insights.execution.reviewStatus')}</Link>
          </Button>
        </>
      ) : requiresCredits || requiresBillingSettings ? (
        <Button asChild className="min-h-11">
          <Link to={billingUrl}>{t(requiresCredits ? 'insights.error.addCredits' : 'insights.cost.billingSettings')}</Link>
        </Button>
      ) : (
        <Button
          onClick={onRetry}
          disabled={coolingDown}
          variant="outline"
          style={{ display: "flex", gap: 8 }}
        >
          <RefreshCw aria-hidden="true" className="h-4 w-4" />
          {coolingDown
            ? t('insights.error.retryIn', { seconds: cooldownSeconds })
            : t('insights.error.retry')}
        </Button>
      )}
      <Button asChild variant="ghost" style={{ color: "var(--ai-muted, #536775)" }}>
        <Link to="/assessment">
          {t('insights.continueAssessment')}
        </Link>
      </Button>
    </div>
    </div>
  );
};

export const CostApprovalState = ({ quote, onApprove, onCancel, submitting }) => {
  const { t, locale } = useI18n();
  const reviewed = reviewAiUsageQuote(quote, locale);
  const balanceSufficient = quote?.sufficient_credits === true;
  const monthlyCapSufficient = quote?.within_monthly_cap === true;
  const canApprove = reviewed.valid && balanceSufficient && monthlyCapSufficient
    && quote?.blocked_by_per_action_cap === false && !submitting;
  const unavailable = t('insights.cost.unavailableValue');

  return (
    <section
      aria-labelledby="insights-cost-approval-title"
      className="ai7-container ai7-cost-approval"
    >
      <div className="ai7-cost-card">
        <h1 id="insights-cost-approval-title">
          {t('insights.cost.title')}
        </h1>
        <p className="ai7-cost-description">
          {t('insights.cost.description')}
        </p>
        <dl>
          <div>
            <dt>{t('insights.cost.maxCredits')}</dt>
            <dd>{reviewed.maximumCredits ?? unavailable}</dd>
          </div>
          <div>
            <dt>{t('insights.cost.maxPrice')}</dt>
            <dd>{reviewed.maximumPrice ?? unavailable}</dd>
          </div>
          <div>
            <dt>{t('insights.cost.availableCredits')}</dt>
            <dd>{reviewed.availableCredits ?? unavailable}</dd>
          </div>
        </dl>
        <p className="ai7-cost-note">
          {t('insights.cost.refundNote')}
        </p>
        {!reviewed.valid && <p role="alert" className="ai7-cost-alert">{t('insights.cost.unavailable')}</p>}
        {reviewed.valid && quote.monthly_cap !== null && (
          <p role="status" className={monthlyCapSufficient ? 'ai7-cost-note' : 'ai7-cost-alert'}>
            {t('insights.cost.monthlyCap', {
              remaining: reviewed.monthlyRemaining,
              cap: reviewed.monthlyCap,
            })}
          </p>
        )}
        {reviewed.valid && quote.per_action_cap_exceeded && quote.requires_per_action_cap_approval && (
          <p role="status" className="ai7-cost-warning">
            {t('insights.cost.capApproval')}
          </p>
        )}
        {reviewed.valid && quote.blocked_by_per_action_cap && (
          <p role="alert" className="ai7-cost-alert">
            {t('insights.cost.capBlocked')}
          </p>
        )}
        {reviewed.valid && !balanceSufficient && (
          <p role="alert" className="ai7-cost-alert">
            {t('insights.cost.insufficientCredits')}
          </p>
        )}
        {reviewed.valid && !monthlyCapSufficient && (
          <p role="alert" className="ai7-cost-alert">
            {t('insights.cost.monthlyLimitReached')}
          </p>
        )}
        <div className="ai7-cost-actions">
          {(reviewed.valid && (!balanceSufficient || !monthlyCapSufficient)) ? (
            <Button asChild className="min-h-11">
              <Link to="/billing">{t(monthlyCapSufficient ? 'insights.error.addCredits' : 'insights.cost.reviewCreditsAndLimits')}</Link>
            </Button>
          ) : (
            <Button className="min-h-11" onClick={onApprove} disabled={!canApprove}>
              {submitting ? t('insights.cost.generating') : t('insights.cost.approve')}
            </Button>
          )}
          <Button className="min-h-11" variant="outline" onClick={onCancel} disabled={submitting}>
            {t('insights.cost.cancel')}
          </Button>
        </div>
        <div className="ai7-cost-alternative">
          <h2>
            {t('insights.cost.manualAlternativeTitle')}
          </h2>
          <p>
            {t('insights.cost.manualAlternativeDescription')}
          </p>
          <Button asChild variant="ghost" className="ai7-cost-manual-link">
            <Link to="/dashboard">{t('insights.cost.manualAlternativeAction')}</Link>
          </Button>
        </div>
      </div>
    </section>
  );
};

const ConfidenceSummary = ({ confidence, t }) => {
  if (!confidence?.label) return null;
  const label = confidence.label.toLowerCase();
  const labelKey = `insights.confidence.${label}`;
  const score = Number(confidence.score);
  return (
    <section aria-live="polite" aria-label={t('insights.confidence')} style={{
      background: 'var(--accent, rgba(36,90,114,0.08))', border: '1px solid var(--ai-line, rgba(36,90,114,0.25))',
      borderRadius: 10, padding: '10px 14px', marginBottom: 16,
    }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}>
        <strong style={{ color: 'var(--ai-ink, #15313c)', fontSize: 13 }}>{t('insights.confidence')}</strong>
        <span style={{ color: 'var(--ai-accent, #245a72)', fontSize: 13, fontWeight: 700 }}>{t(labelKey)}</span>
        {Number.isFinite(score) && <span style={{ color: 'var(--ai-muted, #536775)', fontSize: 13 }}>{Math.round(score * 100)}%</span>}
      </div>
      {confidence.rationale && <p style={{ margin: '6px 0 0', color: 'var(--ai-muted, #536775)', fontSize: 13, lineHeight: 1.5 }}><strong>{t('insights.confidenceRationale')}:</strong> {confidence.rationale}</p>}
      {confidence.caveats?.length > 0 && (
        <div style={{ marginTop: 6 }}>
          <strong style={{ color: 'var(--ai-ink, #15313c)', fontSize: 13 }}>{t('insights.caveats')}</strong>
          <ul style={{ margin: '4px 0 0', paddingLeft: 18, color: 'var(--ai-muted, #536775)', fontSize: 13, lineHeight: 1.5 }}>
            {confidence.caveats.map((caveat) => <li key={caveat}>{caveat}</li>)}
          </ul>
        </div>
      )}
    </section>
  );
};

const DeterministicRealitySummary = ({ realityChecks, locale, onOpenDrawer }) => {
  const isNl = locale === 'nl';
  const checks = Array.isArray(realityChecks?.checks) ? realityChecks.checks : [];
  const unitCheck = checks.find((c) => c.id === 'CHECK_UNIT_ECONOMICS') || null;
  const tamCheck = checks.find((c) => c.id === 'CHECK_TAM_SAM_SOM') || null;
  const blocking = realityChecks?.blocking_count ?? 0;
  const warnings = realityChecks?.warning_count ?? 0;

  return (
    <section
      aria-label={isNl ? 'Deterministische rekencontrole' : 'Deterministic math reality check'}
      data-testid="ai-insights-deterministic-reality"
      style={{
        background: 'var(--accent, rgba(8,127,117,0.06))',
        border: '1px solid var(--ai-line, rgba(8,127,117,0.22))',
        borderRadius: 10,
        padding: '12px 16px',
        marginBottom: 16,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <Scale aria-hidden="true" style={{ width: 15, height: 15, color: 'var(--ai-accent, #087f75)' }} />
          <strong style={{ color: 'var(--ai-ink, #15313c)', fontSize: 13 }}>
            {isNl ? 'Deterministische Rekencontrole (0 credits)' : 'Deterministic Math Reality-Check (0 credits)'}
          </strong>
          {blocking > 0 && (
            <span style={{ fontSize: 12, fontWeight: 700, color: '#ad3f35' }}>
              {blocking} {isNl ? 'blokkerend' : 'blocking'}
            </span>
          )}
          {warnings > 0 && (
            <span style={{ fontSize: 12, fontWeight: 700, color: '#8a5713' }}>
              {warnings} {isNl ? 'waarschuwingen' : 'warnings'}
            </span>
          )}
        </div>
        <Button type="button" variant="outline" size="sm" onClick={onOpenDrawer} data-testid="ai-insights-open-reality-drawer">
          {isNl ? 'Open live rekenchecker & sliders' : 'Open live reality-check & sliders'}
        </Button>
      </div>
      <p style={{ margin: '6px 0 0', color: 'var(--ai-muted, #536775)', fontSize: 12, lineHeight: 1.5 }}>
        {isNl
          ? 'Deterministische Decimal-berekeningen voor unit economics en TAM/SAM/SOM staan los van AI-tekst; modelproza kan deze cijfers nooit wijzigen.'
          : 'Deterministic Decimal unit-economics and bottom-up vs top-down TAM/SAM/SOM checks run independently of LLM prose; AI text never mutates verified math.'}
      </p>
      {(unitCheck || tamCheck) && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 10, marginTop: 10 }}>
          {unitCheck && (
            <div style={{ background: 'rgba(255,255,255,0.65)', border: '1px solid var(--ai-line, rgba(36,90,114,0.18))', borderRadius: 8, padding: '8px 10px', fontSize: 12 }}>
              <strong style={{ color: 'var(--ai-ink, #15313c)' }}>
                {isNl ? unitCheck.title_nl : unitCheck.title_en}
              </strong>
              <p style={{ margin: '4px 0 0', color: 'var(--ai-muted, #536775)' }}>
                {isNl ? unitCheck.explanation_nl : unitCheck.explanation_en}
              </p>
            </div>
          )}
          {tamCheck && (
            <div style={{ background: 'rgba(255,255,255,0.65)', border: '1px solid var(--ai-line, rgba(36,90,114,0.18))', borderRadius: 8, padding: '8px 10px', fontSize: 12 }}>
              <strong style={{ color: 'var(--ai-ink, #15313c)' }}>
                {isNl ? tamCheck.title_nl : tamCheck.title_en}
              </strong>
              <p style={{ margin: '4px 0 0', color: 'var(--ai-muted, #536775)' }}>
                {isNl ? tamCheck.explanation_nl : tamCheck.explanation_en}
              </p>
            </div>
          )}
        </div>
      )}
    </section>
  );
};


const GUIDANCE = {
  nl: {
    title: 'Extra inzicht, wanneer jij dat wilt.',
    intro: 'Laat AI meedenken over je antwoorden, je venture en de verbinding ertussen.',
    cost: 'Deze optionele analyse kan credits gebruiken. Controleer je saldo en gebruik voordat je een rapport aanvraagt.',
    action: 'Analyse aanvragen (kan credits gebruiken)', balance: 'Saldo en gebruik bekijken',
    control: 'Er wordt niets gegenereerd door alleen deze pagina te openen. Je toestemming, actuele prijzen en beschikbare credits worden gecontroleerd voordat een provider wordt ingeschakeld.',
    radarEntrepreneur: 'De 12 ondernemersdimensies in dit AI-rapport, op basis van je eigen antwoorden.',
    radarVenture: 'De 8 ondernemingsdimensies in dit AI-rapport, op basis van je eigen antwoorden.',
    estimate: 'AI-schatting:', advisory: 'Deze scores zijn advies. Ze verifiëren geen bewijs en ontgrendelen geen onderdelen. Je werkelijke voortgang en toegang blijven in je route en componenten bepaald.',
    openComponents: 'Verder met je componenten', regenerateCost: 'Een nieuwe analyse kan credits gebruiken.',
  },
  en: {
    title: 'Another perspective, when you choose.',
    intro: 'Let AI help you reflect on your answers, your venture and the connections between them.',
    cost: 'This optional analysis may use credits. Check your balance and usage before requesting a report.',
    action: 'Request analysis (may use credits)', balance: 'View balance and usage',
    control: 'Opening this page does not generate anything. Consent, current prices and available credits are checked before a provider is used.',
    radarEntrepreneur: 'The 12 founder dimensions in this AI report, based on your own answers.',
    radarVenture: 'The 8 venture dimensions in this AI report, based on your own answers.',
    estimate: 'AI estimate:', advisory: 'These scores are advisory. They do not verify evidence or unlock features. Your actual progress and access remain governed by your journey and components.',
    openComponents: 'Continue with your components', regenerateCost: 'A new analysis may use credits.',
  },
};

const RequestAnalysisState = ({ onRequest }) => {
  const { locale, t } = useI18n();
  const copy = locale === 'nl' ? GUIDANCE.nl : GUIDANCE.en;
  return <section className="ai7-page ai7-intro-page">
    <div className="ai7-container ai7-request-state">
      <div className="ai7-request-icon"><Brain aria-hidden="true" /></div>
      <h1>{copy.title}</h1><p className="ai7-request-lead">{copy.intro}</p>
      <div className="ai7-request-disclosure"><Lock aria-hidden="true" /><p>{copy.control}</p></div>
      <p className="ai7-credit-explanation">{copy.cost}</p>
      <div className="ai7-request-actions"><Button onClick={onRequest} className="min-h-11">{copy.action}</Button><Button asChild variant="outline"><Link to="/billing">{copy.balance}</Link></Button></div>
      <Link className="ai7-request-back" to="/dashboard"><ArrowLeft aria-hidden="true" />{t('insights.backDashboard')}</Link>
    </div>
  </section>;
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------
const AIInsightsOwnerPage = ({ retryStorageKey, initialRetryAt, sessionToken }) => {
  const navigate = useNavigate();
  const { t, formatDate, locale } = useI18n();
  const { isObsidian } = useTheme();
  const copy = locale === 'nl' ? GUIDANCE.nl : GUIDANCE.en;
  const [report, setReport]             = useState(null);
  const [aiConfidence, setAiConfidence] = useState(null);
  const [loading, setLoading]           = useState(false);
  const [hasRequested, setHasRequested] = useState(false);
  const [preparingQuote, setPreparingQuote] = useState(false);
  const [error, setError]               = useState(() => initialRetryAt
    ? { rateLimited: true, retryAt: initialRetryAt }
    : null);
  const [generation, setGeneration]     = useState(null);
  const [costQuote, setCostQuote]       = useState(null);
  const [needsConsent, setNeedsConsent] = useState(false);
  const [requiredConsents, setRequiredConsents] = useState(['AI_PROCESSING']);
  const [grantingConsent, setGrantingConsent] = useState(false);
  const [consentError, setConsentError] = useState(null);
  const [expandedPane, setExpandedPane] = useState(null); // null | "ent" | "ven"
  const [refreshing, setRefreshing]     = useState(false);
  const [realityDrawerOpen, setRealityDrawerOpen] = useState(false);
  const [reportRequestGate] = useState(createInsightsRequestGate);

  const entCompactRef = useRef(null);
  const venCompactRef = useRef(null);
  const entFullRef    = useRef(null);
  const venFullRef    = useRef(null);
  const compactCharts = useRef({ ent: null, ven: null });
  const fullCharts    = useRef({ ent: null, ven: null });
  const mountedRef = useRef(true);
  const reportRequestSequence = useRef(0);
  const consentRequestSequence = useRef(0);
  const refreshSequence = useRef(0);
  const expandedBackRef = useRef(null);
  const previousPaneTrigger = useRef(null);
  const entPaneTrigger = useRef(null);
  const venPaneTrigger = useRef(null);

  useEffect(() => {
    if (expandedPane) expandedBackRef.current?.focus();
    else if (previousPaneTrigger.current) {
      const { element, pane } = previousPaneTrigger.current;
      const trigger = element?.isConnected ? element
        : (pane === 'ent' ? entPaneTrigger.current : venPaneTrigger.current);
      trigger?.focus({ preventScroll: true });
    }
  }, [expandedPane]);

  const expandProfile = (pane, event) => {
    previousPaneTrigger.current = { element: event.currentTarget, pane };
    setExpandedPane(pane);
  };

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      reportRequestSequence.current += 1;
      consentRequestSequence.current += 1;
      refreshSequence.current += 1;
    };
  }, []);

  // ── Fetch ────────────────────────────────────────────────────────────────
  const fetchReport = useCallback(async (forceRefresh = false, approvalToken = null) => {
    if (reportRequestGate.blocked || reportRequestGate.busy) return;
    // Redirect immediately if no session token
    if (!apiService.isAuthenticated()) {
      navigate("/login", { replace: true, state: { from: "/ai-insights" } });
      return;
    }

    const requestSession = apiService.captureSession();
    if (requestSession.token !== sessionToken) return;

    const persistedRetryAt = readRetryDeadline(retryStorageKey);
    if (persistedRetryAt) {
      reportRequestSequence.current += 1;
      setLoading(false);
      setNeedsConsent(false);
      setError({ rateLimited: true, retryAt: persistedRetryAt });
      return;
    }

    if (!reportRequestGate.begin()) return;
    const requestSequence = ++reportRequestSequence.current;
    const requestIsCurrent = () => (
      mountedRef.current && requestSequence === reportRequestSequence.current
    );
    let discarded = false;
    try {
      setHasRequested(true);
      setLoading(true);
      setPreparingQuote(!approvalToken);
      setError(null);
      setConsentError(null);
      setNeedsConsent(false);
      setRequiredConsents(['AI_PROCESSING']);
      setGeneration(null);
      if (approvalToken) setCostQuote(null);
      const result = await apiService.getInsightsReport(forceRefresh, approvalToken);
      if (
        !requestIsCurrent()
        || result.stale
        || (result.status !== 401 && !apiService.isSessionCurrent(requestSession))
      ) {
        discarded = true;
        return;
      }
      if (result.status === 401) {
        navigate("/login", { replace: true, state: { from: "/ai-insights" } });
        return;
      }
      const executionBlock = reportRequestGate.observe(result, { approvedRequest: Boolean(approvalToken) });
      if (executionBlock) {
        setCostQuote(null);
        setError({ executionBlock });
        return;
      }
      if (result.success && result.data?.report) {
        setCostQuote(null);
        setReport(result.data.report);
        setAiConfidence(result.data.ai_confidence || null);
        setGeneration(result.data.generation);
      } else if (result.consentRequired) {
        setRequiredConsents(
          (Array.isArray(result.consentRequired)
            ? result.consentRequired
            : [result.consentRequired]
          ).filter((category) => ['AI_PROCESSING', 'SENSITIVE_DATA'].includes(category)),
        );
        setNeedsConsent(true);
      } else if (result.status === 428 && result.data?.approval_required) {
        setCostQuote(result.data.quote || null);
      } else {
        if (result.status === 429) {
          const retryAt = Math.max(
            readRetryDeadline(retryStorageKey) || 0,
            createRetryDeadline(result.retryAfterSeconds || 60),
          );
          persistRetryDeadline(retryStorageKey, retryAt);
          setError({
            rateLimited: true,
            retryAt,
          });
        } else if (result.status === 402 && result.requiresCredits) {
          setError({
            requiresCredits: true,
            billingUrl: result.billingUrl || '/billing',
          });
        } else if (result.data?.error_code === 'PER_ACTION_SPENDING_CAP_BLOCKED') {
          setError({
            message: result.error,
            fallbackKey: 'insights.cost.capBlocked',
            requiresBillingSettings: true,
          });
        } else {
          const errMsg = result.error || result.data?.error || "";
          setError({
            message: errMsg,
            fallbackKey: 'insights.error.fetch',
          });
        }
      }
    } catch (err) {
      if (!requestIsCurrent() || !apiService.isSessionCurrent(requestSession)) {
        discarded = true;
        return;
      }
      // A lost approved POST response is not proof that execution did not run.
      // No automatic retry, refund, cancellation or successful result is inferred.
      if (approvalToken) {
        const executionBlock = reportRequestGate.observe({ outcomeUnconfirmed: true });
        setCostQuote(null);
        setError({ executionBlock });
      } else {
        setError({
          message: err.message,
          fallbackKey: 'insights.error.network',
        });
      }
    } finally {
      reportRequestGate.finish();
      if (!discarded && requestIsCurrent()) setLoading(false);
    }
  }, [navigate, retryStorageKey, sessionToken, reportRequestGate]);

  const grantAiConsent = useCallback(async () => {
    const requestSequence = ++consentRequestSequence.current;
    const requestSession = apiService.captureSession();
    const requestIsCurrent = () => (
      mountedRef.current
      && requestSequence === consentRequestSequence.current
      && apiService.isSessionCurrent(requestSession)
    );
    setGrantingConsent(true);
    setConsentError(null);
    try {
      const categories = requiredConsents.length
        ? requiredConsents
        : ['AI_PROCESSING'];
      const res = await apiService.post('/v1/consent/grant', { categories });
      if (!requestIsCurrent() || res.stale) return;
      if (res.success) {
        setNeedsConsent(false);
        await fetchReport(false);
      } else {
        setConsentError({
          message: res.error || res.data?.error || '',
          fallbackKey: 'insights.error.unexpected',
        });
      }
    } catch (err) {
      if (!requestIsCurrent()) return;
      setConsentError({
        message: err?.message || '',
        fallbackKey: 'insights.error.network',
      });
    } finally {
      if (requestIsCurrent()) setGrantingConsent(false);
    }
  }, [fetchReport, requiredConsents]);

  // Never dispatch a potentially metered POST merely because this route mounts.
  // Initial request, retry and regeneration each start from an explicit action.

  const handleRefresh = async () => {
    const requestSequence = ++refreshSequence.current;
    const requestSession = apiService.captureSession();
    setRefreshing(true);
    await fetchReport(true);
    if (
      mountedRef.current
      && requestSequence === refreshSequence.current
      && apiService.isSessionCurrent(requestSession)
    ) {
      setRefreshing(false);
    }
  };

  const approveCostQuote = async () => {
    if (!costQuote?.approval_token) return;
    await fetchReport(Boolean(costQuote.refresh), costQuote.approval_token);
  };

  // ── Compact radar charts ──────────────────────────────────────────────────
  useEffect(() => {
    if (!report || expandedPane) return;
    const entSeries = radarVals(report.entrepreneur?.radar, ENT_LABELS);
    const venSeries = radarVals(report.venture?.radar,      VEN_LABELS);

    if (compactCharts.current.ent) compactCharts.current.ent.destroy();
    if (compactCharts.current.ven) compactCharts.current.ven.destroy();

    if (entCompactRef.current) {
      compactCharts.current.ent = new Chart(entCompactRef.current, {
        type: "radar",
        data: {
          labels: ENT_LABEL_KEYS.map(key => t(`insights.dimension.${key}`)),
          datasets: [{
            data: entSeries,
            borderColor: isObsidian ? "#38bdf8" : "#087f75",
            backgroundColor: isObsidian ? "rgba(56,189,248,0.16)" : "rgba(8,127,117,0.12)",
            pointBackgroundColor: isObsidian ? "#38bdf8" : "#087f75",
            pointRadius: 2,
            borderWidth: 1.5,
          }],
        },
        options: buildRadarOptions(isObsidian),
      });
    }
    if (venCompactRef.current) {
      compactCharts.current.ven = new Chart(venCompactRef.current, {
        type: "radar",
        data: {
          labels: VEN_LABEL_KEYS.map(key => t(`insights.dimension.${key}`)),
          datasets: [{
            data: venSeries,
            borderColor: isObsidian ? "#818cf8" : "#245a72",
            backgroundColor: isObsidian ? "rgba(129,140,248,0.16)" : "rgba(36,90,114,0.12)",
            pointBackgroundColor: isObsidian ? "#818cf8" : "#245a72",
            pointRadius: 2,
            borderWidth: 1.5,
          }],
        },
        options: buildRadarOptions(isObsidian),
      });
    }
    return () => {
      if (compactCharts.current.ent) compactCharts.current.ent.destroy();
      if (compactCharts.current.ven) compactCharts.current.ven.destroy();
      compactCharts.current = { ent: null, ven: null };
    };
  }, [report, expandedPane, t, isObsidian]);

  // ── Full radar (expanded pane only) ──────────────────────────────────────
  useEffect(() => {
    if (!report) return;

    const entSeries = radarVals(report.entrepreneur?.radar, ENT_LABELS);
    const venSeries = radarVals(report.venture?.radar,      VEN_LABELS);
    const baseRadar = buildRadarOptions(isObsidian);
    const legendColor = isObsidian ? "#cbd5e1" : "#536775";

    if (expandedPane === "ent" && entFullRef.current && !fullCharts.current.ent) {
      fullCharts.current.ent = new Chart(entFullRef.current, {
        type: "radar",
        data: {
          labels: ENT_LABEL_KEYS.map(key => t(`insights.dimension.${key}`)),
          datasets: [
            { label: t('insights.yourScore'), data: entSeries, borderColor: isObsidian ? "#38bdf8" : "#087f75", backgroundColor: isObsidian ? "rgba(56,189,248,0.18)" : "rgba(8,127,117,0.15)", pointBackgroundColor: isObsidian ? "#38bdf8" : "#087f75", pointRadius: 3, borderWidth: 2 },
          ],
        },
        options: { ...baseRadar, plugins: { legend: { display: true, labels: { color: legendColor, font: { size: 13 } } } } },
      });
    }
    if (expandedPane === "ven" && venFullRef.current && !fullCharts.current.ven) {
      fullCharts.current.ven = new Chart(venFullRef.current, {
        type: "radar",
        data: {
          labels: VEN_LABEL_KEYS.map(key => t(`insights.dimension.${key}`)),
          datasets: [
            { label: t('insights.yourScore'), data: venSeries, borderColor: isObsidian ? "#818cf8" : "#245a72", backgroundColor: isObsidian ? "rgba(129,140,248,0.18)" : "rgba(36,90,114,0.15)", pointBackgroundColor: isObsidian ? "#818cf8" : "#245a72", pointRadius: 3, borderWidth: 2 },
          ],
        },
        options: { ...baseRadar, plugins: { legend: { display: true, labels: { color: legendColor, font: { size: 13 } } } } },
      });
    }
    if (expandedPane !== "ent" && fullCharts.current.ent) { fullCharts.current.ent.destroy(); fullCharts.current.ent = null; }
    if (expandedPane !== "ven" && fullCharts.current.ven) { fullCharts.current.ven.destroy(); fullCharts.current.ven = null; }

    return () => {
      fullCharts.current.ent?.destroy(); fullCharts.current.ven?.destroy();
      fullCharts.current = { ent: null, ven: null };
    };
  }, [expandedPane, report, t, isObsidian]);

  // ── Guards ────────────────────────────────────────────────────────────────
  if (!hasRequested && !error) return <RequestAnalysisState onRequest={() => fetchReport(false)} />;
  if (loading)  return <LoadingState preparingQuote={preparingQuote} />;
  if (needsConsent) {
    return (
      <ConsentRequiredState
        onGrant={grantAiConsent}
        granting={grantingConsent}
        error={consentError}
        sensitiveRequired={requiredConsents.includes('SENSITIVE_DATA')}
      />
    );
  }
  if (error)    return (
    <ErrorState
      message={error.fallbackKey ? t(error.fallbackKey) : error.message}
      onRetry={() => fetchReport(false)}
      rateLimited={error.rateLimited}
      retryAt={error.retryAt}
      requiresCredits={error.requiresCredits}
      requiresBillingSettings={error.requiresBillingSettings}
      billingUrl={error.billingUrl}
      executionBlock={error.executionBlock}
    />
  );
  if (costQuote && !report) {
    return (
      <div className="ai7-page">
        <div className="ai7-bg" />
        <CostApprovalState
          quote={costQuote}
          onApprove={approveCostQuote}
          onCancel={() => navigate('/dashboard')}
          submitting={loading}
        />
      </div>
    );
  }
  if (!report)  return <ErrorState message={t('insights.error.noData')} onRetry={() => fetchReport(false)} />;
  if (generation?.mode === "fallback") {
    return <ErrorState message={generation.message} onRetry={() => fetchReport(true)} />;
  }

  // ── Derived values ────────────────────────────────────────────────────────
  const ent       = report.entrepreneur || {};
  const ven       = report.venture      || {};
  const align     = report.alignment    || {};
  const consensus = report.consensus    || {};

  const entScore  = ent.score   ?? 0;
  const venScore  = ven.score   ?? 0;
  const aliScore  = align.score ?? 0;
  const combined  = align.combined_score ?? Math.round((entScore + venScore) / 2);

  const entSeries = radarVals(ent.radar, ENT_LABELS);
  const venSeries = radarVals(ven.radar, VEN_LABELS);

  const entPhases = ent.phases  || [];
  const venPhases = ven.phases  || [];

  const sweet     = align.sweet_spots       || [];
  const risks     = align.risk_zones        || [];
  const untapped  = align.untapped_potential || [];


  const entDimBars = ENT_LABELS.map((_, i) => ({ label: t(`insights.dimension.${ENT_LABEL_KEYS[i]}`), value: entSeries[i] })).sort((a, b) => b.value - a.value);
  const venDimBars = VEN_LABELS.map((_, i) => ({ label: t(`insights.dimension.${VEN_LABEL_KEYS[i]}`), value: venSeries[i] })).sort((a, b) => b.value - a.value);

  const makePills = (phases) =>
    phases.map((p) => ({
      label: p.title?.replace("Phase ", "P") || p.id,
      state: p.completed ? "done" : p.score != null ? "progress" : "locked",
    }));

  return (
    <div className="ai7-page">
      <div className="ai7-bg" />
      <div className="ai7-container">

        {/* ── HEADER ────────────────────────────────────────── */}
        {!expandedPane && (
          <header className="ai7-header">
            <h1>
              {t('insights.title')} — <span className="o">{t('insights.entrepreneur')}</span> &amp; <span className="b">{t('insights.venture')}</span>
            </h1>
            <p style={{ color: "#536775", fontSize: 13, marginTop: 4 }}>
              {consensus.responses_analyzed
                ? t('insights.basedOnResponses', { responses: consensus.responses_analyzed, phases: consensus.phases_analyzed ?? '?' })
                : t('insights.basedOnAssessment')}
              {report.generated_at && ` · ${formatDate(report.generated_at, { day: 'numeric', month: 'long', year: 'numeric' })}`}
            </p>
            <div className="ai7-combined">
              <div>
                <div className="ai7-combined-score">{combined}</div>
                <div className="ai7-combined-label">{t('insights.combinedScore')}</div>
              </div>
              <div className="ai7-divider" />
              <div className="ai7-align">
                {t('insights.alignment')}: <b style={{ color: "#087f75" }}>{aliScore}%</b>
              </div>
              <div className="ai7-divider" />
              <button
                onClick={handleRefresh}
                disabled={refreshing}
                style={{
                  background: "none", border: "1px solid #dce5e9",
                  borderRadius: 6, padding: "4px 10px", cursor: refreshing ? "not-allowed" : "pointer",
                  color: "#536775", fontSize: 13,
                  display: "flex", alignItems: "center", gap: 4,
                }}
              >
                <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin" : ""}`} />
                {refreshing ? t('insights.regenerating') : t('insights.regenerate')}
              </button><span className="ai7-credit-note">{copy.regenerateCost}</span>
            </div>
          </header>
        )}

        {costQuote && (
          <CostApprovalState
            quote={costQuote}
            onApprove={approveCostQuote}
            onCancel={() => setCostQuote(null)}
            submitting={loading}
          />
        )}

        {/* ── AI DISCLAIMER BANNER ──────────────────────────── */}
        <div
          role="note"
          aria-label={t('insights.estimate')}
          data-disclosure="AI Estimate"
          style={{
            display: "flex", alignItems: "flex-start", gap: 10,
            background: "rgba(8,127,117,0.08)", border: "1px solid rgba(8,127,117,0.25)",
            borderRadius: 10, padding: "10px 14px", marginBottom: 16,
          }}
        >
            <Brain aria-hidden="true" style={{ width: 15, height: 15, color: "#087f75", marginTop: 2, flexShrink: 0 }} />
            <p style={{ margin: 0, fontSize: 13, color: "#536775", lineHeight: 1.5 }}>
              <strong style={{ color: "#15313c" }}>{t('insights.estimate')}</strong>{" "}
              {t('insights.disclaimer')}
            </p>
          </div>

        <ConfidenceSummary confidence={aiConfidence} t={t} />
        <DeterministicRealitySummary
          realityChecks={report?.reality_checks || null}
          locale={locale}
          onOpenDrawer={() => setRealityDrawerOpen(true)}
        />

        {/* ── PANES ─────────────────────────────────────────── */}
        <section className={`ai7-panes ${expandedPane ? "is-expanded" : ""}`}>

          {/* ── ENTREPRENEUR ──────────────────────────────────── */}
          <article className={`ai7-pane ent ${expandedPane === "ent" ? "expanded" : ""} ${expandedPane === "ven" ? "collapsed" : ""}`}>
            <button
              type="button"
              className="ai7-pane-head"
              ref={entPaneTrigger}
              aria-expanded={expandedPane === "ent"}
              aria-controls="entrepreneur-profile"
              disabled={Boolean(expandedPane)}
              onClick={event => expandProfile("ent", event)}
            >
              <div>
                <small>{t('insights.entrepreneurProfile')}</small>
                <h3>{ent.tagline || t('insights.theFounder')}</h3>
              </div>
              <div className="ai7-score ent">{entScore}</div>
            </button>

            {!expandedPane && (
              <>
                <div className="ai7-grid">
                  <div className="ai7-card">
                    <div className="ai7-label">{t('insights.skillsRadar')}</div>
                    <canvas ref={entCompactRef} role="img" aria-label={t('insights.yourEntrepreneurRadar')} />
                  </div>
                  <div className="ai7-card">
                    <div className="ai7-label">{t('insights.keyDimensions')}</div>
                    <div className="ai7-mini-bars">
                      {entDimBars.slice(0, 6).map((d) => (
                        <MiniBar key={d.label} label={d.label} value={d.value} colorClass="ent" />
                      ))}
                    </div>
                  </div>
                  {ent.strengths?.length > 0 && (
                    <div className="ai7-card">
                      <div className="ai7-label">{t('insights.strengths')}</div>
                      {ent.strengths.slice(0, 3).map((s) => (
                        <div key={s.name} className="str-row">
                          <span className="str-dot green" />
                          <span className="s-name">{s.name}</span>
                          <span className="s-val">{s.score}</span>
                        </div>
                      ))}
                    </div>
                  )}
                  {ent.growth_areas?.length > 0 && (
                    <div className="ai7-card">
                      <div className="ai7-label">{t('insights.growthAreas')}</div>
                      {ent.growth_areas.slice(0, 3).map((g) => (
                        <div key={g.name} className="str-row">
                          <span className="str-dot red" />
                          <span className="s-name">{g.name}</span>
                          <span className="s-val">{g.score}</span>
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="ai7-card card-wide">
                    <div className="ai7-label">{t('insights.assessmentProgress')}</div>
                    <div className="phase-pills">
                      {makePills(entPhases).map((p) => (
                        <span key={p.label} className={`phase-pill ${p.state}`}>{p.label}</span>
                      ))}
                    </div>
                    <div style={{ marginTop: 8 }}>
                      <MiniBar
                        label={t('insights.completion')}
                        value={Math.round(entPhases.filter((p) => p.completed).length / Math.max(entPhases.length, 1) * 100)}
                        colorClass="ent"
                      />
                    </div>
                  </div>
                </div>
                {ent.recent_activity?.length > 0 && (
                  <div className="ai7-card card-wide" style={{ marginTop: 0 }}>
                    <div className="ai7-label">{t('insights.recentActivity')}</div>
                    <div className="act-list">
                      {ent.recent_activity.slice(0, 3).map((act, i) => {
                        const iconMap = { completed: { icon: "✓", cls: "green" }, progress: { icon: "◐", cls: "orange" }, unlocked: { icon: "★", cls: "purple" } };
                        const { icon, cls } = iconMap[act.type] || { icon: "•", cls: "orange" };
                        return (
                          <div key={i} className="act-item">
                            <div className={`act-icon ${act.color || cls}`}>{act.icon || icon}</div>
                            <span className="act-text" dangerouslySetInnerHTML={{ __html: sanitizeInsightHtml(act.text || act.label || "") }} />
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
                <button className="ai7-expand-btn" onClick={event => expandProfile("ent", event)}>
                  {t('insights.expandProfile')}
                </button>
              </>
            )}

            {expandedPane === "ent" && (
              <div id="entrepreneur-profile" className="ai7-expanded">
                <button type="button" ref={expandedBackRef} className="back-btn" onClick={() => setExpandedPane(null)}><ArrowLeft aria-hidden="true" />{t('insights.backDashboard')}</button>
                {ent.summary && (
                  <div className="exp-section">
                    <div style={{ background: "var(--accent, rgba(8,127,117,0.06))", border: "1px solid var(--ai-line, rgba(8,127,117,0.15))", borderRadius: 12, padding: "16px 20px", color: "var(--ai-muted, #536775)", fontSize: 13, lineHeight: 1.7 }}>
                      <b style={{ color: "var(--ai-accent, #087f75)" }}>{ent.archetype}</b>{ent.archetype ? " — " : ""}{ent.summary}
                    </div>
                  </div>
                )}
                <div className="exp-section">
                  <h3>{t('insights.yourEntrepreneurRadar')}</h3>
                  <p className="exp-sub">{copy.radarEntrepreneur}</p>
                  <div className="ai7-full-radar"><canvas ref={entFullRef} role="img" aria-label={t('insights.yourEntrepreneurRadar')} /></div>
                </div>
                {entPhases.map((phase) => (
                  <div key={phase.id} className="exp-section">
                    <div className="exp-phase-header">
                      <span className="eph-icon">{phase.icon || "📋"}</span>
                      <h3>{phase.title}</h3>
                      <span className="eph-score" style={{ color: phase.score != null ? scoreColorCss(phase.score) : "var(--ai-muted, #536775)" }}>
                        {phase.score ?? "—"}
                      </span>
                    </div>
                    {(!phase.completed && !phase.cards?.length) ? (
                      <div className="locked-phase">
                        🔒 {t('insights.phaseNotStarted')}
                        <br /><span style={{ fontSize: 13 }}>{t('insights.completeForAnalysis')}</span>
                        <br /><Link to="/assessment" className="lock-btn">{t('insights.beginPhase')}</Link>
                      </div>
                    ) : (
                      <div className="exp-grid">
                        {(phase.cards || []).map((card) => (
                          <PhaseCard key={card.name} card={card} accent="#087f75" />
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </article>

          {/* ── VENTURE ───────────────────────────────────────── */}
          <article className={`ai7-pane ven ${expandedPane === "ven" ? "expanded" : ""} ${expandedPane === "ent" ? "collapsed" : ""}`}>
            <button
              type="button"
              className="ai7-pane-head"
              ref={venPaneTrigger}
              aria-expanded={expandedPane === "ven"}
              aria-controls="venture-profile"
              disabled={Boolean(expandedPane)}
              onClick={event => expandProfile("ven", event)}
            >
              <div>
                <small>{t('insights.ventureProfile')}</small>
                <h3>{ven.tagline || t('insights.theIdea')}</h3>
              </div>
              <div className="ai7-score ven">{venScore}</div>
            </button>

            {!expandedPane && (
              <>
                <div className="ai7-grid">
                  <div className="ai7-card">
                    <div className="ai7-label">{t('insights.ventureRadar')}</div>
                    <canvas ref={venCompactRef} role="img" aria-label={t('insights.yourVentureRadar')} />
                  </div>
                  <div className="ai7-card">
                    <div className="ai7-label">{t('insights.keyDimensions')}</div>
                    <div className="ai7-mini-bars">
                      {venDimBars.slice(0, 6).map((d) => (
                        <MiniBar key={d.label} label={d.label} value={d.value} colorClass="ven" />
                      ))}
                    </div>
                  </div>
                  {ven.validation_pct != null && (
                    <div className="ai7-card">
                      <div className="ai7-label">{t('insights.validationStatus')}</div>
                      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                        {/* Donut */}
                        <div style={{ position: "relative", width: 72, height: 72, flexShrink: 0 }}>
                          {(() => {
                            const pct = ven.validation_pct;
                            const circ = 2 * Math.PI * 30;
                            const offset = circ - (pct / 100) * circ;
                            return (
                              <svg viewBox="0 0 72 72" style={{ width: 72, height: 72, transform: "rotate(-90deg)" }}>
                                <circle cx="36" cy="36" r="30" fill="none" stroke="#dce5e9" strokeWidth={6} />
                                <circle cx="36" cy="36" r="30" fill="none" stroke="#245a72" strokeWidth={6}
                                  strokeLinecap="round" strokeDasharray={circ} strokeDashoffset={offset}
                                   />
                              </svg>
                            );
                          })()}
                          <div style={{ position: "absolute", top: "50%", left: "50%", transform: "translate(-50%,-50%)", textAlign: "center" }}>
                            <div style={{ fontSize: 14, fontWeight: 800, color: "#15313c" }}>{ven.validation_pct}%</div>
                            <div style={{ fontSize: 13, color: "#536775", letterSpacing: 0.5 }}>{t('insights.valid')}</div>
                          </div>
                        </div>
                        {/* Mini bars */}
                        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 6 }}>
                          {[
                            { label: t('insights.interviews'), done: ven.interviews_done ?? 0, target: ven.interviews_target ?? 20, color: "#245a72" },
                            { label: t('insights.competitors'), done: ven.competitors_validated ?? 0, target: ven.competitors_target ?? 5, color: "#087f75" },
                          ].map(({ label, done, target, color }) => (
                            <div key={label}>
                              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, color: "#536775", marginBottom: 3 }}>
                                <span>{label}</span>
                                <span style={{ color: "#536775", fontWeight: 600 }}>{done}/{target}</span>
                              </div>
                              <div style={{ height: 4, background: "#dce5e9", borderRadius: 2, overflow: "hidden" }}>
                                <div style={{ height: 4, width: `${Math.min(100, (done / target) * 100)}%`, background: color, borderRadius: 2 }} />
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  )}
                  {ven.runway_months != null && (
                    <div className="ai7-card">
                      <div className="ai7-label">{t('insights.runwayHealth')}</div>
                      <div style={{ textAlign: "center", marginBottom: 8 }}>
                        <div style={{ fontSize: 24, fontWeight: 800, color: "#15313c" }}>
                          {ven.runway_months}<span style={{ fontSize: 13, color: "#536775", fontWeight: 400 }}>{t('insights.monthsShort')}</span>
                        </div>
                        <div style={{ fontSize: 13, color: "#536775" }}>{t('insights.availableRunway')}</div>
                      </div>
                      {ven.months_to_profit != null && (
                        <>
                          <div style={{ textAlign: "center", marginBottom: 4 }}>
                            <div style={{ fontSize: 16, fontWeight: 700, color: ven.months_to_profit > ven.runway_months ? "#ad3f35" : "#23745d" }}>
                              {ven.months_to_profit}{t('insights.monthsShort')} <span style={{ fontSize: 13, opacity: 0.6 }}>{t('insights.needed')}</span>
                            </div>
                            <div style={{ fontSize: 13, color: "#536775" }}>{t('insights.timeToProfit')}</div>
                          </div>
                          {ven.months_to_profit > ven.runway_months && (
                            <div style={{ fontSize: 13, color: "#ad3f35", fontWeight: 600, textAlign: "center" }}>
                              {t('insights.gap')}: {ven.months_to_profit - ven.runway_months}{t('insights.monthsShort')}
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  )}
                  {ven.heatmap && (() => {
                    const rows = [
                      { key: "Strategic", label: t('insights.heatmap.strategic') },
                      { key: "Behavioral", label: t('insights.heatmap.behavioral') },
                      { key: "Predictive", label: t('insights.heatmap.predictive') },
                    ];
                    const cols = ['model', 'strategy', 'market', 'validation', 'competition', 'sizing'].map(key => t(`insights.heatmap.${key}`));
                    const heatColor = (v) => v >= 70 ? "rgba(34,197,94,0.25)" : v >= 55 ? "rgba(8,127,117,0.2)" : "rgba(239,68,68,0.2)";
                    return (
                      <div className="ai7-card card-wide">
                        <div className="ai7-label">{t('insights.marketTraction')}</div>
                        <div className="heatmap">
                          <div className="h-head" />
                          {cols.map((c) => <div key={c} className="h-head">{c}</div>)}
                          {rows.map((row) => (
                            <React.Fragment key={row.key}>
                              <div className="h-label">{row.label}</div>
                              {(ven.heatmap[row.key] || []).map((val, ci) => (
                                <div key={ci} className="h-cell" style={{ background: heatColor(val) }}>{val}</div>
                              ))}
                            </React.Fragment>
                          ))}
                        </div>
                      </div>
                    );
                  })()}
                  <div className="ai7-card card-wide">
                    <div className="ai7-label">{t('insights.assessmentProgress')}</div>
                    <div className="phase-pills">
                      {makePills(venPhases).map((p) => (
                        <span key={p.label} className={`phase-pill ${p.state}`}>{p.label}</span>
                      ))}
                    </div>
                    <div style={{ marginTop: 8 }}>
                      <MiniBar
                        label={t('insights.completion')}
                        value={Math.round(venPhases.filter((p) => p.completed).length / Math.max(venPhases.length, 1) * 100)}
                        colorClass="ven"
                      />
                    </div>
                  </div>
                </div>
                <button className="ai7-expand-btn" onClick={event => expandProfile("ven", event)}>
                  {t('insights.expandProfile')}
                </button>
              </>
            )}

            {expandedPane === "ven" && (
              <div id="venture-profile" className="ai7-expanded">
                <button type="button" ref={expandedBackRef} className="back-btn" onClick={() => setExpandedPane(null)}><ArrowLeft aria-hidden="true" />{t('insights.backDashboard')}</button>
                {ven.summary && (
                  <div className="exp-section">
                    <div style={{ background: "var(--accent, rgba(36,90,114,0.06))", border: "1px solid var(--ai-line, rgba(36,90,114,0.15))", borderRadius: 12, padding: "16px 20px", color: "var(--ai-muted, #536775)", fontSize: 13, lineHeight: 1.7 }}>
                      <b style={{ color: "var(--ai-venture, #245a72)" }}>{ven.idea_name}</b>{ven.idea_name ? " — " : ""}{ven.summary}
                    </div>
                  </div>
                )}
                <div className="exp-section">
                  <h3>{t('insights.yourVentureRadar')}</h3>
                  <p className="exp-sub">{copy.radarVenture}</p>
                  <div className="ai7-full-radar"><canvas ref={venFullRef} role="img" aria-label={t('insights.yourVentureRadar')} /></div>
                </div>
                {venPhases.map((phase) => (
                  <div key={phase.id} className="exp-section">
                    <div className="exp-phase-header">
                      <span className="eph-icon">{phase.icon || "📊"}</span>
                      <h3>{phase.title}</h3>
                      <span className="eph-score" style={{ color: phase.score != null ? scoreColorCss(phase.score) : "var(--ai-muted, #536775)" }}>
                        {phase.score ?? "—"}
                      </span>
                    </div>
                    {(!phase.completed && !phase.cards?.length) ? (
                      <div className="locked-phase">
                        🔒 {t('insights.phaseNotStarted')}
                        <br /><span style={{ fontSize: 13 }}>{t('insights.completeToUnlock')}</span>
                        <br /><Link to="/assessment" className="lock-btn">{t('insights.beginPhase')}</Link>
                      </div>
                    ) : (
                      <div className="exp-grid">
                        {(phase.cards || []).map((card) => (
                          <PhaseCard key={card.name} card={card} accent="#245a72" />
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </article>
        </section>

        {/* ── CONNECTING THE DOTS ───────────────────────────── */}
        {!expandedPane && (
          <section className="alignment-section">
            <div className="section-divider">
              <div className="div-line" />
              <div className="div-label">{t('insights.connecting')}</div>
              <div className="div-line" />
            </div>

            <div className="align-header">
              <h2>
                {t('insights.where')} <span className="o">{t('insights.you')}</span> {t('insights.and')} <span className="b">{t('insights.yourIdea')}</span>{" "}
                <span className="p">{t('insights.align')}</span>
              </h2>
              <p className="ah-sub">
                {t('insights.alignmentDescription')}
              </p>
            </div>

            <div className="align-overview">
              <div className="ao-pillar">
                <div className="ao-tag orange">{t('insights.entrepreneur')}</div>
                <div className="ao-big orange">{entScore}</div>
                <div className="ao-name">{ent.tagline || t('insights.theFounder')}</div>
              </div>
              <div className="ao-center">
                <div className="ao-venn">
                  <div className="venn-circle left" />
                  <div className="venn-circle right" />
                  <div className="venn-score">
                    <div className="vs-num">{aliScore}%</div>
                    <div className="vs-label">{t('insights.alignment')}</div>
                  </div>
                </div>
                <div className="ao-stats">
                  <div className="ao-stat"><div className="as-num green">{sweet.length}</div><div className="as-label">{t('insights.sweetSpots')}</div></div>
                  <div className="ao-stat"><div className="as-num red">{risks.length}</div><div className="as-label">{t('insights.riskZones')}</div></div>
                  <div className="ao-stat"><div className="as-num purple">{untapped.length}</div><div className="as-label">{t('insights.untapped')}</div></div>
                </div>
              </div>
              <div className="ao-pillar">
                <div className="ao-tag blue">{t('insights.venture')}</div>
                <div className="ao-big blue">{venScore}</div>
                <div className="ao-name">{ven.tagline || t('insights.theIdea')}</div>
              </div>
            </div>

            {sweet.length > 0 && (
              <>
                <div className="cat-header">
                  <span className="ch-icon"><CheckCircle2 aria-hidden="true" /></span>
                  <h3 style={{ color: "#23745d" }}>{t('insights.sweetSpotsTitle')}</h3>
                  <span className="ch-count">{t('insights.foundCount', { count: sweet.length })}</span>
                </div>
                {sweet.map((item, i) => <ConnCard key={i} item={item} type="sweet" />)}
              </>
            )}

            {risks.length > 0 && (
              <>
                <div className="cat-header" style={{ marginTop: 32 }}>
                  <span className="ch-icon"><AlertTriangle aria-hidden="true" /></span>
                  <h3 style={{ color: "#ad3f35" }}>{t('insights.riskZonesTitle')}</h3>
                  <span className="ch-count">{t('insights.detectedCount', { count: risks.length })}</span>
                </div>
                {risks.map((item, i) => <ConnCard key={i} item={item} type="risk" />)}
              </>
            )}

            {untapped.length > 0 && (
              <>
                <div className="cat-header" style={{ marginTop: 32 }}>
                  <span className="ch-icon"><Sparkles aria-hidden="true" /></span>
                  <h3 style={{ color: "#087f75" }}>{t('insights.untappedTitle')}</h3>
                  <span className="ch-count">{t('insights.identifiedCount', { count: untapped.length })}</span>
                </div>
                {untapped.map((item, i) => <ConnCard key={i} item={item} type="potential" />)}
              </>
            )}

            {/* Advisory scores never act as a phase or component access gate. */}
            <section className="readiness" aria-label={copy.estimate}>
              <h3>{copy.estimate} {t('insights.builderReadiness')}</h3>
              <p className="r-sub">{copy.advisory}</p>
              <div className="readiness-bars">
                {[
                  { label: t('insights.entrepreneurScore'), value: entScore, colorClass: 'orange' },
                  { label: t('insights.ventureScore'), value: venScore, colorClass: 'blue' },
                  { label: t('insights.alignmentScore'), value: aliScore, colorClass: 'purple', suffix: '%' },
                ].map(({ label, value, colorClass, suffix = '' }) => <div key={label} className="r-item">
                  <div className={`r-label ${colorClass}`}>{label}</div>
                  <div className="r-bar"><div className={`r-fill ${colorClass}`} style={{ width: `${Math.max(0, Math.min(100, Number(value) || 0))}%` }} /></div>
                  <div className="r-current">{value}{suffix}</div>
                </div>)}
              </div>
              <Button asChild className="min-h-11"><Link to="/venture-builder">{copy.openComponents}</Link></Button>
            </section>

            {/* AI consensus attribution */}
            {consensus.models?.length > 0 && (
              <div style={{ textAlign: "center", marginTop: 24, fontSize: 13, color: "#536775", letterSpacing: 0.5 }}>
                {t('insights.aiConsensus')} ·{" "}
                {consensus.models.map((m) => `${m.provider || ""}/${m.model || ""}`.replace(/^\//, "")).join(" · ")}
                {typeof consensus.confidence === "number" && Number.isFinite(consensus.confidence) && <> · {t('insights.confidence')} {Math.round(consensus.confidence * 100)}%</>}
                {report._from_cache && ` · ${t('insights.cached')}`}
              </div>
            )}
          </section>
        )}

        {/* ── FOOTER ────────────────────────────────────────── */}
        {!expandedPane && (
          <footer style={{ display: "flex", gap: 12, justifyContent: "center", padding: "0 0 40px" }}>
            <Button asChild><Link to="/dashboard">{t('insights.backDashboard')}</Link></Button>
            <Button asChild variant="outline"><Link to="/assessment">{t('insights.continueAssessment')}</Link></Button>
          </footer>
        )}

        <RealityCheckDrawer
          open={realityDrawerOpen}
          onClose={() => setRealityDrawerOpen(false)}
          realityChecks={report?.reality_checks || null}
        />
      </div>
    </div>
  );
};

const AIInsightsPage = () => {
  const { user, sessionToken } = useAuth();
  const sessionGeneration = apiService.captureSession().generation;
  const retryStorageKey = user?.id
    ? `${AI_INSIGHTS_RETRY_STORAGE_PREFIX}:${user.id}`
    : null;
  const initialRetryAt = readRetryDeadline(retryStorageKey);

  return (
    <AIInsightsOwnerPage
      key={`${user?.id || 'unknown'}:${sessionGeneration}`}
      retryStorageKey={retryStorageKey}
      initialRetryAt={initialRetryAt}
      sessionToken={sessionToken}
    />
  );
};

export default AIInsightsPage;
