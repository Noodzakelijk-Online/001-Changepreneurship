import React, { useMemo, useState } from 'react';
import { Link } from 'react-router';
import {
  AlertTriangle,
  Calculator,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Info,
  Scale,
  SlidersHorizontal,
  X,
  XCircle,
} from 'lucide-react';
import { useI18n } from '../../contexts/I18nContext.jsx';

const COPY = {
  en: {
    title: 'Math & Assumption Reality-Check',
    subtitle: 'Deterministic cross-component checks ("de cijfers moeten kloppen")',
    zeroCredits: '0 credits · Deterministic math',
    launchBlocked: 'Launch-readiness blocked until critical mismatches are resolved',
    blockingBadge: 'blocking',
    warningBadge: 'warnings',
    healthyBadge: 'Checks aligned',
    insufficientBadge: 'Awaiting inputs',
    closeDrawer: 'Close reality check drawer',
    formulaBreakdown: 'Exact formula breakdown',
    statedLabel: 'Stated',
    computedLabel: 'Computed',
    editSource: 'Edit source component',
    editPhase: 'Edit phase input',
    editToolkit: 'Open Startup Toolkit',
    slidersTitle: 'Live Decimal Sensitivity Sliders',
    slidersSubtitle: 'Stress-test unit economics, cash runway, and bottom-up market sizing without spending AI credits.',
    trackCommercial: 'Commercial Company',
    trackStichting: 'Dutch Stichting / ANBI',
    arpu: 'ARPU (€/mo)',
    grossMargin: 'Gross Margin (%)',
    churn: 'Monthly Churn (%)',
    cac: 'CAC (€)',
    cashReserve: 'Cash Reserve (€)',
    monthlyBurn: 'Monthly Burn (€)',
    reachableAccounts: 'Reachable Accounts',
    conversionRate: 'Conversion Rate (%)',
    acv: 'ACV (€/yr)',
    statedSom: 'Stated Top-Down SOM (€)',
    anbiPublicBenefit: 'ANBI Public-Benefit Spend (%)',
    ltvLabel: 'Derived LTV',
    ltvCacLabel: 'LTV : CAC',
    paybackLabel: 'CAC Payback',
    runwayLabel: 'Runway',
    bottomUpSomLabel: 'Bottom-Up SOM',
    divergenceLabel: 'Top-Down vs Bottom-Up',
    divergenceFlag: '> 3.0x divergence flagged',
    anbiPass: 'ANBI >= 90% compliant (Art. 5b AWR)',
    anbiFail: 'Below 90% ANBI public-benefit threshold',
    contradictionsTitle: 'Cross-Component Contradictions',
    checksTitle: 'Deterministic Reality Checks',
    noBackendChecks: 'No backend contradictions reported yet. Use the sensitivity sliders below to stress-test your numbers.',
    monthsUnit: 'mo',
  },
  nl: {
    title: 'Reken- & Aannamerealiteitscheck',
    subtitle: 'Deterministische cross-component controles ("de cijfers moeten kloppen")',
    zeroCredits: '0 credits · Deterministische wiskunde',
    launchBlocked: 'Launch-readiness geblokkeerd totdat kritieke afwijkingen zijn opgelost',
    blockingBadge: 'blokkerend',
    warningBadge: 'waarschuwingen',
    healthyBadge: 'Cijfers kloppen',
    insufficientBadge: 'Wacht op invoer',
    closeDrawer: 'Sluit realiteitscheck',
    formulaBreakdown: 'Exacte formule-opbouw',
    statedLabel: 'Opgegeven',
    computedLabel: 'Berekend',
    editSource: 'Bewerk broncomponent',
    editPhase: 'Bewerk fase-invoer',
    editToolkit: 'Open Startup Toolkit',
    slidersTitle: 'Live Decimale Gevoeligheids-sliders',
    slidersSubtitle: 'Stress-test unit economics, cash-runway en bottom-up marktomvang zonder AI-credits te verbruiken.',
    trackCommercial: 'Commerciële Onderneming',
    trackStichting: 'Nederlandse Stichting / ANBI',
    arpu: 'ARPU (€/mnd)',
    grossMargin: 'Brutomarge (%)',
    churn: 'Maandelijkse Churn (%)',
    cac: 'CAC (€)',
    cashReserve: 'Liquide Buffer (€)',
    monthlyBurn: 'Maandlasten / Burn (€)',
    reachableAccounts: 'Bereikbare Accounts',
    conversionRate: 'Conversieratio (%)',
    acv: 'ACV (€/jr)',
    statedSom: 'Opgegeven Top-Down SOM (€)',
    anbiPublicBenefit: 'ANBI Algemeen-Nut Besteding (%)',
    ltvLabel: 'Berekende LTV',
    ltvCacLabel: 'LTV : CAC',
    paybackLabel: 'CAC Terugverdientijd',
    runwayLabel: 'Runway',
    bottomUpSomLabel: 'Bottom-Up SOM',
    divergenceLabel: 'Top-Down vs Bottom-Up',
    divergenceFlag: '> 3.0x afwijking gedetecteerd',
    anbiPass: 'Voldoet aan >= 90% ANBI-norm (Art. 5b AWR)',
    anbiFail: 'Onder 90% ANBI algemeen-nut drempel',
    contradictionsTitle: 'Cross-Component Tegenstrijdigheden',
    checksTitle: 'Deterministische Realiteitschecks',
    noBackendChecks: 'Nog geen backend-tegenstrijdigheden gemeld. Gebruik de sliders hieronder om je aannames door te rekenen.',
    monthsUnit: 'mnd',
  },
};

