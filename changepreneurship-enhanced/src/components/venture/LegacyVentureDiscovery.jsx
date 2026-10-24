import { useEffect, useRef, useState } from 'react'
import { secureUuid } from '../../lib/secureUuid.js'
import apiService from '../../services/api'
import { useI18n } from '../../contexts/I18nContext'
import { GoalSources } from './GoalSources'
import ValueCustomerLinks from './ValueCustomerLinks'
import OfferingValueLinks from './OfferingValueLinks'
import BusinessModelOfferingLinks from './BusinessModelOfferingLinks'
import ExchangeFlowEditor from './ExchangeFlowEditor'
import MarketEstimateEditor, { MarketEstimateReview } from './MarketEstimateEditor'
import CompetitionMarketLinks from './CompetitionMarketLinks'
import AlternativeComparisonsEditor, { AlternativeComparisonReview } from './AlternativeComparisonsEditor'
import { COMPARISON_ISSUES } from '../../lib/alternativeComparisonCopy'
import EarlyWarningSignalsEditor, { EarlyWarningSignalReview } from './EarlyWarningSignalsEditor'
import { SIGNAL_ISSUES } from '../../lib/earlyWarningSignalCopy'
import { environmentEvidenceCount } from '../../lib/earlyWarningSignals'
import StrategyDecisionEditor, { StrategyOptionSelection } from './StrategyDecisionEditor'
import StrategyDependencyLinks from './StrategyDependencyLinks'
import StrategyReview from './StrategyReview'
import { strategyEvidenceCount } from '../../lib/strategyDraft'
import { STRATEGY_ISSUES } from '../../lib/strategyReview'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from '../../lib/discoveryDraft'
import { localizePlanningChangeNextAction } from '../../lib/planningChangeReviewCopy.js'
import { isReviewableProblemOptions, problemPreviewFacts } from '../../lib/problemSources'
import './VentureDiscovery.css'

