import { useEffect, useRef, useState } from 'react'
import { secureUuid } from '../../lib/secureUuid.js'
import apiService from '../../services/api'
import { useI18n } from '../../contexts/I18nContext'
import { CONNECTION_TYPES, connectionDraftDirty, connectionDraftFrom, connectionFailure, connectionPayloadValid, refreshConnectionDraft } from '../../lib/componentConnections'
import { isBuilderCatalogue } from '../../lib/ventureBuilderDrafts'
import { historyFieldLabel, historyValueFields } from '../../lib/componentHistory'
import './VentureComponentConnections.css'
import ComponentReferenceMap from './ComponentReferenceMap.jsx'

const TYPES = {
  depends_on: ['Depends on', 'Is afhankelijk van'], informed_by: ['Uses information from', 'Gebruikt informatie uit'],
  conflicts_with: ['Has a reported conflict with', 'Heeft een gemeld conflict met'],
}
const ISSUES = {
  target_changed: ['The connected component changed. Review its current information.', 'De gekoppelde component is gewijzigd. Beoordeel de actuele informatie.'],
  target_unavailable: ['This component is unavailable. The saved connection has been retained.', 'Deze component is niet beschikbaar. De opgeslagen koppeling is behouden.'],
  target_excluded: ['The connected component is marked not applicable; review this dependency.', 'De gekoppelde component is niet van toepassing verklaard; beoordeel deze afhankelijkheid.'],
  target_deferred: ['The connected component is deferred; check the consequences.', 'De gekoppelde component is uitgesteld; bekijk de gevolgen.'],
  target_undefined: ['The connected component is not yet defined; a current link does not make it ready.', 'De gekoppelde component is nog niet gedefinieerd; een actuele koppeling maakt die niet gereed.'],
  target_review_needed: ['The connected component needs a new review.', 'De gekoppelde component vraagt om herbeoordeling.'],
  review_due: ['The review date has been reached.', 'De herbeoordelingsdatum is bereikt.'],
  reported_conflict: ['A conflict has been reported. Agree how to resolve it before relying on this connection.', 'Er is een conflict gemeld. Spreek af hoe dit wordt opgelost voordat je hierop vertrouwt.'],
  dependency_cycle: ['These dependencies form a loop. Decide where work can start independently.', 'Deze afhankelijkheden vormen een kring. Bepaal waar het werk zelfstandig kan beginnen.'],
  upstream_needs_review: ['Another dependency further upstream needs attention.', 'Een eerdere afhankelijkheid in de keten vraagt aandacht.'],
}
const COPY = {
  en: {
    title: 'Connections & impact', intro: 'Connect this component to work it depends on, learns from or conflicts with. Changes request review; they do not silently rewrite other components.',
    open: 'Review connections', close: 'Close connections', discard: 'Discard connection changes and close', loading: 'Loading connections…', retry: 'Retry loading',
    empty: 'No connections recorded yet.', edit: 'Connection to work on', add: 'Add connection', target: 'Connected component', type: 'How this component connects', rationale: 'Why this connection matters',
    reviewOn: 'Review again on (optional)', choose: 'Choose a component', remove: 'Remove this connection from the draft', draftOnly: 'Removal takes effect when you save. Other retained records are not deleted.',
    inspect: 'Inspect current saved information', inspectHint: 'This is the saved information, not unsaved work in another editor. Acknowledging it is your review, not independent validation.',
    acknowledge: 'I reviewed this information; use this version', acknowledged: 'This draft references the displayed version.', reviewRequired: 'Inspect the connected component and explicitly acknowledge its version before saving.',
    missing: 'Unavailable component', refresh: 'Refresh connected information (keep my draft)', reload: 'Reload saved connections (replaces this connection draft)',
    reloadHint: 'Reload deliberately replaces only this connection draft. Your separate analysis answers remain intact.',
    save: 'Save connections', saving: 'Saving…', saved: 'Connections saved. Your separate analysis answers were not replaced.',
    error: 'Connections could not be loaded safely. Your draft is unchanged.', saveError: 'Connections could not be saved. Your draft is still here.',
    uncertain: 'The save response could not be verified. Reload saved connections to check what was stored before retrying.',
    stale: 'The saved component changed. Reload the saved connections before saving; this will replace this connection draft.',
    malformed: 'Older or malformed entries are preserved by the server and are not editable here.', blocked: 'The saved component data needs repair. It has not been replaced; editing is disabled.',
    current: 'Recorded link current', attention: 'Review needed', previous: 'Last saved review', incoming: 'Components connected to this one', noIncoming: 'No incoming connections recorded.',
    incomingHint: 'Edit an incoming connection from its originating component. Its status reflects the saved records.',
    limits: 'At most 50 connections. Explain each connection and review the current target before saving.',
    notReady: 'Current means the recorded connection is current. It does not establish readiness, valid evidence or permission to launch.',
    unsaved: 'Connection changes not yet saved', unchanged: 'No connection changes', legacy: 'Preserved older entries', malformedCount: 'Preserved malformed entries',
    draftReview: 'You changed this connection. The review below describes its last saved version.',
    total: 'Saved connections',
  },
  nl: {
    title: 'Verbanden & gevolgen', intro: 'Verbind deze component met werk waarvan die afhangt, informatie gebruikt of waarmee een conflict bestaat. Wijzigingen vragen herbeoordeling; ze herschrijven andere componenten niet.',
    open: 'Verbanden beoordelen', close: 'Verbanden sluiten', discard: 'Conceptwijzigingen aan verbanden verwerpen en sluiten', loading: 'Verbanden laden…', retry: 'Opnieuw laden',
    empty: 'Er zijn nog geen verbanden vastgelegd.', edit: 'Verband om aan te werken', add: 'Verband toevoegen', target: 'Gekoppelde component', type: 'Hoe deze component samenhangt', rationale: 'Waarom dit verband belangrijk is',
    reviewOn: 'Opnieuw beoordelen op (optioneel)', choose: 'Kies een component', remove: 'Dit verband uit het concept verwijderen', draftOnly: 'Verwijderen wordt pas opgeslagen als je opslaat. Andere bewaarde gegevens blijven behouden.',
    inspect: 'Actuele opgeslagen informatie bekijken', inspectHint: 'Dit is opgeslagen informatie, geen onopgeslagen werk uit een andere editor. Bevestigen is jouw beoordeling, geen onafhankelijke validatie.',
    acknowledge: 'Ik heb deze informatie beoordeeld; gebruik deze versie', acknowledged: 'Dit concept verwijst naar de getoonde versie.', reviewRequired: 'Bekijk de gekoppelde component en bevestig de versie voordat je opslaat.',
    missing: 'Niet-beschikbare component', refresh: 'Gekoppelde informatie vernieuwen (concept behouden)', reload: 'Opgeslagen verbanden laden (vervangt dit verbandenconcept)',
    reloadHint: 'Opnieuw laden vervangt bewust alleen dit verbandenconcept. Je losse analyse-antwoorden blijven behouden.',
    save: 'Verbanden opslaan', saving: 'Opslaan…', saved: 'Verbanden opgeslagen. Je losse analyse-antwoorden zijn niet vervangen.',
    error: 'De verbanden konden niet veilig worden geladen. Je concept is ongewijzigd.', saveError: 'Opslaan is niet gelukt. Je concept staat hier nog.',
    uncertain: 'Het antwoord op het opslaan kon niet worden gecontroleerd. Laad de opgeslagen verbanden om te controleren wat is bewaard voordat je opnieuw probeert.',
    stale: 'De opgeslagen component is gewijzigd. Laad de opgeslagen verbanden voordat je opslaat; dit vervangt dit verbandenconcept.',
    malformed: 'Oudere of ongeldige gegevens blijven op de server behouden en zijn hier niet bewerkbaar.', blocked: 'De opgeslagen structuur vraagt herstel. Die is niet vervangen; bewerken is uitgeschakeld.',
    current: 'Vastgelegd verband actueel', attention: 'Herbeoordeling nodig', previous: 'Laatst opgeslagen beoordeling', incoming: 'Componenten die naar deze verwijzen', noIncoming: 'Er zijn nog geen inkomende verbanden vastgelegd.',
    incomingHint: 'Bewerk een inkomend verband vanuit de component waar het begint. De toestand betreft de opgeslagen gegevens.',
    limits: 'Maximaal 50 verbanden. Licht ieder verband toe en beoordeel de actuele gekoppelde component voordat je opslaat.',
    notReady: 'Actueel betekent dat het vastgelegde verband actueel is. Het bewijst geen gereedheid, geldig bewijs of toestemming om te lanceren.',
    unsaved: 'Wijzigingen aan verbanden nog niet opgeslagen', unchanged: 'Geen gewijzigde verbanden', legacy: 'Bewaarde oudere gegevens', malformedCount: 'Bewaarde ongeldige gegevens',
    draftReview: 'Je hebt dit verband gewijzigd. De beoordeling hieronder gaat over de laatst opgeslagen versie.',
    total: 'Opgeslagen verbanden',
  },
}

