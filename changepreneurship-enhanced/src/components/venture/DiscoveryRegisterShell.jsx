import { useState } from 'react'
import { secureUuid } from '../../lib/secureUuid.js'
import { useI18n } from '../../contexts/I18nContext'
import { GoalSources } from './GoalSources'
import StrategyDependencyLinks from './StrategyDependencyLinks'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from '../../lib/discoveryDraft'
import { REGISTER_COPY, COMMON_FIELDS_NL, COMMON_OPTIONS_NL } from './discoveryRegisterCopy'
import './VentureDiscovery.css'
import { supplyChainEvidenceOccurrences } from '../../lib/supplyChainDraft'
import { qualityEvidenceOccurrences } from '../../lib/qualityManagementDraft'
import { organisationPeopleEvidenceOccurrences } from '../../lib/organisationPeopleDraft'
import { capabilitiesAssetsEvidenceOccurrences } from '../../lib/capabilitiesAssetsDraft.js'
import { technologyArchitectureEvidenceOccurrences } from '../../lib/technologyArchitectureDraft.js'
import { dataKnowledgeEvidenceOccurrences } from '../../lib/dataKnowledgeDraft.js'
import { ipInnovationEvidenceOccurrences } from '../../lib/ipInnovationDraft.js'

function Field({ field, item, onChange, locale, copy, disabled, descriptor, input, invalidLinks }) {
  if (field.kind === 'component_relation_links') return <StrategyDependencyLinks input={input} context={descriptor.kind} value={item[field.key]} onChange={value => onChange(field.key, value)} locale={locale} disabled={disabled} />
  const label = descriptor.labels[field.key]?.[locale === 'nl' ? 1 : 0] || (locale === 'nl' ? COMMON_FIELDS_NL[field.key] || field.label : field.label)
  if (field.kind === 'scoped_evidence_links') return <details className="cp-discovery-scoped-sources" data-testid={`${descriptor.kind}-${field.key.replace('_evidence_links', '')}-sources`}><summary>{label}</summary><GoalSources key={`${item.id}-${field.key}`} label={label} links={item[field.key]} disabled={disabled || invalidLinks?.has(field.key)} onChange={links => onChange(field.key, links)} locale={locale} /></details>
  const id = `discovery-${item.id}-${field.key}`
  const value = typeof item[field.key] === 'string' ? item[field.key] : ''
  return <label className="cp-discovery-field" htmlFor={id}><span>{label}</span>
    {field.kind === 'select' ? <select id={id} value={value} onChange={event => onChange(field.key, event.target.value)}><option value="" disabled>{copy.choose}</option>
      {field.options.map(option => <option key={option.value} value={option.value}>{descriptor.enums[field.key]?.[option.value]?.[locale === 'nl' ? 1 : 0] || (locale === 'nl' ? COMMON_OPTIONS_NL[option.value] || option.label : option.label)}</option>)}
    </select> : field.kind === 'date' ? <input id={id} type="date" value={value} onChange={event => onChange(field.key, event.target.value)} />
      : <textarea id={id} rows={2} maxLength={2000} value={value} onChange={event => onChange(field.key, event.target.value)} />}
    {descriptor.hints?.[field.key] && <small>{descriptor.hints[field.key][locale === 'nl' ? 1 : 0]}</small>}
  </label>
}

