"""Source-scoped internal knowledge for cross-border venture decisions."""

INTERNATIONAL_BUSINESS_SOURCES = {
    'trade_gov_market_selection': {
        'title': 'U.S. International Trade Administration: Selecting International Markets',
        'url': 'https://www.trade.gov/selecting-international-markets',
        'checked_on': '2026-10-13', 'access_scope': 'official_us_export_planning_guidance',
    },
    'oecd_country_risk_classification': {
        'title': 'OECD: Country Risk Classification',
        'url': 'https://www.oecd.org/en/topics/country-risk-classification.html',
        'checked_on': '2026-10-13', 'access_scope': 'official_export_credit_risk_methodology_only',
    },
    'oecd_responsible_business_due_diligence': {
        'title': 'OECD: Due diligence for responsible business conduct',
        'url': 'https://www.oecd.org/en/topics/due-diligence-for-responsible-business-conduct.html',
        'checked_on': '2026-10-13', 'access_scope': 'official_non_exhaustive_rbc_guidance',
    },
    'wto_tariff_trade_data': {
        'title': 'WTO: Tariff and trade data',
        'url': 'https://www.wto.org/english/tratop_e/tariffs_e/tariff_data_e.htm',
        'checked_on': '2026-10-13', 'access_scope': 'official_trade_data_not_transaction_specific_advice',
    },
    'eu_access2markets': {
        'title': 'European Commission: Access2Markets',
        'url': 'https://trade.ec.europa.eu/access-to-markets/en/my-trade-assistant',
        'checked_on': '2026-10-13', 'access_scope': 'eu_market_access_reference_tool_not_official_decision',
    },
    'eu_dual_use_export_controls': {
        'title': 'European Commission: Exporting dual-use items',
        'url': 'https://policy.trade.ec.europa.eu/help-exporters-and-importers/exporting-dual-use-items_en',
        'checked_on': '2026-10-13', 'access_scope': 'eu_dual_use_regulatory_reference',
    },
    'eu_sanctions_overview': {
        'title': 'European Commission: Overview of sanctions and related resources',
        'url': 'https://finance.ec.europa.eu/eu-and-world/sanctions-restrictive-measures/overview-sanctions-and-related-resources_en',
        'checked_on': '2026-10-13', 'access_scope': 'eu_restrictive_measures_reference',
    },
    'eu_sanctions_competent_authorities': {
        'title': 'European Commission: Contacts on EU sanctions',
        'url': 'https://finance.ec.europa.eu/eu-and-world/sanctions-restrictive-measures/contacts-eu-sanctions_en',
        'checked_on': '2026-10-13', 'access_scope': 'eu_national_authority_referral',
    },
}


def _entry(identity, concept, index_id, definition, application, question,
           example, components, sources):
    return {
        'knowledge_id': identity,
        'concept': concept,
        'index_ids': [index_id],
        'definition': definition,
        'formula': None,
        'formula_status': 'not_applicable',
        'formula_scope': application,
        'diagnostic_question': question,
        'venture_phase': 'market',
        'example': example,
        'prerequisites': [],
        'related_concepts': [],
        'components': components,
        'source_ids': sources,
        'content_version': 1,
    }


