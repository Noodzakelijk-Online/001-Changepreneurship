import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bell,
  Brain,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  Database,
  FileText,
  GitBranch,
  Layers,
  Lock,
  Map,
  Network,
  RefreshCw,
  Rocket,
  Route,
  Search,
  Shield,
  Sparkles,
  Target,
  TrendingUp,
  Users,
  Zap,
} from 'lucide-react';
import { Button } from '@/components/ui/button.jsx';
import { useAuth } from '../contexts/AuthContext';
import { useI18n } from '../contexts/I18nContext.jsx';
import AuthModal from './auth/AuthModal';
import UserProfile from './UserProfile';
import { landingCopy } from './landingCopy.js';

const heroSignals = [
  { icon: Database, label: 'Evidence Ledger', value: 'Proof before progress', tone: 'text-cyan-300' },
  { icon: Activity, label: 'Venture State', value: 'One source of truth', tone: 'text-emerald-300' },
  { icon: Route, label: 'Action Center', value: 'Next moves, not noise', tone: 'text-amber-300' },
  { icon: Shield, label: 'Phase Gates', value: 'Evidence-driven unlocks', tone: 'text-rose-300' },
];

const ecosystemLoop = [
  {
    icon: Users,
    title: 'Founder Input',
    copy: 'The founder captures goals, constraints, assumptions, and market signals.',
    accent: 'from-cyan-400 to-blue-400',
  },
  {
    icon: Database,
    title: 'Evidence Ledger',
    copy: 'Every claim is backed by source type, strength, date, phase, and validation state.',
    accent: 'from-emerald-400 to-teal-300',
  },
  {
    icon: Activity,
    title: 'Venture State',
    copy: 'The platform recalculates risks, readiness, gate status, and recommended mode.',
    accent: 'from-amber-300 to-orange-300',
  },
  {
    icon: Map,
    title: 'Mind Map',
    copy: 'Assumptions, evidence, blockers, actions, and outputs stay connected in one view.',
    accent: 'from-fuchsia-400 to-rose-300',
  },
  {
    icon: Target,
    title: 'Value Zone',
    copy: 'Best-fit customers, painful jobs, willingness to pay, and differentiation converge.',
    accent: 'from-lime-300 to-emerald-300',
  },
  {
    icon: Rocket,
    title: 'Operating Outputs',
    copy: 'The system produces action plans, deliverables, alerts, and investor-ready narratives.',
    accent: 'from-sky-300 to-indigo-300',
  },
];

const previewPanels = [
  {
    icon: Activity,
    label: 'Venture State',
    title: 'Mode: Validate & Narrow',
    detail: 'Confidence increased after two direct signals, but pricing proof is still thin.',
    status: 'Live',
    tone: 'border-emerald-400/30 bg-emerald-400/10 text-emerald-200',
  },
  {
    icon: Database,
    label: 'Evidence Ledger',
    title: 'Direct signal detected',
    detail: 'Customer interview and signed LOI now affect Phase 4 gate and Value Zone fit.',
    status: 'Validated',
    tone: 'border-cyan-400/30 bg-cyan-400/10 text-cyan-200',
  },
  {
    icon: Map,
    label: 'Mind Map',
    title: 'Assumption chain updated',
    detail: 'Segment pain -> buying trigger -> pilot offer -> onboarding risk are connected.',
    status: 'Mapped',
    tone: 'border-fuchsia-400/30 bg-fuchsia-400/10 text-fuchsia-200',
  },
  {
    icon: Target,
    label: 'Value Zone',
    title: 'Best-fit cluster found',
    detail: 'Founder-led B2B teams with urgent prioritization pain show strongest pull.',
    status: 'Focused',
    tone: 'border-amber-300/30 bg-amber-300/10 text-amber-100',
  },
];

const impactChain = [
  { icon: RefreshCw, text: 'You edit a customer segment or evidence record.' },
  { icon: GitBranch, text: 'Dependent assumptions and gate rules recalculate.' },
  { icon: Bell, text: 'The system explains which phase, value zone, or action changed.' },
  { icon: ClipboardCheck, text: 'Action Center promotes the next verified task.' },
];

