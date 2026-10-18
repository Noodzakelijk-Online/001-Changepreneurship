export const DATA_KNOWLEDGE_AREAS = ['purpose_and_boundaries', 'ownership_and_stewardship', 'meaning_and_structure', 'quality_and_traceability', 'lifecycle_and_review']
export const DATA_KNOWLEDGE_AREA_LABELS = {
  purpose_and_boundaries: ['Purpose and boundaries', 'Doel en grenzen'],
  ownership_and_stewardship: ['Ownership and stewardship', 'Eigenaarschap en beheer'],
  meaning_and_structure: ['Meaning and structure', 'Betekenis en structuur'],
  quality_and_traceability: ['Quality and traceability', 'Kwaliteit en herkomst'],
  lifecycle_and_review: ['Lifecycle and review', 'Levenscyclus en evaluatie'],
}
export const DATA_KNOWLEDGE_STATES = ['unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable']
const stateLabels = {
  unknown: ['Not established', 'Nog niet vastgesteld'], planned: ['Planned', 'Gepland'],
  reported_in_place: ['Reported in place', 'Gemeld als aanwezig'], needs_change: ['Change needed', 'Aanpassing nodig'],
  mixed: ['Mixed report', 'Gemengd beeld'], not_applicable: ['Not applicable', 'Niet van toepassing'],
}
export const DATA_KNOWLEDGE_ENUMS = Object.fromEntries(DATA_KNOWLEDGE_AREAS.map(area => [`${area}_state`, Object.fromEntries(DATA_KNOWLEDGE_STATES.map(state => [state, stateLabels[state]]))]))
export const DATA_KNOWLEDGE_FIELD_NAMES = {
  data_asset_scope: ['Data or information in scope', 'Data of informatie binnen scope'],
  intended_data_use: ['Intended use', 'Beoogd gebruik'], decision_and_user_needs: ['Decision and user needs', 'Besluit- en gebruikersbehoefte'],
  use_boundaries: ['Use boundaries and exclusions', 'Grenzen en uitsluitingen van gebruik'],
  data_owner_role: ['Accountable data-owner role', 'Verantwoordelijke data-eigenaarsrol'], data_steward_role: ['Data-steward role', 'Rol voor dagelijks databeheer'],
  data_decision_rights: ['Decision rights and escalation', 'Beslissingsbevoegdheid en escalatie'], shared_data_responsibilities: ['Shared-data responsibilities', 'Verantwoordelijkheden bij gedeelde data'],
  data_definitions: ['Shared definitions', 'Gedeelde definities'], data_model_scope: ['Information structure in scope', 'Informatiemodel binnen scope'],
  reference_and_master_data: ['Shared reference definitions', 'Gedeelde referentiedefinities'], metadata_description: ['Context needed to interpret the information', 'Context voor de interpretatie'],
  authoritative_source: ['Authoritative source and limits', 'Gezaghebbende bron en beperkingen'],
  quality_requirements: ['Quality needed for the intended use', 'Benodigde kwaliteit voor het beoogde gebruik'], known_quality_limits: ['Known quality limitations', 'Bekende kwaliteitsbeperkingen'],
  data_lineage: ['Source and transformation trail', 'Bron- en wijzigingsherkomst'], change_and_provenance_record: ['Change and provenance record', 'Wijzigings- en herkomstregistratie'],
  evidence_relationships: ['Related evidence references', 'Verwijzingen naar gerelateerd bewijs'],
  data_creation_and_collection: ['Creation or collection arrangement', 'Aanpak voor aanmaak of verzameling'], storage_and_access_arrangement: ['Storage and access arrangement', 'Opslag en toegang'],
  sharing_and_reuse: ['Sharing and reuse conditions', 'Voorwaarden voor delen en hergebruik'], retention_and_disposition: ['Retention and disposition plan', 'Bewaar- en verwijderplan'],
  knowledge_capture: ['Knowledge capture and continuity', 'Kennisborging en continuïteit'], review_triggers: ['Review triggers', 'Aanleidingen voor herbeoordeling'],
}
