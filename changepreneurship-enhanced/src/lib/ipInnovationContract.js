export const IP_INNOVATION_AREAS = ['innovation_direction', 'knowledge_and_rights', 'development_and_collaboration', 'protection_and_exposure', 'commercialisation_and_review']
export const IP_INNOVATION_AREA_LABELS = {
  innovation_direction: ['Innovation direction', 'Innovatierichting'],
  knowledge_and_rights: ['Knowledge and rights context', 'Kennis en rechten'],
  development_and_collaboration: ['Development and collaboration', 'Ontwikkeling en samenwerking'],
  protection_and_exposure: ['Protection and exposure questions', 'Bescherming en openbaarmaking'],
  commercialisation_and_review: ['Commercialisation and review', 'Commercialisering en evaluatie'],
}
export const IP_INNOVATION_STATES = ['unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable']
const stateLabels = {
  unknown: ['Not established', 'Nog niet vastgesteld'], planned: ['Planned', 'Gepland'],
  reported_in_place: ['Reported in place', 'Gemeld als aanwezig'], needs_change: ['Change needed', 'Aanpassing nodig'],
  mixed: ['Mixed report', 'Gemengd beeld'], not_applicable: ['Not applicable', 'Niet van toepassing'],
}
export const IP_INNOVATION_ENUMS = Object.fromEntries(IP_INNOVATION_AREAS.map(area => [
  `${area}_state`, Object.fromEntries(IP_INNOVATION_STATES.map(state => [state, stateLabels[state]])),
]))
export const IP_INNOVATION_FIELD_NAMES = {
  innovation_goal: ['Intended innovation outcome', 'Beoogde innovatie-uitkomst'], innovation_opportunity: ['Opportunity being explored', 'Te onderzoeken kans'], intended_beneficiary: ['Who should benefit?', 'Wie moet hiervan profiteren?'], commercial_use_context: ['How might this be used or delivered?', 'Hoe kan dit worden gebruikt of geleverd?'],
  intangible_asset_types: ['Types of intangible assets in scope', 'Soorten immateriële activa binnen scope'], creation_and_contribution_roles: ['Roles involved in creating or contributing', 'Rollen bij creatie of bijdrage'], existing_rights_context: ['What rights or permissions need clarification?', 'Welke rechten of toestemmingen vragen om duidelijkheid?'], third_party_material_use: ['Third-party material or tools to review', 'Te beoordelen materiaal of tools van derden'], open_source_or_open_content_use: ['Open-source or openly licensed material to review', 'Te beoordelen open-source of open gelicentieerd materiaal'],
  development_work_scope: ['Development work in scope', 'Ontwikkelwerk binnen scope'], partner_and_contributor_context: ['Partner and contributor roles', 'Rollen van partners en bijdragers'], access_and_use_arrangements: ['Access or use arrangements to review', 'Te beoordelen afspraken over toegang of gebruik'], confidentiality_and_disclosure_controls: ['High-level confidentiality or disclosure controls', 'Beheersing van vertrouwelijkheid of openbaarmaking op hoofdlijnen'],
  protection_options_for_expert_review: ['Options or questions for specialist review', 'Opties of vragen voor specialistische beoordeling'], jurisdiction_and_market_context: ['Relevant markets or territories to discuss', 'Relevante markten of gebieden om te bespreken'], search_or_clearance_questions: ['Search, clearance or third-party-rights questions', 'Vragen over onderzoek, vrijgave of rechten van derden'], disclosure_timing_and_risks: ['Disclosure timing or exposure to review', 'Te beoordelen timing of risico van openbaarmaking'],
  commercialisation_path: ['Potential route to users or market', 'Mogelijke route naar gebruikers of markt'], licensing_or_sharing_intent: ['Licensing or sharing intent', 'Intentie voor licentiëring of delen'], cost_and_resource_assumptions: ['Cost and resource assumptions', 'Kosten- en middelenaannames'], review_triggers: ['Events that should trigger a review', 'Gebeurtenissen die herbeoordeling vragen'], next_expert_question: ['Next question for an authorised specialist', 'Volgende vraag voor een bevoegde specialist'],
}