const NL_FIELDS = {
  strategic_intent: 'Wat wil je met deze koers bereiken?', target_market: 'Op welke markt richt je je?', beachhead_segment: 'Met welke eerste doelgroep begin je?', product_scope: 'Welk aanbod valt binnen je keuze?', customer_scope: 'Welke klanten en betrokkenen vallen binnen je keuze?', position_in_value_chain: 'Welke plek neem je in tussen leveranciers en eindgebruikers?', competitive_strategy: 'Hoe wil je je onderscheiden van alternatieven?', growth_strategy: 'Hoe wil je ontwikkelen of groeien?', market_entry_strategy: 'Hoe betreed je de markt?', build_buy_or_partner_choices: 'Wat ontwikkel je zelf, koop je of regel je samen?', make_or_buy_choices: 'Wat maak je zelf en wat koop je in?', vertical_integration_choices: 'Welke opeenvolgende activiteiten regel je zelf?', resource_allocation: 'Hoe verdeel je tijd, mensen en middelen?', strategic_priorities: 'Wat krijgt voorrang?', sequencing: 'In welke volgorde voer je de keuzes uit?', strategic_trade_offs: 'Welke afwegingen en offers maak je?', strategic_options: 'Welke opties overweeg je?', contingencies: 'Wat doe je als omstandigheden anders worden?', pivot_triggers: 'Wat zou aanleiding zijn om van koers te veranderen?', abandonment_conditions: 'Wanneer zou je deze keuze loslaten?', strategic_roadmap: 'Welke stappen en beslismomenten plan je?', decision_owner: 'Wie is verantwoordelijk voor deze keuze?', decision_question: 'Welke vraag wil je beslissen?', will_not_do: 'Wat doe je bewust niet?', selection_reason: 'Waarom kies je deze optie?', alternatives_not_compared_reason: 'Waarom vergelijk je minder dan twee opties?', selected_option_id: 'Expliciet gekozen optie', decision_options: 'Afzonderlijke opties', decision_conditions: 'Beslisvoorwaarden', dependency_relation_ids: 'Geselecteerde componentverbindingen',
  political_environment: 'Welke politieke ontwikkelingen zijn relevant?', economic_environment: 'Welke economische omstandigheden zijn relevant?', social_and_demographic_change: 'Welke sociale en demografische veranderingen spelen er?', technology_developments: 'Welke technologische ontwikkelingen zijn relevant?', environmental_conditions: 'Welke omgevings- en milieuomstandigheden spelen er?', legal_and_regulatory_developments: 'Welke juridische en regelgevende ontwikkelingen volg je?', cultural_factors: 'Welke culturele factoren zijn relevant?', macroeconomic_conditions: 'Welke brede economische omstandigheden spelen er?', interest_rates_and_inflation: 'Wat is relevant aan rente en inflatie?', labour_market_conditions: 'Welke arbeidsmarktomstandigheden zijn relevant?', geopolitical_risk: 'Welke geopolitieke onzekerheid kan invloed hebben?', infrastructure: 'Van welke infrastructuur ben je afhankelijk?', climate_risk: 'Welke klimaatrisico’s kunnen relevant zijn?', public_policy: 'Welk overheidsbeleid volg je?', industry_standards: 'Welke sectornormen zijn relevant?', social_attitudes: 'Welke maatschappelijke opvattingen veranderen?', scenario_drivers: 'Welke veranderingen kunnen tot verschillende situaties leiden?', early_warning_indicators: 'Welke signalen wil je volgen?', early_warning_signals: 'Afzonderlijke signaleringen', geographic_scope: 'Welk geografisch gebied betreft dit?', jurisdiction: 'Welke rechtsgebieden en bevoegde instanties zijn relevant?', time_horizon: 'Over welke periode kijk je vooruit?',
  direct_competitors: 'Wie bieden een vergelijkbare oplossing aan?', indirect_competitors: 'Wie richten zich anders op dezelfde behoefte?', substitutes: 'Welke vervangende oplossingen zijn mogelijk?', internal_customer_solutions: 'Hoe lossen klanten dit intern op?', do_nothing_alternative: 'Wat gebeurt er als mensen niets veranderen?', complementors: 'Welke aanbieders vullen elkaar aan?', ecosystem_actors: 'Welke andere partijen zijn van belang?', competitive_groups: 'Welke groepen aanbieders kun je onderscheiden?',
  competitor_positioning: 'Hoe presenteren alternatieven hun plek in de markt?', competitor_capabilities: 'Wat kunnen alternatieven leveren?', competitor_economics: 'Wat is bekend over hun kosten, inkomsten en beperkingen?', competitor_strengths_and_weaknesses: 'Welke sterke en zwakke punten zijn onderbouwd?', market_shares: 'Wat is bekend over marktaandelen en de beperkingen van die cijfers?', entry_barriers: 'Wat bemoeilijkt toetreding?', exit_barriers: 'Wat bemoeilijkt stoppen of vertrekken?', supplier_power: 'Welke invloed hebben leveranciers?', buyer_power: 'Welke invloed hebben afnemers?', rivalry: 'Hoe verloopt de concurrentie?', threat_of_entry: 'Welke nieuwe toetreders zijn mogelijk?', competitive_responses: 'Hoe zouden andere partijen kunnen reageren?', white_spaces: 'Welke behoeften of gebieden worden nog onvoldoende bediend?', comparison_scope: 'Wat vergelijk je, voor wie en binnen welke grenzen?', alternative_comparisons: 'Afzonderlijke vergelijkingen van alternatieven',
  market_definition: 'Welke markt onderzoek je?', category_definition: 'Welke categorie gebruiken betrokkenen?', market_boundaries: 'Wat valt wel en niet binnen deze markt?', tam_scope: 'Afbakening van de totale potentiële markt', sam_scope: 'Afbakening van de markt die je kunt bedienen', som_scope: 'Afbakening van de markt die realistisch bereikbaar is',
  market_segments: 'Welke groepen onderscheid je in deze markt?', market_size: 'Wat weet je over de omvang en de beperkingen van die schatting?', growth_rate: 'Welke groei of krimp is waargenomen?', demand_drivers: 'Wat stimuleert de vraag?', demand_constraints: 'Wat beperkt de vraag?', buying_frequency: 'Hoe vaak kopen mensen of vragen ze ondersteuning?',
  market_maturity: 'Hoe ontwikkeld is deze markt?', seasonality: 'Welke seizoenspatronen zijn relevant?', geographic_variation: 'Welke regionale verschillen zijn relevant?', customer_concentration: 'Hoe afhankelijk is de markt van enkele grote afnemers?', market_accessibility: 'Hoe toegankelijk is deze markt?', route_to_market_availability: 'Welke routes naar de markt zijn beschikbaar?',
  pricing_norms: 'Welke prijsgewoonten zie je?', market_standards: 'Welke normen en verwachtingen gelden?', category_language: 'Welke woorden gebruiken mensen voor deze categorie?', market_evidence: 'Welke bronnen ondersteunen je marktbeeld?', adoption_curve: 'Hoe ontwikkelt het gebruik zich?', emerging_opportunities: 'Welke nieuwe kansen ontstaan?',
  observed_demand: 'Welke vraag heb je daadwerkelijk waargenomen?', observation_method: 'Hoe heb je die vraag waargenomen?', observation_limits: 'Wat zijn de beperkingen van deze waarneming?', market_estimate: 'Vergelijkbare schattingen van marktomvang',
  title: 'Korte naam', problem_statement: 'Welk probleem speelt er?', opportunity_statement: 'Welke kans zie je?',
  affected_population: 'Wie hebben hiermee te maken?', problem_owners: 'Wie draagt de gevolgen en wil dit oplossen?',
  root_causes: 'Mogelijke achterliggende oorzaken', symptoms: 'Waarneembare symptomen', problem_frequency: 'Hoe vaak speelt het?',
  problem_severity: 'Hoe ernstig is het voor de betrokkenen?', economic_consequences: 'Economische gevolgen', social_consequences: 'Sociale gevolgen',
  existing_coping_mechanisms: 'Hoe gaan mensen er nu mee om?', current_alternatives: 'Welke alternatieven gebruiken ze?', unmet_needs: 'Welke behoeften blijven onvervuld?',
  trigger_events: 'Welke gebeurtenissen zetten verandering in gang?', urgency: 'Waarom zou het nu moeten veranderen?', willingness_to_change: 'Bereidheid om te veranderen',
  barriers_to_resolution: 'Wat belemmert een oplossing?', opportunity_window: 'Binnen welke periode is de kans relevant?',
  opportunity_opens_on: 'Begin van die periode', opportunity_closes_on: 'Einde van die periode',
  evidence_of_problem: 'Wat heb je waargenomen over het probleem?', problem_assumptions: 'Welke aannames moet je nog toetsen?',
  problem_solution_fit: 'Waarom zou de voorgestelde oplossing helpen?', customer_segments: 'Omschrijving van deze klantgroep',
  ideal_customer_profiles: 'Welke kenmerken passen bij de eerste doelgroep?', users: 'Wie gebruiken het?', beneficiaries: 'Wie hebben er baat bij?', personas: 'Typische personen en hun situatie',
  buyers: 'Wie regelt de aankoop?', decision_makers: 'Wie beslist?', economic_buyers: 'Wie geeft financieel akkoord?', budget_holders: 'Wie beheert het budget?', payers: 'Wie betaalt?',
  funding_model: 'Hoe wordt de levering gefinancierd?', funding_logic: 'Leg de financiering en verantwoordelijkheden uit',
  willingness_to_pay: 'Welke betalingsbereidheid is waargenomen?', ability_to_pay: 'Welk beschikbaar budget is onderbouwd?',
  influencers: 'Wie beïnvloedt de keuze?', gatekeepers: 'Wie regelt de toegang?', blockers: 'Wie kan de keuze tegenhouden?', referrers: 'Wie verwijst mensen door?',
  jobs_to_be_done: 'Wat willen mensen in hun situatie voor elkaar krijgen?', needs: 'Behoeften', pains: 'Frustraties en belemmeringen', gains: 'Gewenste voordelen',
  behaviour_patterns: 'Waargenomen gedragspatronen', customer_context: 'Situatie en omstandigheden', decision_criteria: 'Waarop baseren mensen hun keuze?', purchase_process: 'Hoe verloopt de aankoop of toekenning?',
  adoption_barriers: 'Wat belemmert het eerste gebruik?', switching_costs: 'Wat kost het om over te stappen?', customer_journey: 'Van eerste contact tot gebruik en nazorg',
  accessibility_requirements: 'Welke toegankelijkheid is nodig?', customer_rights: 'Welke rechten en bescherming zijn relevant?',
  segment_attractiveness: 'Waarom is deze groep interessant — en wat zijn de beperkingen?', segment_priority: 'Welke prioriteit krijgt deze groep, en waarom?',
  finding: 'Wat zeggen de waarnemingen?', finding_reason: 'Leg je interpretatie en de beperkingen uit', observed_on: 'Datum van de waarneming', review_on: 'Datum voor herbeoordeling',
  target_stakeholder: 'Voor welke groep betrokkenen is deze belofte?', stakeholder_job: 'Wat wil deze groep bereiken?', value_promise: 'Welke waarde beloof je?',
  functional_benefits: 'Wat wordt praktisch beter?', economic_benefits: 'Wat levert het economisch op?', emotional_benefits: 'Hoe wil iemand zich hierdoor voelen?',
  social_benefits: 'Wat betekent dit in het contact met anderen?', impact_benefits: 'Welke maatschappelijke of ecologische verbetering verwacht je?',
  pain_relievers: 'Welke frustraties of belemmeringen verminder je?', gain_creators: 'Welke gewenste voordelen maak je mogelijk?',
  differentiators: 'Wat onderscheidt je aanbod?', points_of_parity: 'Wat moet minstens gelijkwaardig zijn aan alternatieven?', points_of_difference: 'Waarin verschil je van de alternatieven?',
  reason_to_believe: 'Waarom zou iemand de belofte geloven?', supporting_proof: 'Welke waarnemingen ondersteunen die uitleg?',
  positioning_statement: 'Hoe omschrijf je jouw plek voor deze doelgroep?', category_position: 'Met welk soort aanbod vergelijkt de doelgroep je?',
  brand_promise: 'Wat mogen mensen consequent van je verwachten?', claims: 'Welke concrete uitspraken wil je doen?', claim_substantiation: 'Waarop zijn die uitspraken gebaseerd, en wat zijn de grenzen?',
  value_proposition_tests: 'Hoe toets je de belofte, en wat heb je waargenomen?', alternative_context: 'Met welke alternatieven of huidige aanpak vergelijk je?', test_stage: 'Hoe ver is de toets van deze belofte?',
  test_hypothesis: 'Welke aanname toets je?', test_method: 'Hoe voer je de toets uit?', test_measure: 'Wat meet of observeer je?', test_decision_rule: 'Wanneer kies je voor doorgaan, aanpassen of stoppen?', observed_result: 'Wat is er daadwerkelijk waargenomen?',
  current_state: 'Opgeslagen probleemcontext', desired_state: 'Gewenste uitkomst', accountable_owner: 'Verantwoordelijke', key_assumption: 'Belangrijkste aanname', applicability: 'Hoe deze component is geregeld', evidence_status: 'Toestand van de bronnen',
  products: 'Welke producten omvat dit aanbod?', services: 'Welke diensten omvat dit aanbod?', platforms: 'Welk platform bied je aan?', experiences: 'Welke ervaring bied je aan?', content: 'Welke inhoud bied je aan?',
  marketplaces: 'Welke partijen brengt je marktplaats samen?', memberships: 'Wat houdt het lidmaatschap in?', licences: 'Welke gebruiksrechten bied je aan?', data_products: 'Welke gegevensproducten bied je aan?',
  physical_products: 'Welke fysieke producten horen erbij?', digital_products: 'Welke digitale producten horen erbij?', hybrid_offerings: 'Hoe combineer je fysieke en digitale levering?',
  product_variants: 'Welke productvarianten bestaan er?', service_packages: 'Welke dienstenpakketten bied je aan?', features: 'Welke functies horen erbij?', capabilities: 'Wat kan de gebruiker ermee?', deliverables: 'Wat ontvangt de gebruiker concreet?',
  skus: 'Hoe herken je iedere bestelbare uitvoering?', bundles: 'Welke onderdelen bied je samen aan?', service_levels: 'Welke dienstverlening spreek je af?', warranties: 'Welke productgaranties en voorwaarden stel je voor?', guarantees: 'Welke overige garanties en beperkingen stel je voor?',
  documentation: 'Welke instructies en documentatie zijn nodig?', accessibility: 'Welke toegankelijkheid is nodig, en hoe toets je die?', localisation: 'Welke talen en lokale aanpassingen zijn nodig?',
  product_lifecycle: 'Hoe ziet de levensloop van dit aanbod eruit?', product_roadmap: 'Welke verbeteringen staan gepland?', versioning: 'Hoe leg je versies en wijzigingen vast?', deprecation_and_retirement: 'Hoe bouw je dit aanbod af of beëindig je het?',
  lifecycle_stage: 'Welke levensfase rapporteer je voor dit aanbod?', release_version: 'Welke leveringsversie of editie betreft dit?', acceptance_criteria: 'Wanneer is de afgesproken levering goed genoeg?',
  delivery_constraints: 'Welke voorwaarden en beperkingen gelden voor levering?', support_plan: 'Hoe regel je ondersteuning?', transition_plan: 'Hoe help je betrokkenen bij overgang of beëindiging?', retirement_on: 'Datum voor geplande of gerapporteerde beëindiging',
  value_creation_logic: 'Hoe creëer je waarde?', value_delivery_logic: 'Hoe komt die waarde bij de betrokkenen?', value_capture_logic: 'Hoe blijft dit model financieel of maatschappelijk houdbaar?',
  customer_relationships: 'Welke relatie onderhoud je met klanten en gebruikers?', key_activities: 'Welke activiteiten zijn onmisbaar?', key_resources: 'Welke middelen zijn onmisbaar?', key_partners: 'Welke partners zijn nodig?', channels: 'Via welke kanalen lever je de waarde?',
  cost_structure: 'Welke kosten ontstaan, en waardoor?', revenue_or_funding_streams: 'Welke inkomsten of financiering houden het model in stand?', platform_sides: 'Welke groepen verbindt het platform?', network_effects: 'Hoe zou deelname van de ene groep de andere beïnvloeden?',
  cross_subsidisation: 'Welke activiteit of groep financiert een andere, en onder welke voorwaarden?', marketplace_mechanics: 'Hoe werken matching en uitwisseling op de marktplaats?', partner_incentives: 'Waarom zouden partners willen meewerken?', transaction_structure: 'Hoe is de uitwisseling afgesproken?',
  resource_flows: 'Hoe bewegen middelen tussen partijen?', information_flows: 'Welke informatie delen partijen, en waarom?', money_flows: 'Hoe zou geld of financiering tussen partijen bewegen?', risk_allocation: 'Wie draagt welke risico’s volgens de afspraken?', business_model_dependencies: 'Waarvan is dit model afhankelijk?',
  transaction_parties: 'Welke partijen zijn bij de uitwisseling betrokken?', delivery_responsibility: 'Wie is verantwoordelijk voor de levering?', funding_conditions: 'Onder welke voorwaarden is de financiering beschikbaar?', dependency_fallback: 'Wat doe je als een afhankelijkheid wegvalt?', exchange_flows: 'Afzonderlijke uitwisselingen',
  stakeholder_group: 'Welke groep mensen kan hierdoor worden geraakt?', venture_relationship: 'Hoe hangt deze groep samen met je activiteiten of besluiten?', possible_effect: 'Wat kan er voor deze groep veranderen of misgaan?', uncertainty_and_gaps: 'Wat weet je nog niet, en wie ontbreekt mogelijk?', input_needed: 'Welke ervaringen of perspectieven heb je nodig?', participation_method: 'Hoe kan deze groep veilig en toegankelijk meedenken?', accessibility_and_safety: 'Welke aanpassingen of waarborgen zijn nodig?', groups_not_yet_heard: 'Welke groepen zijn nog niet gehoord?', engagement_method: 'Hoe is input uitgenodigd of ontvangen?', limitations_and_absence: 'Welke beperkingen, ontbrekende reacties of verschillen spelen mee?', response_to_input: 'Hoe wordt met de ontvangen input omgegaan?', reported_input: 'Wat is op groepsniveau gerapporteerd?', accountable_role: 'Welke rol is verantwoordelijk voor de opvolging?', follow_up_action: 'Welke vervolgstap is gepland?', follow_up_due_on: 'Uiterste datum voor de geplande vervolgstap', review_question: 'Welke vraag moet bij de volgende beoordeling worden beantwoord?', engagement_on: 'Datum van de gerapporteerde input', follow_up_on: 'Datum van de gerapporteerde opvolging',
  counterparty_context: 'Welke organisatie of welk type instelling betreft dit? Gebruik geen persoonsprofielen.', counterparty_role: 'Welke rol heeft de externe partij?', venture_objective: 'Welk doel van de venture ondersteunt deze relatie?', relationship_scope: 'Wat valt wel en niet onder deze samenwerking?', venture_contribution: 'Wat brengt jouw venture in?', counterparty_contribution: 'Wat verwacht je van de externe partij?', complementary_capabilities: 'Welke aanvullende kennis of mogelijkheden zijn relevant?', shared_assets_and_knowledge: 'Welke middelen of kennis worden mogelijk gedeeld?', decision_rights: 'Wie mag volgens de gerapporteerde afspraken welke besluiten nemen?', review_and_escalation: 'Hoe worden knelpunten besproken of geëscaleerd?', arrangement_scope: 'Waarover gaan de gerapporteerde afspraken?', responsibilities: 'Wie neemt welke verantwoordelijkheid op zich?', commitments_and_conditions: 'Welke inzet of voorwaarden zijn gemeld?', information_and_ip_boundaries: 'Welke informatie- of intellectuele-eigendomsgrenzen zijn relevant?', access_and_authority_limits: 'Welke toegang of bevoegdheid is wel of niet verleend?', agreement_observation: 'Wat is over de regeling gerapporteerd? Plak geen contracttekst.', agreement_until: 'Eind- of herbeoordelingsdatum van de regeling', dependency_and_alternatives: 'Welke afhankelijkheid ontstaat, en welke alternatieven zijn er?', alternative_if_no_agreement: 'Als er geen overeenkomst komt, wat is dan je beste alternatief?', criticality_and_exit_constraints: 'Wat kan vertrek lastig of ontwrichtend maken?', possible_adverse_impacts: 'Welke nadelige gevolgen voor mensen of omgeving kunnen samenhangen met de relatie?', safeguards_and_response: 'Welke voorzorgsmaatregelen of reacties zijn gepland?', knowledge_gaps_and_uncertainty: 'Wat is onbekend of nog niet onderbouwd?', outcome_intent: 'Wat zou een bruikbare uitkomst zijn?', milestones_and_deliverables: 'Welke resultaten of momenten zijn gepland?', performance_observation: 'Wat is daadwerkelijk waargenomen over de samenwerking?', change_or_exit_triggers: 'Wat zou herziening, pauzeren of stoppen uitlokken?', transition_and_offboarding: 'Wat vraagt een ordelijke overgang of beëindiging?', ended_on: 'Datum van de gerapporteerde beëindiging', agreement_on: 'Datum van de gerapporteerde regeling', relationship_state: 'Gerapporteerde status van de relatie', relationship_type: 'Type externe relatie', agreement_status: 'Gerapporteerde status van de regeling', scope_and_objective_evidence_links: 'Bronnen voor doel en afbakening', contributions_and_governance_evidence_links: 'Bronnen voor bijdragen en besluitvorming', arrangements_and_boundaries_evidence_links: 'Bronnen voor gerapporteerde afspraken en grenzen', dependence_and_responsible_conduct_evidence_links: 'Bronnen voor afhankelijkheden en mogelijke gevolgen', review_and_transition_evidence_links: 'Bronnen voor herbeoordeling en overgang',
}
Object.assign(NL_FIELDS, {
  scope_and_objective_state: 'Toestand doel en afbakening', scope_and_objective_observation: 'Gerapporteerde waarneming over doel en afbakening', scope_and_objective_on: 'Datum van deze waarneming',
  contributions_and_governance_state: 'Toestand bijdragen en besluitvorming', contributions_and_governance_observation: 'Gerapporteerde waarneming over bijdragen en besluitvorming', contributions_and_governance_on: 'Datum van deze waarneming',
  arrangements_and_boundaries_state: 'Toestand afspraken en grenzen', arrangements_and_boundaries_observation: 'Gerapporteerde waarneming over afspraken en grenzen', arrangements_and_boundaries_on: 'Datum van deze waarneming',
  dependence_and_responsible_conduct_state: 'Toestand afhankelijkheden en mogelijke gevolgen', dependence_and_responsible_conduct_observation: 'Gerapporteerde waarneming over afhankelijkheden en mogelijke gevolgen', dependence_and_responsible_conduct_on: 'Datum van deze waarneming',
  review_and_transition_state: 'Toestand herbeoordeling en overgang', review_and_transition_observation: 'Gerapporteerde waarneming over herbeoordeling en overgang', reviewed_on: 'Datum van herbeoordeling of overgang',
  observed_on: 'Datum van de gerapporteerde relatiestatus', review_on: 'Datum voor herbeoordeling', follow_up_due_on: 'Uiterste datum voor opvolging',
  agreement_on: 'Datum van de gerapporteerde regeling', agreement_until: 'Eind- of herbeoordelingsdatum van de regeling', ended_on: 'Datum van gerapporteerde beëindiging',
  scope_and_objective_evidence_links: 'Bronnen voor doel en afbakening',
  contributions_and_governance_evidence_links: 'Bronnen voor bijdragen en besluitvorming',
  arrangements_and_boundaries_evidence_links: 'Bronnen voor gerapporteerde afspraken en grenzen',
  dependence_and_responsible_conduct_evidence_links: 'Bronnen voor afhankelijkheden en mogelijke gevolgen',
  review_and_transition_evidence_links: 'Bronnen voor herbeoordeling en overgang',
})
const NL_SECTIONS = {
  benefit_and_comparison: 'Voordeel en vergelijking', assets_and_ability: 'Middelen en het vermogen om ze te benutten', advantage_mechanisms: 'Hoe het voordeel zou kunnen ontstaan', durability_and_dependencies: 'Houdbaarheid en afhankelijkheden', actions_and_observations: 'Voorgestelde acties en waarnemingen',
  intent_and_scope: 'Bedoeling en afbakening', strategic_direction: 'Richting en organisatiekeuzes', priorities_and_dependencies: 'Prioriteiten en afhankelijkheden', options_and_selection: 'Opties en expliciete keuze', conditions_and_observations: 'Beslisvoorwaarden en waarnemingen',
  environment_scope: 'Gebied, rechtsgebied en tijdshorizon', political_and_social: 'Politieke en maatschappelijke ontwikkelingen', economy_and_infrastructure: 'Economie, arbeid en infrastructuur', technology_nature_and_rules: 'Technologie, omgeving en regels', drivers_and_warning_signals: 'Mogelijke veranderingen, signalen en waarnemingen',
  alternatives_and_scope: 'Alternatieven en afbakening', ecosystem_and_groups: 'Aanvullende partijen en groepen', competitor_context: 'Aanbod vergelijken op onderbouwde criteria', structural_conditions: 'Toegang, afhankelijkheden en invloed', responses_and_observations: 'Mogelijke reacties, waarnemingen en herbeoordeling',
  market_scope: 'Markt, categorie en afbakening', size_and_estimates: 'Omvang, bereik en schattingen', demand_patterns: 'Vraag en gedragspatronen', access_and_category: 'Toegang en gewoonten in de markt', observations_and_opportunities: 'Waarnemingen, kansen en herbeoordeling',
  starting_point: 'Begin bij de situatie en de betrokkenen', causes_and_consequences: 'Oorzaken, symptomen en gevolgen',
  alternatives_and_change: 'Huidige alternatieven en mogelijke verandering', timing: 'Timing en urgentie', observations: 'Waarnemingen, aannames en herbeoordeling',
  roles_and_funding: 'Wie beslist, betaalt en over het budget gaat', needs_and_context: 'Hun werk, behoeften en omstandigheden',
  decision_and_access: 'Keuze, gebruik en toegankelijkheid', priority_and_observations: 'Prioriteit, waarnemingen en herbeoordeling',
  benefits_and_outcomes: 'Verwachte voordelen en uitkomsten', positioning_and_alternatives: 'Plek in de markt en alternatieven',
  promise_and_proof: 'Beloften, uitspraken en onderbouwing', tests_and_observations: 'Toetsen, waarnemingen en herbeoordeling',
  offering_shapes: 'Wat je aanbiedt', packages_and_outputs: 'Pakketten, varianten en concrete levering', delivery_and_support: 'Levering, afspraken en ondersteuning',
  access_and_guidance: 'Toegang, talen en uitleg', lifecycle_and_observations: 'Levensfase, wijzigingen en waarnemingen',
  value_architecture: 'Waarde creëren, leveren en behouden', operations_and_relationships: 'Activiteiten, middelen en relaties', funding_and_capture: 'Kosten, inkomsten en financiering', exchanges_and_platforms: 'Partijen, uitwisselingen en platforms', dependencies_and_observations: 'Risico’s, afhankelijkheden en waarnemingen',
  group_and_effect: 'Wie kan worden geraakt?', participation_plan: 'Uitnodigen en ruimte geven voor input', reported_engagement: 'Gerapporteerde input', follow_up_and_review: 'Reactie en herbeoordeling',
  scope_and_objective: 'Doel en afbakening van de relatie', contributions_and_governance: 'Bijdragen en besluitvorming', arrangements_and_boundaries: 'Gerapporteerde afspraken en grenzen', dependence_and_responsible_conduct: 'Afhankelijkheden en mogelijke gevolgen', review_and_transition: 'Herbeoordeling, verandering en overgang',
  scope_and_principles: 'Doel, reikwijdte en uitgangspunten', authority_and_decisions: 'Rollen, beslisruimte en escalatie', oversight_and_accountability: 'Toezicht, verantwoording en vastlegging', decision_record: 'Een besluit beschrijven', implementation_observation: 'Waarnemingen over uitvoering', review_and_learning: 'Herbeoordeling en leren',
}
const NL_OPTIONS = { unknown: 'Nog niet vastgesteld', supports: 'Gerapporteerde steun', mixed: 'Gemengde waarnemingen', contradicts: 'Gerapporteerde tegenspraak', commercial: 'Door klanten betaalde verkoop', noncommercial: 'Subsidies, donaties of publieke financiering', planned: 'Gepland, nog niet uitgevoerd', reported: 'Gerapporteerd', not_started: 'Nog niet gestart', not_applicable: 'Niet van toepassing', running: 'In uitvoering', observed: 'Waarnemingen vastgelegd', proposed: 'Voorgesteld', selected: 'Geselecteerd', active_reported: 'Als actief gerapporteerd', paused_reported: 'Als gepauzeerd gerapporteerd', ended_reported: 'Als beëindigd gerapporteerd', not_pursued: 'Niet voortgezet', reported_in_effect: 'Als van kracht gerapporteerd', reported_changed: 'Als gewijzigd gerapporteerd', reported_ended: 'Als beëindigd gerapporteerd', strategic_alliance: 'Strategische samenwerking', public_institution: 'Overheids- of publieke instelling', research_or_education: 'Onderzoek of onderwijs', joint_delivery: 'Gezamenlijke levering', distribution: 'Distributie', funding_or_investment: 'Financiering of investering', industry_network: 'Sectornetwerk', community_or_civil_society: 'Gemeenschap of maatschappelijk initiatief', other: 'Anders' }
Object.assign(NL_FIELDS, {
  governance_purpose: 'Waarom heeft deze venture afspraken over besluitvorming nodig?', venture_scope: 'Voor welke activiteiten en grenzen gelden deze afspraken?', decision_bodies: 'Welke overleg- of besluitvormingsgroepen zijn er?', governing_roles: 'Welke rollen zijn betrokken? Gebruik rollen, geen persoonsprofielen.', governance_principles: 'Welke uitgangspunten wil je volgen?', stakeholder_interests: 'Welke belangen moeten in beeld blijven?',
  decision_domains: 'Over welke onderwerpen moeten besluiten worden genomen?', decision_rights: 'Welke beslisruimte is volgens de huidige afspraken aan rollen gekoppeld?', delegated_authority: 'Welke beslisruimte is volgens de venture gedelegeerd?', reserved_decisions: 'Welke besluiten blijven voorbehouden?', decision_criteria: 'Welke criteria helpen bij een keuze?', decision_owner: 'Welke rol bereidt de keuze voor of houdt deze bij?', consultation_path: 'Wie wordt vooraf geraadpleegd?', escalation_path: 'Waarheen gaat een onopgelost knelpunt?',
  reporting_expectations: 'Welke terugkoppeling is afgesproken?', oversight_rhythm: 'Hoe vaak is herbeoordeling gepland?', risk_and_control_review: 'Welke risico’s en controles worden besproken?', conflict_of_interest_handling: 'Hoe worden mogelijke belangenconflicten gemeld en besproken?', accountability_owner: 'Welke rol volgt de afspraken op?', recordkeeping_practice: 'Hoe worden besluiten en wijzigingen bijgehouden?',
  decision_question: 'Welke vraag moest worden beantwoord?', decision_scope: 'Wat viel binnen en buiten dit besluit?', authorized_role: 'Welke rol wordt in het verslag als beslisser genoemd?', alternatives_considered: 'Welke alternatieven zijn besproken?', decision_rationale: 'Welke redenen zijn vastgelegd?', conditions_and_assumptions: 'Welke voorwaarden en aannames golden?', decision_record: 'Wat is over het besluit gerapporteerd? Noem geen gevoelige persoonsgegevens.',
  implementation_scope: 'Welk deel van het besluit is gevolgd?', observed_effects_and_limits: 'Welke effecten en beperkingen zijn waargenomen?', implementation_observation: 'Wat is over de uitvoering waargenomen?',
  governance_review_question: 'Welke vraag moet de herbeoordeling beantwoorden?', governance_change_trigger: 'Welke verandering kan aanleiding zijn om afspraken te herzien?', governance_change_report: 'Welke wijziging is gerapporteerd?', lessons_and_learning: 'Wat is geleerd?', governance_review_owner: 'Welke rol is verantwoordelijk voor herbeoordeling?',
  decision_status: 'Gerapporteerde status van het besluit', decision_on: 'Datum van het gerapporteerde besluit', reviewed_on: 'Datum van deze governancewaarneming',
  scope_and_principles_state: 'Toestand doel en uitgangspunten', scope_and_principles_observation: 'Gerapporteerde waarneming over doel en uitgangspunten', scope_and_principles_on: 'Datum van deze waarneming', scope_and_principles_evidence_links: 'Bronnen voor doel en uitgangspunten',
  authority_and_decisions_state: 'Toestand rollen en besluitvorming', authority_and_decisions_observation: 'Gerapporteerde waarneming over rollen en besluitvorming', authority_and_decisions_on: 'Datum van deze waarneming', authority_and_decisions_evidence_links: 'Bronnen voor rollen en besluitvorming',
  oversight_and_accountability_state: 'Toestand toezicht en verantwoording', oversight_and_accountability_observation: 'Gerapporteerde waarneming over toezicht en verantwoording', oversight_and_accountability_on: 'Datum van deze waarneming', oversight_and_accountability_evidence_links: 'Bronnen voor toezicht en verantwoording',
  decision_record_state: 'Toestand besluitverslag', decision_record_observation: 'Gerapporteerde waarneming over het besluitverslag', decision_record_on: 'Datum van deze waarneming', decision_record_evidence_links: 'Bronnen voor het besluitverslag',
  implementation_observation_state: 'Toestand waarneming over uitvoering', implementation_observation_on: 'Datum van deze uitvoeringswaarneming', implementation_observation_evidence_links: 'Bronnen voor de uitvoeringswaarneming',
  review_and_learning_state: 'Toestand herbeoordeling en leren', review_and_learning_observation: 'Gerapporteerde waarneming over herbeoordeling en leren', review_and_learning_evidence_links: 'Bronnen voor herbeoordeling en leren',
  observed_on: 'Datum van de gerapporteerde waarneming', review_on: 'Geplande datum voor herbeoordeling', follow_up_due_on: 'Uiterste datum van de geplande vervolgstap', dependency_relation_ids: 'Geselecteerde componentverbindingen',
})
Object.assign(NL_OPTIONS, { disputed: 'Betwist', made_reported: 'Als genomen gerapporteerd', implemented_reported: 'Als uitgevoerd gerapporteerd', deferred_reported: 'Als uitgesteld gerapporteerd', withdrawn_reported: 'Als ingetrokken gerapporteerd', superseded_reported: 'Als vervangen gerapporteerd' })
const NL_LIFECYCLE = { unknown: 'Nog niet vastgesteld', planned: 'Gepland', pilot: 'Proeflevering', active: 'Gerapporteerd in gebruik', deprecating: 'Wordt afgebouwd', retired: 'Gerapporteerd beëindigd' }
const ISSUES = {
  ...STRATEGY_ISSUES,
  ...SIGNAL_ISSUES,
  planning_change_priority_context_incomplete: [
    'Record the reason for this priority and the capacity assumptions it depends on; no work is ranked or allocated.',
    'Leg de reden voor deze prioriteit en de bijbehorende capaciteitsaannames vast; werk wordt niet gerangschikt of verdeeld.',
  ],
  external_relationships_lifecycle_needs_evidence: ['Support reported relationship status with a dated observation and current source.', 'Onderbouw de gerapporteerde relatiestatus met een gedateerde waarneming en actuele bron.'],
  external_relationships_no_agreement_alternative_needs_review: ['Consider what the venture would do if this planned relationship does not go ahead; no option is ranked or checked for feasibility.', 'Bedenk wat de venture doet als deze geplande relatie niet doorgaat; opties worden niet gerangschikt of op haalbaarheid beoordeeld.'],
  external_relationships_lifecycle_future: ['A reported relationship status cannot be dated in the future.', 'Een gerapporteerde relatiestatus kan geen datum in de toekomst hebben.'],
  external_relationships_agreement_needs_evidence: ['Support the arrangement summary with a dated observation and current source; this does not determine legal effect.', 'Onderbouw de samenvatting van afspraken met een gedateerde waarneming en actuele bron; dit bepaalt geen juridische werking.'],
  external_relationships_agreement_future: ['A reported arrangement cannot be dated in the future.', 'Een gerapporteerde afspraak kan geen datum in de toekomst hebben.'],
  external_relationships_review_date_missing: ['Set a review date for reported relationship activity.', 'Stel een herbeoordelingsdatum vast voor gerapporteerde relatieactiviteit.'],
  external_relationships_review_due: ['The relationship review date has been reached; review the report and its sources.', 'De herbeoordelingsdatum van de relatie is bereikt; beoordeel het dossier en de bronnen.'],
  external_relationships_review_before_observation: ['The review date cannot precede a reported observation.', 'De herbeoordelingsdatum kan niet vóór een gerapporteerde waarneming liggen.'],
  external_relationships_follow_up_due: ['The planned follow-up date has passed.', 'De datum voor de geplande opvolging is verstreken.'],
  environment_jurisdiction_missing: ['Identify the relevant jurisdiction before interpreting policy, law or standards.', 'Benoem het relevante rechtsgebied voordat je beleid, recht of normen interpreteert.'],
  environment_observation_context_missing: ['Describe how the external conditions were observed and the limits.', 'Beschrijf hoe externe omstandigheden zijn waargenomen en welke beperkingen gelden.'],
  environment_driver_context_missing: ['Connect proposed warning indicators to the external changes that matter.', 'Verbind voorgestelde signalen met de relevante externe veranderingen.'],
  ...COMPARISON_ISSUES,
  alternative_context_missing: ['Describe the main alternatives, including internal solutions and doing nothing.', 'Beschrijf de belangrijkste alternatieven, inclusief interne oplossingen en niets doen.'],
  substitute_context_missing: ['Consider substitutes and indirect alternatives for the same stakeholder need.', 'Onderzoek vervangende en indirecte alternatieven voor dezelfde behoefte.'],
  structural_context_incomplete: ['Describe the relevant barriers, influence and competitive conditions.', 'Beschrijf relevante drempels, invloed en concurrentieomstandigheden.'],
  switching_context_missing: ['Describe what changing alternatives would require.', 'Beschrijf wat overstappen naar een alternatief vraagt.'],
  competition_observation_context_missing: ['Record the observation method and limitations behind these comparisons.', 'Leg de waarnemingsmethode en beperkingen achter deze vergelijkingen vast.'],
  group_context_missing: ['Explain how the relevant actors are grouped.', 'Leg uit hoe de relevante partijen zijn gegroepeerd.'],
  opportunity_comparison_context_missing: ['Explain the unmet opportunity against existing alternatives.', 'Beschrijf de onbenutte kans ten opzichte van bestaande alternatieven.'],
  competition_claims_need_evidence: ['Support comparison claims with relevant observations; labels alone are not proof.', 'Onderbouw uitspraken over de vergelijking met relevante waarnemingen; labels zijn geen bewijs.'],
  market_link_needs_review: ['Review the linked market and its customer and source conditions.', 'Beoordeel de gekoppelde markt en de toestand van doelgroepen en bronnen.'],
  market_scope_needs_review: ['Clarify the market, category and boundaries.', 'Verduidelijk de markt, categorie en afbakening.'],
  demand_context_missing: ['Describe what drives and limits demand.', 'Beschrijf wat de vraag stimuleert en beperkt.'],
  market_access_context_missing: ['Describe market access and available routes.', 'Beschrijf de toegang tot de markt en de beschikbare routes.'],
  market_observation_context_missing: ['Record the observation method and its limits.', 'Leg de waarnemingsmethode en de beperkingen vast.'],
  observed_demand_needs_evidence: ['Link relevant observations before interpreting reported demand.', 'Koppel relevante waarnemingen voordat je de gerapporteerde vraag interpreteert.'],
  market_estimate_context_missing: ['Supply shared population, region, period, unit, sources, method and assumptions.', 'Vul de gedeelde populatie, regio, periode, eenheid, bronnen, methode en aannames in.'],
  market_estimate_amounts_missing: ['Record all three comparable estimates before interpreting ratios.', 'Leg alle drie vergelijkbare schattingen vast voordat je verhoudingen interpreteert.'],
  market_estimate_hierarchy_invalid: ['The reachable market cannot exceed the serviceable market, and the serviceable market cannot exceed the total.', 'De bereikbare markt kan niet groter zijn dan de bedienbare markt, en de bedienbare markt niet groter dan het totaal.'],
  market_estimate_zero_denominator: ['A ratio with a zero denominator is not calculated.', 'Een verhouding met nul als noemer wordt niet berekend.'],
  causes_need_separation: ['Distinguish possible causes from observed symptoms.', 'Onderscheid mogelijke oorzaken van waargenomen symptomen.'],
  alternatives_not_described: ['Describe what people currently do instead.', 'Beschrijf wat mensen nu als alternatief doen.'],
  opportunity_window_elapsed: ['The stated opportunity window has ended.', 'De vastgelegde kansperiode is voorbij.'],
  opportunity_window_not_open: ['The stated opportunity window has not started.', 'De vastgelegde kansperiode is nog niet begonnen.'],
  funding_route_needs_review: ['Review the funding route and its conditions.', 'Beoordeel de financieringsroute en de voorwaarden.'],
  decision_process_not_described: ['Describe the decision process and criteria.', 'Beschrijf het beslisproces en de criteria.'],
  customer_job_not_described: ['Describe what this group wants to accomplish.', 'Beschrijf wat deze groep voor elkaar wil krijgen.'],
  pain_need_connection_missing: ['Connect the reported frustration to the underlying need.', 'Verbind de gerapporteerde frustratie met de achterliggende behoefte.'],
  gain_job_connection_missing: ['Connect the desired benefit to what people want to accomplish.', 'Verbind het gewenste voordeel met wat mensen willen bereiken.'],
  access_needs_not_described: ['Clarify accessibility needs.', 'Verduidelijk de toegankelijkheidsbehoeften.'],
  contradiction_reported: ['Contradictory observations have been reported.', 'Er zijn tegenstrijdige waarnemingen gemeld.'],
  mixed_findings: ['The reported findings are mixed.', 'De gerapporteerde bevindingen zijn gemengd.'],
  finding_not_established: ['No observation-based finding has been established.', 'Er is nog geen bevinding op basis van waarnemingen vastgelegd.'],
  review_due: ['The review date has been reached.', 'De herbeoordelingsdatum is bereikt.'],
  needs_evidence: ['Link current direct observations; source labels alone are not validation.', 'Koppel actuele directe waarnemingen; een bronlabel is geen validatie.'],
  problem_link_needs_review: ['Review the linked problem and its source conditions.', 'Beoordeel het gekoppelde probleem en de toestand van de bronnen.'],
  needs_input: ['Some core details still need an answer.', 'Enkele kerngegevens vragen nog een antwoord.'],
  benefits_not_described: ['Describe the expected benefits for this group.', 'Beschrijf de verwachte voordelen voor deze groep.'],
  pain_relief_context_missing: ['Connect the proposed relief to the stakeholder’s difficulty and intended outcome.', 'Verbind de voorgestelde verlichting met de belemmering en het gewenste resultaat van deze groep.'],
  gain_creation_context_missing: ['Explain which desired outcome the proposed benefit serves.', 'Leg uit aan welke gewenste uitkomst het voorgestelde voordeel bijdraagt.'],
  positioning_context_missing: ['Describe the category and alternatives used for this comparison.', 'Beschrijf de categorie en alternatieven voor deze vergelijking.'],
  parity_difference_need_review: ['Distinguish expected similarities from meaningful differences.', 'Onderscheid verwachte overeenkomsten van betekenisvolle verschillen.'],
  proof_not_described: ['Describe the supporting observations and their limits.', 'Beschrijf de ondersteunende waarnemingen en hun beperkingen.'],
  claim_substantiation_missing: ['Describe what substantiates each proposed claim and its limits.', 'Beschrijf wat iedere voorgestelde claim onderbouwt en welke beperkingen gelden.'],
  claims_need_evidence: ['Claims need relevant, current evidence; recording a claim does not approve its publication.', 'Claims vragen relevant, actueel bewijs; een claim vastleggen geeft geen toestemming voor publicatie.'],
  test_plan_missing: ['Describe how you will test this promise.', 'Beschrijf hoe je deze belofte gaat toetsen.'],
  test_not_observed: ['A planned or running test is not an observed outcome.', 'Een geplande of lopende toets is nog geen waargenomen uitkomst.'],
  test_finding_missing: ['Record what the completed observations support or contradict, including their limits.', 'Leg vast wat de waarnemingen ondersteunen of tegenspreken, inclusief de beperkingen.'],
  test_design_incomplete: ['Define the assumption, method, measure and decision rule before interpreting the test.', 'Beschrijf de aanname, methode, meting en beslisregel voordat je de toets interpreteert.'],
  test_result_missing: ['Record the actual result; a test plan is not a result.', 'Leg het werkelijke resultaat vast; een testplan is geen resultaat.'],
  customer_link_needs_review: ['Review the linked stakeholder group and its underlying sources and problems.', 'Beoordeel de gekoppelde doelgroep en de onderliggende bronnen en problemen.'],
  offering_shape_missing: ['Describe which forms this offering takes.', 'Beschrijf welke vormen dit aanbod heeft.'],
  offering_output_missing: ['Describe the concrete delivery, features or capabilities.', 'Beschrijf de concrete levering, functies of mogelijkheden.'],
  acceptance_criteria_missing: ['Define how the agreed delivery will be accepted.', 'Leg vast wanneer de afgesproken levering wordt geaccepteerd.'],
  delivery_conditions_missing: ['Describe delivery conditions, limits and service levels.', 'Beschrijf leveringsvoorwaarden, beperkingen en dienstverlening.'],
  support_conditions_missing: ['Describe who provides support and under what conditions.', 'Beschrijf wie ondersteuning levert en onder welke voorwaarden.'],
  warranty_guarantee_needs_review: ['Review warranty and guarantee terms; recorded text does not establish legal or operational sufficiency.', 'Beoordeel garantievoorwaarden; vastgelegde tekst bewijst geen juridische of operationele toereikendheid.'],
  documentation_missing: ['Describe the guidance people need to use the offering.', 'Beschrijf welke uitleg mensen nodig hebben om het aanbod te gebruiken.'],
  accessibility_not_described: ['Describe accessibility requirements and how they will be checked.', 'Beschrijf de toegankelijkheidseisen en hoe je die controleert.'],
  localisation_not_described: ['Describe relevant languages and local adaptations.', 'Beschrijf relevante talen en lokale aanpassingen.'],
  roadmap_release_needs_review: ['Review the roadmap against the intended release; a plan is not a delivered result.', 'Beoordeel de planning tegenover de beoogde versie; een plan is geen geleverde uitkomst.'],
  lifecycle_stage_unknown: ['Record the current reported stage of this offering.', 'Leg de huidige gerapporteerde levensfase van dit aanbod vast.'],
  transition_plan_missing: ['Describe how affected people transition or receive continued support.', 'Beschrijf hoe betrokkenen overstappen of verdere ondersteuning krijgen.'],
  retirement_date_missing: ['Record the planned or reported retirement date.', 'Leg de geplande of gerapporteerde beëindigingsdatum vast.'],
  retirement_date_due: ['The recorded retirement date has been reached; review the actual transition. Nothing is retired automatically.', 'De vastgelegde beëindigingsdatum is bereikt; beoordeel de daadwerkelijke overgang. Er wordt niets automatisch beëindigd.'],
  retirement_date_future: ['The recorded retirement date is still in the future.', 'De vastgelegde beëindigingsdatum ligt nog in de toekomst.'],
  versioning_missing: ['Record the release version and how changes are tracked.', 'Leg de leveringsversie vast en hoe je wijzigingen bijhoudt.'],
  value_link_needs_review: ['Review the linked promise and its underlying stakeholder, problem and source conditions.', 'Beoordeel de gekoppelde belofte en de onderliggende doelgroep, problemen en bronnen.'],
  delivery_responsibility_missing: ['Identify who is responsible for delivery.', 'Benoem wie verantwoordelijk is voor de levering.'],
  operating_inputs_missing: ['Describe the key activities and resources this model requires.', 'Beschrijf de belangrijkste activiteiten en middelen die dit model vraagt.'],
  funding_conditions_missing: ['Describe the conditions of the funding route.', 'Beschrijf de voorwaarden van de financieringsroute.'],
  transaction_parties_missing: ['Identify the parties involved in the exchange.', 'Benoem de partijen die bij de uitwisseling betrokken zijn.'],
  transaction_structure_missing: ['Describe how the exchange is arranged.', 'Beschrijf hoe de uitwisseling is geregeld.'],
  partner_incentives_missing: ['Explain why the declared partners would participate.', 'Leg uit waarom de genoemde partners zouden meewerken.'],
  platform_context_incomplete: ['Describe the platform’s groups and how their exchanges work.', 'Beschrijf de groepen van het platform en hoe hun uitwisseling werkt.'],
  network_effect_context_missing: ['Explain which groups and exchanges the expected participation effect concerns.', 'Leg uit op welke groepen en uitwisselingen het verwachte deelname-effect betrekking heeft.'],
  network_effects_need_evidence: ['Expected participation effects need relevant observations, not just a claim.', 'Verwachte deelname-effecten vragen relevante waarnemingen, niet alleen een bewering.'],
  cross_subsidy_context_missing: ['Explain the funding source and conditions of the stated subsidy between activities or groups.', 'Licht de financieringsbron en voorwaarden van de genoemde subsidie tussen activiteiten of groepen toe.'],
  risk_allocation_missing: ['Describe the stated risk responsibilities and their limits.', 'Beschrijf de genoemde risicoverantwoordelijkheden en hun beperkingen.'],
  dependency_fallback_missing: ['Describe what happens if a critical dependency fails.', 'Beschrijf wat er gebeurt als een belangrijke afhankelijkheid wegvalt.'],
  offering_link_needs_review: ['Review the linked offering and its underlying promise, stakeholder, problem and sources.', 'Beoordeel het gekoppelde aanbod en de onderliggende belofte, doelgroep, problemen en bronnen.'],
  offering_lifecycle_needs_review: ['A linked offering is being phased out or reported retired; review the consequences for this model.', 'Gekoppeld aanbod wordt afgebouwd of is als beëindigd gerapporteerd; beoordeel de gevolgen voor dit model.'],
  flow_kind_unknown: ['Record what the exchange concerns.', 'Leg vast wat de uitwisseling betreft.'],
  flow_party_missing: ['Record the sender and recipient.', 'Leg de afzender en ontvanger vast.'],
  flow_description_missing: ['Describe what is being exchanged.', 'Beschrijf wat wordt uitgewisseld.'],
  flow_condition_missing: ['Describe the conditions of the exchange.', 'Beschrijf de voorwaarden van de uitwisseling.'],
  flow_risk_owner_missing: ['Identify who carries the stated risk of the exchange.', 'Benoem wie het genoemde risico van de uitwisseling draagt.'],
  flow_same_party_needs_review: ['The sender and recipient have the same recorded name; review this exchange.', 'Afzender en ontvanger hebben dezelfde vastgelegde naam; beoordeel deze uitwisseling.'],
  stakeholders_engagement_needs_evidence: ['Add current sources for the reported input.', 'Voeg actuele bronnen toe voor de gerapporteerde input.'],
  stakeholders_engagement_not_reported: ['A planned approach is not a report that engagement happened.', 'Een aanpak op papier is geen melding dat er contact is geweest.'],
  stakeholders_engagement_limits_missing: ['Record what remains unknown, absent or disputed.', 'Leg vast wat onbekend, afwezig of betwist blijft.'],
  stakeholders_follow_up_needs_evidence: ['Add current sources for this reported follow-up.', 'Voeg actuele bronnen toe voor deze gerapporteerde opvolging.'],
  stakeholders_review_date_missing: ['Set a date to revisit this stakeholder account.', 'Plan een datum om deze beschrijving opnieuw te beoordelen.'],
  stakeholders_review_due: ['Review this stakeholder account.', 'Beoordeel deze beschrijving opnieuw.'],
  stakeholders_review_before_observation: ['The review date cannot precede reported input or observations.', 'De beoordelingsdatum kan niet vóór gerapporteerde input of waarnemingen liggen.'],
  stakeholders_group_and_effect_needs_evidence: ['Add current sources for this reported observation.', 'Voeg actuele bronnen toe voor deze gerapporteerde waarneming.'],
  stakeholders_participation_plan_needs_evidence: ['Add current sources for this reported observation.', 'Voeg actuele bronnen toe voor deze gerapporteerde waarneming.'],
  stakeholders_reported_engagement_needs_evidence: ['Add current sources for this reported observation.', 'Voeg actuele bronnen toe voor deze gerapporteerde waarneming.'],
  stakeholders_follow_up_and_review_needs_evidence: ['Add current sources for this reported observation.', 'Voeg actuele bronnen toe voor deze gerapporteerde waarneming.'],
}
for (const [area, label] of Object.entries({
  scope_and_objective: 'scope and purpose', contributions_and_governance: 'contributions and governance',
  arrangements_and_boundaries: 'reported arrangements and boundaries',
  dependence_and_responsible_conduct: 'dependencies and possible effects', review_and_transition: 'review and transition',
})) {
  ISSUES[`external_relationships_${area}_needs_evidence`] = [
    `Support ${label} with a current source before treating it as reported.`,
    `Onderbouw ${label === 'scope and purpose' ? 'doel en afbakening' : label === 'contributions and governance' ? 'bijdragen en besluitvorming' : label === 'reported arrangements and boundaries' ? 'gerapporteerde afspraken en grenzen' : label === 'dependencies and possible effects' ? 'afhankelijkheden en mogelijke gevolgen' : 'herbeoordeling en overgang'} met een actuele bron voordat je dit als gerapporteerd beschouwt.`,
  ]
  ISSUES[`external_relationships_${area}_not_applicable_needs_reason`] = [
    `Explain why ${label} does not apply to this relationship.`,
    `Leg uit waarom ${area === 'scope_and_objective' ? 'doel en afbakening' : area === 'contributions_and_governance' ? 'bijdragen en besluitvorming' : area === 'arrangements_and_boundaries' ? 'afspraken en grenzen' : area === 'dependence_and_responsible_conduct' ? 'afhankelijkheden en mogelijke gevolgen' : 'herbeoordeling en overgang'} niet van toepassing is op deze relatie.`,
  ]
}
const GOVERNANCE_AREA_LABELS = {
  scope_and_principles: ['scope and guiding principles', 'doel en uitgangspunten'],
  authority_and_decisions: ['decision roles and escalation', 'rollen en besluitvorming'],
  oversight_and_accountability: ['oversight and accountability', 'toezicht en verantwoording'],
  decision_record: ['the decision record', 'het besluitverslag'],
  implementation_observation: ['implementation observation', 'de uitvoeringswaarneming'],
  review_and_learning: ['review and learning', 'herbeoordeling en leren'],
}
for (const [area, [english, dutch]] of Object.entries(GOVERNANCE_AREA_LABELS)) {
  ISSUES[`governance_decisions_${area}_needs_evidence`] = [`Add a current source for ${english}.`, `Voeg een actuele bron toe voor ${dutch}.`]
  ISSUES[`governance_decisions_${area}_not_applicable_needs_reason`] = [`Explain why ${english} does not apply.`, `Leg uit waarom ${dutch} niet van toepassing is.`]
  ISSUES[`governance_decisions_${area}_future`] = ['A reported governance observation cannot be dated in the future.', 'Een gerapporteerde governancewaarneming kan geen datum in de toekomst hebben.']
}
Object.assign(ISSUES, {
  governance_decisions_decision_record_needs_evidence: ['Add a current source for this reported decision.', 'Voeg een actuele bron toe voor dit gerapporteerde besluit.'],
  governance_decisions_decision_future: ['A reported decision cannot be dated in the future.', 'Een gerapporteerd besluit kan geen datum in de toekomst hebben.'],
  governance_decisions_implementation_observation_needs_evidence: ['Add a separate current source for this implementation observation.', 'Voeg een afzonderlijke actuele bron toe voor deze uitvoeringswaarneming.'],
  governance_decisions_implementation_without_reported_decision: ['Record the decision separately before describing its implementation.', 'Leg eerst het besluit afzonderlijk vast voordat je de uitvoering beschrijft.'],
  governance_decisions_implementation_future: ['An implementation observation cannot be dated in the future.', 'Een uitvoeringswaarneming kan geen datum in de toekomst hebben.'],
  governance_decisions_implementation_observation_missing: ['A reported implementation needs a separate dated observation.', 'Een gerapporteerde uitvoering vraagt een afzonderlijke, gedateerde waarneming.'],
  governance_decisions_review_date_missing: ['Set a date to review the reported governance account.', 'Plan een datum om het governancedossier opnieuw te beoordelen.'],
  governance_decisions_review_due: ['The governance review date has arrived; review the report and sources.', 'De herbeoordelingsdatum is bereikt; beoordeel het dossier en de bronnen.'],
  governance_decisions_review_before_observation: ['The review date cannot precede a reported governance observation.', 'De herbeoordelingsdatum kan niet vóór een gerapporteerde governancewaarneming liggen.'],
  governance_decisions_follow_up_due: ['The planned governance follow-up date has passed.', 'De geplande datum voor governance-opvolging is verstreken.'],
})