function parseDecimalToBigInt(value, scaleDecimals = 6) {
  const str = String(value ?? '').trim();
  if (!/^-?\d+(?:\.\d+)?$/.test(str)) return null;
  const neg = str.startsWith('-');
  const unsigned = neg ? str.slice(1) : str;
  const [intPart, fracPart = ''] = unsigned.split('.');
  const paddedFrac = (fracPart + '0'.repeat(scaleDecimals)).slice(0, scaleDecimals);
  const scaled = BigInt(intPart + paddedFrac);
  return neg ? -scaled : scaled;
}

function divBigIntRoundHalfUp(numerator, numScale, denominator, denScale, outDecimals) {
  if (numerator === null || denominator === null || denominator === 0n) return null;
  const shift = outDecimals + denScale - numScale;
  let num = numerator;
  let den = denominator;
  if (shift >= 0) {
    num = num * (10n ** BigInt(shift));
  } else {
    den = den * (10n ** BigInt(-shift));
  }
  const negative = (num < 0n) !== (den < 0n);
  const absNum = num < 0n ? -num : num;
  const absDen = den < 0n ? -den : den;
  let q = absNum / absDen;
  const rem = absNum % absDen;
  if (rem * 2n >= absDen) {
    q += 1n;
  }
  const signedQ = negative ? -q : q;
  const factor = 10n ** BigInt(outDecimals);
  const whole = signedQ / factor;
  const frac = (signedQ < 0n ? -signedQ : signedQ) % factor;
  if (outDecimals === 0) return whole.toString();
  const signPrefix = signedQ < 0n && whole === 0n ? '-' : '';
  return `${signPrefix}${whole.toString()}.${frac.toString().padStart(outDecimals, '0')}`;
}

