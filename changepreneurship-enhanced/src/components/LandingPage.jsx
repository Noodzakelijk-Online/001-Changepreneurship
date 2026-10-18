import { useState } from 'react';
import { Link } from 'react-router';
import { ArrowDown, ArrowRight, ArrowUpRight, Box, Euro, Menu, Plus, ShieldCheck, SquareArrowRight, UserRound, X } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useI18n } from '../contexts/I18nContext.jsx';
import AuthModal from './auth/AuthModal';
import './landing/website.css';

const COMPONENT_ICONS = {
  customer: UserRound,
  offer: Box,
  economics: Euro,
  action: ArrowRight,
};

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
      { title: 'Does AI do all the work for me?', answer: 'No. Changepreneurship helps connect information and support better-grounded choices. You bring context and evidence, review the insights and decide. AI supports your judgment; it does not replace it or professional advice.' },
      { title: 'What does it cost?', answer: 'Core features are not tied to a subscription. Optional AI insights use prepaid credits and require your consent. Check the current terms and rates in the app before starting paid use.' },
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
      { title: 'Doet AI al het werk voor mij?', answer: 'Nee. Changepreneurship helpt je om informatie te verbinden en keuzes te onderbouwen. Jij brengt context en bewijs in, beoordeelt de inzichten en beslist. AI is ondersteuning, geen vervanging voor je eigen oordeel of professioneel advies.' },
      { title: 'Wat kost het gebruik?', answer: 'De kernfuncties zijn niet gekoppeld aan een abonnement. Optionele AI-inzichten gebruiken prepaid credits en vragen je toestemming. Bekijk de actuele voorwaarden en tarieven in de app voordat je betaald gebruik start.' },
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

function VentureConnections({ copy }) {
  const [selectedId, setSelectedId] = useState('customer');
  const selected = copy.components.find(({ id }) => id === selectedId) || copy.components[0];
  return (
    <div className="cp-connections" aria-label={copy.mapLabel}>
      <div className="cp-connection-map">
        <svg className="cp-connection-lines" viewBox="0 0 600 470" fill="none" aria-hidden="true">
          <path d="M260 218 H204 Q194 218 194 208 V166 Q194 160 188 154 L120 87 M340 218 H396 Q406 218 406 208 V166 Q406 160 412 154 L480 87 M260 257 H204 Q194 257 194 267 V309 Q194 315 188 321 L120 378 M340 257 H396 Q406 257 406 267 V309 Q406 315 412 321 L480 378" />
          <path d="M120 100 V87 H133 M467 87 H480 V100 M120 365 V378 H133 M467 378 H480 V365" />
        </svg>
        <div className="cp-venture-core">{copy.ventureLabel}</div>
        {copy.components.map(({ id, label }) => {
          const Icon = COMPONENT_ICONS[id];
          return (
            <button key={id} type="button" className={`cp-venture-node cp-node-${id}`}
              aria-pressed={selected.id === id} aria-controls="venture-explanation"
              onClick={() => setSelectedId(id)}>
              <Icon aria-hidden="true" /><span>{label}</span>
            </button>
          );
        })}
      </div>
      <div className="cp-map-caption">
        <p>{copy.mapCaption}</p>
        <div id="venture-explanation" role="status" aria-live="polite" aria-atomic="true">
          <strong>{selected.label}</strong><span aria-hidden="true"> — </span>{selected.question}
        </div>
      </div>
    </div>
  );
}

