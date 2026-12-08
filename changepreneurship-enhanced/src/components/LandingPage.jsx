import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import { Activity, AlertTriangle, ArrowDown, ArrowRight, ArrowUpRight, Bell, Box, CheckCircle2, Compass, Database, Euro, FileText, Layers, Lightbulb, Lock, Map, Menu, Network, Plus, Rocket, Route, Search, ShieldCheck, Sparkles, SquareArrowRight, Target, UserRound, Users, X, Zap } from 'lucide-react';
import { Button } from '@/components/ui/button.jsx';
import { useAuth } from '../contexts/AuthContext';
import { useI18n } from '../contexts/I18nContext.jsx';
import AuthModal from './auth/AuthModal';
import UserProfile from './UserProfile';
import { landingCopy } from './landingCopy.js';
import PreSignupSnapshotWidget from './PreSignupSnapshotWidget.jsx';
import SampleDeliverablesShowcase from './SampleDeliverablesShowcase.jsx';
import { trackFunnelEvent } from '../lib/funnelTelemetry.js';

const COMPONENT_ICONS = {
  customer: UserRound,
  offer: Box,
  economics: Euro,
  action: ArrowRight,
};

const animatedNodes = [
  { id: 'a', left: '12%', top: '24%', delay: '0s', duration: '5s' },
  { id: 'b', left: '82%', top: '18%', delay: '1s', duration: '6s' },
  { id: 'c', left: '74%', top: '72%', delay: '2s', duration: '5.5s' },
  { id: 'd', left: '22%', top: '78%', delay: '0.5s', duration: '6.5s' },
];