const COPY = {
  en: {
    advantage: 'Competitive advantage and defensibility', addAdvantage: 'Add advantage claim', sourceAdvantage: 'Sources for this advantage claim', advantageIntro: 'Examine one claimed advantage at a time. Start with who benefits and which alternative you compare with, then describe how the benefit might arise and what could undermine it.', advantageDisclaimer: 'These are declared advantages, not verified superiority or legal rights. Access to assets, data, intellectual property or regulatory permissions remains unverified. More participants or switching friction do not by themselves demonstrate a durable benefit. Proposed actions are not evidence or automatic instructions.', advantageComparison: 'Comparison details and observed differences', advantageMechanisms: 'Other possible ways the benefit could arise',
    strategy: 'Strategic choices', addStrategy: 'Add strategy account', sourceStrategy: 'Sources for this strategy account', strategyIntro: 'Work through one strategic decision at a time: its purpose, options, trade-offs and conditions for reviewing it. Choosing an option does not execute it.', strategyDisclaimer: 'These are declared choices and reported observations, not a ranking, approval or automatic decision. Options and conditions need their own sources. Review dependencies through Connections & impact.', strategyScope: 'Market, people and activity boundaries', strategyEvidenceLimit: 'This register exceeds 1,000 source references across accounts, options and conditions. Remove unnecessary links explicitly before saving; nothing has been trimmed.',
    environmentEvidenceLimit: 'This environment register exceeds 1,000 source references across accounts and signals. Repeated links count separately. Remove selected links explicitly before saving; no answers have been trimmed.',
    environment: 'External environment', addEnvironment: 'Add environment account', sourceEnvironment: 'Sources for this environment account', environmentIntro: 'Describe one external context at a time. Start with the area and time horizon, then record developments and optional watch plans. A watch plan is not an automated monitor.', environmentDisclaimer: 'These are reported conditions and possible scenarios, not verified current facts, legal advice or forecasts. Each signal needs its own observation sources; a reached review date does not mean an event occurred.',
    competition: 'Competition, alternatives and ecosystem', addCompetition: 'Add comparison context', sourceCompetition: 'Sources for alternatives and comparison claims', competitionIntro: 'Describe one comparison context at a time, starting with the stakeholder’s task and alternatives. Individual comparisons are optional and remain drafts until you add observations.', competitionDisclaimer: 'These are reported comparisons and hypotheses, not verified competitive advantage, market share or permission to make public claims. Record counts do not describe the market as a whole.', marketStatus: 'Linked market condition',
    market: 'Market, category and demand', addMarket: 'Add market', sourceMarket: 'Sources for this market and observed demand',
    marketIntro: 'Describe one market at a time. Start with its boundaries, then explore demand, access and your observations. Comparable numerical estimates are optional.',
    marketDisclaimer: 'Market totals and ratios are your declared estimates, not verified demand, actual sales, forecasts or investment advice. Observed demand needs separate sources and explicit limits.',
    problem: 'Problems and opportunities', customer: 'Customers, users and beneficiaries', value: 'Value promises and positioning', offering: 'Offering and portfolio', business_model: 'Business model and value architecture',
    stakeholders: 'People affected by the venture', stakeholderIntro: 'Consider who may be affected, what you still need to learn, and how their input can shape a decision. Start with groups; do not enter personal profiles.', stakeholderDisclaimer: 'These are founder-reported group descriptions and plans. A plan, contact list, interview or survey does not establish consent, representation, support or legitimacy. No one is contacted and no consent is recorded here.',
    external_relationships: 'External relationships', addExternalRelationship: 'Add relationship account', sourceExternalRelationship: 'Sources for this relationship account', externalRelationshipReview: 'Relationship review', relationshipStatus: 'Reported relationship status', arrangementStatus: 'Reported arrangement status', relationshipLimit: 'Plans and reports are not independent verification, proof of legal effect or evidence of mutual benefit.', externalRelationshipIntro: 'Describe one organization-to-organization or institutional relationship at a time. Start with its purpose and boundaries, then record contributions, reported arrangements, dependencies and review plans. Keep people affected in Stakeholder system and procurement or delivery cases in Supply chain.', externalRelationshipDisclaimer: 'These are venture-reported plans and observations, not verified partner commitments, legal agreements, due diligence, endorsement or permission to contact anyone. Do not paste contract text or personal profiles. There is no automatic personal-data scanner, so keep all free-text answers organization-level and non-sensitive. Planned arrangements are not active relationships; reported status requires dated sources.',
    intro: 'Work on one case at a time. Start with the situation; open more detail when it helps. Unknown answers can stay blank and partial work can be saved.',
    disclaimer: 'These are your reported observations and interpretations, not independently verified demand or permission to launch.',
    select: 'Case to work on', addProblem: 'Add problem or opportunity', addCustomer: 'Add customer group', addValue: 'Add value promise', addOffering: 'Add offering', untitled: 'Untitled case',
    repair: 'Some saved details need repair. Editing another answer keeps the original data; invalid records are not silently discarded.',
    schemaError: 'The questions for this component could not be loaded safely. Refresh the component list; your draft is unchanged.',
    limit: 'cases; maximum 50', choose: 'Not yet answered', removeTitle: 'Remove this case from the draft', remove: 'Remove selected case',
    removeHint: 'This changes your draft only until you save. Linked customer groups may require review. Existing retained history is unchanged.',
    sourceProblem: 'Problem source records', sourceCustomer: 'Customer source records', sourceValue: 'Sources for this promise and its tests', sourceOffering: 'Sources for delivery and use of this offering',
    offeringIntro: 'Describe one offering or package at a time. Fill only the formats it actually uses; other formats can stay blank. Open the other groups when you are ready.',
    otherFormats: 'Other offering formats (optional)',
    platformDetails: 'Platform-specific details (optional)', addBusinessModel: 'Add business model', sourceBusinessModel: 'Sources for this model and its exchanges',
    businessModelIntro: 'Work on one model at a time. Describe how value is created, delivered and sustained. Platform details and individual exchanges are optional; incomplete answers can be saved.',
    businessModelDisclaimer: 'These are reported arrangements and hypotheses, not verified profitability, secured funding, legal risk allocation or executed transactions. Saving does not transfer money, resources or information.',
    offeringStatus: 'Linked offering condition', exchangeReview: 'Exchanges to review', exchange: 'Exchange',
    offeringDisclaimer: 'Lifecycle stages, accessibility, warranties and guarantees are your reported plans or facts, not certification or approval. Saving does not activate, retire, delete or publish an offering.',
    valueStatus: 'Linked promise condition',
    valueDisclaimer: 'Promises, benefits and claims are your hypotheses or reported findings. Recorded proof does not independently establish customer fit, legal substantiation or permission to publish a claim.',
    customerStatus: 'Linked stakeholder group condition',
    inspectProblem: 'Review saved problem details before linking or acknowledging', problemPreviewHint: 'These are saved reports, not independently established facts. Review the context and observations before using this version.', sourceRecords: 'Linked source record IDs',
    linkedProblems: 'Problems this group experiences', linkHint: 'Link saved problems. A later change will request a new review, not silently change this customer group.',
    refreshLinks: 'Refresh saved problems', loading: 'Loading…', linkError: 'Saved problems could not be loaded. Your selections are unchanged.',
    noProblems: 'No saved problem cases are available. Save a problem first, then refresh this list.',
    acknowledge: 'I reviewed this changed problem; use this version', unavailable: 'Linked problem unavailable in the current list', removeLink: 'Remove link',
    reviewTitle: 'Your discovery review', needs_input: 'More detail needed', needs_review: 'Review needed',
    stakeholderReview: 'Stakeholder input summary', engagementReported: 'Reported engagement', engagementUnknown: 'Not yet reported', engagementPlanned: 'Planned only', stakeholderLimit: 'This summary does not establish consent, representation or support.',
    evidence: 'Source condition', next: 'Suggested next step', sourceUnlinked: 'No linked sources', sourceCurrent: 'Current linked sources — not proof of the interpretation',
    sourceOther: 'Sources require review', issues: 'Points to review', problemStatus: 'Linked problem condition',
  },
  nl: {
    advantage: 'Concurrentievoordeel en verdedigbaarheid', addAdvantage: 'Voordeelclaim toevoegen', sourceAdvantage: 'Bronnen voor deze voordeelclaim', advantageIntro: 'Onderzoek één verondersteld voordeel tegelijk. Begin met wie baat heeft en met welk alternatief je vergelijkt; beschrijf daarna hoe het voordeel kan ontstaan en wat het kan ondermijnen.', advantageDisclaimer: 'Dit zijn veronderstelde voordelen, geen geverifieerde superioriteit of juridische rechten. Toegang tot middelen, gegevens, intellectuele eigendom of vergunningen blijft onbevestigd. Meer deelnemers of overstapdrempels tonen op zichzelf geen duurzaam voordeel aan. Voorgestelde acties zijn geen bewijs of automatische opdrachten.', advantageComparison: 'Vergelijkingsdetails en waargenomen verschillen', advantageMechanisms: 'Andere mogelijke manieren waarop het voordeel ontstaat',
    strategy: 'Strategische keuzes', addStrategy: 'Strategiedossier toevoegen', sourceStrategy: 'Bronnen voor dit strategiedossier', strategyIntro: 'Werk één strategische beslissing tegelijk uit: de bedoeling, opties, afwegingen en voorwaarden voor herbeoordeling. Een optie kiezen voert die niet uit.', strategyDisclaimer: 'Dit zijn vastgelegde keuzes en gerapporteerde waarnemingen, geen ranglijst, goedkeuring of automatische beslissing. Opties en voorwaarden vragen eigen bronnen. Beoordeel afhankelijkheden via Verbindingen en gevolgen.', strategyScope: 'Afbakening van markt, betrokkenen en activiteiten', strategyEvidenceLimit: 'Dit register bevat meer dan 1.000 bronverwijzingen over dossiers, opties en voorwaarden. Verwijder overbodige koppelingen expliciet vóór opslaan; niets is ingekort.',
    environmentEvidenceLimit: 'Dit omgevingsregister bevat meer dan 1.000 bronverwijzingen over dossiers en signaleringen samen. Herhaalde koppelingen tellen apart mee. Verwijder bewust enkele koppelingen voordat je opslaat; er zijn geen antwoorden ingekort.',
    environment: 'Externe omgeving', addEnvironment: 'Omgevingsdossier toevoegen', sourceEnvironment: 'Bronnen voor dit omgevingsdossier', environmentIntro: 'Beschrijf één externe context tegelijk. Begin bij het gebied en de tijdshorizon en leg daarna ontwikkelingen en optionele volgplannen vast. Een volgplan is geen automatische bewaking.', environmentDisclaimer: 'Dit zijn gerapporteerde omstandigheden en mogelijke situaties, geen geverifieerde actuele feiten, juridisch advies of voorspellingen. Iedere signalering vraagt eigen bronnen; een bereikte herbeoordelingsdatum betekent niet dat een gebeurtenis heeft plaatsgevonden.',
    competition: 'Concurrentie, alternatieven en ecosysteem', addCompetition: 'Vergelijkingscontext toevoegen', sourceCompetition: 'Bronnen voor alternatieven en uitspraken over de vergelijking', competitionIntro: 'Beschrijf één vergelijkingscontext tegelijk. Begin bij wat de doelgroep wil bereiken en de alternatieven. Afzonderlijke vergelijkingen zijn optioneel en blijven concepten totdat je waarnemingen toevoegt.', competitionDisclaimer: 'Dit zijn gerapporteerde vergelijkingen en hypotheses, geen bewezen concurrentievoordeel, marktaandeel of toestemming voor publieke claims. Dossieraantallen beschrijven niet de markt als geheel.', marketStatus: 'Toestand van de gekoppelde markt',
    market: 'Markt, categorie en vraag', addMarket: 'Markt toevoegen', sourceMarket: 'Bronnen voor deze markt en de waargenomen vraag',
    marketIntro: 'Beschrijf één markt tegelijk. Begin bij de afbakening en werk daarna aan vraag, toegang en waarnemingen. Vergelijkbare cijfermatige schattingen zijn optioneel.',
    marketDisclaimer: 'Markttotalen en verhoudingen zijn jouw opgegeven schattingen, geen bewezen vraag, daadwerkelijke verkoop, prognose of beleggingsadvies. Waargenomen vraag vraagt afzonderlijke bronnen en expliciete beperkingen.',
    problem: 'Problemen en kansen', customer: 'Klanten, gebruikers en begunstigden', value: 'Waardebeloften en positionering', offering: 'Aanbod en portfolio', business_model: 'Bedrijfsmodel en waardestructuur',
    stakeholders: 'Mensen en groepen die door de venture kunnen worden geraakt', stakeholderIntro: 'Breng in beeld wie mogelijk wordt geraakt, wat je nog moet begrijpen en hoe input een besluit kan beïnvloeden. Begin met groepen; leg geen persoonlijke profielen vast.', stakeholderDisclaimer: 'Dit zijn beschrijvingen en plannen van de initiatiefnemer. Een plan, contactenlijst, interview of enquête bewijst geen toestemming, representativiteit, steun of legitimiteit. Er wordt niemand benaderd en hier wordt geen toestemming vastgelegd.',
    external_relationships: 'Externe relaties', addExternalRelationship: 'Relatiedossier toevoegen', sourceExternalRelationship: 'Bronnen voor deze relatie', externalRelationshipReview: 'Relatiebeoordeling', relationshipStatus: 'Gerapporteerde relatiestatus', arrangementStatus: 'Gerapporteerde status van afspraken', relationshipLimit: 'Plannen en meldingen zijn geen onafhankelijke verificatie, bewijs van juridische werking of bewijs van wederzijds voordeel.', externalRelationshipIntro: 'Beschrijf één relatie tussen organisaties of instellingen tegelijk. Begin bij doel en grenzen en leg daarna bijdragen, gerapporteerde afspraken, afhankelijkheden en herbeoordeling vast. Mensen die geraakt kunnen worden horen bij Betrokkenen; inkoop- en leveringsdossiers bij Toeleveringsketen.', externalRelationshipDisclaimer: 'Dit zijn door de venture opgegeven plannen en waarnemingen, geen geverifieerde partnerverplichtingen, juridische overeenkomsten, due diligence, steunbetuiging of toestemming om contact op te nemen. Plak geen contracttekst of persoonlijke profielen. Er is geen automatische scanner voor persoonsgegevens; houd vrije antwoorden daarom op organisatieniveau en niet-vertrouwelijk. Geplande afspraken zijn geen actieve relatie; een gerapporteerde status vraagt gedateerde bronnen.',
    intro: 'Werk aan één dossier tegelijk. Begin bij de situatie en open meer details wanneer dat helpt. Onbekende antwoorden mogen leeg blijven; tussentijds opslaan kan.',
    disclaimer: 'Dit zijn je eigen waarnemingen en interpretaties, geen onafhankelijk vastgestelde vraag of toestemming om te lanceren.',
    select: 'Dossier om aan te werken', addProblem: 'Probleem of kans toevoegen', addCustomer: 'Klantgroep toevoegen', addValue: 'Waardebelofte toevoegen', addOffering: 'Aanbod toevoegen', untitled: 'Dossier zonder naam',
    repair: 'Sommige opgeslagen details vragen herstel. Een ander antwoord wijzigen bewaart de oorspronkelijke gegevens; ongeldige dossiers worden niet stilzwijgend weggegooid.',
    schemaError: 'De vragen voor deze component konden niet veilig worden geladen. Vernieuw de componentenlijst; je concept is ongewijzigd.',
    limit: 'dossiers; maximaal 50', choose: 'Nog niet beantwoord', removeTitle: 'Dit dossier uit het concept verwijderen', remove: 'Geselecteerd dossier verwijderen',
    removeHint: 'Dit verandert alleen je concept totdat je opslaat. Gekoppelde klantgroepen kunnen herbeoordeling vragen. Bestaande bewaarde geschiedenis verandert niet.',
    sourceProblem: 'Bronnen voor het probleem', sourceCustomer: 'Bronnen voor de klantgroep', sourceValue: 'Bronnen voor deze belofte en de toetsing', sourceOffering: 'Bronnen voor levering en gebruik van dit aanbod',
    offeringIntro: 'Beschrijf één aanbod of pakket tegelijk. Vul alleen de vormen in die het daadwerkelijk heeft; andere vormen mogen leeg blijven. Open de overige groepen wanneer je eraan toe bent.',
    otherFormats: 'Andere aanbodvormen (optioneel)',
    platformDetails: 'Platformspecifieke details (optioneel)', addBusinessModel: 'Bedrijfsmodel toevoegen', sourceBusinessModel: 'Bronnen voor dit model en de uitwisselingen',
    businessModelIntro: 'Werk aan één model tegelijk. Beschrijf hoe waarde wordt gecreëerd, geleverd en in stand gehouden. Platformdetails en afzonderlijke uitwisselingen zijn optioneel; tussentijdse antwoorden kun je opslaan.',
    businessModelDisclaimer: 'Dit zijn gerapporteerde afspraken en hypotheses, geen bewezen winstgevendheid, verzekerde financiering, juridische risicoverdeling of uitgevoerde transacties. Opslaan verplaatst geen geld, middelen of informatie.',
    offeringStatus: 'Toestand van het gekoppelde aanbod', exchangeReview: 'Uitwisselingen om te beoordelen', exchange: 'Uitwisseling',
    offeringDisclaimer: 'Levensfasen, toegankelijkheid en garanties zijn jouw gerapporteerde plannen of feiten, geen certificering of goedkeuring. Opslaan activeert, beëindigt, verwijdert of publiceert geen aanbod.',
    valueStatus: 'Toestand van de gekoppelde belofte',
    valueDisclaimer: 'Beloften, voordelen en claims zijn jouw hypotheses of gerapporteerde bevindingen. Vastgelegde onderbouwing bewijst niet onafhankelijk de aansluiting bij de doelgroep, juridische toelaatbaarheid of toestemming om een claim te publiceren.',
    customerStatus: 'Toestand van de gekoppelde doelgroep',
    inspectProblem: 'Opgeslagen probleemdetails beoordelen vóór koppelen of bevestigen', problemPreviewHint: 'Dit zijn opgeslagen meldingen, geen onafhankelijk vastgestelde feiten. Beoordeel de context en waarnemingen voordat je deze versie gebruikt.', sourceRecords: 'Nummers van gekoppelde brondossiers',
    linkedProblems: 'Problemen die deze groep ervaart', linkHint: 'Koppel opgeslagen problemen. Een latere wijziging vraagt om herbeoordeling en verandert deze klantgroep niet stilzwijgend.',
    refreshLinks: 'Opgeslagen problemen vernieuwen', loading: 'Laden…', linkError: 'Opgeslagen problemen konden niet worden geladen. Je keuzes zijn behouden.',
    noProblems: 'Er zijn nog geen opgeslagen probleemdossiers beschikbaar. Sla eerst een probleem op en vernieuw daarna deze lijst.',
    acknowledge: 'Ik heb dit gewijzigde probleem beoordeeld; gebruik deze versie', unavailable: 'Gekoppeld probleem ontbreekt in de huidige lijst', removeLink: 'Koppeling verwijderen',
    reviewTitle: 'Beoordeel je inzicht', needs_input: 'Meer informatie nodig', needs_review: 'Herbeoordeling nodig',
    stakeholderReview: 'Samenvatting van input van betrokken groepen', engagementReported: 'Gerapporteerde input', engagementUnknown: 'Nog niet gerapporteerd', engagementPlanned: 'Alleen gepland', stakeholderLimit: 'Deze samenvatting stelt geen toestemming, representativiteit of steun vast.',
    evidence: 'Toestand van de bronnen', next: 'Voorgestelde volgende stap', sourceUnlinked: 'Geen bronnen gekoppeld', sourceCurrent: 'Actuele gekoppelde bronnen — geen bewijs voor de interpretatie',
    sourceOther: 'Bronnen vragen herbeoordeling', issues: 'Aandachtspunten', problemStatus: 'Toestand van het gekoppelde probleem',
  },
}