const FACT_LABELS = {
  definition: ['Purpose', 'Doel'], current_state: ['Current situation', 'Huidige situatie'], desired_state: ['Desired outcome', 'Gewenste uitkomst'],
  accountable_owner: ['Accountable owner', 'Verantwoordelijke'], applicability: ['How this is handled', 'Hoe dit is geregeld'],
  lifecycle_status: ['Lifecycle', 'Levensfase'], maturity_level: ['Development stage', 'Ontwikkelingsfase'], confidence_level: ['Recorded confidence (not evidence-rated)', 'Vastgelegd vertrouwen (niet op basis van bewijs berekend)'],
  target_date: ['Target date', 'Streefdatum'], inputs: ['Saved answers', 'Opgeslagen antwoorden'], assumptions: ['Assumptions', 'Aannames'],
  evidence: ['Evidence', 'Bewijs'], risks_controls: ['Risks and safeguards', 'Risico’s en waarborgen'], decisions: ['Decisions', 'Besluiten'], actions: ['Actions', 'Acties'],
  stakeholders: ['Stakeholders', 'Betrokkenen'], financial_effects: ['Financial effects', 'Financiële gevolgen'], metrics: ['Measures', 'Metingen'],
  connections: ['Recorded connections', 'Vastgelegde verbanden'], foundation_reports: ['Foundation reviews', 'Beoordelingen van fundamenten'],
  problem_register: ['Problems and opportunities', 'Problemen en kansen'], customer_register: ['Customer groups', 'Klantgroepen'],
  goal_register: ['Goals and outcomes', 'Doelen en uitkomsten'], key_assumption: ['Key assumption', 'Belangrijkste aanname'],
}
const visibleFacts = value => historyValueFields(value).filter(([key, item]) => !['basis', 'reviewed_basis'].includes(key)
  && item !== null && item !== undefined && item !== '' && (!Array.isArray(item) || item.length)
  && (typeof item !== 'object' || Object.keys(item).length))