function computeDecimalSensitivity(inputs) {
  const SCALE = 6;
  const arpu = parseDecimalToBigInt(inputs.arpu, SCALE);
  const gmPct = parseDecimalToBigInt(inputs.grossMarginPct, SCALE);
  const churnPct = parseDecimalToBigInt(inputs.churnPct, SCALE);
  const cac = parseDecimalToBigInt(inputs.cac, SCALE);
  const cash = parseDecimalToBigInt(inputs.cashReserve, SCALE);
  const burn = parseDecimalToBigInt(inputs.monthlyBurn, SCALE);
  const accounts = parseDecimalToBigInt(inputs.reachableAccounts, SCALE);
  const convPct = parseDecimalToBigInt(inputs.conversionRatePct, SCALE);
  const acv = parseDecimalToBigInt(inputs.acv, SCALE);
  const statedSom = parseDecimalToBigInt(inputs.statedSom, SCALE);

  let ltv = null;
  let ltvCac = null;
  let payback = null;
  if (arpu !== null && arpu > 0n && gmPct !== null && gmPct > 0n && churnPct !== null && churnPct > 0n) {
    // LTV = (ARPU * (GM/100)) / (Churn/100) = (ARPU * GM) / Churn
    const num = arpu * gmPct;
    ltv = divBigIntRoundHalfUp(num, SCALE * 2, churnPct, SCALE, 2);
    const ltvScaled = parseDecimalToBigInt(ltv, SCALE);
    if (ltvScaled !== null && cac !== null && cac > 0n) {
      ltvCac = divBigIntRoundHalfUp(ltvScaled, SCALE, cac, SCALE, 2);
    }
    // Payback = CAC / (ARPU * GM / 100) = (CAC * 100) / (ARPU * GM)
    if (cac !== null && cac >= 0n) {
      payback = divBigIntRoundHalfUp(cac * 100n, SCALE, num, SCALE * 2, 1);
    }
  }

  let runwayMonths = null;
  if (cash !== null && cash >= 0n && burn !== null && burn > 0n) {
    runwayMonths = divBigIntRoundHalfUp(cash, SCALE, burn, SCALE, 1);
  }

  let bottomUpSom = null;
  let divergenceRatio = null;
  let divergenceGt3x = false;
  if (accounts !== null && accounts >= 0n && convPct !== null && convPct >= 0n && acv !== null && acv >= 0n) {
    // BottomUp = accounts * (convPct / 100) * acv
    const rawNum = accounts * convPct * acv;
    bottomUpSom = divBigIntRoundHalfUp(rawNum, SCALE * 3, 100n, 0, 2);
    const buScaled = parseDecimalToBigInt(bottomUpSom, SCALE);
    if (buScaled !== null && statedSom !== null) {
      if (buScaled > 0n && statedSom > 0n) {
        const hi = buScaled >= statedSom ? buScaled : statedSom;
        const lo = buScaled <= statedSom ? buScaled : statedSom;
        divergenceRatio = divBigIntRoundHalfUp(hi, SCALE, lo, SCALE, 2);
        const divScaled = parseDecimalToBigInt(divergenceRatio, 2);
        divergenceGt3x = divScaled !== null && divScaled > 300n;
      } else if (buScaled !== statedSom) {
        divergenceRatio = '999.00';
        divergenceGt3x = true;
      } else {
        divergenceRatio = '1.00';
      }
    }
  }

  return {
    ltv,
    ltvCac,
    payback,
    runwayMonths,
    bottomUpSom,
    divergenceRatio,
    divergenceGt3x,
  };
}

function sourceRouteForCheck(check) {
  const comps = check?.source_components || [];
  if (comps.includes('economic_model') || comps.includes('market_demand') || comps.includes('finance_capital')) {
    return '/venture-builder';
  }
  if (check?.category === 'stichting_anbi') {
    return '/startup-toolkit';
  }
  return '/assessment';
}

