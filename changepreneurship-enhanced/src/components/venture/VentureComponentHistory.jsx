import { useEffect, useState } from 'react'
import { useI18n } from '../../contexts/I18nContext'
import apiService from '../../services/api'
import { changedHistoryFields, historyFieldLabel, historyRecordFields, historyTimestamp, historyValueFields, isComponentHistory } from '../../lib/componentHistory'
import './VentureComponentHistory.css'

const COPY = {
  en: {
    title: 'Previous decisions & changes', intro: 'Review saved versions without changing your current work. Only the latest 30 saved snapshots are retained here; this is not a complete audit log.',
    loading: 'Loading saved history…', failed: 'The saved history could not be loaded. Your current work has not changed.',
    retry: 'Try again', empty: 'No saved changes are available yet.', version: 'Version', select: 'Choose a saved version',
    changed: 'What changed', before: 'Previously recorded', after: 'Recorded in this version', same: 'No changes to the displayed record fields.',
    gap: 'Earlier versions are not available. This view does not reconstruct missing history.',
    omitted: 'Some stored entries could not be displayed safely. The original records have not been changed.',
    baseline: 'The preceding version is not available, so a complete before-and-after comparison cannot be shown.',
    snapshot: 'Review the saved record', missing: 'Not recorded', yes: 'Yes', no: 'No', unknownTime: 'Time not recorded',
    noZone: 'timezone not recorded', saved: 'Saved change', details: 'Details',
    events: { component_composed: 'Answers connected', component_record_updated: 'Component updated', foundation_reported: 'Foundation reviewed' },
    labels: { definition: 'Purpose of this component', applicability: 'How this is handled', lifecycle_status: 'Lifecycle', current_state: 'Current situation', desired_state: 'Desired outcome', maturity_level: 'Development stage', accountable_owner: 'Accountable owner', confidence_level: 'Recorded confidence (not evidence-rated)', contributors: 'Contributors', boundaries: 'Scope and boundaries', assumptions: 'Assumptions', evidence: 'Evidence', inputs: 'Answers', outputs: 'Saved analysis', dependencies: 'Connections', stakeholders: 'Stakeholders', capabilities_resources: 'Capabilities and resources', processes: 'Processes', activities: 'Activities', resources: 'Resources', policies: 'Policies', business_rules: 'Operating rules', data_systems: 'Data and systems', financial_effects: 'Financial effects', metrics: 'Measures', metric_thresholds: 'Decision thresholds', risks_controls: 'Risks and safeguards', obligations: 'Obligations', decisions: 'Decisions', actions: 'Actions', target_date: 'Target date', review_date: 'Review date' },
  },
  nl: {
    title: 'Eerdere keuzes & wijzigingen', intro: 'Bekijk opgeslagen versies zonder je huidige werk te veranderen. Alleen de laatste 30 opgeslagen momentopnamen worden hier bewaard; dit is geen volledig auditlogboek.',
    loading: 'Opgeslagen geschiedenis laden…', failed: 'De opgeslagen geschiedenis kon niet worden geladen. Je huidige werk is niet veranderd.',
    retry: 'Opnieuw proberen', empty: 'Er zijn nog geen opgeslagen wijzigingen beschikbaar.', version: 'Versie', select: 'Kies een opgeslagen versie',
    changed: 'Wat is veranderd', before: 'Eerder vastgelegd', after: 'Vastgelegd in deze versie', same: 'Geen wijzigingen in de getoonde velden.',
    gap: 'Eerdere versies zijn niet beschikbaar. Ontbrekende geschiedenis wordt niet achteraf ingevuld.',
    omitted: 'Sommige opgeslagen vermeldingen konden niet veilig worden getoond. De oorspronkelijke gegevens zijn niet gewijzigd.',
    baseline: 'De voorgaande versie is niet beschikbaar; een volledige vergelijking kan daarom niet worden getoond.',
    snapshot: 'Bekijk de opgeslagen gegevens', missing: 'Niet vastgelegd', yes: 'Ja', no: 'Nee', unknownTime: 'Tijdstip niet vastgelegd',
    noZone: 'tijdzone niet vastgelegd', saved: 'Opgeslagen wijziging', details: 'Details',
    events: { component_composed: 'Antwoorden verbonden', component_record_updated: 'Component bijgewerkt', foundation_reported: 'Fundament beoordeeld' },
    labels: { definition: 'Doel van deze component', applicability: 'Hoe dit is geregeld', lifecycle_status: 'Levensfase', current_state: 'Huidige situatie', desired_state: 'Gewenst resultaat', maturity_level: 'Ontwikkelfase', accountable_owner: 'Verantwoordelijke', confidence_level: 'Vastgelegd vertrouwen (niet op basis van bewijs berekend)', contributors: 'Bijdragers', boundaries: 'Reikwijdte en grenzen', assumptions: 'Aannames', evidence: 'Onderbouwing', inputs: 'Antwoorden', outputs: 'Opgeslagen analyse', dependencies: 'Verbanden', stakeholders: 'Betrokkenen', capabilities_resources: 'Vaardigheden en middelen', processes: 'Processen', activities: 'Activiteiten', resources: 'Middelen', policies: 'Beleid', business_rules: 'Werkafspraken', data_systems: 'Gegevens en systemen', financial_effects: 'Financiële gevolgen', metrics: 'Maatstaven', metric_thresholds: 'Beslisgrenzen', risks_controls: 'Risico’s en maatregelen', obligations: 'Verplichtingen', decisions: 'Beslissingen', actions: 'Acties', target_date: 'Streefdatum', review_date: 'Beoordelingsdatum' },
  },
}