const PAGE_COPY = {
  en: {
    language: 'Website language',
    english: 'English',
    dutch: 'Nederlands',
    brand: 'Changepreneurship home',
    skip: 'Skip to content',
    menuOpen: 'Open menu',
    menuClose: 'Close menu',
    navigation: 'Main navigation',
    howLink: 'How it works',
    overviewLink: 'Your overview',
    faqLink: 'Frequently asked questions',
    resources: 'Project library',
    login: 'Sign in',
    dashboard: 'Dashboard',
    start: 'Get started',
    startIdea: 'Start with your idea',
    openOverview: 'Open your overview',
    heroLead: 'From idea to an evidence-informed next step. Changepreneurship connects your plans, insights and actions. You stay in control.',
    discover: 'See how it works',
    founderControl: 'Your direction. Your pace. Your decisions.',
    ventureLabel: 'Your venture',
    mapLabel: 'Explore how venture components connect',
    mapCaption: 'See how your choices connect',
    components: [
      { id: 'customer', label: 'Customer', question: 'Who are you solving a problem for?' },
      { id: 'offer', label: 'Offer', question: 'What makes your solution valuable?' },
      { id: 'economics', label: 'Revenue model', question: 'How can your venture become financially sustainable?' },
      { id: 'action', label: 'Next step', question: 'Which assumption will you explore first?' },
    ],
    manifesto: 'Fewer disconnected plans. More coherence.',
    howTitle: 'From a big idea to',
    howTitleAccent: 'small, focused steps.',
    steps: [
      { title: 'Share where you are.', text: 'Map your idea, ambitions and available capacity.' },
      { title: 'Connect what you know.', text: 'Keep your customer, offer, assumptions and evidence together.' },
      { title: 'Choose your next step.', text: 'Work on focused actions. See what needs attention first.' },
    ],
    overviewTitle: 'The bigger picture.',
    overviewTitleAccent: 'Always within reach.',
    overviewLead: 'Your venture is more than a business plan. See what you know, what is still uncertain and which choices affect one another.',
    benefits: [
      { icon: UserRound, title: 'One venture profile', text: 'Your plans and insights in one place.' },
      { icon: ShieldCheck, title: 'Reasoning behind your choices', text: 'Distinguish an assumption from evidence.' },
      { icon: SquareArrowRight, title: 'Actions with direction', text: 'Keep track of what you will do and why.' },
    ],
    faqTitle: 'A few',
    faqTitleAccent: 'good questions.',
    faqLead: 'Clear answers, even before you begin.',
    questions: [
      { title: 'Do I need a fully developed idea?', answer: 'No. You can begin with your ambitions, resources and an initial direction. You will develop your idea step by step.' },
      { title: 'Does AI do all the work for me?', answer: 'Yes — that is our intent. Changepreneurship is built so AI does the heavy lifting: structuring research, drafting plans, connecting venture data across stages, modeling numbers, and preparing next steps. We keep you in the loop for top-level direction and key approvals, because the business is built for you and must match your goals, boundaries, and real-world decisions.' },
      { title: 'What does it cost?', answer: 'Core features are not tied to a subscription. Optional AI insights use prepaid credits: actual attributable provider-token cost × 2.5, with no minimum charge per workflow. Before paid insights run, review the estimate and maximum debit and give explicit approval. Model rates can change; check the current quote and terms in the app.' },
      { title: 'What if my idea is not ready yet?', answer: 'Moving forward is not always the right next step. If evidence is missing or conflicting, Changepreneurship helps you see what needs attention. Revising, researching further or pausing are all part of venture-building.' },
    ],
    closingTitle: 'You do not need to know everything.',
    closingAccent: 'Just where you want to begin.',
    footerNavigation: 'Footer navigation',
    privacy: 'Privacy information',
    source: 'Source code',
    disclaimer: 'Support for venture-building. No guarantee of success.',
  },
  nl: {
    language: 'Websitettaal',
    english: 'English',
    dutch: 'Nederlands',
    brand: 'Changepreneurship startpagina',
    skip: 'Naar de inhoud',
    menuOpen: 'Menu openen',
    menuClose: 'Menu sluiten',
    navigation: 'Hoofdnavigatie',
    howLink: 'Zo werkt het',
    overviewLink: 'Jouw overzicht',
    faqLink: 'Veelgestelde vragen',
    resources: 'Documentencentrum',
    login: 'Inloggen',
    dashboard: 'Dashboard',
    start: 'Aan de slag',
    startIdea: 'Begin met jouw idee',
    openOverview: 'Open jouw overzicht',
    heroLead: 'Van een idee naar een onderbouwde volgende stap. Changepreneurship verbindt je plannen, inzichten en acties. Jij houdt het overzicht.',
    discover: 'Ontdek hoe het werkt',
    founderControl: 'Jouw richting. Jouw tempo. Jouw beslissingen.',
    ventureLabel: 'Jouw venture',
    mapLabel: 'Ontdek hoe ventureonderdelen samenhangen',
    mapCaption: 'Zo hangen jouw keuzes samen',
    components: [
      { id: 'customer', label: 'Klant', question: 'Voor wie los je een probleem op?' },
      { id: 'offer', label: 'Aanbod', question: 'Wat maakt jouw oplossing waardevol?' },
      { id: 'economics', label: 'Verdienmodel', question: 'Hoe wordt jouw venture financieel houdbaar?' },
      { id: 'action', label: 'Volgende stap', question: 'Welke aanname ga je als eerste onderzoeken?' },
    ],
    manifesto: 'Minder losse plannen. Meer samenhang.',
    howTitle: 'Van groot idee naar',
    howTitleAccent: 'kleine, gerichte stappen.',
    steps: [
      { title: 'Vertel waar je staat.', text: 'Breng je idee, ambities en beschikbare ruimte in kaart.' },
      { title: 'Verbind wat je weet.', text: 'Houd je klant, aanbod, aannames en bewijs bij elkaar.' },
      { title: 'Kies je volgende stap.', text: 'Werk aan gerichte acties. Ontdek wat eerst aandacht nodig heeft.' },
    ],
    overviewTitle: 'Het grotere plaatje.',
    overviewTitleAccent: 'Altijd bij de hand.',
    overviewLead: 'Je venture is meer dan een los businessplan. Zie wat je weet, wat nog onzeker is en welke keuzes elkaar beïnvloeden.',
    benefits: [
      { icon: UserRound, title: 'Eén ventureprofiel', text: 'Je plannen en inzichten op één plek.' },
      { icon: ShieldCheck, title: 'Onderbouwing bij je keuzes', text: 'Maak verschil tussen een aanname en bewijs.' },
      { icon: SquareArrowRight, title: 'Acties die richting geven', text: 'Houd vast wat je gaat doen en waarom.' },
    ],
    faqTitle: 'Een paar',
    faqTitleAccent: 'goede vragen.',
    faqLead: 'Duidelijkheid, ook voordat je begint.',
    questions: [
      { title: 'Moet ik al een uitgewerkt idee hebben?', answer: 'Nee. Je kunt beginnen bij je ambities, mogelijkheden en een eerste richting. Je werkt je idee stap voor stap verder uit.' },
      { title: 'Doet AI al het werk voor mij?', answer: 'Ja — dat is precies de bedoeling. Changepreneurship is ontworpen zodat AI het zware werk uitvoert: onderzoek structureren, plannen uitwerken, je venture-data over alle fasen verbinden, cijfers doorrekenen en volgende stappen voorbereiden. We houden jou erbij voor de koers op hoofdlijnen en belangrijke keuzes, omdat het bedrijf voor jou wordt gebouwd en moet passen bij jouw doelen en grenzen.' },
      { title: 'Wat kost het gebruik?', answer: 'De kernfuncties zijn niet gekoppeld aan een abonnement. Optionele AI-inzichten gebruiken prepaid credits: de werkelijke toerekenbare tokenkosten van de provider × 2,5, zonder minimumbedrag per workflow. Bekijk vooraf de raming en maximale afschrijving en geef expliciet toestemming voordat betaalde AI-inzichten starten. Modeltarieven kunnen wijzigen; controleer de actuele prijsopgave en voorwaarden in de app.' },
      { title: 'Wat als mijn idee nog niet klaar is?', answer: 'Verdergaan is niet altijd de beste volgende stap. Ontbreekt er bewijs of zijn er tegenstrijdigheden, dan helpt Changepreneurship je te zien wat aandacht nodig heeft. Bijstellen, extra onderzoek doen of pauzeren hoort ook bij venture-building.' },
    ],
    closingTitle: 'Je hoeft niet alles te weten.',
    closingAccent: 'Alleen waar je wilt beginnen.',
    footerNavigation: 'Footernavigatie',
    privacy: 'Privacyinformatie',
    source: 'Broncode',
    disclaimer: 'Ondersteuning bij ondernemen. Geen garantie op succes.',
  },
};