Object.assign(COPY.en, {
  governance_decisions: 'Governance and decisions', addGovernanceDecision: 'Add governance account', sourceGovernanceDecision: 'Sources for this governance account',
  governanceIntro: 'Describe roles, decision practices and review for this venture. Start with scope; record an actual decision separately from a plan, and implementation observations separately from the decision.',
  governanceDisclaimer: 'These are venture-reported arrangements and records, not legal advice or independent verification. Changepreneurship does not establish legal authority, compliance, governance effectiveness or that a decision was executed. Check formal authority and applicable law with qualified advisers. Use roles, not personal profiles.',
  governanceDecisionReview: 'Governance and decision record review', governanceStatus: 'Reported decision status', governanceLimit: 'Plans and reports do not establish legal authority, compliance, effectiveness or execution.', plannedOnly: 'Planned only', governanceNext: 'Review the declared decision roles, records, sources and next review date; no authority or action has been established.',
})
Object.assign(COPY.nl, {
  governance_decisions: 'Bestuur en besluitvorming', addGovernanceDecision: 'Governancedossier toevoegen', sourceGovernanceDecision: 'Bronnen voor dit governancedossier',
  governanceIntro: 'Beschrijf rollen, besluitvorming en herbeoordeling voor deze venture. Begin bij de reikwijdte; leg een genomen besluit los van een plan vast en beschrijf uitvoeringswaarnemingen apart.',
  governanceDisclaimer: 'Dit zijn door de venture gerapporteerde afspraken en verslagen, geen juridisch advies of onafhankelijke verificatie. Changepreneurship stelt geen juridische bevoegdheid, naleving, effectiviteit of uitvoering van besluiten vast. Laat formele bevoegdheden en toepasselijk recht beoordelen door een deskundige. Gebruik rollen, geen persoonsprofielen.',
  governanceDecisionReview: 'Beoordeling van governance en besluitverslagen', governanceStatus: 'Gerapporteerde besluitstatus', governanceLimit: 'Plannen en meldingen bewijzen geen juridische bevoegdheid, naleving, effectiviteit of uitvoering.', plannedOnly: 'Alleen gepland', governanceNext: 'Beoordeel de beschreven beslisrollen, verslagen, bronnen en herbeoordelingsdatum; bevoegdheid of uitvoering is niet vastgesteld.',
})