function SavedValue({ value, copy, labels }) {
  if (value === null || value === undefined || value === '' || (Array.isArray(value) && !value.length)) return <span className="cp-history-empty-value">{copy.missing}</span>
  if (typeof value === 'boolean') return <span>{value ? copy.yes : copy.no}</span>
  if (Array.isArray(value)) return <ol className="cp-history-value-list">{value.map((item, index) => <li key={index}><SavedValue value={item} copy={copy} labels={labels} /></li>)}</ol>
  if (typeof value === 'object') {
    const fields = historyValueFields(value)
    if (!fields.length) return <span className="cp-history-empty-value">{copy.missing}</span>
    return <dl className="cp-history-values">{fields.map(([key, item]) => <div key={key}><dt>{historyFieldLabel(key, labels)}</dt><dd><SavedValue value={item} copy={copy} labels={labels} /></dd></div>)}</dl>
  }
  return <span>{String(value)}</span>
}

export default function VentureComponentHistory({ component }) {
  const { locale } = useI18n()
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  const [open, setOpen] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState({ loading: false, data: null, failed: false })
  const [selectedVersion, setSelectedVersion] = useState(null)
  const componentId = component.id
  const version = component.state?.version

  useEffect(() => {
    if (!open) return undefined
    const controller = new AbortController()
    setState({ loading: true, data: null, failed: false })
    apiService.get(`/v1/venture-builder/components/${componentId}/history`, { signal: controller.signal })
      .then(response => {
        if (controller.signal.aborted) return
        const valid = response.success && isComponentHistory(response.data, componentId)
        setState({ loading: false, data: valid ? response.data : null, failed: !valid })
      }).catch(() => {
        if (!controller.signal.aborted) setState({ loading: false, data: null, failed: true })
      })
    return () => controller.abort()
  }, [open, componentId, version, attempt])

  const entries = state.data ? [...state.data.entries].sort((a, b) => b.version - a.version) : []
  const selected = entries.find(entry => entry.version === selectedVersion) || entries[0]
  // Never imply that a gap is an adjacent version comparison.
  const previous = selected && entries.find(entry => entry.version === selected.version - 1)
  const changes = selected ? changedHistoryFields(selected.snapshot, previous?.snapshot) : null
  const labels = { ...Object.fromEntries((component.inputs || []).map(input => [input.key, input.label])), ...copy.labels }
  const timestamp = historyTimestamp(selected?.at, locale)

  return <details className="cp-component-history" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{copy.title}</summary>
    {open && <div className="cp-history-body"><p>{copy.intro}</p>
      {state.loading && <p role="status">{copy.loading}</p>}
      {state.failed && <div role="alert"><p>{copy.failed}</p><button type="button" className="cp-builder-button cp-builder-button-secondary" onClick={() => setAttempt(current => current + 1)}>{copy.retry}</button></div>}
      {state.data && <>
        {state.data.omitted_entries > 0 && <p className="cp-history-warning" role="status">{copy.omitted}</p>}
        {state.data.has_earlier_gap && <p className="cp-history-warning">{copy.gap}</p>}
        {!entries.length ? <p>{copy.empty}</p> : <>
          <label htmlFor={`history-version-${componentId}`}>{copy.select}</label>
          <select id={`history-version-${componentId}`} value={selected.version} onChange={event => setSelectedVersion(Number(event.target.value))}>
            {entries.map(entry => <option key={entry.version} value={entry.version}>{copy.version} {entry.version} — {copy.events[entry.event] || copy.saved}</option>)}
          </select>
          <p className="cp-history-time">{timestamp ? `${timestamp.label} (${timestamp.hasZone ? 'UTC' : copy.noZone})` : copy.unknownTime}</p>
          <h3>{copy.changed}</h3>
          {changes === null ? <p>{copy.baseline}</p> : changes.length === 0 ? <p>{copy.same}</p> : <div className="cp-history-changes">{changes.map(field => <details key={`${selected.version}-${field}`}><summary>{historyFieldLabel(field, labels)}</summary><div className="cp-history-comparison"><section><h4>{copy.before}</h4><SavedValue value={previous.snapshot[field]} copy={copy} labels={labels} /></section><section><h4>{copy.after}</h4><SavedValue value={selected.snapshot[field]} copy={copy} labels={labels} /></section></div></details>)}</div>}
          <details key={`snapshot-${selected.version}`} className="cp-history-snapshot"><summary>{copy.snapshot}</summary><dl>{historyRecordFields(selected.snapshot).map(([field, value]) => <div key={field}><dt>{historyFieldLabel(field, labels)}</dt><dd><SavedValue value={value} copy={copy} labels={labels} /></dd></div>)}</dl></details>
        </>}
      </>}
    </div>}
  </details>
}