export default function LandingPage() {
  const { isAuthenticated } = useAuth();
  const { locale, setLocale } = useI18n();
  const copy = PAGE_COPY[locale] || PAGE_COPY.en;
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState('login');
  const [menuOpen, setMenuOpen] = useState(false);
  const openAuth = (mode) => {
    setMenuOpen(false);
    setAuthModalMode(mode);
    setAuthModalOpen(true);
  };
  const start = () => openAuth('register');
  const startButton = (className = '') => isAuthenticated
    ? <Link className={`cp-button ${className}`} to="/dashboard">{copy.openOverview}<ArrowRight aria-hidden="true" /></Link>
    : <button className={`cp-button ${className}`} type="button" onClick={start}>{copy.startIdea}<ArrowRight aria-hidden="true" /></button>;

  return (
    <>
      <div className="cp-website" lang={locale}>
        <a className="cp-skip" href="#inhoud">{copy.skip}</a>
        <header className="cp-header cp-container">
          <Brand copy={copy} />
          <LanguageSwitch copy={copy} locale={locale} setLocale={setLocale} />
          <button className="cp-menu" type="button" aria-label={menuOpen ? copy.menuClose : copy.menuOpen}
            aria-expanded={menuOpen} aria-controls="website-navigation" onClick={() => setMenuOpen(!menuOpen)}>
            {menuOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
          </button>
          <nav className={`cp-nav ${menuOpen ? 'cp-nav-open' : ''}`} id="website-navigation" aria-label={copy.navigation}>
            <a href="#zo-werkt-het" onClick={() => setMenuOpen(false)}>{copy.howLink}</a>
            <a href="#jouw-overzicht" onClick={() => setMenuOpen(false)}>{copy.overviewLink}</a>
            <a href="#vragen" onClick={() => setMenuOpen(false)}>{copy.faqLink}</a>
            <Link to="/resources" onClick={() => setMenuOpen(false)}>{copy.resources}</Link>
            <Link className="cp-mobile-auth" to={isAuthenticated ? '/dashboard' : '/login'} onClick={() => setMenuOpen(false)}>{isAuthenticated ? copy.openOverview : copy.login}</Link>
          </nav>
          <div className="cp-header-actions">
            {isAuthenticated ? <Link className="cp-login" to="/dashboard">{copy.dashboard}</Link> : <>
              <button className="cp-login" type="button" onClick={() => openAuth('login')}>{copy.login}</button>
              <button className="cp-button cp-header-start" type="button" onClick={start}>{copy.start}</button>
            </>}
          </div>
        </header>

        <main id="inhoud" tabIndex={-1}>
          <section className="cp-hero cp-container" aria-labelledby="hero-title">
            <div className="cp-hero-copy">
              <h1 id="hero-title" lang="en">Venture-building<br /><span>simplified.</span></h1>
              <p className="cp-lead">{copy.heroLead}</p>
              <div className="cp-hero-actions">
                {startButton()}
                <a className="cp-text-link" href="#zo-werkt-het">{copy.discover}<ArrowDown aria-hidden="true" /></a>
              </div>
              <p className="cp-founder-control">{copy.founderControl}</p>
            </div>
            <VentureConnections copy={copy} />
          </section>

          <div className="cp-manifesto cp-container">{copy.manifesto}</div>
          <section className="cp-how cp-container" id="zo-werkt-het" aria-labelledby="how-title">
            <h2 id="how-title">{copy.howTitle}<br /><span>{copy.howTitleAccent}</span></h2>
            <ol className="cp-steps">
              {copy.steps.map((step, index) => <li key={step.title}>
                <span className="cp-step-number" aria-hidden="true">0{index + 1}</span>
                <h3>{step.title}</h3><p>{step.text}</p>
              </li>)}
            </ol>
          </section>

          <section className="cp-overview" id="jouw-overzicht" aria-labelledby="overview-title">
            <div className="cp-container cp-overview-inner">
              <div>
                <h2 id="overview-title">{copy.overviewTitle}<br /><span>{copy.overviewTitleAccent}</span></h2>
                <p>{copy.overviewLead}</p>
              </div>
              <ul className="cp-benefits">
                {copy.benefits.map(({ icon: Icon, title, text }) => <li key={title}>
                  <Icon aria-hidden="true" /><h3>{title}</h3><p>{text}</p>
                </li>)}
              </ul>
            </div>
          </section>

          <section className="cp-faq cp-container" id="vragen" aria-labelledby="faq-title">
            <div><h2 id="faq-title">{copy.faqTitle}<br /><span>{copy.faqTitleAccent}</span></h2><p>{copy.faqLead}</p></div>
            <div className="cp-questions">
              {copy.questions.map((question, index) => <details key={question.title} open={index === 0 ? true : undefined}>
                <summary>{question.title}<Plus aria-hidden="true" /></summary>
                <p>{question.answer}</p>
              </details>)}
            </div>
          </section>

          <section className="cp-closing" aria-label={copy.startIdea}>
            <div className="cp-container cp-closing-inner">
              <h2>{copy.closingTitle}<br />{copy.closingAccent}</h2>
              {startButton('cp-button-white')}
            </div>
          </section>
        </main>

        <footer className="cp-footer cp-container">
          <div className="cp-footer-top">
            <div><Brand copy={copy} /><p lang="en">Venture-building <span>simplified.</span></p></div>
            <nav aria-label={copy.footerNavigation}>
              <a href="#zo-werkt-het">{copy.howLink}</a>
              <a href="#vragen">{copy.faqLink}</a>
              <Link to="/resources">{copy.resources}</Link>
              <Link to="/privacy-notice">{copy.privacy}</Link>
              <a href="https://github.com/Noodzakelijk-Online/001-Changepreneurship">{copy.source}</a>
            </nav>
          </div>
          <p className="cp-disclaimer">{copy.disclaimer}</p>
        </footer>
      </div>
      <div lang={locale}>
        <AuthModal isOpen={authModalOpen} onClose={() => setAuthModalOpen(false)} initialMode={authModalMode} />
      </div>
    </>
  );
}