function SavedFacts({ value, locale }) {
  const nl = locale === 'nl'
  if (typeof value === 'boolean') return <span>{value ? nl ? 'Ja' : 'Yes' : nl ? 'Nee' : 'No'}</span>
  if (value === null || value === undefined || value === '') return <span>{nl ? 'Niet vastgelegd' : 'Not recorded'}</span>
  if (Array.isArray(value)) return <ol className="cp-connections-fact-list">{value.map((item, index) => <li key={index}>{item && typeof item === 'object'
    ? <details><summary>{typeof item.title === 'string' && item.title ? item.title : `${nl ? 'Onderdeel' : 'Item'} ${index + 1}`}</summary><SavedFacts value={item} locale={locale} /></details>
    : <SavedFacts value={item} locale={locale} />}</li>)}</ol>
  if (typeof value === 'object') return <dl className="cp-connections-facts">{visibleFacts(value).map(([key, item]) => <div key={key}><dt>{FACT_LABELS[key]?.[nl ? 1 : 0] || historyFieldLabel(key)}</dt><dd>{item && typeof item === 'object'
    ? <details><summary>{nl ? 'Details bekijken' : 'View details'}</summary><SavedFacts value={item} locale={locale} /></details>
    : <SavedFacts value={item} locale={locale} />}</dd></div>)}</dl>
  const statuses = { unknown: ['Not yet recorded', 'Nog niet vastgelegd'], low: ['Low', 'Laag'], medium: ['Medium', 'Gemiddeld'], high: ['High', 'Hoog'],
    defined: ['Defined', 'Gedefinieerd'], active: ['Active', 'Actief'], not_applicable: ['Not applicable', 'Niet van toepassing'], deferred: ['Deferred', 'Uitgesteld'] }
  return <span>{statuses[value]?.[nl ? 1 : 0] || String(value)}</span>
}

