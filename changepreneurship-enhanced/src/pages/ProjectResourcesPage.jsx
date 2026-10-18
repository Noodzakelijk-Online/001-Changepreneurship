import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { ArrowRight, ArrowUpRight, CodeXml, FileText, Folder, LockKeyhole, Search, Table2, UsersRound } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import apiService from '../services/api.js';
import { filterResources, isResourceCatalogue } from '../lib/projectResources.js';
import '../components/landing/website.css';
import './ProjectResourcesPage.css';

function ResourceState({ title, children, retry }) {
  return <section className="cp-resource-state" role="status">
    <h2>{title}</h2><p>{children}</p>
    {retry && <button className="cp-resource-button" type="button" onClick={retry}>Opnieuw proberen</button>}
  </section>;
}

function ResourceLibrary() {
  const [snapshot, setSnapshot] = useState({ state: 'loading', resources: [] });
  const [attempt, setAttempt] = useState(0);
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState('current');
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const session = apiService.captureSession();
    apiService.request('/v1/project-resources', { signal: controller.signal, cache: 'no-store' }).then(result => {
      if (!active || !apiService.isSessionCurrent(session)) return;
      if (result.success && isResourceCatalogue(result.data)) {
        setSnapshot({ state: 'ready', resources: result.data.resources });
      } else {
        setSnapshot({ state: result.status === 403 ? 'denied' : 'error', resources: [] });
      }
    });
    return () => { active = false; controller.abort(); };
  }, [attempt]);
  const retry = () => { setSnapshot({ state: 'loading', resources: [] }); setAttempt(value => value + 1); };
  if (snapshot.state === 'loading') return <ResourceState title="Documenten laden…">Je toegang en de documentlijst worden gecontroleerd.</ResourceState>;
  if (snapshot.state === 'denied') return <ResourceState title="Toegang voor het projectteam">Je bent ingelogd, maar dit account heeft geen toegang tot de interne projectbestanden. Vraag de beheerder om toegang; een toolaccount geeft deze toegang niet automatisch.</ResourceState>;
  if (snapshot.state === 'error') return <ResourceState title="Documenten niet beschikbaar" retry={retry}>De documentlijst kon niet veilig worden geladen. Er worden geen eerder geladen bestanden getoond.</ResourceState>;
  const categories = [...new Set(snapshot.resources.map(item => item.category))].sort((a, b) => a.localeCompare(b, 'nl'));
  const shown = filterResources(snapshot.resources, { query, category, status });
  const reset = () => { setQuery(''); setCategory(''); };
  return <section className="cp-resource-library" aria-label="Projectdocumenten">
    <div className="cp-resource-filters">
      <label className="cp-resource-search"><span className="cp-resource-sr">Zoek een document of onderwerp</span><Search aria-hidden="true" />
        <input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Zoek een document of onderwerp" />
      </label>
      <label className="cp-resource-category">Categorie<select value={category} onChange={event => setCategory(event.target.value)}>
        <option value="">Alles</option>{categories.map(value => <option key={value}>{value}</option>)}
      </select></label>
    </div>
    <div className="cp-resource-toolbar"><div className="cp-resource-status" aria-label="Documentstatus">
      {[['current', 'Actueel'], ['archive', 'Archief']].map(([value, label]) =>
        <button key={value} type="button" aria-pressed={status === value} onClick={() => setStatus(value)}>{label}</button>)}
    </div><p role="status" aria-live="polite">{shown.length} {shown.length === 1 ? 'document' : 'documenten'}</p></div>
    {status === 'archive' && <p className="cp-resource-archive">Historische bronnen en eerdere versies. Geen actuele product- of onderzoeksclaims.</p>}
    {shown.length ? <ul className="cp-resource-list">
      {shown.map(item => {
        const Icon = item.kind === 'Google Sheets' ? Table2 : item.kind === 'GitHub' ? CodeXml
          : item.category === 'Project' ? Folder : item.id.includes('audience') ? UsersRound : FileText;
        return <li key={item.id}><a href={item.url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
          <Icon className="cp-resource-icon" aria-hidden="true" />
          <span className="cp-resource-description"><strong>{item.title}</strong><span>{item.description}</span></span>
          <span className="cp-resource-kind">{item.category} · {item.kind}</span>
          <ArrowUpRight className="cp-resource-external" aria-hidden="true" /><span className="cp-resource-sr"> (opent in een nieuw tabblad)</span>
        </a></li>;
      })}
    </ul> : <ResourceState title="Geen documenten gevonden">{query || category ? <><span>Pas je zoekterm of categorie aan.</span> <button className="cp-resource-reset" type="button" onClick={reset}>Filters wissen</button></> : 'Er zijn nog geen documenten in deze weergave opgenomen.'}</ResourceState>}
  </section>;
}

export default function ProjectResourcesPage() {
  const { user, isAuthenticated, isLoading, sessionVerificationError, retrySessionVerification } = useAuth();
  const sessionGeneration = apiService.captureSession().generation;
  return <div className="cp-website cp-resource-page" lang="nl">
    <a className="cp-skip" href="#project-inhoud">Naar de inhoud</a>
    <header className="cp-resource-header">
      <Link className="cp-brand" to="/" aria-label="Changepreneurship home"><span className="cp-public-mark"><ArrowUpRight aria-hidden="true" /></span>Changepreneurship</Link>
      <nav aria-label="Projectnavigatie"><Link to="/">Website</Link><Link to="/resources" aria-current="page">Documentencentrum</Link></nav>
      <Link className="cp-resource-button" to={isAuthenticated ? '/dashboard' : '/login'} state={{ from: '/dashboard' }}>Open de tool<ArrowRight aria-hidden="true" /></Link>
    </header>
    <main className="cp-resource-main" id="project-inhoud" tabIndex={-1}>
      <h1>Alles bij elkaar.</h1>
      <p className="cp-resource-lead">De plannen, bronnen en bouwstenen achter Changepreneurship.</p>
      <div className="cp-resource-notice"><LockKeyhole aria-hidden="true" /><p>Interne projectomgeving. De toegangsrechten van elk bronbestand blijven gelden.</p></div>
      {isLoading ? <ResourceState title="Toegang controleren…">Een moment geduld.</ResourceState>
        : sessionVerificationError ? <ResourceState title="Sessie niet te controleren" retry={retrySessionVerification}>Probeer het opnieuw voordat je documenten opent.</ResourceState>
          : !isAuthenticated ? <ResourceState title="Log in voor het documentencentrum">Deze omgeving is voor het Changepreneurship-projectteam, los van je eigen venture.
            <Link className="cp-resource-button" to="/login" state={{ from: '/resources' }}>Inloggen voor projecttoegang</Link>
          </ResourceState>
            : <ResourceLibrary key={`${user?.id}:${sessionGeneration}`} />}
    </main>
    <footer className="cp-resource-footer">Eén website. Je tool en je projectoverzicht binnen handbereik.</footer>
  </div>;
}