function LandingPage() {
  const { isAuthenticated } = useAuth();
  const { locale, setLocale } = useI18n();
  const copy = landingCopy[locale] || landingCopy.en;
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState('login');

  const animatedNodes = useMemo(
    () =>
      Array.from({ length: 18 }, (_, index) => ({
        id: index,
        left: `${8 + ((index * 17) % 84)}%`,
        top: `${12 + ((index * 23) % 72)}%`,
        delay: `${(index % 6) * 0.55}s`,
        duration: `${6 + (index % 5)}s`,
      })),
    []
  );

  const openAuth = (mode) => {
    setAuthModalMode(mode);
    setAuthModalOpen(true);
  };

  useEffect(() => {
    const previousTitle = document.title;
    const title = locale === 'nl'
      ? 'Changepreneurship — Venture-building simplified'
      : 'Changepreneurship — Venture-building simplified';
    document.title = title;
    const description = document.querySelector('meta[name="description"]');
    const previousDescription = description?.content;
    if (description) description.content = copy.heroDescription;
    return () => {
      document.title = previousTitle;
      if (description && previousDescription !== undefined) description.content = previousDescription;
    };
  }, [copy.heroDescription, locale]);

  return (
    <div className="min-h-screen bg-[#04070f] text-white">
      <LandingAnimationStyles />

      <section className="relative min-h-[92vh] overflow-hidden">
        <HeroBackdrop nodes={animatedNodes} />

        <nav className="relative z-20 border-b border-white/10 bg-[#04070f]/45 backdrop-blur-xl">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-3 py-3 sm:px-6 sm:py-4 lg:px-8">
            <Link to="/" className="flex min-w-0 items-center gap-2 sm:gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-cyan-300/40 bg-cyan-300/10 sm:h-10 sm:w-10">
                <Sparkles className="h-5 w-5 text-cyan-200" />
              </div>
              <div className="min-w-0">
                <div className="truncate text-base font-semibold tracking-normal sm:text-lg">Changepreneurship</div>
                <div className="hidden text-xs text-slate-300 sm:block">{copy.brandSubtitle}</div>
              </div>
            </Link>

            <Link to="/resources" className="hidden rounded-lg px-3 py-2 text-sm text-slate-200 underline-offset-4 hover:bg-white/10 hover:underline lg:inline-flex">
              {copy.projectResources}
            </Link>

            <div className="flex shrink-0 items-center gap-1 sm:gap-3">
              <div className="inline-flex items-center rounded-lg border border-white/15 bg-white/5 p-0.5" role="group" aria-label={copy.languageLabel}>
                {['en', 'nl'].map((language) => (
                  <button
                    key={language}
                    type="button"
                    lang={language}
                    aria-label={language === 'en' ? 'English' : 'Nederlands'}
                    aria-pressed={locale === language}
                    onClick={() => setLocale(language)}
                    className={`rounded-md px-2.5 py-1.5 text-xs font-semibold transition-colors ${locale === language ? 'bg-cyan-300 text-slate-950' : 'text-slate-300 hover:bg-white/10 hover:text-white'}`}
                  >
                    {language.toUpperCase()}
                  </button>
                ))}
              </div>
              {isAuthenticated ? (
                <>
                  <Link to="/dashboard" className="hidden sm:block">
                    <Button className="gap-2 bg-cyan-500 text-slate-950 hover:bg-cyan-300">
                      <Activity className="h-4 w-4" />
                      {copy.dashboard}
                    </Button>
                  </Link>
                  <UserProfile />
                </>
              ) : (
                <>
                  <Button
                    variant="ghost"
                    onClick={() => openAuth('login')}
                    className="px-2 text-slate-200 hover:bg-white/10 hover:text-white sm:px-4"
                  >
                    {copy.login}
                  </Button>
                  <Button
                    aria-label={copy.readiness}
                    onClick={() => openAuth('register')}
                    className="gap-2 bg-cyan-500 px-2 text-slate-950 hover:bg-cyan-300 sm:px-4"
                  >
                    <Rocket className="h-4 w-4" />
                    <span className="sr-only sm:not-sr-only">{copy.start}</span>
                  </Button>
                </>
              )}
            </div>
          </div>
        </nav>

        <div className="relative z-10 mx-auto flex max-w-7xl flex-col items-center px-4 pb-24 pt-20 text-center sm:px-6 lg:px-8 lg:pt-28">
          <div className="mb-7 inline-flex items-center gap-2 rounded-lg border border-cyan-300/25 bg-cyan-300/10 px-3 py-2 text-sm text-cyan-100">
            <Network className="h-4 w-4" />
            {copy.eyebrow}
          </div>

          <h1 className="max-w-5xl break-words text-4xl font-black leading-tight tracking-normal text-white sm:text-6xl lg:text-7xl">
            Changepreneurship
          </h1>
          <p className="mt-6 max-w-3xl text-lg leading-8 text-slate-200 sm:text-xl">
            {copy.heroDescription}
          </p>
          {/* TASK-24: CEO §3.1 honest feedback statement */}
          <p className="mt-4 max-w-2xl text-sm text-slate-400 italic">
            {copy.honesty}
          </p>

          <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row">
            {isAuthenticated ? (
              <>
                <Link to="/action-center">
                  <Button size="lg" className="gap-2 bg-cyan-500 px-8 text-slate-950 hover:bg-cyan-300">
                    <Zap className="h-5 w-5" />
                    {copy.actionCenter}
                    <ArrowRight className="h-5 w-5" />
                  </Button>
                </Link>
                <Link to="/venture-profile">
                  <Button
                    size="lg"
                    variant="outline"
                    className="gap-2 border-white/25 bg-white/5 px-8 text-white hover:bg-white/10"
                  >
                    <Compass className="h-5 w-5" />
                    {copy.ventureState}
                  </Button>
                </Link>
              </>
            ) : (
              <>
                <Button size="lg" onClick={() => openAuth('register')} className="gap-2 bg-cyan-500 px-8 text-slate-950 hover:bg-cyan-300">
                  <Zap className="h-5 w-5" />
                  {copy.startFree}
                  <ArrowRight className="h-5 w-5" />
                </Button>
                <Button
                  size="lg"
                  variant="outline"
                  onClick={() => openAuth('login')}
                  className="gap-2 border-white/25 bg-white/5 px-8 text-white hover:bg-white/10"
                >
                  <Lock className="h-5 w-5" />
                  {copy.founderLogin}
                </Button>
              </>
            )}
          </div>

          <div className="mt-14 grid w-full gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {heroSignals.map((signal, index) => (
              <SignalTile key={copy.signalLabels[index]} {...signal} label={copy.signalLabels[index]} value={copy.signalValues[index]} />
            ))}
          </div>
        </div>

        <div className="absolute inset-x-0 bottom-0 z-10 h-24 bg-gradient-to-t from-[#04070f] to-transparent" />
      </section>

      <main>
        <section className="relative border-y border-white/10 bg-[#04070f] py-18">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-[0.85fr_1.15fr] lg:px-8">
            <div>
              <div className="mb-4 inline-flex items-center gap-2 rounded-lg border border-emerald-300/25 bg-emerald-300/10 px-3 py-2 text-sm text-emerald-100">
                <Activity className="h-4 w-4" />
                {copy.connectedEyebrow}
              </div>
              <h2 className="text-3xl font-bold tracking-normal text-white sm:text-4xl">
                {copy.connectedTitle}
              </h2>
              <p className="mt-5 text-base leading-7 text-slate-300">
                {copy.connectedDescription}
              </p>
              <div className="mt-8 space-y-3">
                {copy.proofRules.map((rule) => (
                  <div key={rule} className="flex items-start gap-3 text-sm text-slate-200">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />
                    <span>{rule}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              {previewPanels.map((panel, index) => (
                <PreviewPanel key={copy.panelLabels[index]} {...panel} label={copy.panelLabels[index]} title={copy.panelTitles[index]} detail={copy.panelDetails[index]} status={copy.panelStatuses[index]} />
              ))}
            </div>
          </div>
        </section>

        <section className="relative overflow-hidden bg-[#060a13] py-20">
          <div className="absolute inset-0 cp-grid opacity-30" aria-hidden="true" />
          <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mb-12 max-w-3xl">
              <div className="mb-4 inline-flex items-center gap-2 rounded-lg border border-amber-300/25 bg-amber-300/10 px-3 py-2 text-sm text-amber-100">
                <Route className="h-4 w-4" />
                {copy.loopEyebrow}
              </div>
              <h2 className="text-3xl font-bold tracking-normal text-white sm:text-4xl">
                {copy.loopTitle}
              </h2>
              <p className="mt-4 text-base leading-7 text-slate-300">
                {copy.loopDescription}
              </p>
            </div>

            <div className="relative">
              <div className="absolute left-6 top-8 hidden h-[calc(100%-4rem)] w-px bg-slate-700 md:block">
                <div className="cp-line absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-cyan-300 via-emerald-300 to-transparent" />
              </div>
              <div className="grid gap-5">
                {ecosystemLoop.map((step, index) => (
                  <FlowStep key={copy.loopTitles[index]} step={{ ...step, title: copy.loopTitles[index], copy: copy.loopCopies[index] }} index={index} copy={copy} />
                ))}
              </div>
            </div>
          </div>
        </section>

        <section className="bg-[#04070f] py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mx-auto mb-12 max-w-3xl text-center">
              <div className="mb-4 inline-flex items-center gap-2 rounded-lg border border-cyan-300/25 bg-cyan-300/10 px-3 py-2 text-sm text-cyan-100">
                <Search className="h-4 w-4" />
                {copy.previewEyebrow}
              </div>
              <h2 className="text-3xl font-bold tracking-normal text-white sm:text-4xl">
                {copy.previewTitle}
              </h2>
              <p className="mt-4 text-base leading-7 text-slate-300">
                {copy.previewDescription}
              </p>
            </div>

            <EcosystemCockpit copy={copy} />
          </div>
        </section>

        <section className="border-y border-white/10 bg-[#071019] py-20">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 sm:px-6 lg:grid-cols-[0.9fr_1.1fr] lg:px-8">
            <div>
              <div className="mb-4 inline-flex items-center gap-2 rounded-lg border border-rose-300/25 bg-rose-300/10 px-3 py-2 text-sm text-rose-100">
                <Bell className="h-4 w-4" />
                {copy.impactEyebrow}
              </div>
              <h2 className="text-3xl font-bold tracking-normal text-white sm:text-4xl">
                {copy.impactTitle}
              </h2>
              <p className="mt-5 text-base leading-7 text-slate-300">
                {copy.impactDescription}
              </p>
            </div>

            <div className="grid gap-4">
              {impactChain.map((item, index) => {
                const Icon = item.icon;
                return (
                  <div key={copy.impactSteps[index]} className="flex items-center gap-4 rounded-lg border border-white/10 bg-white/[0.04] p-5">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-cyan-300/25 bg-cyan-300/10 text-cyan-200">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{copy.stepLabel} {index + 1}</div>
                      <div className="mt-1 text-sm font-medium text-slate-100">{copy.impactSteps[index]}</div>
                    </div>
                    <ArrowRight className="ml-auto hidden h-4 w-4 text-slate-500 sm:block" />
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        <section className="relative overflow-hidden bg-[#04070f] py-20">
          <div className="absolute inset-0 cp-scan opacity-20" aria-hidden="true" />
          <div className="relative mx-auto max-w-4xl px-4 text-center sm:px-6 lg:px-8">
            <div className="mx-auto mb-6 flex h-14 w-14 items-center justify-center rounded-lg border border-cyan-300/30 bg-cyan-300/10">
              <Rocket className="h-7 w-7 text-cyan-200" />
            </div>
            <h2 className="text-3xl font-bold tracking-normal text-white sm:text-4xl">
              {copy.ctaTitle}
            </h2>
            <p className="mt-5 text-base leading-7 text-slate-300">
              {copy.ctaDescription}
            </p>
            <div className="mt-8">
              {isAuthenticated ? (
                <Link to="/dashboard">
                  <Button size="lg" className="gap-2 bg-cyan-500 px-8 text-slate-950 hover:bg-cyan-300">
                    <Activity className="h-5 w-5" />
                    {copy.continueDashboard}
                    <ArrowRight className="h-5 w-5" />
                  </Button>
                </Link>
              ) : (
                <Button size="lg" onClick={() => openAuth('register')} className="gap-2 bg-cyan-500 px-8 text-slate-950 hover:bg-cyan-300">
                  <Sparkles className="h-5 w-5" />
                  {copy.finalStart}
                  <ArrowRight className="h-5 w-5" />
                </Button>
              )}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-white/10 bg-[#04070f] px-4 py-7 text-sm text-slate-400 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <p>{copy.brandSubtitle}</p>
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            <Link to="/resources" className="text-slate-200 underline-offset-4 hover:underline">{copy.projectResources}</Link>
            <Link to="/privacy" className="underline-offset-4 hover:underline">{locale === 'nl' ? 'Privacy' : 'Privacy'}</Link>
            <a href="https://github.com/Noodzakelijk-Online/001-Changepreneurship" target="_blank" rel="noreferrer" className="underline-offset-4 hover:underline">{locale === 'nl' ? 'Broncode' : 'Source code'}</a>
          </div>
        </div>
      </footer>

      <AuthModal isOpen={authModalOpen} onClose={() => setAuthModalOpen(false)} initialMode={authModalMode} />
    </div>
  );
}

function HeroBackdrop({ nodes }) {
  return (
    <div className="absolute inset-0" aria-hidden="true">
      <div className="absolute inset-0 bg-cover bg-center" style={{ backgroundImage: 'url(/bg.jpg)' }} />
      <div className="absolute inset-0 bg-[#030711]/75" />
      <div className="absolute inset-0 cp-grid opacity-40" />
      <div className="absolute inset-0 cp-scan opacity-25" />
      <div className="absolute inset-x-0 top-1/4 h-px bg-gradient-to-r from-transparent via-cyan-300/40 to-transparent cp-pulse-line" />
      <div className="absolute inset-x-0 top-[58%] h-px bg-gradient-to-r from-transparent via-emerald-300/30 to-transparent cp-pulse-line-delayed" />
      {nodes.map((node) => (
        <span
          key={node.id}
          className="cp-node absolute h-1.5 w-1.5 rounded-full bg-cyan-200/70"
          style={{
            left: node.left,
            top: node.top,
            animationDelay: node.delay,
            animationDuration: node.duration,
          }}
        />
      ))}
    </div>
  );
}

function SignalTile({ icon, label, value, tone }) {
  const Icon = icon;

  return (
    <div className="rounded-lg border border-white/10 bg-white/[0.055] p-5 text-left shadow-2xl shadow-black/30 backdrop-blur-md">
      <div className={`mb-4 inline-flex h-10 w-10 items-center justify-center rounded-lg border border-white/10 bg-white/5 ${tone}`}>
        <Icon className="h-5 w-5" />
      </div>
      <div className="text-sm font-semibold text-white">{label}</div>
      <div className="mt-1 text-xs text-slate-400">{value}</div>
    </div>
  );
}

function PreviewPanel({ icon, label, title, detail, status, tone }) {
  const Icon = icon;

  return (
    <div className="rounded-lg border border-white/10 bg-white/[0.04] p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-white/10 bg-white/5">
            <Icon className="h-5 w-5 text-cyan-200" />
          </div>
          <div>
            <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
            <div className="mt-1 font-semibold text-white">{title}</div>
          </div>
        </div>
        <span className={`rounded-md border px-2 py-1 text-xs ${tone}`}>{status}</span>
      </div>
      <p className="mt-4 text-sm leading-6 text-slate-300">{detail}</p>
    </div>
  );
}

function FlowStep({ step, index, copy }) {
  const Icon = step.icon;
  return (
    <div className="group relative grid gap-4 rounded-lg border border-white/10 bg-[#08111d]/85 p-5 backdrop-blur-md transition duration-300 hover:border-cyan-300/35 hover:bg-[#0a1624] md:grid-cols-[4rem_1fr_auto] md:items-center">
      <div className={`flex h-12 w-12 items-center justify-center rounded-lg bg-gradient-to-br ${step.accent} text-slate-950 shadow-lg shadow-black/30`}>
        <Icon className="h-6 w-6" />
      </div>
      <div>
        <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{copy.loopLabel} {String(index + 1).padStart(2, '0')}</div>
        <h3 className="mt-1 text-lg font-semibold text-white">{step.title}</h3>
        <p className="mt-2 text-sm leading-6 text-slate-300">{step.copy}</p>
      </div>
      <div className="hidden items-center gap-2 text-xs text-slate-500 md:flex">
        <span className="h-px w-12 bg-gradient-to-r from-cyan-300/70 to-transparent" />
        {copy.connected}
      </div>
    </div>
  );
}

function EcosystemCockpit({ copy }) {
  return (
    <div className="overflow-hidden rounded-lg border border-white/10 bg-[#070d18] shadow-2xl shadow-black/40">
      <div className="flex items-center justify-between border-b border-white/10 bg-white/[0.035] px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-300/25 bg-cyan-300/10">
            <Layers className="h-4 w-4 text-cyan-200" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">{copy.cockpitTitle}</div>
            <div className="text-xs text-slate-500">{copy.cockpitSubtitle}</div>
          </div>
        </div>
        <div className="hidden items-center gap-2 text-xs text-emerald-200 sm:flex">
          <span className="h-2 w-2 rounded-full bg-emerald-300 cp-dot" />
          {copy.recalculating}
        </div>
      </div>

      <div className="grid gap-px bg-white/10 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="bg-[#070d18] p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{copy.mindMap}</div>
              <div className="mt-1 text-lg font-semibold text-white">{copy.mindMapTitle}</div>
            </div>
            <Map className="h-5 w-5 text-fuchsia-200" />
          </div>

          <div className="relative min-h-[330px] overflow-hidden rounded-lg border border-white/10 bg-[#050a13] p-5">
            <div className="absolute inset-0 cp-grid opacity-25" aria-hidden="true" />
            <MapNode className="left-[39%] top-[12%]" icon={Users} title={copy.mapNodes[0]} detail={copy.mapNodes[1]} tone="cyan" />
            <MapNode className="left-[8%] top-[42%]" icon={AlertTriangle} title={copy.mapNodes[2]} detail={copy.mapNodes[3]} tone="rose" />
            <MapNode className="left-[58%] top-[43%]" icon={Database} title={copy.mapNodes[4]} detail={copy.mapNodes[5]} tone="emerald" />
            <MapNode className="left-[32%] top-[72%]" icon={Target} title={copy.mapNodes[6]} detail={copy.mapNodes[7]} tone="amber" />
            <div className="absolute left-[26%] top-[33%] h-px w-[34%] rotate-[18deg] bg-cyan-300/35" />
            <div className="absolute left-[45%] top-[32%] h-px w-[26%] rotate-[118deg] bg-emerald-300/35" />
            <div className="absolute left-[26%] top-[58%] h-px w-[28%] rotate-[32deg] bg-amber-300/35" />
          </div>
        </div>

        <div className="grid gap-px bg-white/10">
          <CockpitPanel
            icon={Activity}
            title={copy.panels[0]}
            meta={copy.panels[1]}
            body={copy.panels[2]}
            tone="text-emerald-200"
          />
          <CockpitPanel
            icon={Target}
            title={copy.panels[3]}
            meta={copy.panels[4]}
            body={copy.panels[5]}
            tone="text-amber-100"
          />
          <CockpitPanel
            icon={FileText}
            title={copy.panels[6]}
            meta={copy.panels[7]}
            body={copy.panels[8]}
            tone="text-cyan-200"
          />
        </div>
      </div>
    </div>
  );
}

function MapNode({ className, icon, title, detail, tone }) {
  const Icon = icon;
  const tones = {
    cyan: 'border-cyan-300/35 bg-cyan-300/10 text-cyan-100',
    rose: 'border-rose-300/35 bg-rose-300/10 text-rose-100',
    emerald: 'border-emerald-300/35 bg-emerald-300/10 text-emerald-100',
    amber: 'border-amber-300/35 bg-amber-300/10 text-amber-100',
  };

  return (
    <div className={`absolute w-44 rounded-lg border p-3 shadow-xl shadow-black/30 backdrop-blur-sm ${tones[tone]} ${className}`}>
      <div className="flex items-center gap-2">
        <Icon className="h-4 w-4" />
        <div className="text-sm font-semibold">{title}</div>
      </div>
      <div className="mt-2 text-xs leading-5 text-slate-300">{detail}</div>
    </div>
  );
}

function CockpitPanel({ icon, title, meta, body, tone }) {
  const Icon = icon;

  return (
    <div className="bg-[#070d18] p-5">
      <div className="flex items-start gap-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-white/5">
          <Icon className={`h-5 w-5 ${tone}`} />
        </div>
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold text-white">{title}</h3>
            <span className="rounded-md border border-white/10 bg-white/5 px-2 py-1 text-xs text-slate-300">{meta}</span>
          </div>
          <p className="mt-2 text-sm leading-6 text-slate-300">{body}</p>
        </div>
      </div>
    </div>
  );
}

function LandingAnimationStyles() {
  return (
    <style>{`
      @keyframes cp-grid-drift {
        from { background-position: 0 0, 0 0; }
        to { background-position: 80px 80px, 80px 80px; }
      }

      @keyframes cp-scan-move {
        0% { transform: translateY(-100%); opacity: 0; }
        20% { opacity: 0.7; }
        80% { opacity: 0.35; }
        100% { transform: translateY(100%); opacity: 0; }
      }

      @keyframes cp-node-float {
        0%, 100% { transform: translate3d(0, 0, 0) scale(1); opacity: 0.22; }
        45% { transform: translate3d(14px, -18px, 0) scale(1.2); opacity: 0.75; }
      }

      @keyframes cp-line-pass {
        0% { transform: translateY(0); opacity: 0; }
        15% { opacity: 1; }
        100% { transform: translateY(520px); opacity: 0; }
      }

      @keyframes cp-pulse-wide {
        0%, 100% { opacity: 0.08; transform: scaleX(0.9); }
        50% { opacity: 0.65; transform: scaleX(1); }
      }

      @keyframes cp-dot-pulse {
        0%, 100% { opacity: 0.35; box-shadow: 0 0 0 0 rgba(110, 231, 183, 0.25); }
        50% { opacity: 1; box-shadow: 0 0 0 6px rgba(110, 231, 183, 0); }
      }

      .cp-grid {
        background-image:
          linear-gradient(rgba(125, 211, 252, 0.08) 1px, transparent 1px),
          linear-gradient(90deg, rgba(125, 211, 252, 0.08) 1px, transparent 1px);
        background-size: 40px 40px;
        animation: cp-grid-drift 28s linear infinite;
      }

      .cp-scan {
        background: linear-gradient(180deg, transparent 0%, rgba(125, 211, 252, 0.18) 48%, transparent 100%);
        animation: cp-scan-move 8s ease-in-out infinite;
      }

      .cp-node {
        animation: cp-node-float 7s ease-in-out infinite;
      }

      .cp-line {
        animation: cp-line-pass 5s linear infinite;
      }

      .cp-pulse-line {
        animation: cp-pulse-wide 4.5s ease-in-out infinite;
      }

      .cp-pulse-line-delayed {
        animation: cp-pulse-wide 5.5s ease-in-out infinite;
        animation-delay: 1.4s;
      }

      .cp-dot {
        animation: cp-dot-pulse 1.8s ease-in-out infinite;
      }

      @media (prefers-reduced-motion: reduce) {
        .cp-grid,
        .cp-scan,
        .cp-node,
        .cp-line,
        .cp-pulse-line,
        .cp-pulse-line-delayed,
        .cp-dot {
          animation: none !important;
        }
      }
    `}</style>
  );
}

export default LandingPage;
