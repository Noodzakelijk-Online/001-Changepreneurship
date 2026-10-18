import { DATA_KNOWLEDGE_AREAS, DATA_KNOWLEDGE_AREA_LABELS, DATA_KNOWLEDGE_FIELD_NAMES } from './dataKnowledgeContract.js'

export const DATA_KNOWLEDGE_COPY = {
  en: { title: 'Data, information and knowledge', intro: 'Clarify what information the venture depends on, who is responsible, and what limits or review needs matter. Describe information; do not enter its contents.', add: 'Add a data and knowledge plan', sources: 'Sources for this plan', sourceLimit: 'Scoped source links', choose: 'Choose a reported status', select: 'Plan', untitled: 'Plan', limit: 'of 50 plans', repair: 'Some saved details need review before editing.', privacy: 'Do not enter personal information, dataset contents, credentials, confidential records or security details. Link to an approved protected source instead. This is not a privacy, security, data-quality or legal-compliance assessment.' },
  nl: { title: 'Data, informatie en kennis', intro: 'Maak duidelijk van welke informatie de onderneming afhankelijk is, wie verantwoordelijk is en welke grenzen of evaluaties tellen. Beschrijf de informatie; vul de inhoud niet in.', add: 'Data- en kennisplan toevoegen', sources: 'Bronnen bij dit plan', sourceLimit: 'Bronkoppelingen per onderwerp', choose: 'Kies een gemelde status', select: 'Plan', untitled: 'Plan', limit: 'van 50 plannen', repair: 'Enkele opgeslagen gegevens moeten eerst worden gecontroleerd.', privacy: 'Vul geen persoonsgegevens, datasetinhoud, inloggegevens, vertrouwelijke dossiers of beveiligingsdetails in. Verwijs zo nodig naar een goedgekeurde beveiligde bron. Dit is geen privacy-, beveiligings-, datakwaliteits- of juridische toets.' },
}

const topics = {
  purpose_and_boundaries: ['data_asset_scope', 'intended_data_use', 'decision_and_user_needs', 'use_boundaries'],
  ownership_and_stewardship: ['data_owner_role', 'data_steward_role', 'data_decision_rights', 'shared_data_responsibilities'],
  meaning_and_structure: ['data_definitions', 'data_model_scope', 'reference_and_master_data', 'metadata_description', 'authoritative_source'],
  quality_and_traceability: ['quality_requirements', 'known_quality_limits', 'data_lineage', 'change_and_provenance_record', 'evidence_relationships'],
  lifecycle_and_review: ['data_creation_and_collection', 'storage_and_access_arrangement', 'sharing_and_reuse', 'retention_and_disposition', 'knowledge_capture', 'review_triggers'],
}

export const DATA_KNOWLEDGE_SECTIONS = Object.fromEntries(DATA_KNOWLEDGE_AREAS.map(area => [area, DATA_KNOWLEDGE_AREA_LABELS[area][0]]))
export const DATA_KNOWLEDGE_SECTIONS_NL = Object.fromEntries(DATA_KNOWLEDGE_AREAS.map(area => [area, DATA_KNOWLEDGE_AREA_LABELS[area][1]]))
export const DATA_KNOWLEDGE_GROUP_FIELDS = Object.fromEntries(DATA_KNOWLEDGE_AREAS.map(area => [area, [...topics[area], `${area}_state`, `${area}_observation`, area === 'lifecycle_and_review' ? 'reviewed_on' : `${area}_on`, `${area}_evidence_links`]]))
export const DATA_KNOWLEDGE_LABELS = DATA_KNOWLEDGE_FIELD_NAMES