function Brand({ copy }) {
  return <Link className="cp-brand" to="/" aria-label={copy.brand}><span className="cp-public-mark"><ArrowUpRight aria-hidden="true" /></span><span>Changepreneurship<small>Venture-building simplified.</small></span></Link>;
}

function LanguageSwitch({ copy, locale, setLocale }) {
  return (
    <div className="cp-language-switch" role="group" aria-label={copy.language}>
      <button type="button" aria-label={copy.english} aria-pressed={locale === 'en'} onClick={() => setLocale('en')}>EN</button>
      <button type="button" aria-label={copy.dutch} aria-pressed={locale === 'nl'} onClick={() => setLocale('nl')}>NL</button>
    </div>
  );
}

function LandingPage() {
  const { isAuthenticated } = useAuth();
  const { locale, setLocale } = useI18n();
  const copy = { ...PAGE_COPY.en, ...PAGE_COPY[locale], ...(landingCopy[locale] || landingCopy.en) };
  const heroSignals = [
    { icon: Network, tone: 'text-cyan-300' }, { icon: Target, tone: 'text-emerald-300' },
    { icon: Activity, tone: 'text-amber-300' }, { icon: ShieldCheck, tone: 'text-rose-300' },
  ].map((item, index) => ({ ...item, label: copy.signalLabels[index], value: copy.signalValues[index] }));
  const previewIcons = [Compass, Users, Database, Target];
  const previewTones = ['border-cyan-300/25 bg-cyan-300/10 text-cyan-100', 'border-emerald-300/25 bg-emerald-300/10 text-emerald-100', 'border-amber-300/25 bg-amber-300/10 text-amber-100', 'border-indigo-300/25 bg-indigo-300/10 text-indigo-100'];
  const previewPanels = copy.panelTitles.map((title, index) => ({ icon: previewIcons[index], tone: previewTones[index], title }));
  const loopIcons = [Lightbulb, Users, Box, Search, Database, ArrowRight];
  const loopAccents = ['from-cyan-300 to-blue-400', 'from-emerald-300 to-cyan-400', 'from-amber-300 to-orange-400', 'from-indigo-300 to-cyan-400', 'from-rose-300 to-amber-400', 'from-cyan-300 to-emerald-400'];
  const ecosystemLoop = copy.loopTitles.map((title, index) => ({ icon: loopIcons[index], accent: loopAccents[index] }));
  const impactChain = [Users, Box, Network, Target].map(icon => ({ icon }));
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState('login');
  const openAuth = (mode) => {
    setAuthModalMode(mode);
    setAuthModalOpen(true);
  };
  const start = () => openAuth('register');
  const startButton = (className = '') => isAuthenticated
    ? <Link className={`inline-flex items-center justify-center gap-2 rounded-xl px-6 py-3 text-sm font-semibold transition-colors ${className}`} to="/dashboard">{copy.openOverview}<ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
    : <button className={`inline-flex items-center justify-center gap-2 rounded-xl px-6 py-3 text-sm font-semibold transition-colors ${className}`} type="button" onClick={start}>{copy.startIdea}<ArrowRight className="h-4 w-4" aria-hidden="true" /></button>;

  const landingTrackedRef = useRef(false);
  useEffect(() => {
    if (landingTrackedRef.current) return;
    landingTrackedRef.current = true;
    trackFunnelEvent('landing_view', locale);
  }, [locale]);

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
    <div className="min-h-screen bg-[#060a13] text-slate-100">
      <LandingAnimationStyles />

      <section className="relative min-h-[92vh] overflow-hidden">
        <HeroBackdrop nodes={animatedNodes} />

        <nav aria-label={copy.navigation} className="relative z-20 border-b border-sky-400/20 bg-[#060a13]/75 backdrop-blur-xl">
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

            <Link to="/pricing" className="hidden rounded-lg px-3 py-2 text-sm text-slate-200 underline-offset-4 hover:bg-white/10 hover:underline lg:inline-flex">
              {copy.pricingLink}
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
            Changepreneurship — Venture-building simplified.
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

        <div className="absolute inset-x-0 bottom-0 z-10 h-24 bg-gradient-to-t from-[#060a13] to-transparent" />
      </section>

      <main>
        <section className="relative border-y border-sky-400/20 bg-[#080f1e] py-18">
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
              <p className="mt-6 text-xs font-mono uppercase tracking-wider text-sky-300/80">{copy.founderControl}</p>
            </div>
            <VentureConnections copy={copy} />
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="grid gap-4 sm:grid-cols-2">
              {previewPanels.map((panel, index) => (
                <PreviewPanel key={copy.panelLabels[index]} {...panel} label={copy.panelLabels[index]} title={copy.panelTitles[index]} detail={copy.panelDetails[index]} status={copy.panelStatuses[index]} />
              ))}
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

        <section className="bg-[#060a13] py-20">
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

        <section className="border-y border-sky-400/20 bg-[#080f1e] py-20">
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
                  <div key={copy.impactSteps[index]} className="flex items-center gap-4 rounded-lg border border-sky-400/20 bg-[#0c1426]/90 p-5">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-sky-400/30 bg-sky-400/10 text-sky-300">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="text-xs uppercase tracking-[0.18em] text-slate-400">{copy.stepLabel} {index + 1}</div>
                      <div className="mt-1 text-sm font-medium text-slate-100">{copy.impactSteps[index]}</div>
                    </div>
                    <ArrowRight className="ml-auto hidden h-4 w-4 text-slate-400 sm:block" />
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        <section className="relative overflow-hidden bg-[#060a13] py-20">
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

        <PreSignupSnapshotWidget locale={locale} onContinueToRegister={() => openAuth('register')} />

        <SampleDeliverablesShowcase locale={locale} />

        <section className="border-t border-sky-400/20 bg-[#080f1e] py-20" id="vragen" aria-labelledby="faq-title">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 sm:px-6 lg:grid-cols-[0.8fr_1.2fr] lg:px-8">
            <div>
              <span className="inline-block font-mono text-xs uppercase tracking-[0.2em] text-sky-400">FAQ</span>
              <h2 id="faq-title" className="mt-2 text-3xl font-bold tracking-normal text-white sm:text-4xl">
                {copy.faqTitle}<br /><span className="text-sky-400">{copy.faqTitleAccent}</span>
              </h2>
              <p className="mt-4 text-base leading-7 text-slate-300">{copy.faqLead}</p>
            </div>
            <div className="space-y-3">
              {copy.questions.map((question, index) => <details key={question.title} open={index === 0 ? true : undefined} className="group rounded-xl border border-sky-400/20 bg-[#0c1426]/90 px-5 py-4 [&_summary]:flex [&_summary]:cursor-pointer [&_summary]:list-none [&_summary]:items-center [&_summary]:justify-between [&_summary]:gap-4 [&_summary]:text-base [&_summary]:font-semibold [&_summary]:text-white [&_summary_svg]:h-5 [&_summary_svg]:w-5 [&_summary_svg]:shrink-0 [&_summary_svg]:text-sky-400 [&_summary_svg]:transition-transform group-open:[&_summary_svg]:rotate-45 [&_p]:mt-3 [&_p]:text-sm [&_p]:leading-6 [&_p]:text-slate-300">
                <summary>{question.title}<Plus aria-hidden="true" /></summary>
                <p>{question.answer}</p>
              </details>)}
            </div>
          </div>
        </section>

        <section className="border-t border-sky-400/25 bg-gradient-to-r from-[#0c1a33] via-[#0a1428] to-[#0c1a33] py-16" aria-label={copy.startIdea}>
          <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-6 px-4 sm:flex-row sm:items-center sm:px-6 lg:px-8">
            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">{copy.closingTitle}<br /><span className="text-sky-400">{copy.closingAccent}</span></h2>
            {startButton('bg-sky-500 text-white hover:bg-sky-400 shrink-0 shadow-lg shadow-sky-500/20')}
          </div>
        </section>
      </main>

      <footer className="border-t border-sky-400/20 bg-[#060a13] px-4 py-7 text-sm text-slate-400 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <p>{copy.brandSubtitle}</p>
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            <Link to="/pricing" className="text-slate-200 underline-offset-4 hover:underline">{copy.pricingLink}</Link>
            <Link to="/terms" className="underline-offset-4 hover:underline">{copy.termsLink}</Link>
            <Link to="/privacy-notice" className="underline-offset-4 hover:underline">{copy.privacy}</Link>
          </div>
        </div>
        <p className="mx-auto mt-4 max-w-7xl">{copy.disclaimer}</p>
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

function VentureConnections({ copy }) {
  const items = [
    { icon: Users, pair: copy.mapNodes.slice(0, 2) },
    { icon: Search, pair: copy.mapNodes.slice(2, 4) },
    { icon: Database, pair: copy.mapNodes.slice(4, 6) },
    { icon: Box, pair: copy.mapNodes.slice(6, 8) },
  ];
  return <div className="grid grid-cols-2 gap-3" aria-label={copy.mindMapTitle}>
    {items.map(({ icon: Icon, pair }, index) => <div key={pair[0]} className="relative rounded-xl border border-sky-400/20 bg-[#0c1426]/90 p-4">
      <Icon className="mb-3 h-5 w-5 text-sky-300" aria-hidden="true" />
      <p className="font-semibold text-white">{pair[0]}</p><p className="mt-1 text-sm text-slate-400">{pair[1]}</p>
      {index < items.length - 1 && <span className="absolute -right-2 top-1/2 z-10 hidden h-3 w-3 rounded-full border border-sky-300/60 bg-[#0c1426] lg:block" aria-hidden="true" />}
    </div>)}
  </div>;
}

function SignalTile({ icon, label, value, tone }) {
  const Icon = icon;

  return (
    <div className="rounded-xl border border-sky-400/20 bg-[#0c1426]/85 p-5 text-left shadow-2xl shadow-black/35 backdrop-blur-md">
      <div className={`mb-4 inline-flex h-10 w-10 items-center justify-center rounded-lg border border-sky-400/20 bg-white/5 ${tone}`}>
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
    <div className="rounded-xl border border-sky-400/20 bg-[#0c1426]/90 p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-sky-400/20 bg-white/5">
            <Icon className="h-5 w-5 text-sky-300" />
          </div>
          <div>
            <div className="text-xs uppercase tracking-[0.18em] text-slate-400">{label}</div>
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
    <div className="group relative grid gap-4 rounded-xl border border-sky-400/20 bg-[#0c1426]/90 p-5 backdrop-blur-md transition duration-300 hover:border-sky-400/45 hover:bg-[#0f1a31] md:grid-cols-[4rem_1fr_auto] md:items-center">
      <div className={`flex h-12 w-12 items-center justify-center rounded-lg bg-gradient-to-br ${step.accent} text-slate-950 shadow-lg shadow-black/30`}>
        <Icon className="h-6 w-6" />
      </div>
      <div>
        <div className="text-xs uppercase tracking-[0.18em] text-slate-400">{copy.loopLabel} {String(index + 1).padStart(2, '0')}</div>
        <h3 className="mt-1 text-lg font-semibold text-white">{step.title}</h3>
        <p className="mt-2 text-sm leading-6 text-slate-300">{step.copy}</p>
      </div>
      <div className="hidden items-center gap-2 text-xs text-slate-400 md:flex">
        <span className="h-px w-12 bg-gradient-to-r from-sky-400/70 to-transparent" />
        {copy.connected}
      </div>
    </div>
  );
}

function EcosystemCockpit({ copy }) {
  return (
    <div className="overflow-hidden rounded-xl border border-sky-400/20 bg-[#0c1426] shadow-2xl shadow-black/45">
      <div className="flex items-center justify-between border-b border-sky-400/15 bg-white/[0.03] px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-sky-400/30 bg-sky-400/10">
            <Layers className="h-4 w-4 text-sky-300" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">{copy.cockpitTitle}</div>
            <div className="text-xs text-slate-400">{copy.cockpitSubtitle}</div>
          </div>
        </div>
        <div className="hidden items-center gap-2 text-xs text-emerald-200 sm:flex">
          <span className="h-2 w-2 rounded-full bg-emerald-300 cp-dot" />
          {copy.recalculating}
        </div>
      </div>

      <div className="grid gap-px bg-sky-400/15 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="bg-[#08101f] p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <div className="text-xs uppercase tracking-[0.18em] text-slate-400">{copy.mindMap}</div>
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

        <div className="grid gap-px bg-sky-400/15">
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
    <div className="bg-[#08101f] p-5">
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