function Field({ field, item, onChange, locale, copy, disabled, registerType, input }) {
  if (field.kind === 'scoped_evidence_links') return <GoalSources label={locale === 'nl' ? NL_FIELDS[field.key] || field.label : field.label} links={item[field.key]} disabled={disabled} onChange={links => onChange(field.key, links)} locale={locale} />
  if (['decision_options', 'decision_conditions'].includes(field.kind)) return <StrategyDecisionEditor kind={field.kind === 'decision_options' ? 'options' : 'conditions'} value={item[field.key]} onChange={value => onChange(field.key, value)} selectedOptionId={item.selected_option_id} locale={locale} disabled={disabled} />
  if (field.kind === 'decision_selection') return <StrategyOptionSelection value={item[field.key]} options={item.decision_options} onChange={value => onChange(field.key, value)} locale={locale} disabled={disabled} />
  if (field.kind === 'component_relation_links') return <StrategyDependencyLinks input={input} context={registerType} value={item[field.key]} onChange={value => onChange(field.key, value)} locale={locale} disabled={disabled} />
  if (field.kind === 'early_warning_signals') return <EarlyWarningSignalsEditor value={item[field.key]} onChange={value => onChange(field.key, value)} locale={locale} disabled={disabled} />
  if (field.kind === 'alternative_comparisons') return <AlternativeComparisonsEditor value={item[field.key]} onChange={value => onChange(field.key, value)} locale={locale} disabled={disabled} />
  if (field.kind === 'market_estimate') return <MarketEstimateEditor value={item[field.key]} onChange={value => onChange(field.key, value)} locale={locale} disabled={disabled} />
  if (field.kind === 'exchange_flows') return <ExchangeFlowEditor value={item[field.key]} onChange={value => onChange(field.key, value)} locale={locale} disabled={disabled} />
  const label = registerType === 'competition' && field.key === 'platforms' ? locale === 'nl' ? 'Welke platforms beïnvloeden de alternatieven en het ecosysteem?' : 'Which platforms influence the alternatives and ecosystem?' : locale === 'nl' ? NL_FIELDS[field.key] || field.label : field.label
  const id = `discovery-${item.id}-${field.key}`
  const value = typeof item[field.key] === 'string' ? item[field.key] : ''
  return <label className="cp-discovery-field" htmlFor={id}><span>{label}</span>
    {field.kind === 'select' ? <select id={id} value={value} onChange={event => onChange(field.key, event.target.value)}><option value="" disabled>{copy.choose}</option>
      {field.options.map(option => <option key={option.value} value={option.value}>{locale === 'nl' ? field.key === 'funding_model' && option.value === 'mixed' ? 'Verkoop en niet-commerciële financiering' : field.key === 'lifecycle_stage' ? NL_LIFECYCLE[option.value] || option.label : NL_OPTIONS[option.value] || option.label : option.label}</option>)}
    </select> : field.kind === 'date' ? <input id={id} type="date" value={value} onChange={event => onChange(field.key, event.target.value)} />
      : <textarea id={id} rows={2} maxLength={2000} value={value} onChange={event => onChange(field.key, event.target.value)} />}
  </label>
}

