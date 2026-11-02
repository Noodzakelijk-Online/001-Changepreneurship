import { IP_INNOVATION_AREAS, IP_INNOVATION_AREA_LABELS, IP_INNOVATION_FIELD_NAMES } from './ipInnovationContract.js'

export const IP_INNOVATION_COPY = {
  en: { title: 'Innovation and intellectual property', intro: 'Connect innovation choices, contributors, use and specialist-review questions to the venture. Work at a high level.', add: 'Add an innovation and IP plan', sources: 'Sources for this plan', sourceLimit: 'Scoped source links', choose: 'Choose a reported status', select: 'Plan', untitled: 'Plan', limit: 'of 50 plans', repair: 'Some saved details need review before editing.', disclaimer: 'This is not legal advice. Do not enter confidential invention details, unpublished designs, credentials, privileged communications or trade secrets. Use an authorised protected source for sensitive material.', optional: 'More context' },
  nl: { title: 'Innovatie en intellectueel eigendom', intro: 'Verbind innovatiekeuzes, bijdragers, gebruik en vragen voor specialisten aan de onderneming. Werk op hoofdlijnen.', add: 'Innovatie- en IE-plan toevoegen', sources: 'Bronnen bij dit plan', sourceLimit: 'Bronkoppelingen per onderwerp', choose: 'Kies een gemelde status', select: 'Plan', untitled: 'Plan', limit: 'van 50 plannen', repair: 'Enkele opgeslagen gegevens moeten eerst worden gecontroleerd.', disclaimer: 'Dit is geen juridisch advies. Vul geen vertrouwelijke uitvindingsdetails, ongepubliceerde ontwerpen, inloggegevens, geprivilegieerde communicatie of bedrijfsgeheimen in. Gebruik voor gevoelige informatie een bevoegde beveiligde bron.', optional: 'Meer context' },
}

const topics = {
  innovation_direction: ['innovation_goal', 'innovation_opportunity', 'intended_beneficiary', 'commercial_use_context'],
  knowledge_and_rights: ['intangible_asset_types', 'creation_and_contribution_roles', 'existing_rights_context', 'third_party_material_use', 'open_source_or_open_content_use'],
  development_and_collaboration: ['development_work_scope', 'partner_and_contributor_context', 'access_and_use_arrangements', 'confidentiality_and_disclosure_controls'],
  protection_and_exposure: ['protection_options_for_expert_review', 'jurisdiction_and_market_context', 'search_or_clearance_questions', 'disclosure_timing_and_risks'],
  commercialisation_and_review: ['commercialisation_path', 'licensing_or_sharing_intent', 'cost_and_resource_assumptions', 'review_triggers', 'next_expert_question'],
}

export const IP_INNOVATION_GROUP_FIELDS = Object.fromEntries(IP_INNOVATION_AREAS.map(area => [area, [...topics[area], `${area}_state`, `${area}_observation`, area === 'commercialisation_and_review' ? 'reviewed_on' : `${area}_on`, `${area}_evidence_links`]]))
export const IP_INNOVATION_SECTIONS = Object.fromEntries(IP_INNOVATION_AREAS.map(area => [area, IP_INNOVATION_AREA_LABELS[area][0]]))
export const IP_INNOVATION_SECTIONS_NL = Object.fromEntries(IP_INNOVATION_AREAS.map(area => [area, IP_INNOVATION_AREA_LABELS[area][1]]))
export const IP_INNOVATION_LABELS = IP_INNOVATION_FIELD_NAMES
