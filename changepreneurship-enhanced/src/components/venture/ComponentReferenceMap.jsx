import { ArrowRight, GitBranch } from 'lucide-react'

const types = {
  depends_on: ['Is afhankelijk van', 'Depends on'],
  informed_by: ['Gebruikt informatie uit', 'Uses information from'],
  conflicts_with: ['Gemeld conflict met', 'Reported conflict with'],
}

/** Only saved, owner-scoped relationships; a connection never implies readiness. */
export default function ComponentReferenceMap({ component, snapshot, locale, selectedId, editableIds, onSelect, disabled }) {
  const nl = locale === 'nl'
  const status = row => row.status === 'current' ? (nl ? 'Actueel' : 'Current') : (nl ? 'Herbeoordeling nodig' : 'Needs review')
  return <section className="cp-reference-map" aria-label={nl ? 'Opgeslagen componentverbanden' : 'Saved component reference map'}>
    <header><div><GitBranch size={17} aria-hidden="true" /><h4>{nl ? 'Verbandenkaart' : 'Reference map'}</h4></div><span>{nl ? 'OPGESLAGEN VERBANDEN' : 'SAVED CONNECTIONS'}</span></header>
    <div className="cp-reference-columns">
      <section><h5>{nl ? 'Verwijst naar deze component' : 'References this component'} <span>{snapshot.incoming.length}</span></h5>
        {snapshot.incoming.length ? <ul>{snapshot.incoming.map(row => <li key={`${row.source_component_id}-${row.id}`} data-status={row.status}><strong>{row.source_title}</strong><span>{types[row.type][nl ? 0 : 1]} <ArrowRight size={12} aria-hidden="true" /></span><small>{status(row)}</small></li>)}</ul> : <p className="cp-reference-empty">{nl ? 'Geen inkomende verbanden opgeslagen.' : 'No incoming connections recorded.'}</p>}
      </section>
      <div className="cp-reference-anchor"><span>{nl ? 'GESELECTEERDE COMPONENT' : 'SELECTED COMPONENT'}</span><GitBranch size={25} aria-hidden="true" /><strong>{component.title}</strong><small>{component.phase}</small></div>
      <section><h5>{nl ? 'Deze component verwijst naar' : 'This component references'} <span>{snapshot.relations.length}</span></h5>
        {snapshot.relations.length ? <ul>{snapshot.relations.map(row => <li key={row.id} data-status={row.status}><button type="button" disabled={disabled || !editableIds.includes(row.id)} aria-pressed={selectedId === row.id} onClick={() => onSelect(row.id)}><span>{types[row.type][nl ? 0 : 1]} <ArrowRight size={12} aria-hidden="true" /></span><strong>{row.target_title || (nl ? 'Component niet beschikbaar' : 'Component unavailable')}</strong><small>{!editableIds.includes(row.id) ? (nl ? 'Verwijderd in concept' : 'Removed in draft') : status(row)}</small></button></li>)}</ul> : <p className="cp-reference-empty">{nl ? 'Geen uitgaande verbanden opgeslagen. Voeg hieronder een verband toe.' : 'No outgoing connections recorded. Add a connection below.'}</p>}
      </section>
    </div>
    <p className="cp-reference-caption">{nl ? 'Pijlen tonen de richting van een verwijzing. Kies rechts een verband om de onderbouwing te bekijken. Niet-opgeslagen wijzigingen staan alleen in de editor hieronder.' : 'Arrows show reference direction. Select a connection on the right to inspect its rationale. Unsaved changes appear only in the editor below.'}</p>
  </section>
}