const PROBLEM_STATUS_LABELS = {
  unknown: ['Not established', 'Niet vastgesteld'], supports: ['Reported support', 'Gerapporteerde steun'], mixed: ['Mixed observations', 'Gemengde waarnemingen'], contradicts: ['Reported contradiction', 'Gerapporteerde tegenspraak'],
  current: ['Current recorded sources — not proof of the interpretation', 'Actuele vastgelegde bronnen — geen bewijs voor de interpretatie'], needs_review: ['Review needed', 'Herbeoordeling nodig'],
  unlinked: ['No sources linked', 'Geen bronnen gekoppeld'], unavailable: ['Source unavailable', 'Bron niet beschikbaar'], changed: ['Source changed since review', 'Bron gewijzigd sinds beoordeling'],
  stale: ['Source is out of date', 'Bron is verouderd'], undated: ['Source dates need review', 'Brondata vragen herbeoordeling'], weak: ['Source does not establish direct support', 'Bron toont geen directe ondersteuning aan'],
  active_internally: ['Handled internally', 'Intern geregeld'], partner_provided: ['Provided by a partner', 'Geleverd door een partner'], outsourced: ['Outsourced', 'Uitbesteed'], automated: ['Automated', 'Geautomatiseerd'],
  planned: ['Planned', 'Gepland'], experimenting: ['Being tested', 'Wordt getoetst'], deliberately_deferred: ['Deliberately deferred', 'Bewust uitgesteld'], not_applicable: ['Not applicable', 'Niet van toepassing'],
}