function IssueList({ issues, locale, fallback }) {
  return issues?.length > 0 ? <ul className="cp-connections-issues">{issues.map((issue, index) => <li key={`${issue}-${index}`}>{ISSUES[issue]?.[locale === 'nl' ? 1 : 0] || fallback}</li>)}</ul> : null
}

export default function VentureComponentConnections({ component, open, disabled, onOpenChange, onSaved, onDirtyChange, onBusyChange, onObservedVersion }) {
  const { locale } = useI18n()
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  const [snapshot, setSnapshot] = useState(null)
  const [draft, setDraft] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const request = useRef(null)
  const live = useRef(true)
  const dirty = connectionDraftDirty(draft)
  useEffect(() => { live.current = true; return () => { live.current = false; request.current?.abort() } }, [])
  useEffect(() => { onDirtyChange?.(Boolean(open && dirty)) }, [open, dirty, onDirtyChange])
  useEffect(() => { onBusyChange?.(busy) }, [busy, onBusyChange])
  useEffect(() => () => { onDirtyChange?.(false); onBusyChange?.(false) }, [onDirtyChange, onBusyChange])

  const load = async mode => {
    if (busy) return
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    setBusy(true); setError(''); setNotice('')
    const response = await apiService.get(`/v1/venture-builder/components/${component.id}/connections`, { signal: controller.signal })
    if (!live.current || controller.signal.aborted || request.current !== controller) return
    if (response.success && connectionPayloadValid(response.data, component.id)) {
      setSnapshot(response.data)
      setDraft(current => mode === 'refresh' && current ? refreshConnectionDraft(current, response.data) : connectionDraftFrom(response.data))
      if (mode !== 'refresh') setSelectedId(null)
      onObservedVersion?.(component.id, response.data.base_version)
    } else setError(response.error || copy.error)
    setBusy(false)
  }
  const begin = () => { onOpenChange(true); load('initial') }
  const close = () => { if (!busy) { onOpenChange(false); setDraft(null); setSnapshot(null); setError(''); setNotice('') } }
  const update = (id, values) => {
    setDraft(current => ({ ...current, relations: current.relations.map(row => row.id === id ? { ...row, ...values } : row) }))
    setNotice('')
  }
  const add = () => {
    if (!draft || draft.relations.length >= 50 || !snapshot.writable) return
    const id = secureUuid()
    setDraft(current => ({ ...current, relations: [...current.relations, { id, type: 'depends_on', target_component_id: '', rationale: '', review_on: '', reviewed_basis: '' }] }))
    setSelectedId(id); setNotice('')
  }
  const save = async event => {
    event.preventDefault()
    if (!draft || busy || draft.stale || !snapshot.writable) return
    if (draft.relations.some(row => !row.target_component_id || !row.rationale.trim() || !/^[a-f0-9]{64}$/.test(row.reviewed_basis))) { setError(copy.reviewRequired); return }
    const submitted = structuredClone(draft)
    const controller = new AbortController()
    request.current?.abort(); request.current = controller
    setBusy(true); setError(''); setNotice('')
    // A write may finish on the server even after navigation. Do not treat
    // cancelling a fetch as cancelling a save; fence callbacks by request/life.
    const response = await apiService.put(`/v1/venture-builder/components/${component.id}/connections`, { base_version: submitted.baseVersion, relations: submitted.relations })
    if (!live.current || controller.signal.aborted || request.current !== controller) return
    if (response.success && connectionPayloadValid(response.data, component.id)
      && isBuilderCatalogue({ components: [response.data.component] }) && response.data.component.id === component.id
      && response.data.component.state.version === response.data.base_version) {
      setSnapshot(response.data); setDraft(connectionDraftFrom(response.data)); setNotice(copy.saved)
      onSaved(response.data.component, submitted.baseVersion)
    } else {
      setDraft(current => response.success ? { ...current, stale: true } : connectionFailure(current, response.status, response.data?.conflict_kind))
      setError(response.success ? copy.uncertain : response.error || copy.saveError)
    }
    setBusy(false)
  }
  const row = draft?.relations.find(item => item.id === selectedId) || draft?.relations[0]
  const target = row && snapshot?.targets.find(item => item.component_id === row.target_component_id)
  const savedRow = row && snapshot?.relations.find(item => item.id === row.id)
  const selectedChanged = row && savedRow && ['type', 'target_component_id', 'rationale', 'review_on', 'reviewed_basis'].some(key => row[key] !== savedRow[key])
  const locked = busy || !snapshot?.writable
  const acknowledged = target && row?.reviewed_basis === target.basis

  return <section className="cp-component-connections" data-testid="component-connections">
    <header><div><h3>{copy.title}</h3><p>{copy.intro}</p></div>{!open && <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="connections-open" disabled={disabled} aria-expanded={false} aria-controls="component-connections-editor" onClick={begin}>{copy.open}</button>}</header>
    {open && <div id="component-connections-editor" aria-busy={busy}>
      {busy && <p role="status">{copy.loading}</p>}
      {error && <p className="cp-connections-warning" role="alert">{error}</p>}
      {!snapshot && !busy && <button type="button" className="cp-builder-text-button" onClick={() => load('initial')}>{copy.retry}</button>}
      {snapshot && draft && <>
        <p className="cp-connections-note">{copy.notReady}</p>
        <p className="cp-connections-summary" data-testid="connections-summary">{copy.total}: {snapshot.summary.total} · {copy.attention}: {snapshot.summary.needs_review} · {copy.current}: {snapshot.summary.current}</p>
        <ComponentReferenceMap component={component} snapshot={snapshot} locale={locale} selectedId={row?.id} editableIds={draft.relations.map(item => item.id)} onSelect={setSelectedId} disabled={busy} />
        {(snapshot.legacy_count > 0 || snapshot.malformed_count > 0) && <p className="cp-connections-warning">{copy.malformed} {copy.legacy}: {snapshot.legacy_count}. {copy.malformedCount}: {snapshot.malformed_count}.</p>}
        {!snapshot.writable && <p role="alert" className="cp-connections-warning">{copy.blocked}</p>}
        {draft.stale && <p role="alert" className="cp-connections-warning">{copy.stale}</p>}
        <div className="cp-connections-actions"><button type="button" disabled={busy} className="cp-builder-text-button" data-testid="connections-refresh" onClick={() => load('refresh')}>{copy.refresh}</button><button type="button" disabled={busy} className="cp-builder-text-button" data-testid="connections-reload" onClick={() => load('reload')}>{copy.reload}</button></div>
        <p className="cp-connections-note">{copy.reloadHint}</p>
        <form onSubmit={save} data-testid="connections-form">
          <fieldset disabled={locked}>
            {draft.relations.length === 0 ? <p>{copy.empty}</p> : <label className="cp-connections-field"><span>{copy.edit}</span><select data-testid="connections-selection" value={row?.id || ''} onChange={event => setSelectedId(event.target.value)}>{draft.relations.map((item, index) => <option key={item.id} value={item.id}>{index + 1}. {snapshot.targets.find(option => option.component_id === item.target_component_id)?.title || snapshot.relations.find(saved => saved.id === item.id)?.target_title || copy.choose}</option>)}</select></label>}
            <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="connections-add" disabled={draft.relations.length >= 50} onClick={add}>{copy.add}</button>
            <p className="cp-connections-note">{copy.limits}</p>
            {row && <div className="cp-connection-editor" key={row.id}>
              <div className="cp-connections-grid"><label className="cp-connections-field"><span>{copy.type}</span><select data-testid="connection-type" value={row.type} onChange={event => update(row.id, { type: event.target.value })}>{CONNECTION_TYPES.map(type => <option value={type} key={type}>{TYPES[type][locale === 'nl' ? 1 : 0]}</option>)}</select></label>
                <label className="cp-connections-field"><span>{copy.target}</span><select required data-testid="connection-target" value={row.target_component_id} onChange={event => update(row.id, { target_component_id: event.target.value, reviewed_basis: '' })}><option value="" disabled>{copy.choose}</option>{row.target_component_id && !target && <option value={row.target_component_id}>{savedRow?.target_title || row.target_component_id} — {copy.missing}</option>}{snapshot.targets.map(option => <option key={option.component_id} value={option.component_id}>{option.title}</option>)}</select></label></div>
              <label className="cp-connections-field"><span>{copy.rationale}</span><textarea required maxLength={2000} rows={3} data-testid="connection-rationale" value={row.rationale} onChange={event => update(row.id, { rationale: event.target.value })} /></label>
              <label className="cp-connections-field"><span>{copy.reviewOn}</span><input type="date" data-testid="connection-review-date" value={row.review_on} onChange={event => update(row.id, { review_on: event.target.value })} /></label>
              {target ? <section className="cp-connections-target"><details><summary>{copy.inspect}: {target.title}</summary><p>{copy.inspectHint}</p><SavedFacts value={target.preview} locale={locale} /></details>
                {acknowledged ? <p className="cp-connections-note" data-testid="connection-acknowledged">{copy.acknowledged}</p> : <><p>{copy.reviewRequired}</p><button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="connection-acknowledge" onClick={() => update(row.id, { reviewed_basis: target.basis })}>{copy.acknowledge}</button></>}
              </section> : row.target_component_id && <p className="cp-connections-warning">{copy.missing}. {copy.notReady}</p>}
              <details className="cp-connections-remove"><summary>{copy.remove}</summary><p>{copy.draftOnly}</p><button type="button" className="cp-builder-text-button" data-testid="connection-remove" onClick={() => { setDraft(current => ({ ...current, relations: current.relations.filter(item => item.id !== row.id) })); setSelectedId(null); setNotice('') }}>{copy.remove}</button></details>
            </div>}
          </fieldset>
          {savedRow && <section className="cp-connections-review" data-testid="connection-review"><h4>{copy.previous}: {savedRow.status === 'current' ? copy.current : copy.attention}</h4>{selectedChanged && <p>{copy.draftReview}</p>}<IssueList issues={savedRow.issues} locale={locale} fallback={copy.attention} /></section>}
          <div className="cp-connections-actions"><button type="submit" className="cp-builder-button" data-testid="connections-save" disabled={locked || draft.stale || !dirty}>{busy ? copy.saving : copy.save}</button><span role="status">{dirty ? copy.unsaved : copy.unchanged}</span></div>
        </form>
        <details className="cp-connections-incoming"><summary>{copy.incoming} ({snapshot.incoming.length})</summary><p>{copy.incomingHint}</p>{snapshot.incoming.length === 0 ? <p>{copy.noIncoming}</p> : <ul>{snapshot.incoming.map(item => <li key={`${item.source_component_id}-${item.id}`}><strong>{item.source_title}</strong> · {TYPES[item.type][locale === 'nl' ? 1 : 0]} · {item.status === 'current' ? copy.current : copy.attention}<IssueList issues={item.issues} locale={locale} fallback={copy.attention} /></li>)}</ul>}</details>
      </>}
      <p role="status" className="cp-connections-notice">{notice}</p>
      <button type="button" className="cp-builder-text-button" data-testid="connections-close" disabled={busy} onClick={close}>{dirty ? copy.discard : copy.close}</button>
    </div>}
  </section>
}