function CheckCard({ check, copy, isNl }) {
  const [formulaOpen, setFormulaOpen] = useState(false);
  const title = isNl ? (check.title_nl || check.title_en) : (check.title_en || check.title_nl);
  const explanation = isNl ? (check.explanation_nl || check.explanation_en) : (check.explanation_en || check.explanation_nl);
  const recommendation = isNl ? (check.recommendation_nl || check.recommendation_en) : (check.recommendation_en || check.recommendation_nl);
  const vs = check.expected_vs_stated;
  const statusStyles = {
    critical: 'border-red-500/35 bg-red-500/8 text-red-700',
    warning: 'border-amber-500/35 bg-amber-500/8 text-amber-800',
    ok: 'border-emerald-500/30 bg-emerald-500/8 text-emerald-700',
    insufficient_inputs: 'border-border bg-muted/60 text-muted-foreground',
  };
  const cls = statusStyles[check.status] || statusStyles.insufficient_inputs;

  return (
    <div className={`rounded-xl border p-4 ${cls}`} data-testid={`reality-check-card-${check.id}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          {check.status === 'critical' ? (
            <XCircle className="h-4 w-4 mt-0.5 shrink-0 text-red-700" aria-hidden="true" />
          ) : check.status === 'warning' ? (
            <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0 text-amber-700" aria-hidden="true" />
          ) : check.status === 'ok' ? (
            <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0 text-emerald-700" aria-hidden="true" />
          ) : (
            <Info className="h-4 w-4 mt-0.5 shrink-0 text-muted-foreground" aria-hidden="true" />
          )}
          <div>
            <p className="text-sm font-semibold text-foreground">{title}</p>
            <p className="text-xs text-foreground/85 mt-1 leading-relaxed">{explanation}</p>
          </div>
        </div>
        <span className="text-[11px] font-bold uppercase px-2 py-0.5 rounded-full border border-current/25 shrink-0">
          {check.status}
        </span>
      </div>

      {/* Side-by-side conflicting values */}
      {vs && (
        <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 rounded-lg border border-border bg-background/85 p-2.5 text-xs">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-muted-foreground">{copy.statedLabel}</p>
            <p className="font-semibold text-foreground mt-0.5">{vs.stated}</p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wider text-muted-foreground">{copy.computedLabel}</p>
            <p className="font-semibold text-foreground mt-0.5">{vs.computed}</p>
          </div>
        </div>
      )}

      {recommendation && check.status !== 'insufficient_inputs' && (
        <p className="text-xs text-muted-foreground mt-2">{recommendation}</p>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        {check.formula && (
          <button
            type="button"
            onClick={() => setFormulaOpen((v) => !v)}
            className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
            aria-expanded={formulaOpen}
          >
            {formulaOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            {copy.formulaBreakdown}
          </button>
        )}
        <Link
          to={sourceRouteForCheck(check)}
          className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
        >
          {check.category === 'stichting_anbi' ? copy.editToolkit : copy.editSource}
          <ExternalLink className="h-3 w-3" aria-hidden="true" />
        </Link>
      </div>

      {formulaOpen && (
        <div className="mt-2 rounded-lg border border-border bg-background p-2.5 text-xs text-muted-foreground font-mono break-words">
          <div>{check.formula}</div>
          {check.computed_values && Object.keys(check.computed_values).length > 0 && (
            <div className="mt-1 text-foreground">
              {Object.entries(check.computed_values)
                .map(([k, v]) => `${k}: ${String(v)}`)
                .join(' · ')}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function RealityCheckDrawer({
  open = true,
  onClose = null,
  embedded = false,
  realityChecks = null,
  initialInputs = null,
  entityTrack = 'COMMERCIAL',
}) {
  const { locale } = useI18n();
  const isNl = locale === 'nl';
  const copy = isNl ? COPY.nl : COPY.en;

  const resolvedTrackInit = String(
    realityChecks?.entity_track || entityTrack || 'COMMERCIAL',
  ).toUpperCase() === 'STICHTING'
    ? 'STICHTING'
    : 'COMMERCIAL';

  const [track, setTrack] = useState(resolvedTrackInit);
  const [sliderInputs, setSliderInputs] = useState(() => ({
    arpu: String(initialInputs?.arpu ?? 49),
    grossMarginPct: String(initialInputs?.grossMarginPct ?? 80),
    churnPct: String(initialInputs?.churnPct ?? 3),
    cac: String(initialInputs?.cac ?? 150),
    cashReserve: String(initialInputs?.cashReserve ?? 18000),
    monthlyBurn: String(initialInputs?.monthlyBurn ?? 3000),
    reachableAccounts: String(initialInputs?.reachableAccounts ?? 1000),
    conversionRatePct: String(initialInputs?.conversionRatePct ?? 2),
    acv: String(initialInputs?.acv ?? 1000),
    statedSom: String(initialInputs?.statedSom ?? 45000),
    anbiPublicBenefitPct: String(initialInputs?.anbiPublicBenefitPct ?? 92),
  }));

  const sim = useMemo(() => computeDecimalSensitivity(sliderInputs), [sliderInputs]);

  if (!embedded && !open) return null;

  const checks = Array.isArray(realityChecks?.checks) ? realityChecks.checks : [];
  const contradictions = Array.isArray(realityChecks?.contradictions) ? realityChecks.contradictions : [];
  const blockingCount = realityChecks?.blocking_count ?? 0;
  const warningCount = realityChecks?.warning_count ?? 0;
  const anbiPctNum = Number(sliderInputs.anbiPublicBenefitPct);
  const anbiCompliant = Number.isFinite(anbiPctNum) && anbiPctNum >= 90;

  const ltvCacNum = sim.ltvCac ? Number(sim.ltvCac) : null;
  const ltvCacTone = ltvCacNum === null
    ? 'text-muted-foreground'
    : ltvCacNum < 1.5
      ? 'text-red-700'
      : ltvCacNum < 3.0
        ? 'text-amber-800'
        : 'text-emerald-700';

  const updateSlider = (key, value) => {
    setSliderInputs((prev) => ({ ...prev, [key]: value }));
  };

  const body = (
    <div className="space-y-5" data-testid="reality-check-drawer">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <div className="rounded-lg bg-primary/10 border border-primary/25 p-2">
            <Scale className="h-4 w-4 text-primary" aria-hidden="true" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold text-foreground">{copy.title}</h2>
              <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-primary/10 text-primary border border-primary/25">
                {copy.zeroCredits}
              </span>
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">{copy.subtitle}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {blockingCount > 0 && (
            <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-red-500/15 text-red-700 border border-red-500/30">
              {blockingCount} {copy.blockingBadge}
            </span>
          )}
          {warningCount > 0 && (
            <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-800 border border-amber-500/30">
              {warningCount} {copy.warningBadge}
            </span>
          )}
          {!embedded && onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label={copy.closeDrawer}
              className="cp-icon-button"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {realityChecks?.launch_ready_blocked && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-red-500/35 bg-red-500/10 px-3 py-2 text-xs font-semibold text-red-700"
        >
          <XCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{copy.launchBlocked}</span>
        </div>
      )}

      {/* Backend Deterministic Checks */}
      {checks.length > 0 ? (
        <div className="space-y-3">
          <p className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
            {copy.checksTitle}
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {checks.map((chk) => (
              <CheckCard key={chk.id} check={chk} copy={copy} isNl={isNl} />
            ))}
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground">
          {copy.noBackendChecks}
        </div>
      )}

      {/* Backend Contradictions */}
      {contradictions.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
            {copy.contradictionsTitle}
          </p>
          {contradictions.map((c, idx) => (
            <div
              key={`${c.type}-${idx}`}
              className={`rounded-lg border p-3 text-xs ${
                c.blocking ? 'border-red-500/35 bg-red-500/8' : 'border-amber-500/35 bg-amber-500/8'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-foreground">{c.type}</span>
                <span className="text-[11px] font-bold uppercase">
                  L{c.level} {c.blocking ? '· BLOCK' : ''}
                </span>
              </div>
              <p className="text-foreground/90 mt-1">{c.explanation}</p>
              {c.recommendation && <p className="text-muted-foreground mt-1">{c.recommendation}</p>}
            </div>
          ))}
        </div>
      )}

      {/* Live Sensitivity Sliders */}
      <div className="rounded-xl border border-primary/25 bg-primary/5 p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-primary" aria-hidden="true" />
            <div>
              <h3 className="text-sm font-bold text-foreground">{copy.slidersTitle}</h3>
              <p className="text-xs text-muted-foreground">{copy.slidersSubtitle}</p>
            </div>
          </div>
          <div className="flex rounded-lg border border-border bg-background p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setTrack('COMMERCIAL')}
              className={`px-2.5 py-1 rounded-md font-medium ${track === 'COMMERCIAL' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'}`}
            >
              {copy.trackCommercial}
            </button>
            <button
              type="button"
              onClick={() => setTrack('STICHTING')}
              className={`px-2.5 py-1 rounded-md font-medium ${track === 'STICHTING' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'}`}
            >
              {copy.trackStichting}
            </button>
          </div>
        </div>

        {/* Computed summary cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <div className="rounded-lg border border-border bg-background p-2.5">
            <p className="text-[11px] text-muted-foreground">{copy.ltvLabel}</p>
            <p className="text-sm font-bold text-foreground">€{sim.ltv ?? '—'}</p>
          </div>
          <div className="rounded-lg border border-border bg-background p-2.5">
            <p className="text-[11px] text-muted-foreground">{copy.ltvCacLabel}</p>
            <p className={`text-sm font-bold ${ltvCacTone}`}>{sim.ltvCac ? `${sim.ltvCac}:1` : '—'}</p>
          </div>
          <div className="rounded-lg border border-border bg-background p-2.5">
            <p className="text-[11px] text-muted-foreground">{copy.paybackLabel}</p>
            <p className="text-sm font-bold text-foreground">
              {sim.payback ? `${sim.payback} ${copy.monthsUnit}` : '—'}
            </p>
          </div>
          <div className="rounded-lg border border-border bg-background p-2.5">
            <p className="text-[11px] text-muted-foreground">{copy.runwayLabel}</p>
            <p className="text-sm font-bold text-foreground">
              {sim.runwayMonths ? `${sim.runwayMonths} ${copy.monthsUnit}` : '—'}
            </p>
          </div>
        </div>

        {/* Bottom-up vs Top-down comparison */}
        <div className="rounded-lg border border-border bg-background p-3 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div>
            <p className="text-muted-foreground">{copy.bottomUpSomLabel}</p>
            <p className="font-bold text-foreground text-sm">€{sim.bottomUpSom ?? '—'}</p>
          </div>
          <div>
            <p className="text-muted-foreground">{copy.statedSom}</p>
            <p className="font-bold text-foreground text-sm">€{Number(sliderInputs.statedSom).toLocaleString()}</p>
          </div>
          <div>
            <p className="text-muted-foreground">{copy.divergenceLabel}</p>
            <p className={`font-bold text-sm ${sim.divergenceGt3x ? 'text-amber-800' : 'text-emerald-700'}`}>
              {sim.divergenceRatio ? `${sim.divergenceRatio}x` : '—'}
              {sim.divergenceGt3x ? ` (${copy.divergenceFlag})` : ''}
            </p>
          </div>
        </div>

        {track === 'STICHTING' && (
          <div className={`rounded-lg border p-3 text-xs flex items-center justify-between gap-2 ${
            anbiCompliant ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700' : 'border-red-500/35 bg-red-500/10 text-red-700'
          }`}>
            <span className="font-semibold">
              {anbiCompliant ? copy.anbiPass : copy.anbiFail}
            </span>
            <span className="font-bold">{sliderInputs.anbiPublicBenefitPct}%</span>
          </div>
        )}

        {/* Sliders grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {[
            { key: 'arpu', label: copy.arpu, min: 10, max: 500, step: 1 },
            { key: 'grossMarginPct', label: copy.grossMargin, min: 10, max: 95, step: 1 },
            { key: 'churnPct', label: copy.churn, min: 0.5, max: 25, step: 0.5 },
            { key: 'cac', label: copy.cac, min: 10, max: 1500, step: 10 },
            { key: 'cashReserve', label: copy.cashReserve, min: 0, max: 150000, step: 1000 },
            { key: 'monthlyBurn', label: copy.monthlyBurn, min: 500, max: 25000, step: 250 },
            { key: 'reachableAccounts', label: copy.reachableAccounts, min: 50, max: 10000, step: 50 },
            { key: 'conversionRatePct', label: copy.conversionRate, min: 0.5, max: 25, step: 0.5 },
            { key: 'acv', label: copy.acv, min: 100, max: 10000, step: 100 },
            { key: 'statedSom', label: copy.statedSom, min: 5000, max: 500000, step: 5000 },
            ...(track === 'STICHTING'
              ? [{ key: 'anbiPublicBenefitPct', label: copy.anbiPublicBenefit, min: 50, max: 100, step: 1 }]
              : []),
          ].map((cfg) => (
            <label key={cfg.key} className="block space-y-1">
              <div className="flex justify-between">
                <span className="text-muted-foreground">{cfg.label}</span>
                <span className="font-semibold text-foreground">{sliderInputs[cfg.key]}</span>
              </div>
              <input
                type="range"
                min={cfg.min}
                max={cfg.max}
                step={cfg.step}
                value={sliderInputs[cfg.key]}
                onChange={(e) => updateSlider(cfg.key, e.target.value)}
                className="w-full accent-primary cursor-pointer"
                aria-label={cfg.label}
              />
            </label>
          ))}
        </div>

        <div className="flex flex-wrap gap-3 pt-1 text-xs">
          <Link to="/venture-builder" className="inline-flex items-center gap-1 text-primary font-medium hover:underline">
            <Calculator className="h-3.5 w-3.5" aria-hidden="true" />
            {copy.editSource}
          </Link>
          <Link to="/assessment" className="inline-flex items-center gap-1 text-primary font-medium hover:underline">
            {copy.editPhase}
          </Link>
          <Link to="/startup-toolkit" className="inline-flex items-center gap-1 text-primary font-medium hover:underline">
            {copy.editToolkit}
          </Link>
        </div>
      </div>
    </div>
  );

  if (embedded) {
    return (
      <section className="rounded-xl border border-border bg-card p-5">
        {body}
      </section>
    );
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/45 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={copy.title}
    >
      <div className="h-full w-full max-w-3xl overflow-y-auto bg-background border-l border-border p-6 shadow-2xl">
        {body}
      </div>
    </div>
  );
}