function ProblemLinks({ options: supplied, links, onChange, disabled, copy, locale }) {
  const [options, setOptions] = useState(() => isReviewableProblemOptions(supplied) ? supplied : [])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(() => !isReviewableProblemOptions(supplied))
  const request = useRef(null)
  useEffect(() => {
    request.current?.abort(); setLoading(false)
    if (isReviewableProblemOptions(supplied)) { setOptions(supplied); setError(false) }
    else setError(true)
  }, [supplied])
  useEffect(() => () => request.current?.abort(), [])
  const refresh = async () => {
    if (disabled || loading) return
    const controller = new AbortController()
    request.current?.abort(); request.current = controller
    setLoading(true); setError(false)
    try {
      const response = await apiService.get('/v1/venture-builder/components', { signal: controller.signal })
      if (controller.signal.aborted || request.current !== controller) return
      const components = response.data?.components
      const matches = Array.isArray(components) ? components.filter(item => item?.id === 'customer_system') : []
      const inputs = matches.length === 1 && matches[0].inputs
      const registers = Array.isArray(inputs) ? inputs.filter(input => input?.key === 'customer_register') : []
      const rows = registers.length === 1 ? registers[0].problem_options : null
      if (!response.success || !isReviewableProblemOptions(rows)) setError(true)
      else setOptions(rows)
    } catch { if (!controller.signal.aborted && request.current === controller) setError(true) }
    finally { if (!controller.signal.aborted && request.current === controller) setLoading(false) }
  }
  return <section className="cp-discovery-links" data-testid="problem-links" aria-label={copy.linkedProblems}><h4>{copy.linkedProblems}</h4><p>{copy.linkHint}</p>
    <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="problem-refresh" disabled={disabled || loading} onClick={refresh}>{loading ? copy.loading : copy.refreshLinks}</button>
    {error && <p role="alert">{copy.linkError}</p>}
    {!options.length && !error && <p>{copy.noProblems}</p>}
    {options.map(option => {
      const selected = links.find(link => link.id === option.id)
      return <div key={option.id} className="cp-discovery-link" data-testid={`problem-option-${option.id}`}><label><input type="checkbox" checked={!!selected} disabled={disabled || loading || error || (!selected && links.length >= 50)} onChange={event => onChange(event.target.checked ? [...links, { id: option.id, basis: option.basis }] : links.filter(link => link.id !== option.id))} /><span>{option.title || copy.untitled}</span></label>
        <details className="cp-discovery-customer-preview" key={option.basis} data-testid={`problem-preview-${option.id}`}><summary>{copy.inspectProblem}</summary>
          <p>{copy.problemPreviewHint}</p><p>{copy.problemStatus}: {PROBLEM_STATUS_LABELS[option.status]?.[locale === 'nl' ? 1 : 0]}.</p>
          <dl>{problemPreviewFacts(option.preview).map(([key, value]) => <div key={key}><dt>{locale === 'nl' ? NL_FIELDS[key] || key.replaceAll('_', ' ') : key.replaceAll('_', ' ')}</dt><dd>{['finding', 'evidence_status', 'applicability'].includes(key) ? PROBLEM_STATUS_LABELS[value]?.[locale === 'nl' ? 1 : 0] : value}</dd></div>)}</dl>
          {!!option.preview.evidence_links.length && <p>{copy.sourceRecords}: {option.preview.evidence_links.map(link => link.id).join(', ')}</p>}
        </details>
        {selected && selected.basis !== option.basis && <button type="button" className="cp-builder-text-button" data-testid={`problem-acknowledge-${option.id}`} disabled={disabled || loading || error} onClick={() => onChange(links.map(link => link.id === option.id ? { id: option.id, basis: option.basis } : link))}>{copy.acknowledge}</button>}
      </div>
    })}
    {links.filter(link => !options.some(option => option.id === link.id)).map(link => <p key={link.id}>{copy.unavailable}: {link.id}. <button type="button" className="cp-builder-text-button" disabled={disabled} onClick={() => onChange(links.filter(item => item.id !== link.id))}>{copy.removeLink}</button></p>)}
  </section>
}

