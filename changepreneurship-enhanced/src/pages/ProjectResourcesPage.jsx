import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';
import { ArrowLeft, ArrowUpRight, BookOpen, FileText, Folder, LockKeyhole, Search, Table2 } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useI18n } from '../contexts/I18nContext.jsx';
import apiService from '../services/api.js';
import { filterResources, isResourceCatalogue } from '../lib/projectResources.js';
import './ProjectResourcesPage.css';

const COPY = {
  en: {
    title: 'Project library', heading: 'Everything behind Changepreneurship.',
    lead: 'The plans, source material, and working files behind the product—in one place.',
    notice: 'For the Changepreneurship project team. Each file keeps its own Google Drive or GitHub access rules.',
    loading: 'Checking project access…', loadingDetail: 'Your account and the document list are being checked.',
    signIn: 'Sign in to the project library', signInDetail: 'This library is separate from your personal venture workspace.',
    signInButton: 'Sign in for project access', tool: 'Open the tool', back: 'Back to website',
    denied: 'This account does not have project access', deniedDetail: 'A Changepreneurship tool account does not automatically grant access to internal project files. Ask the project owner to add the exact account.',
    sessionError: 'Could not verify your session', retrySession: 'Try again',
    unavailable: 'Project files are unavailable', unavailableDetail: 'The list could not be loaded safely. No cached or partial document list is shown.', retry: 'Retry',
    search: 'Search documents or topics', category: 'Category', all: 'All categories', current: 'Current', archive: 'Archive',
    countOne: 'document', countMany: 'documents', archiveNote: 'Earlier materials and superseded versions. Check the current plan before relying on an archived file.',
    empty: 'No documents found', emptyDetail: 'Try another search or category.', clear: 'Clear filters',
    openNew: '(opens in a new tab)', footer: 'Venture-building simplified. Your plans and project references, kept together.',
    language: 'Website language', website: 'Website',
  },
  nl: {
    title: 'Projectbibliotheek', heading: 'Alles achter Changepreneurship.',
    lead: 'De plannen, bronnen en werkbestanden achter het product—in één overzicht.',
    notice: 'Voor het Changepreneurship-projectteam. Elk bestand behoudt de eigen toegangsrechten van Google Drive of GitHub.',
    loading: 'Projecttoegang controleren…', loadingDetail: 'Je account en de documentlijst worden gecontroleerd.',
    signIn: 'Log in voor de projectbibliotheek', signInDetail: 'Deze bibliotheek staat los van je persoonlijke venture-werkruimte.',
    signInButton: 'Inloggen voor projecttoegang', tool: 'Open de tool', back: 'Terug naar de website',
    denied: 'Dit account heeft geen projecttoegang', deniedDetail: 'Een Changepreneurship-toolaccount geeft niet automatisch toegang tot interne projectbestanden. Vraag de projecteigenaar om het exacte account toe te voegen.',
    sessionError: 'Je sessie kon niet worden gecontroleerd', retrySession: 'Probeer opnieuw',
    unavailable: 'Projectbestanden zijn niet beschikbaar', unavailableDetail: 'De lijst kon niet veilig worden geladen. Er wordt geen eerder geladen of gedeeltelijke lijst getoond.', retry: 'Opnieuw proberen',
    search: 'Zoek documenten of onderwerpen', category: 'Categorie', all: 'Alle categorieën', current: 'Actueel', archive: 'Archief',
    countOne: 'document', countMany: 'documenten', archiveNote: 'Eerdere bronnen en vervangen versies. Controleer het actuele plan voordat je een archiefbestand gebruikt.',
    empty: 'Geen documenten gevonden', emptyDetail: 'Probeer een andere zoekterm of categorie.', clear: 'Filters wissen',
    openNew: '(opent in een nieuw tabblad)', footer: 'Venture-building simplified. Je plannen en projectbronnen bij elkaar.',
    language: 'Websitettaal', website: 'Website',
  },
};

function ResourceState({ title, children, retry, action }) {
  return <section className="cp-resource-state" role="status">
    <h2>{title}</h2><p>{children}</p>
    {action}
    {retry && <button className="cp-resource-button cp-resource-button--secondary" type="button" onClick={retry}>{retry.label}</button>}
  </section>;
}