// The descriptor and editor identity are module-level. No defaults or owner data
// are written while code loads; only the explicit Add action creates a record.
export default function DiscoveryRegisterShell({ descriptor, input, value, onChange, disabled }) {
  const { locale } = useI18n()
  const language = locale === 'nl' ? 'nl' : 'en'
  const copy = REGISTER_COPY[language]
  const kindCopy = descriptor.copy[language]
  const [selectedId, setSelectedId] = useState(null)
  if (!isDiscoverySchema(input) || input.register_type !== descriptor.kind) return <p role="alert">{copy.schemaError}</p>
  const { register, rawItems, items, needsRepair, ambiguousIds, invalidLinkFields } = discoveryDraftView(value, input)
  const occurrences = input.register_type === 'supply_chain' ? supplyChainEvidenceOccurrences(register) : input.register_type === 'quality_management' ? qualityEvidenceOccurrences(register) : input.register_type === 'organisation_people' ? organisationPeopleEvidenceOccurrences(register) : input.register_type === 'capabilities_assets' ? capabilitiesAssetsEvidenceOccurrences(register) : input.register_type === 'technology_architecture' ? technologyArchitectureEvidenceOccurrences(register) : input.register_type === 'data_knowledge' ? dataKnowledgeEvidenceOccurrences(register) : input.register_type === 'ip_innovation' ? ipInnovationEvidenceOccurrences(register) : 0
  const item = items.find(row => row.id === selectedId) || items[0]
  const update = (field, answer) => onChange(updateDiscoveryItem(register, item.id, field, answer))
  const add = () => {
    const id = secureUuid()
    const created = { id, title: '', finding: 'unknown', evidence_links: [], dependency_relation_ids: [], ...descriptor.defaults }
    onChange({ ...register, items: [...rawItems, created] }); setSelectedId(id)
  }
  return <fieldset disabled={disabled} className="cp-discovery" data-testid={`${input.register_type}-register`}>
    <legend>{kindCopy.title}</legend><p>{kindCopy.intro}</p>
    {kindCopy.privacy && <p className="cp-discovery-warning" role="note" data-testid={`${descriptor.kind}-privacy-boundary`}>{kindCopy.privacy}</p>}
    {needsRepair && <p className="cp-discovery-warning" role="alert">{copy.repair}</p>}
    {occurrences > 1000 && <p className="cp-discovery-warning" role="alert" data-testid={`${descriptor.kind}-source-limit`}>{kindCopy.sourceLimit} ({occurrences}/1000)</p>}
    {!!items.length && <label className="cp-discovery-field" htmlFor={`discovery-selection-${input.register_type}`}><span>{copy.select}</span><select id={`discovery-selection-${input.register_type}`} value={item.id} onChange={event => setSelectedId(event.target.value)}>{items.map((row, index) => <option value={row.id} key={row.id}>{row.title || `${copy.untitled} ${index + 1}`}</option>)}</select></label>}
    <div className="cp-discovery-add"><button type="button" className="cp-builder-button cp-builder-button-secondary" disabled={rawItems.length >= 50 || needsRepair} onClick={add}>{kindCopy.add}</button><span>{rawItems.length} {copy.limit}</span></div>
    {item && <fieldset key={item.id} disabled={ambiguousIds.has(item.id)} className="cp-discovery-item">
      {input.sections.map((section, index) => {
        const fields = discoverySectionFields(input.register_type, section, item)
        const fieldProps = { item, onChange: update, locale, copy, disabled: disabled || ambiguousIds.has(item.id), descriptor, input, invalidLinks: invalidLinkFields.get(item.id) }
        const subgroupSpecs = descriptor.subgroups?.[section.key]
        const groupedFields = subgroupSpecs?.map(group => ({
          ...group,
          fields: fields.primary.filter(field => group.fields.includes(field.key)),
        })).filter(group => group.fields.length) || []
        const groupedKeys = new Set(groupedFields.flatMap(group => group.fields.map(field => field.key)))
        const remainingFields = fields.primary.filter(field => !groupedKeys.has(field.key))
        const renderFields = list => list.map(field => <Field key={field.key} field={field} {...fieldProps} />)
        return <details className="cp-discovery-section" key={section.key} open={index === 0 ? true : undefined}>
          <summary>{descriptor.sections[language]?.[section.key] || section.label}</summary>
          {groupedFields.length ? <>
            {!!remainingFields.length && <div className="cp-discovery-fields">{renderFields(remainingFields)}</div>}
            {groupedFields.map((group, groupIndex) => {
              const populated = group.fields.some(field => {
                const value = item[field.key]
                return typeof value === 'string' ? value.trim() && !(field.kind === 'select' && value === 'unknown') : Array.isArray(value) && value.length > 0
              })
              return <details className="cp-discovery-optional-types cp-supply-chain-subgroup" key={group.key} open={groupIndex === 0 || populated || undefined}>
                <summary>{group.label[language]}</summary><div className="cp-discovery-fields">{renderFields(group.fields)}</div>
              </details>
            })}
          </> : <div className="cp-discovery-fields">{renderFields(fields.primary)}</div>}
          {!!fields.optional.length && <details className="cp-discovery-optional-types" data-testid={descriptor.optionalId(section.key)} open={fields.showOptional ? true : undefined}>
            <summary>{kindCopy[descriptor.optionalCopy(section.key)]}</summary>
            <div className="cp-discovery-fields">{fields.optional.map(field => <Field key={field.key} field={field} {...fieldProps} />)}</div>
          </details>}
        </details>
      })}
      <GoalSources key={`sources-${item.id}`} label={kindCopy.sources} links={item.evidence_links} disabled={disabled || invalidLinkFields.get(item.id)?.has('evidence_links')} onChange={links => update('evidence_links', links)} locale={locale} />
      <p className="cp-discovery-note">{kindCopy.disclaimer}</p>
      <details className="cp-discovery-remove"><summary>{copy.removeTitle}</summary><p>{copy.removeHint}</p><button type="button" className="cp-builder-text-button" disabled={needsRepair} onClick={() => onChange({ ...register, items: rawItems.filter(row => row?.id !== item.id) })}>{copy.remove}</button></details>
    </fieldset>}
  </fieldset>
}