export default function VentureDiscovery({ input, value, onChange, disabled }) {
  const { locale } = useI18n()
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  const [selectedId, setSelectedId] = useState(null)
  if (!isDiscoverySchema(input)) return <p role="alert">{copy.schemaError}</p>
  const { register, rawItems, items, needsRepair, ambiguousIds, invalidLinkFields } = discoveryDraftView(value, input)
  const item = items.find(row => row.id === selectedId) || items[0]
  const update = (field, answer) => onChange(updateDiscoveryItem(register, item.id, field, answer))
  const add = () => {
    const id = secureUuid()
    const created = { id, title: '', finding: 'unknown', evidence_links: [] }
    if (input.register_type === 'customer') { created.problem_links = []; created.funding_model = 'unknown' }
    if (input.register_type === 'value') { created.customer_links = []; created.test_stage = 'unknown' }
    if (input.register_type === 'offering') { created.value_links = []; created.lifecycle_stage = 'unknown' }
    if (input.register_type === 'business_model') { created.offering_links = []; created.exchange_flows = []; created.funding_model = 'unknown' }
    if (input.register_type === 'market') { created.customer_links = []; created.market_estimate = {} }
    if (input.register_type === 'competition') { created.market_links = []; created.alternative_comparisons = [] }
    if (input.register_type === 'environment') { created.market_links = []; created.early_warning_signals = [] }
    if (input.register_type === 'strategy') { created.decision_options = []; created.decision_conditions = []; created.dependency_relation_ids = []; created.selected_option_id = '' }
    if (input.register_type === 'governance_decisions') created.dependency_relation_ids = []
    onChange({ ...register, items: [...rawItems, created] }); setSelectedId(id)
  }
  return <fieldset disabled={disabled} className="cp-discovery" data-testid={`${input.register_type}-register`}>
    <legend>{copy[input.register_type]}</legend><p>{input.register_type === 'governance_decisions' ? copy.governanceIntro : input.register_type === 'external_relationships' ? copy.externalRelationshipIntro : input.register_type === 'stakeholders' ? copy.stakeholderIntro : input.register_type === 'strategy' ? copy.strategyIntro : input.register_type === 'offering' ? copy.offeringIntro : input.register_type === 'business_model' ? copy.businessModelIntro : input.register_type === 'market' ? copy.marketIntro : input.register_type === 'competition' ? copy.competitionIntro : input.register_type === 'environment' ? copy.environmentIntro : copy.intro}</p>
    {needsRepair && <p className="cp-discovery-warning" role="alert">{copy.repair}</p>}
    {input.register_type === 'strategy' && strategyEvidenceCount(register) > 1000 && <p role="alert" data-testid="strategy-source-limit">{copy.strategyEvidenceLimit} ({strategyEvidenceCount(register)}/1000)</p>}
    {input.register_type === 'environment' && environmentEvidenceCount(register) > 1000 && <p role="alert" data-testid="environment-source-limit">{copy.environmentEvidenceLimit} ({environmentEvidenceCount(register)}/1000)</p>}
    {!!items.length && <label className="cp-discovery-field" htmlFor={`discovery-selection-${input.register_type}`}><span>{copy.select}</span><select id={`discovery-selection-${input.register_type}`} value={item.id} onChange={event => setSelectedId(event.target.value)}>{items.map((row, index) => <option value={row.id} key={row.id}>{row.title || `${copy.untitled} ${index + 1}`}</option>)}</select></label>}
    <div className="cp-discovery-add"><button type="button" className="cp-builder-button cp-builder-button-secondary" disabled={rawItems.length >= 50 || needsRepair} onClick={add}>{input.register_type === 'governance_decisions' ? copy.addGovernanceDecision : input.register_type === 'external_relationships' ? copy.addExternalRelationship : input.register_type === 'strategy' ? copy.addStrategy : input.register_type === 'problem' ? copy.addProblem : input.register_type === 'value' ? copy.addValue : input.register_type === 'offering' ? copy.addOffering : input.register_type === 'business_model' ? copy.addBusinessModel : input.register_type === 'market' ? copy.addMarket : input.register_type === 'competition' ? copy.addCompetition : input.register_type === 'environment' ? copy.addEnvironment : copy.addCustomer}</button><span>{rawItems.length} {copy.limit}</span></div>
    {item && <fieldset key={item.id} disabled={ambiguousIds.has(item.id)} className="cp-discovery-item">
      {input.sections.map((section, index) => {
        const fields = discoverySectionFields(input.register_type, section, item)
        return <details className="cp-discovery-section" key={section.key} open={index === 0 ? true : undefined}>
          <summary>{locale === 'nl' ? NL_SECTIONS[section.key] || section.label : section.label}</summary>
          <div className="cp-discovery-fields">{fields.primary.map(field => <Field key={field.key} field={field} item={item} onChange={update} locale={locale} copy={copy} disabled={disabled || ambiguousIds.has(item.id)} registerType={input.register_type} input={input} />)}</div>
          {!!fields.optional.length && <details className="cp-discovery-optional-types" data-testid={input.register_type === 'strategy' ? 'strategy-scope-details' : input.register_type === 'business_model' ? 'business-model-platform-details' : 'offering-other-formats'} open={fields.showOptional ? true : undefined}>
            <summary>{input.register_type === 'strategy' ? copy.strategyScope : input.register_type === 'business_model' ? copy.platformDetails : copy.otherFormats}</summary><div className="cp-discovery-fields">{fields.optional.map(field => <Field key={field.key} field={field} item={item} onChange={update} locale={locale} copy={copy} disabled={disabled || ambiguousIds.has(item.id)} registerType={input.register_type} input={input} />)}</div>
          </details>}
        </details>
      })}
      {input.register_type === 'customer' && <ProblemLinks key={`problems-${item.id}`} options={input.problem_options} links={item.problem_links} disabled={disabled || ambiguousIds.has(item.id) || invalidLinkFields.get(item.id)?.has('problem_links')} onChange={links => update('problem_links', links)} copy={copy} locale={locale} />}
      {input.register_type === 'value' && <ValueCustomerLinks key={`customers-${item.id}`} options={input.customer_options} links={item.customer_links} disabled={disabled || ambiguousIds.has(item.id) || invalidLinkFields.get(item.id)?.has('customer_links')} onChange={links => update('customer_links', links)} locale={locale} labels={NL_FIELDS} />}
      {input.register_type === 'market' && <ValueCustomerLinks key={`market-customers-${item.id}`} context="market" options={input.customer_options} links={item.customer_links} disabled={disabled || ambiguousIds.has(item.id) || invalidLinkFields.get(item.id)?.has('customer_links')} onChange={links => update('customer_links', links)} locale={locale} labels={NL_FIELDS} />}
      {input.register_type === 'offering' && <OfferingValueLinks key={`values-${item.id}`} options={input.value_options} links={item.value_links} disabled={disabled || ambiguousIds.has(item.id) || invalidLinkFields.get(item.id)?.has('value_links')} onChange={links => update('value_links', links)} locale={locale} labels={NL_FIELDS} />}
      {input.register_type === 'business_model' && <BusinessModelOfferingLinks key={`offerings-${item.id}`} options={input.offering_options} links={item.offering_links} disabled={disabled || ambiguousIds.has(item.id) || invalidLinkFields.get(item.id)?.has('offering_links')} onChange={links => update('offering_links', links)} locale={locale} labels={NL_FIELDS} />}
      {input.register_type === 'competition' && <CompetitionMarketLinks key={`markets-${item.id}`} options={input.market_options} links={item.market_links} disabled={disabled || ambiguousIds.has(item.id) || invalidLinkFields.get(item.id)?.has('market_links')} onChange={links => update('market_links', links)} locale={locale} labels={NL_FIELDS} />}
      {input.register_type === 'environment' && <CompetitionMarketLinks key={`environment-markets-${item.id}`} context="environment" options={input.market_options} links={item.market_links} disabled={disabled || ambiguousIds.has(item.id) || invalidLinkFields.get(item.id)?.has('market_links')} onChange={links => update('market_links', links)} locale={locale} labels={NL_FIELDS} />}
      <GoalSources key={`sources-${item.id}`} label={input.register_type === 'governance_decisions' ? copy.sourceGovernanceDecision : input.register_type === 'external_relationships' ? copy.sourceExternalRelationship : input.register_type === 'strategy' ? copy.sourceStrategy : input.register_type === 'problem' ? copy.sourceProblem : input.register_type === 'value' ? copy.sourceValue : input.register_type === 'offering' ? copy.sourceOffering : input.register_type === 'business_model' ? copy.sourceBusinessModel : input.register_type === 'market' ? copy.sourceMarket : input.register_type === 'competition' ? copy.sourceCompetition : input.register_type === 'environment' ? copy.sourceEnvironment : copy.sourceCustomer} links={item.evidence_links} disabled={disabled || invalidLinkFields.get(item.id)?.has('evidence_links')} onChange={links => update('evidence_links', links)} locale={['environment', 'strategy', 'external_relationships', 'governance_decisions'].includes(input.register_type) ? locale : undefined} />
      <p className="cp-discovery-note">{input.register_type === 'governance_decisions' ? copy.governanceDisclaimer : input.register_type === 'external_relationships' ? copy.externalRelationshipDisclaimer : input.register_type === 'stakeholders' ? copy.stakeholderDisclaimer : input.register_type === 'strategy' ? copy.strategyDisclaimer : input.register_type === 'value' ? copy.valueDisclaimer : input.register_type === 'offering' ? copy.offeringDisclaimer : input.register_type === 'business_model' ? copy.businessModelDisclaimer : input.register_type === 'market' ? copy.marketDisclaimer : input.register_type === 'competition' ? copy.competitionDisclaimer : input.register_type === 'environment' ? copy.environmentDisclaimer : copy.disclaimer}</p>
      <details className="cp-discovery-remove"><summary>{copy.removeTitle}</summary><p>{copy.removeHint}</p><button type="button" className="cp-builder-text-button" disabled={needsRepair} onClick={() => onChange({ ...register, items: rawItems.filter(row => row?.id !== item.id) })}>{copy.remove}</button></details>
    </fieldset>}
  </fieldset>
}

export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  if (!review || !Array.isArray(review.items)) return null
  return <section className="cp-discovery-review" data-testid="discovery-review"><h3>{copy.reviewTitle}</h3><p>{review.kind === 'governance_decisions' ? copy.governanceDisclaimer : review.kind === 'external_relationships' ? copy.externalRelationshipDisclaimer : copy.disclaimer}</p>
    {review.items.map(row => <details key={row.id}><summary>{row.title || copy.untitled} — {copy[row.status] || copy.needs_review}</summary>
      <p>{copy.evidence}: {row.evidence_status === 'current' ? copy.sourceCurrent : row.evidence_status === 'unlinked' ? copy.sourceUnlinked : copy.sourceOther}.</p>
      {row.stakeholder_review && <section aria-label={copy.stakeholderReview}><h4>{copy.stakeholderReview}</h4><p>{copy.engagementReported}: {row.stakeholder_review.engagement_state === 'reported' ? copy.needs_review : row.stakeholder_review.engagement_state === 'planned' ? copy.engagementPlanned : copy.engagementUnknown}</p><p>{copy.stakeholderLimit}</p></section>}
      {row.external_relationship_review && <section aria-label={copy.externalRelationshipReview} data-testid="external-relationship-review"><h4>{copy.externalRelationshipReview}</h4><p>{copy.relationshipStatus}: {NL_OPTIONS[row.external_relationship_review.relationship_state] || row.external_relationship_review.relationship_state.replaceAll('_', ' ')}</p><p>{copy.arrangementStatus}: {NL_OPTIONS[row.external_relationship_review.agreement_status] || row.external_relationship_review.agreement_status.replaceAll('_', ' ')}</p><p>{copy.relationshipLimit}</p></section>}
      {row.governance_decision_review && <section aria-label={copy.governanceDecisionReview} data-testid="governance-decision-review"><h4>{copy.governanceDecisionReview}</h4><p>{copy.governanceStatus}: {NL_OPTIONS[row.governance_decision_review.decision_status] || row.governance_decision_review.decision_status.replaceAll('_', ' ')}</p><p>{copy.governanceLimit}</p><ul>{Object.entries(row.governance_decision_review.areas || {}).map(([area, detail]) => <li key={area}>{locale === 'nl' ? NL_SECTIONS[area] : area.replaceAll('_', ' ')} — {detail.status === 'planned' ? copy.plannedOnly : copy.needs_review}</li>)}</ul></section>}
      {row.problem_status && <p>{copy.problemStatus}: {row.problem_status === 'current' ? copy.sourceCurrent : copy.sourceOther}.</p>}
      {row.customer_status && <p>{copy.customerStatus}: {row.customer_status === 'current' ? copy.sourceCurrent : copy.sourceOther}.</p>}
      {row.value_status && <p>{copy.valueStatus}: {row.value_status === 'current' ? copy.sourceCurrent : copy.sourceOther}.</p>}
      {row.offering_status && <p>{copy.offeringStatus}: {row.offering_status === 'current' ? copy.sourceCurrent : copy.sourceOther}.</p>}
      {row.market_estimate !== undefined && <MarketEstimateReview value={row.market_estimate} locale={locale} />}
      {row.market_status && <p>{copy.marketStatus}: {row.market_status === 'current' ? copy.sourceCurrent : copy.sourceOther}.</p>}
      {row.comparison_review !== undefined && <AlternativeComparisonReview value={row.comparison_review} locale={locale} />}
      {row.signal_review !== undefined && <EarlyWarningSignalReview value={row.signal_review} locale={locale} />}
      {(row.option_review !== undefined || row.condition_review !== undefined || row.dependency_review !== undefined) && <StrategyReview row={row} locale={locale} />}
      <p><strong>{copy.next}</strong>: {review.kind === 'governance_decisions' ? copy.governanceNext : localizePlanningChangeNextAction(row.next_action, row.issues, locale)}</p>
      {Array.isArray(row.issues) && row.issues.length > 0 && <ul>{row.issues.map(issue => <li key={issue}>{ISSUES[issue]?.[locale === 'nl' ? 1 : 0] || copy.needs_review}</li>)}</ul>}
      {Array.isArray(row.exchange_review) && row.exchange_review.some(flow => Array.isArray(flow?.issues) && flow.issues.length) && <section aria-label={copy.exchangeReview}><h4>{copy.exchangeReview}</h4>{row.exchange_review.map((flow, index) => Array.isArray(flow?.issues) && flow.issues.length > 0 ? <div key={`${flow.id}-${index}`}><p>{copy.exchange} {index + 1}</p><ul>{flow.issues.map((issue, issueIndex) => <li key={`${issue}-${issueIndex}`}>{ISSUES[issue]?.[locale === 'nl' ? 1 : 0] || copy.needs_review}</li>)}</ul></div> : null)}</section>}
      {Object.entries(row.field_errors || {}).map(([key, message]) => <p key={key}>{locale === 'nl' ? NL_FIELDS[key] || key.replaceAll('_', ' ') : key.replaceAll('_', ' ')}: {message}</p>)}
    </details>)}
  </section>
}