INTERNATIONAL_BUSINESS_CONCEPT_DETAILS = [
    _entry(
        'international_foreign_market_entry', 'Foreign market entry',
        'international_business_and_cross_cultural_management__foreign_market_entry',
        'A venture choice about whether and how to serve a market outside its current operating context, taking product fit, route to customers, local conditions, logistics and continuing service into account.',
        'Supports a structured comparison of candidate routes and unresolved questions. It does not rank countries, make a market recommendation or substitute for locally qualified advice.',
        'Which market-entry assumption, local requirement or delivery dependency could change the choice to enter, defer or use a different route?',
        'A team records a target market, service and logistics assumptions, possible local partners, after-sales responsibilities and the questions that must be checked before committing.',
        ['strategic_choices', 'market_demand', 'external_environment', 'channels_distribution', 'supply_chain'],
        ['trade_gov_market_selection', 'eu_access2markets'],
    ),
    _entry(
        'international_exporting', 'Exporting',
        'international_business_and_cross_cultural_management__exporting',
        'Supplying a good or service from one jurisdiction to a customer or intermediary in another, where destination, product, delivery and counterparty conditions can affect the transaction.',
        'Prompts review of the intended buyer, destination, delivery, service and source-of-truth checks; it does not classify a product, clear a shipment or interpret export law.',
        'What must be confirmed about the destination, product or service, delivery route, customer support and responsible specialist before this export plan is relied on?',
        'A venture distinguishes a cross-border service sale from a physical-goods shipment and records the applicable route, customer support owner and unresolved checks separately.',
        ['channels_distribution', 'sales_operations', 'supply_chain', 'legal_compliance', 'industry_modules'],
        ['trade_gov_market_selection', 'eu_access2markets'],
    ),
    _entry(
        'international_country_risk', 'Country risk',
        'international_business_and_cross_cultural_management__country_risk',
        'A broad label for exposures arising from a cross-border operating context; its meaning depends on the decision, exposure, time horizon and method used.',
        'Keeps exposure and source scope explicit. The OECD classification cited here is specifically for repayment risk in officially supported export credits and must not be treated as a general country rating or venture decision.',
        'Which concrete exposure matters to this venture, who or what is exposed, over what period, and does the cited source actually cover that question?',
        'A founder records a payment-transfer concern as a specific exposure and asks a qualified adviser to assess relevance rather than copying an export-credit category into a general market score.',
        ['external_environment', 'risk_control_audit', 'finance_capital'],
        ['oecd_country_risk_classification'],
    ),
    _entry(
        'international_global_supply_chain', 'Global supply chain',
        'international_business_and_cross_cultural_management__global_supply_chain',
        'A cross-border network of organisations and activities through which inputs, production, services or delivery contribute to an offering.',
        'Connects material upstream dependencies to resilience and responsible-business questions. OECD due-diligence guidance is a risk-based reference, not a guarantee of coverage or a jurisdiction-specific compliance test.',
        'Which upstream or downstream relationship could materially affect delivery or people and environmental outcomes, and what source and review owner would make that concern actionable?',
        'A venture maps a critical component beyond its direct supplier, records continuity and impact questions, and assigns a dated follow-up without claiming the full chain has been verified.',
        ['supply_chain', 'operations_delivery', 'risk_control_audit', 'ethics_impact_sustainability'],
        ['oecd_responsible_business_due_diligence'],
    ),
    _entry(
        'international_tariff', 'Tariff',
        'international_business_and_cross_cultural_management__tariff',
        'A customs duty applied to imported goods. The applicable rate can depend on product classification, origin, destination, trade arrangements and the date of the transaction.',
        'Explains why a product-and-route-specific source check is necessary. WTO datasets distinguish bound commitments from applied rates; neither this concept record nor an aggregate rate establishes the duty for a particular shipment.',
        'What product classification, origin, destination, preferential eligibility and effective date must an authorised source confirm before this cost assumption is used?',
        'A venture keeps a tariff assumption separate from freight and taxes, records its product code and source date, and requests confirmation before pricing a shipment.',
        ['economic_model', 'supply_chain', 'external_environment', 'legal_compliance'],
        ['wto_tariff_trade_data', 'eu_access2markets'],
    ),
    _entry(
        'international_trade_barrier', 'Trade barrier',
        'international_business_and_cross_cultural_management__trade_barrier',
        'A measure or practice that affects cross-border trade; the category and consequences depend on the measure, products or services, jurisdiction and date.',
        'Prompts a dated, product-specific source check. The European Commission barrier records cover reported barriers affecting EU exports to non-EU markets and are not a complete inventory of all trade restrictions.',
        'Which measure, affected good or service, jurisdiction and effective date are involved, and what authority or specialist can verify its current status?',
        'A founder logs an observed import-licence requirement with its official source, affected product and date, then routes its applicability to the responsible specialist.',
        ['external_environment', 'supply_chain', 'legal_compliance', 'industry_modules'],
        ['eu_access2markets'],
    ),
    _entry(
        'international_export_control', 'Export control',
        'international_business_and_cross_cultural_management__export_control',
        'A jurisdiction-specific control that can govern export, transfer, transit, brokering or technical assistance for defined items, software or technology and circumstances.',
        'Surfaces an authorised-classification and licensing review when relevant. The cited European Commission source concerns EU dual-use controls; the Brain does not classify items, identify end-use restrictions or determine licensing requirements.',
        'Could the item, software, technology, destination, end user or assistance fall within a current control, and which competent authority must assess it?',
        'A technology venture flags a planned cross-border transfer for specialist screening before access is granted, without entering technical secrets into the planning record.',
        ['external_environment', 'technology_architecture', 'ip_innovation', 'legal_compliance', 'industry_modules', 'supply_chain'],
        ['eu_dual_use_export_controls'],
    ),
    _entry(
        'international_sanction', 'Sanction',
        'international_business_and_cross_cultural_management__sanction',
        'A restrictive measure adopted by a competent public authority that can target jurisdictions, people, organisations, goods, services, financing or transactions under specific legal instruments.',
        'Requires current jurisdiction-, party-, goods- and transaction-specific verification with authoritative legal acts and competent authorities. The Brain performs no screening, interpretation, clearance or compliance decision.',
        'Which jurisdictions, counterparties, goods, services, financing and transaction steps require current screening by an authorised person before proceeding?',
        'A venture pauses a proposed cross-border transaction for an authorised, current review of the parties and transaction rather than relying on a general country label or saved result.',
        ['external_environment', 'legal_compliance', 'risk_control_audit', 'industry_modules', 'supply_chain', 'governance_decisions'],
        ['eu_sanctions_overview', 'eu_sanctions_competent_authorities'],
    ),
]