function ResourceLibrary({ locale, copy, retryKey }) {
  const [snapshot, setSnapshot] = useState({ state: 'loading', resources: [] });
  const [attempt, setAttempt] = useState(0);
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState('current');

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const session = apiService.captureSession();
    setSnapshot({ state: 'loading', resources: [] });
    apiService.request('/v1/project-resources', { signal: controller.signal, cache: 'no-store' })
      .then(result => {
        if (!active || !apiService.isSessionCurrent(session)) return;
        if (result.success && isResourceCatalogue(result.data)) {
          setSnapshot({ state: 'ready', resources: result.data.resources });
        } else {
          setSnapshot({ state: result.status === 403 ? 'denied' : 'error', resources: [] });
        }
      })
      .catch(() => {
        if (active) setSnapshot({ state: 'error', resources: [] });
      });
    return () => { active = false; controller.abort(); };
  }, [attempt, retryKey]);

  const retry = () => setAttempt(value => value + 1);
  const categories = useMemo(() => [...new Set(snapshot.resources
    .filter(item => item.status === status)
    .map(item => locale === 'nl' ? item.category_nl || item.category : item.category))]
    .sort((a, b) => a.localeCompare(b, locale)), [locale, snapshot.resources, status]);
  const shown = filterResources(snapshot.resources, { query, category, status, locale });
  const clear = () => { setQuery(''); setCategory(''); };

  if (snapshot.state === 'loading') return <ResourceState title={copy.loading}>{copy.loadingDetail}</ResourceState>;
  if (snapshot.state === 'denied') return <ResourceState title={copy.denied}>{copy.deniedDetail}</ResourceState>;
  if (snapshot.state === 'error') return <ResourceState title={copy.unavailable}>{copy.unavailableDetail}<button className="cp-resource-inline" type="button" onClick={retry}>{copy.retry}</button></ResourceState>;

  return <section className="cp-resource-library" aria-label={copy.title}>
    <div className="cp-resource-filters">
      <label className="cp-resource-search"><span className="cp-resource-sr">{copy.search}</span><Search aria-hidden="true" />
        <input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder={copy.search} />
      </label>
      <label className="cp-resource-category">{copy.category}<select value={category} onChange={event => setCategory(event.target.value)}>
        <option value="">{copy.all}</option>{categories.map(value => <option key={value} value={value}>{value}</option>)}
      </select></label>
    </div>
    <div className="cp-resource-toolbar">
      <div className="cp-resource-status" aria-label={copy.title}>
        {[["current", copy.current], ["archive", copy.archive]].map(([value, label]) =>
          <button key={value} type="button" aria-pressed={status === value} onClick={() => { setStatus(value); setCategory(''); }}>{label}</button>)}
      </div>
      <p role="status" aria-live="polite">{shown.length} {shown.length === 1 ? copy.countOne : copy.countMany}</p>
    </div>
    {status === 'archive' && <p className="cp-resource-archive">{copy.archiveNote}</p>}
    {shown.length ? <ul className="cp-resource-list">
      {shown.map(item => {
        const Icon = item.kind.toLowerCase().includes('sheet') ? Table2
          : item.kind.toLowerCase().includes('github') ? Folder : FileText;
        return <li key={item.id}><a href={item.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
          <Icon className="cp-resource-icon" aria-hidden="true" />
          <span className="cp-resource-description"><strong>{locale === 'nl' ? item.title : item.title_en || item.title}</strong>
            <span>{locale === 'nl' ? item.description : item.description_en || item.description}</span></span>
          <span className="cp-resource-kind">{locale === 'nl' ? item.category_nl || item.category : item.category} · {item.kind}</span>
          <ArrowUpRight className="cp-resource-external" aria-hidden="true" /><span className="cp-resource-sr"> {copy.openNew}</span>
        </a></li>;
      })}
    </ul> : <ResourceState title={copy.empty}>{copy.emptyDetail}<button className="cp-resource-inline" type="button" onClick={clear}>{copy.clear}</button></ResourceState>}
  </section>;
}

export default function ProjectResourcesPage() {
  const { isAuthenticated, isLoading, sessionVerificationError, retrySessionVerification } = useAuth();
  const { locale, setLocale } = useI18n();
  const copy = COPY[locale] || COPY.en;
  const retryKey = apiService.captureSession().generation;

  return <div className="cp-resource-page" lang={locale}>
    <a className="cp-resource-skip" href="#project-content">{copy.back}</a>
    <header className="cp-resource-header">
      <Link className="cp-resource-brand" to="/" aria-label={`Changepreneurship — ${copy.back}`}><span aria-hidden="true">↗</span>Changepreneurship</Link>
      <nav aria-label={locale === 'nl' ? 'Projectnavigatie' : 'Project navigation'}>
        <Link to="/">{copy.website}</Link><Link to="/resources" aria-current="page">{copy.title}</Link>
      </nav>
      <div className="cp-resource-header-actions">
        <div className="cp-resource-languages" role="group" aria-label={copy.language}>
          {['en', 'nl'].map(value => <button key={value} type="button" lang={value} aria-pressed={locale === value} onClick={() => setLocale(value)}>{value.toUpperCase()}</button>)}
        </div>
        <Link className="cp-resource-button" to={isAuthenticated ? '/dashboard' : '/login'} state={{ from: '/resources' }}>{copy.tool}<ArrowUpRight aria-hidden="true" /></Link>
      </div>
    </header>
    <main className="cp-resource-main" id="project-content" tabIndex={-1}>
      <div className="cp-resource-intro">
        <BookOpen aria-hidden="true" />
        <p>{copy.title}</p>
      </div>
      <h1>{copy.heading}</h1><p className="cp-resource-lead">{copy.lead}</p>
      <div className="cp-resource-notice"><LockKeyhole aria-hidden="true" /><p>{copy.notice}</p></div>
      {isLoading ? <ResourceState title={copy.loading}>{copy.loadingDetail}</ResourceState>
        : sessionVerificationError ? <ResourceState title={copy.sessionError}>{copy.retrySession}<button className="cp-resource-inline" type="button" onClick={retrySessionVerification}>{copy.retry}</button></ResourceState>
          : !isAuthenticated ? <ResourceState title={copy.signIn} action={<Link className="cp-resource-button" to="/login" state={{ from: '/resources' }}>{copy.signInButton}</Link>}>{copy.signInDetail}</ResourceState>
            : <ResourceLibrary key={retryKey} locale={locale} copy={copy} retryKey={retryKey} />}
    </main>
    <footer className="cp-resource-footer"><Link to="/"><ArrowLeft aria-hidden="true" />{copy.back}</Link><span>{copy.footer}</span></footer>
  </div>;
}
