"""Public, progressive questions for the discovery registers.

Source coverage is explicit: the original 21 problem and 28 customer topics
remain individually addressable. Compound topics have separate answer fields.
These questions describe the venture, not the private methods interpreting it.
"""
from copy import deepcopy


PROBLEM_TOPICS = (
    ('Problem statement', ('problem_statement',)),
    ('Opportunity statement', ('opportunity_statement',)),
    ('Affected population', ('affected_population',)),
    ('Problem owners', ('problem_owners',)),
    ('Root causes', ('root_causes',)), ('Symptoms', ('symptoms',)),
    ('Problem frequency', ('problem_frequency',)), ('Problem severity', ('problem_severity',)),
    ('Economic consequences', ('economic_consequences',)), ('Social consequences', ('social_consequences',)),
    ('Existing coping mechanisms', ('existing_coping_mechanisms',)), ('Current alternatives', ('current_alternatives',)),
    ('Unmet needs', ('unmet_needs',)), ('Trigger events', ('trigger_events',)),
    ('Urgency', ('urgency',)), ('Willingness to change', ('willingness_to_change',)),
    ('Barriers to resolution', ('barriers_to_resolution',)), ('Opportunity window', ('opportunity_window',)),
    ('Evidence of the problem', ('evidence_of_problem',)), ('Problem assumptions', ('problem_assumptions',)),
    ('Problem-solution fit', ('problem_solution_fit',)),
)
CUSTOMER_TOPICS = (
    ('Customer segments', ('customer_segments',)), ('Ideal customer profiles', ('ideal_customer_profiles',)),
    ('Users', ('users',)), ('Buyers', ('buyers',)), ('Decision-makers', ('decision_makers',)),
    ('Economic buyers', ('economic_buyers',)), ('Budget holders', ('budget_holders',)), ('Payers', ('payers',)),
    ('Beneficiaries', ('beneficiaries',)), ('Influencers', ('influencers',)), ('Gatekeepers', ('gatekeepers',)),
    ('Blockers', ('blockers',)), ('Referrers', ('referrers',)), ('Personas', ('personas',)),
    ('Jobs to be done', ('jobs_to_be_done',)), ('Needs, pains and gains', ('needs', 'pains', 'gains')),
    ('Behaviour patterns', ('behaviour_patterns',)), ('Customer context', ('customer_context',)),
    ('Decision criteria', ('decision_criteria',)), ('Purchase process', ('purchase_process',)),
    ('Willingness and ability to pay', ('willingness_to_pay', 'ability_to_pay')),
    ('Adoption barriers', ('adoption_barriers',)), ('Switching costs', ('switching_costs',)),
    ('Customer journey', ('customer_journey',)), ('Accessibility requirements', ('accessibility_requirements',)),
    ('Customer rights', ('customer_rights',)), ('Segment attractiveness', ('segment_attractiveness',)),
    ('Segment priority', ('segment_priority',)),
)
VALUE_TOPICS = (
    ('Target stakeholder', ('target_stakeholder',)),
    ('Stakeholder job or desired outcome', ('stakeholder_job',)),
    ('Value promise', ('value_promise',)),
    ('Functional benefits', ('functional_benefits',)), ('Economic benefits', ('economic_benefits',)),
    ('Emotional benefits', ('emotional_benefits',)), ('Social benefits', ('social_benefits',)),
    ('Impact benefits', ('impact_benefits',)), ('Pain relievers', ('pain_relievers',)),
    ('Gain creators', ('gain_creators',)), ('Differentiators', ('differentiators',)),
    ('Points of parity', ('points_of_parity',)), ('Points of difference', ('points_of_difference',)),
    ('Reason to believe', ('reason_to_believe',)), ('Supporting proof', ('supporting_proof',)),
    ('Positioning statement', ('positioning_statement',)), ('Category position', ('category_position',)),
    ('Brand promise', ('brand_promise',)), ('Claims', ('claims',)),
    ('Claim substantiation', ('claim_substantiation',)), ('Value-proposition tests', ('value_proposition_tests',)),
)
FINDINGS = ('unknown', 'supports', 'mixed', 'contradicts')
FUNDING_MODELS = ('unknown', 'commercial', 'noncommercial', 'mixed')
TEST_STAGES = ('unknown', 'planned', 'running', 'observed')
LIFECYCLE_STAGES = ('unknown', 'planned', 'pilot', 'active', 'deprecating', 'retired')
EXCHANGE_KINDS = ('unknown', 'resource', 'information', 'money')
MARKET_UNITS = ('unknown', 'people', 'organisations', 'transactions', 'currency')
ALTERNATIVE_KINDS = ('unknown', 'direct', 'indirect', 'substitute', 'internal', 'do_nothing', 'complementor', 'platform', 'ecosystem')
COMPARISON_CHOICES = ('unknown', 'similar', 'different', 'not_comparable')
SIGNAL_STATES = ('unknown', 'not_observed', 'observed', 'mixed')
INTENDED_DECISIONS = ('unknown', 'continue', 'reconsider', 'pivot', 'abandon')
STRATEGY_TOPICS = (
    ('Strategic intent', ('strategic_intent',)), ('Target market', ('target_market',)), ('Beachhead segment', ('beachhead_segment',)),
    ('Geographic scope', ('geographic_scope',)), ('Product scope', ('product_scope',)), ('Customer scope', ('customer_scope',)),
    ('Position in the value chain', ('position_in_value_chain',)), ('Competitive strategy', ('competitive_strategy',)),
    ('Growth strategy', ('growth_strategy',)), ('Market-entry strategy', ('market_entry_strategy',)),
    ('Build, buy or partner choices', ('build_buy_or_partner_choices',)), ('Make-or-buy choices', ('make_or_buy_choices',)),
    ('Vertical-integration choices', ('vertical_integration_choices',)), ('Resource allocation', ('resource_allocation',)),
    ('Strategic priorities', ('strategic_priorities',)), ('Sequencing', ('sequencing',)), ('Strategic trade-offs', ('strategic_trade_offs',)),
    ('Strategic options', ('strategic_options',)), ('Contingencies', ('contingencies',)), ('Pivot triggers', ('pivot_triggers',)),
    ('Abandonment conditions', ('abandonment_conditions',)), ('Strategic roadmap', ('strategic_roadmap',)),
)
ENVIRONMENT_TOPICS = (
    ('Political environment', ('political_environment',)), ('Economic environment', ('economic_environment',)),
    ('Social and demographic change', ('social_and_demographic_change',)), ('Technology developments', ('technology_developments',)),
    ('Environmental conditions', ('environmental_conditions',)), ('Legal and regulatory developments', ('legal_and_regulatory_developments',)),
    ('Cultural factors', ('cultural_factors',)), ('Macroeconomic conditions', ('macroeconomic_conditions',)),
    ('Interest rates and inflation', ('interest_rates_and_inflation',)), ('Labour-market conditions', ('labour_market_conditions',)),
    ('Geopolitical risk', ('geopolitical_risk',)), ('Infrastructure', ('infrastructure',)), ('Climate risk', ('climate_risk',)),
    ('Public policy', ('public_policy',)), ('Industry standards', ('industry_standards',)), ('Social attitudes', ('social_attitudes',)),
    ('Scenario drivers', ('scenario_drivers',)), ('Early-warning indicators', ('early_warning_indicators',)),
)
COMPETITION_TOPICS = (
    ('Direct competitors', ('direct_competitors',)), ('Indirect competitors', ('indirect_competitors',)),
    ('Substitutes', ('substitutes',)), ('Internal customer solutions', ('internal_customer_solutions',)),
    ('Do nothing alternative', ('do_nothing_alternative',)), ('Complementors', ('complementors',)),
    ('Platforms', ('platforms',)), ('Ecosystem actors', ('ecosystem_actors',)), ('Competitive groups', ('competitive_groups',)),
    ('Competitor positioning', ('competitor_positioning',)), ('Competitor capabilities', ('competitor_capabilities',)),
    ('Competitor economics', ('competitor_economics',)), ('Competitor strengths and weaknesses', ('competitor_strengths_and_weaknesses',)),
    ('Market shares', ('market_shares',)), ('Entry barriers', ('entry_barriers',)), ('Exit barriers', ('exit_barriers',)),
    ('Switching costs', ('switching_costs',)), ('Network effects', ('network_effects',)), ('Supplier power', ('supplier_power',)),
    ('Buyer power', ('buyer_power',)), ('Rivalry', ('rivalry',)), ('Threat of entry', ('threat_of_entry',)),
    ('Competitive responses', ('competitive_responses',)), ('White spaces', ('white_spaces',)),
)
MARKET_TOPICS = (
    ('Market definition', ('market_definition',)), ('Category definition', ('category_definition',)),
    ('Market boundaries', ('market_boundaries',)), ('TAM, SAM and SOM', ('tam_scope', 'sam_scope', 'som_scope')),
    ('Market segments', ('market_segments',)), ('Market size', ('market_size',)), ('Growth rate', ('growth_rate',)),
    ('Demand drivers', ('demand_drivers',)), ('Demand constraints', ('demand_constraints',)),
    ('Buying frequency', ('buying_frequency',)), ('Market maturity', ('market_maturity',)),
    ('Seasonality', ('seasonality',)), ('Geographic variation', ('geographic_variation',)),
    ('Customer concentration', ('customer_concentration',)), ('Market accessibility', ('market_accessibility',)),
    ('Route-to-market availability', ('route_to_market_availability',)), ('Pricing norms', ('pricing_norms',)),
    ('Market standards', ('market_standards',)), ('Category language', ('category_language',)),
    ('Market evidence', ('market_evidence',)), ('Adoption curve', ('adoption_curve',)),
    ('Emerging opportunities', ('emerging_opportunities',)),
)
BUSINESS_MODEL_TOPICS = (
    ('Value-creation logic', ('value_creation_logic',)), ('Value-delivery logic', ('value_delivery_logic',)),
    ('Value-capture logic', ('value_capture_logic',)), ('Customer relationships', ('customer_relationships',)),
    ('Key activities', ('key_activities',)), ('Key resources', ('key_resources',)), ('Key partners', ('key_partners',)),
    ('Channels', ('channels',)), ('Cost structure', ('cost_structure',)),
    ('Revenue or funding streams', ('revenue_or_funding_streams',)), ('Platform sides', ('platform_sides',)),
    ('Network effects', ('network_effects',)), ('Cross-subsidisation', ('cross_subsidisation',)),
    ('Marketplace mechanics', ('marketplace_mechanics',)), ('Partner incentives', ('partner_incentives',)),
    ('Transaction structure', ('transaction_structure',)), ('Resource flows', ('resource_flows',)),
    ('Information flows', ('information_flows',)), ('Money flows', ('money_flows',)),
    ('Risk allocation', ('risk_allocation',)), ('Business-model dependencies', ('business_model_dependencies',)),
)
OFFERING_TOPICS = (
    ('Products', ('products',)), ('Services', ('services',)), ('Platforms', ('platforms',)),
    ('Experiences', ('experiences',)), ('Content', ('content',)), ('Marketplaces', ('marketplaces',)),
    ('Memberships', ('memberships',)), ('Licences', ('licences',)), ('Data products', ('data_products',)),
    ('Physical products', ('physical_products',)), ('Digital products', ('digital_products',)),
    ('Hybrid offerings', ('hybrid_offerings',)), ('Product variants', ('product_variants',)),
    ('Service packages', ('service_packages',)), ('Features', ('features',)), ('Capabilities', ('capabilities',)),
    ('Deliverables', ('deliverables',)), ('SKUs', ('skus',)), ('Bundles', ('bundles',)),
    ('Service levels', ('service_levels',)), ('Warranties', ('warranties',)), ('Guarantees', ('guarantees',)),
    ('Documentation', ('documentation',)), ('Accessibility', ('accessibility',)), ('Localisation', ('localisation',)),
    ('Product lifecycle', ('product_lifecycle',)), ('Product roadmap', ('product_roadmap',)),
    ('Versioning', ('versioning',)), ('Deprecation and retirement', ('deprecation_and_retirement',)),
)


def _field(key, label=None, *, kind='text', options=None):
    result = {'key': key, 'label': label or key.replace('_', ' ').capitalize(), 'kind': kind}
    if options:
        result['options'] = [{'value': value, 'label': text} for value, text in options]
    return result


def _section(key, label, fields):
    return {'key': key, 'label': label, 'fields': [_field(item) if isinstance(item, str) else item for item in fields]}


OBSERVATION_FIELDS = [
    _field('finding', 'What do the observations say?', kind='select', options=[
        ('unknown', 'Not established'), ('supports', 'Reported support'),
        ('mixed', 'Mixed observations'), ('contradicts', 'Reported contradiction')]),
    _field('finding_reason', 'Explain this interpretation and its limits'),
    _field('observed_on', 'Observation date', kind='date'),
    _field('review_on', 'Review date', kind='date'),
]
PROBLEM_SECTIONS = [
    _section('starting_point', 'The situation and the people affected', [
        'title', 'problem_statement', 'opportunity_statement', 'affected_population', 'problem_owners']),
    _section('causes_and_consequences', 'Causes, symptoms and consequences', [
        'root_causes', 'symptoms', 'problem_frequency', 'problem_severity', 'economic_consequences', 'social_consequences']),
    _section('alternatives_and_change', 'What happens today and what might change', [
        'existing_coping_mechanisms', 'current_alternatives', 'unmet_needs', 'trigger_events',
        'willingness_to_change', 'barriers_to_resolution']),
    _section('timing', 'Timing and urgency', [
        'urgency', 'opportunity_window', _field('opportunity_opens_on', kind='date'),
        _field('opportunity_closes_on', kind='date')]),
    _section('observations', 'Observations, assumptions and next review', [
        'evidence_of_problem', 'problem_assumptions',
        _field('problem_solution_fit', 'How a proposed response addresses this situation'), *OBSERVATION_FIELDS]),
]
CUSTOMER_SECTIONS = [
    _section('starting_point', 'Who this is for', [
        'title', 'customer_segments', 'ideal_customer_profiles', 'users', 'beneficiaries', 'personas']),
    _section('roles_and_funding', 'Who decides, pays and controls the budget', [
        'buyers', 'decision_makers', 'economic_buyers', 'budget_holders', 'payers',
        _field('funding_model', 'How is delivery funded?', kind='select', options=[
            ('unknown', 'Not established'), ('commercial', 'Customer-funded sales'),
            ('noncommercial', 'Grants, donations or public funding'),
            ('mixed', 'Sales and non-commercial funding')]),
        'funding_logic', 'willingness_to_pay', 'ability_to_pay', 'influencers', 'gatekeepers', 'blockers', 'referrers']),
    _section('needs_and_context', 'Their work, needs and context', [
        _field('jobs_to_be_done', 'What they are trying to achieve'), 'needs', 'pains', 'gains',
        'behaviour_patterns', 'customer_context']),
    _section('decision_and_access', 'Decision, adoption and access', [
        'decision_criteria', 'purchase_process', 'adoption_barriers', 'switching_costs',
        'customer_journey', 'accessibility_requirements', 'customer_rights']),
    _section('priority_and_observations', 'Priority, observations and next review', [
        'segment_attractiveness', 'segment_priority', *OBSERVATION_FIELDS]),
]
VALUE_SECTIONS = [
    _section('starting_point', 'Who the promise serves and what they want to achieve', [
        'title', 'target_stakeholder', _field('stakeholder_job', 'What they want to achieve'), 'value_promise']),
    _section('benefits_and_outcomes', 'Benefits and the outcomes that matter', [
        'functional_benefits', 'economic_benefits', 'emotional_benefits', 'social_benefits', 'impact_benefits',
        _field('pain_relievers', 'How the offer addresses their difficulties'),
        _field('gain_creators', 'How the offer creates the outcomes they value')]),
    _section('positioning_and_alternatives', 'Position and comparison with alternatives', [
        'differentiators', _field('points_of_parity', 'What must be comparable with alternatives'),
        _field('points_of_difference', 'What is meaningfully different'), 'positioning_statement',
        'category_position', _field('alternative_context', 'Which alternatives are being compared and in what context')]),
    _section('promise_and_proof', 'The promise, claims and supporting proof', [
        'reason_to_believe', 'supporting_proof', 'brand_promise', 'claims', 'claim_substantiation']),
    _section('tests_and_observations', 'Tests, observations and the next review', [
        'value_proposition_tests', _field('test_stage', 'What stage has this test reached?', kind='select', options=[
            ('unknown', 'Not established'), ('planned', 'Planned, not yet run'),
            ('running', 'In progress'), ('observed', 'Observations recorded')]),
        _field('test_hypothesis', 'What specific assumption will this test examine?'),
        _field('test_method', 'How will the test be carried out?'),
        _field('test_measure', 'What will you observe or measure?'),
        _field('test_decision_rule', 'What result would change your decision?'),
        _field('observed_result', 'What result was actually observed?'), *OBSERVATION_FIELDS]),
]
OFFERING_SECTIONS = [
    _section('offering_shapes', 'What the venture provides', [
        'title', 'products', 'services', 'platforms', 'experiences', 'content', 'marketplaces',
        'memberships', 'licences', 'data_products', 'physical_products', 'digital_products', 'hybrid_offerings']),
    _section('packages_and_outputs', 'Packages, capabilities and delivered outcomes', [
        'product_variants', 'service_packages', 'features', 'capabilities', 'deliverables', 'skus', 'bundles',
        'acceptance_criteria']),
    _section('delivery_and_support', 'Delivery conditions and support commitments', [
        'service_levels', 'delivery_constraints', 'support_plan', 'warranties', 'guarantees']),
    _section('access_and_guidance', 'Guidance, access and local requirements', [
        'documentation', 'accessibility', 'localisation']),
    _section('lifecycle_and_observations', 'Reported lifecycle, plans and observations', [
        'product_lifecycle', _field('lifecycle_stage', 'What is the reported operational state?', kind='select',
            options=[(stage, stage.capitalize()) for stage in LIFECYCLE_STAGES]),
        'product_roadmap', 'release_version', 'versioning', 'deprecation_and_retirement',
        'transition_plan', _field('retirement_on', 'Reported or planned retirement date', kind='date'),
        *OBSERVATION_FIELDS]),
]
BUSINESS_MODEL_SECTIONS = [
    _section('value_architecture', 'How value is created, delivered and sustained', [
        'title', 'value_creation_logic', 'value_delivery_logic', 'value_capture_logic', 'delivery_responsibility']),
    _section('operations_and_relationships', 'Activities, resources and relationships', [
        'customer_relationships', 'key_activities', 'key_resources', 'key_partners', 'channels', 'partner_incentives']),
    _section('funding_and_capture', 'Costs, revenue and funding conditions', [
        'cost_structure', 'revenue_or_funding_streams', _field('funding_model', 'How is this model funded?', kind='select',
            options=[('unknown', 'Not established'), ('commercial', 'Customer-funded sales'),
                     ('noncommercial', 'Grants, donations or public funding'), ('mixed', 'Sales and non-commercial funding')]),
        'funding_conditions', 'cross_subsidisation']),
    _section('exchanges_and_platforms', 'Parties and the exchanges between them', [
        'transaction_parties', 'transaction_structure', 'resource_flows', 'information_flows', 'money_flows',
        _field('exchange_flows', 'Describe individual exchanges', kind='exchange_flows'),
        'platform_sides', 'network_effects', 'marketplace_mechanics']),
    _section('dependencies_and_observations', 'Risks, dependencies and observations', [
        'risk_allocation', 'business_model_dependencies', 'dependency_fallback', *OBSERVATION_FIELDS]),
]
MARKET_SECTIONS = [
    _section('market_scope', 'Which market and categories are in scope', [
        'title', 'market_definition', 'category_definition', 'market_boundaries', 'market_segments']),
    _section('size_and_estimates', 'Size and the scope of your estimates', [
        _field('tam_scope', 'Full market scope'), _field('sam_scope', 'Serviceable market scope'),
        _field('som_scope', 'Realistically obtainable market scope'), 'market_size', 'growth_rate',
        _field('market_estimate', 'Optional estimates using one shared scope', kind='market_estimate')]),
    _section('demand_patterns', 'Demand patterns, conditions and variation', [
        'demand_drivers', 'demand_constraints', 'buying_frequency', 'market_maturity', 'seasonality',
        'geographic_variation', 'customer_concentration']),
    _section('access_and_category', 'Access, pricing context and category expectations', [
        'market_accessibility', 'route_to_market_availability', 'pricing_norms', 'market_standards', 'category_language']),
    _section('observations_and_opportunities', 'Observations, adoption and emerging opportunities', [
        'market_evidence', 'adoption_curve', 'emerging_opportunities', 'observed_demand',
        'observation_method', 'observation_limits', *OBSERVATION_FIELDS]),
]
COMPETITION_SECTIONS = [
    _section('alternatives_and_scope', 'Alternatives and the stakeholder outcome', [
        'title', 'stakeholder_job', 'comparison_scope', 'direct_competitors', 'indirect_competitors', 'substitutes',
        'internal_customer_solutions', 'do_nothing_alternative']),
    _section('ecosystem_and_groups', 'Ecosystem actors and groups', [
        'complementors', 'platforms', 'ecosystem_actors', 'competitive_groups']),
    _section('competitor_context', 'Capabilities and comparable observations', [
        'competitor_positioning', 'competitor_capabilities', 'competitor_economics',
        'competitor_strengths_and_weaknesses', 'market_shares',
        _field('alternative_comparisons', 'Individual alternative comparisons', kind='alternative_comparisons')]),
    _section('structural_conditions', 'Structural conditions and constraints', [
        'entry_barriers', 'exit_barriers', 'switching_costs', 'network_effects', 'supplier_power', 'buyer_power',
        'rivalry', 'threat_of_entry']),
    _section('responses_and_observations', 'Responses, opportunities and observations', [
        'competitive_responses', 'white_spaces', 'observation_method', 'observation_limits', *OBSERVATION_FIELDS]),
]
ENVIRONMENT_SECTIONS = [
    _section('environment_scope', 'Place, jurisdiction and time horizon', ['title', 'geographic_scope', 'jurisdiction', 'time_horizon']),
    _section('political_and_social', 'Political and social context', [
        'political_environment', 'public_policy', 'social_and_demographic_change', 'cultural_factors', 'social_attitudes']),
    _section('economy_and_infrastructure', 'Economy, infrastructure and wider risks', [
        'economic_environment', 'macroeconomic_conditions', 'interest_rates_and_inflation', 'labour_market_conditions',
        'geopolitical_risk', 'infrastructure']),
    _section('technology_nature_and_rules', 'Technology, environment and reported rules', [
        'technology_developments', 'environmental_conditions', 'climate_risk', 'legal_and_regulatory_developments', 'industry_standards']),
    _section('drivers_and_warning_signals', 'Drivers, watch plans and observations', [
        'scenario_drivers', 'early_warning_indicators', _field('early_warning_signals', 'Individual early-warning plans', kind='early_warning_signals'),
        'observation_method', 'observation_limits', *OBSERVATION_FIELDS]),
]
STRATEGY_SECTIONS = [
    _section('intent_and_scope', 'The decision, boundaries and intended scope', [
        'title', 'decision_owner', 'decision_question', 'strategic_intent', 'will_not_do', 'target_market', 'beachhead_segment',
        'geographic_scope', 'product_scope', 'customer_scope', 'position_in_value_chain']),
    _section('strategic_direction', 'Direction and how to provide it', [
        'competitive_strategy', 'growth_strategy', 'market_entry_strategy', 'build_buy_or_partner_choices',
        'make_or_buy_choices', 'vertical_integration_choices']),
    _section('priorities_and_dependencies', 'Resources, priorities and connected prerequisites', [
        'resource_allocation', 'strategic_priorities', 'sequencing', 'strategic_trade_offs', 'strategic_roadmap',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links')]),
    _section('options_and_selection', 'Alternatives and an explicit reported selection', [
        'strategic_options', _field('decision_options', 'Individual strategic options', kind='decision_options'),
        _field('selected_option_id', 'Reported selected option', kind='decision_selection'),
        'selection_reason', 'alternatives_not_compared_reason']),
    _section('conditions_and_observations', 'Conditions for review and reported observations', [
        'contingencies', 'pivot_triggers', 'abandonment_conditions',
        _field('decision_conditions', 'Individual decision conditions', kind='decision_conditions'),
        'observation_method', 'observation_limits', *OBSERVATION_FIELDS]),
]
ADVANTAGE_SECTIONS = [
    _section('benefit_and_comparison', 'The claimed benefit and its comparison', [
        'title', 'intended_beneficiary', 'claimed_benefit', 'reference_alternative', 'comparison_scope',
        'rival_availability', 'observed_difference']),
    _section('assets_and_ability', 'Resources and the ability to use them', [
        'differentiating_capabilities', 'proprietary_assets', 'intellectual_property', 'data_advantage',
        'talent_advantage', 'speed_advantage', 'organizational_ability']),
    _section('advantage_mechanisms', 'Possible sources of an advantage', [
        'cost_advantage', 'scale_advantage', 'brand_advantage', 'trust_advantage', 'distribution_advantage',
        'location_advantage', 'learning_curves', 'switching_costs', 'network_effects', 'community',
        'ecosystem_position', 'regulatory_advantage', 'capital_advantage']),
    _section('durability_and_dependencies', 'Replication, alternatives and durability', [
        'replication_difficulty', 'replication_route', 'substitution_route', 'advantage_durability',
        'durability_horizon', 'threats_to_the_advantage', 'failure_condition',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links')]),
    _section('actions_and_observations', 'Proposed actions and separate observations', [
        'moat_strengthening_actions', 'action_owner', 'observation_method', 'observation_limits', *OBSERVATION_FIELDS]),
]
ECONOMIC_PRICING_MODES = ('unknown', 'fixed', 'per_unit', 'cost_plus', 'commission', 'funded', 'mixed')
ECONOMIC_SECTIONS = [
    _section('pricing_and_usage', 'Pricing basis and what is measured', [
        'title', 'accountable_party', _field('pricing_mode', 'Reported pricing or funding approach', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in ECONOMIC_PRICING_MODES]),
        'pricing_basis', 'charging_unit', 'usage_unit', 'metering_method', 'conversion_rule']),
    _section('costs_and_adjustments', 'Costs, adjustments and partners', [
        'cost_aggregation', 'markup', 'markup_interpretation', 'margin', 'price_floors_and_ceilings', 'minimum_charge',
        'free_allowances', 'discounts', 'commissions', 'commission_base', 'rebates', 'refunds', 'partner_economics']),
    _section('collection_and_terms', 'Collection, balances and terms', [
        'prepayment', 'wallet_or_credit_balance', 'payment_methods', 'payment_timing', 'billing_frequency',
        'invoicing', 'payment_terms', 'credit_risk', 'promised_vs_received']),
    _section('currency_and_accounting', 'Declared currency, tax and accounting context', [
        'currency', 'tax_and_vat', 'jurisdiction', 'revenue_recognition', 'accounting_scope']),
    _section('sustainability_and_observations', 'Sustainability and actual observations', [
        'unit_economics', 'contribution_margin', 'break_even_point', 'customer_acquisition_payback',
        'subsidies_donations_or_grants', 'funding_conditions', 'economic_sustainability', 'observed_result',
        'observation_method', 'observation_limits',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]
BRAND_RECORD_KINDS = ('identity', 'public_claim', 'testimonial', 'case_study', 'asset', 'crisis_plan', 'watch_report', 'employer_brand')
BRAND_PERMISSION_STATES = ('unknown', 'requested', 'reported_granted', 'restricted', 'withdrawn')
BRAND_SECTIONS = [
    _section('identity_and_audience', 'Identity, audience and intended perception', [
        'title', _field('record_kind', 'This specific record describes', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in BRAND_RECORD_KINDS]),
        'accountable_party', 'audience_context', 'brand_identity', 'brand_architecture', 'name_and_visual_identity',
        'narrative', 'tone_of_voice', 'intended_perception', 'employer_brand']),
    _section('claims_and_reputation', 'Claims and separately observed reputation', [
        'public_claim', 'observed_perception', 'reputation', 'trust_signals', 'credibility', 'thought_leadership',
        'social_proof', 'testimonials', 'case_studies', 'attribution', 'material_connection']),
    _section('assets_and_use', 'Material, origin and reported use conditions', [
        'brand_assets', 'brand_guidelines', 'origin_reference',
        _field('permission_status', 'Reported permission state, not approval to publish', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in BRAND_PERMISSION_STATES]),
        'permission_scope', _field('permission_until', 'Reported permission ends on', kind='date')]),
    _section('response_and_watch', 'Watch plans and unexecuted responses', [
        'crisis_communications', 'brand_risk_monitoring', 'watch_condition',
        _field('watch_state', 'Reported watch observation', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in SIGNAL_STATES]),
        _field('watch_observed_on', 'Date of the reported watch observation', kind='date'), 'response_plan', 'response_owner']),
    _section('sources_and_connections', 'Observation limits, sources and connected context', [
        'observation_method', 'observation_limits',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]
MARKETING_ACTIVITY_STATES = ('unknown', 'planned', 'in_progress', 'reported_completed', 'paused', 'cancelled')
MARKETING_COMMUNICATION_MODES = ('unknown', 'public_audience', 'direct_contact', 'mixed')
MARKETING_CONTACT_STATES = ('unknown', 'reported_basis', 'restricted', 'withdrawn', 'not_applicable')
MARKETING_SECTIONS = [
    _section('audience_and_objective', 'One activity, its audience and intended outcome', [
        'title', 'accountable_party', 'audience_context', 'objective', 'message', 'market_research', 'segmentation', 'targeting']),
    _section('activity_and_channels', 'Proposed activity, channels and time window', [
        _field('activity_state', 'Reported activity state', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in MARKETING_ACTIVITY_STATES]),
        'channel_context', _field('starts_on', 'Planned start date', kind='date'), _field('ends_on', 'Planned end date', kind='date'),
        'campaigns', 'content', 'search_and_discovery', 'advertising', 'public_relations', 'events', 'community_marketing',
        'partnerships', 'referral_marketing', 'lifecycle_marketing', 'marketing_operations']),
    _section('results_and_resources', 'Reported results, measurement and separate resources', [
        'acquisition_funnel', 'lead_generation', 'lead_nurturing', 'conversion', 'attribution', 'marketing_budget',
        'marketing_performance', 'reported_result', 'observation_period', 'measurement_method', 'event_definition',
        'attribution_rule', 'planned_budget', 'reported_spend', 'budget_scope']),
    _section('contact_conditions', 'Record-specific contact conditions, never a sending grant', [
        _field('communication_mode', 'Intended communication context', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in MARKETING_COMMUNICATION_MODES]),
        _field('contact_status', 'Reported contact condition', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in MARKETING_CONTACT_STATES]),
        'consent_management', 'contact_basis', 'contact_scope', 'contact_origin',
        _field('contact_until', 'Reported contact condition ends on', kind='date')]),
    _section('review_and_connections', 'Review conditions, sources and connected context', [
        'stop_condition', _field('stop_state', 'Reported stop-condition observation', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in SIGNAL_STATES]),
        'stop_observation', _field('stop_observed_on', 'Stop-condition observation date', kind='date'),
        'response_plan', 'response_owner', 'observation_limits',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]
CHANNEL_ROUTE_STATES = ('unknown', 'planned', 'pilot', 'active', 'suspended', 'retired')
CHANNEL_DISTRIBUTION_MODES = ('unknown', 'direct', 'indirect', 'mixed')
CHANNEL_ACCESS_STATES = ('unknown', 'reported_basis', 'restricted', 'withdrawn', 'not_applicable')
CHANNEL_AVAILABILITY_STATES = ('unknown', 'planned', 'reported_available', 'limited', 'unavailable')
CHANNEL_SECTIONS = [
    _section('route_and_audience', 'One route, its audience and purpose', [
        'title', 'accountable_party', 'audience_context', 'offer_scope', 'route_purpose',
        'awareness_channels', 'communication_channels', 'sales_channels', 'delivery_channels', 'support_channels']),
    _section('distribution_and_partners', 'Distribution format and declared partners', [
        _field('route_state', 'Reported route state', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in CHANNEL_ROUTE_STATES]),
        _field('distribution_mode', 'Declared distribution mode', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in CHANNEL_DISTRIBUTION_MODES]),
        'direct_distribution', 'indirect_distribution', 'digital_distribution', 'physical_distribution',
        'platforms_and_app_stores', 'resellers', 'distributors', 'affiliates', 'franchises', 'agents', 'operator', 'counterparty']),
    _section('rights_and_handoffs', 'Record-specific access and responsibilities', [
        'channel_ownership', 'channel_owner', 'handoff_owner', 'handoff_process',
        _field('access_status', 'Reported access condition', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in CHANNEL_ACCESS_STATES]),
        'access_basis', 'access_scope', 'access_origin', _field('access_until', 'Reported access ends on', kind='date')]),
    _section('availability_and_resources', 'Availability, inclusive access and separate resources', [
        _field('availability_state', 'Reported availability', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in CHANNEL_AVAILABILITY_STATES]),
        _field('starts_on', 'Planned start date', kind='date'), _field('ends_on', 'Optional planned end date', kind='date'),
        'availability_scope', 'capacity_limits', 'accessibility_and_availability', 'access_needs', 'alternative_access',
        'channel_economics', 'planned_costs', 'reported_costs', 'cost_scope', 'channel_performance', 'reported_performance',
        'observation_period', 'measurement_method', 'performance_definition', 'observation_limits']),
    _section('review_and_connections', 'Reported conflicts, response plans and reviewed sources', [
        'channel_conflict', 'conflict_condition',
        _field('conflict_state', 'Reported conflict observation', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in SIGNAL_STATES]),
        'conflict_observation', _field('conflict_observed_on', 'Conflict observation date', kind='date'),
        'response_plan', 'response_owner',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]
SALES_CHOICES = {
    'record_type': ('unknown', 'process', 'opportunity'),
    'process_state': ('unknown', 'planned', 'in_use', 'paused', 'retired'),
    'opportunity_stage': ('unknown', 'identified', 'discovery', 'proposal', 'negotiation', 'reported_closed'),
    'qualification_state': ('unknown', 'reported_fit', 'not_fit', 'mixed'),
    'contact_status': ('unknown', 'reported_basis', 'restricted', 'withdrawn', 'not_applicable'),
    'price_approval_status': ('unknown', 'requested', 'reported_approved', 'restricted', 'withdrawn', 'not_required'),
    'discount_approval_status': ('unknown', 'requested', 'reported_approved', 'restricted', 'withdrawn', 'not_required'),
    'agreement_state': ('unknown', 'proposed', 'reported_agreed', 'reported_signed', 'disputed', 'withdrawn'),
    'outcome_state': ('unknown', 'open', 'reported_won', 'reported_lost', 'abandoned'),
    'payment_state': ('unknown', 'not_requested', 'requested', 'reported_received', 'disputed', 'refunded'),
}
SALES_SECTIONS = [
    _section('record_and_scope', 'A commercial process or a specific opportunity', [
        'title', _field('record_type', 'Record concerns', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES['record_type']]),
        'accountable_party', 'audience_context', 'offer_scope', 'commercial_purpose', 'sales_model', 'self_service_sales',
        'inside_sales', 'field_sales', 'enterprise_sales', 'partner_sales', 'party_role']),
    _section('process_and_progress', 'Process, reported stage and proposed next step', [
        *[_field(key, key.replace('_', ' ').capitalize(), kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES[key]])
          for key in ('process_state', 'opportunity_stage')],
        'discovery', 'pipeline', 'sales_stages', 'stage_entry_conditions', 'stage_exit_conditions', 'next_step',
        'handoff_owner', 'handoff_context', 'territories', 'quotas', 'sales_enablement',
        _field('starts_on', 'Planned start date', kind='date'), _field('expected_close_on', 'Expected close date, not an outcome', kind='date')]),
    _section('qualification_and_contact', 'Qualification is separate from contact conditions', [
        'lead_qualification', _field('qualification_state', 'Reported qualification', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES['qualification_state']]),
        'qualification_criteria', 'qualification_observation',
        _field('contact_status', 'Reported contact condition', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES['contact_status']]),
        'contact_basis', 'contact_scope', 'contact_origin', _field('contact_until', 'Reported contact condition ends on', kind='date')]),
    _section('terms_and_approvals', 'Proposed terms and independent reported approvals', [
        'proposals', 'tendering', 'negotiation', 'proposed_price', 'proposed_discount', 'terms_scope', 'pricing_approval', 'discount_approval',
        *[field for prefix in ('price', 'discount') for field in (
            _field(prefix + '_approval_status', prefix.capitalize() + ' approval status', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES[prefix + '_approval_status']]),
            prefix + '_approval_approver', prefix + '_approval_scope', prefix + '_approval_origin',
            _field(prefix + '_approved_on', prefix.capitalize() + ' approval date', kind='date'),
            _field(prefix + '_approval_until', prefix.capitalize() + ' approval ends on', kind='date'))]]),
    _section('agreement_and_outcomes', 'Agreement, outcome and payment are independent reports', [
        'contracting', _field('agreement_state', 'Reported agreement', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES['agreement_state']]),
        'agreement_scope', 'agreement_origin', _field('agreement_on', 'Reported agreement date', kind='date'),
        _field('outcome_state', 'Reported opportunity outcome', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES['outcome_state']]),
        'outcome_observation', _field('outcome_on', 'Outcome observation date', kind='date'),
        _field('payment_state', 'Reported payment condition', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SALES_CHOICES['payment_state']]),
        'payment_observation', _field('payment_on', 'Payment observation date', kind='date'),
        'account_management', 'renewals', 'expansion']),
    _section('review_and_connections', 'Observations, forecast context and reviewed sources', [
        'commercial_reporting', 'observed_progress', 'observation_period', 'measurement_method', 'observation_limits',
        'forecasting', 'forecast_scope', 'forecast_method', 'forecast_assumptions', 'sales_compensation', 'compensation_scope',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]
CUSTOMER_SUCCESS_CHOICES = {
    'record_type': ('unknown', 'process', 'customer_account', 'service_case'),
    'process_state': ('unknown', 'planned', 'in_use', 'paused', 'retired'),
    'acceptance_state': ('unknown', 'proposed', 'reported_accepted', 'restricted', 'withdrawn'),
    'activation_state': ('unknown', 'planned', 'in_progress', 'reported_active', 'blocked'),
    'adoption_state': ('unknown', 'planned', 'reported_adopting', 'limited', 'not_adopting'),
    'issue_state': ('unknown', 'not_observed', 'reported_open', 'in_progress', 'reported_resolved', 'disputed'),
    'renewal_state': ('unknown', 'planned', 'reported_requested', 'reported_renewed', 'declined'),
    'offboarding_state': ('unknown', 'planned', 'requested', 'in_progress', 'reported_completed', 'cancelled'),
    'privacy_state': ('unknown', 'not_requested', 'requested', 'planned', 'in_progress', 'reported_completed', 'disputed'),
    'privacy_request_kind': ('unknown', 'export', 'deletion', 'both', 'other'),
}
CUSTOMER_SUCCESS_SECTIONS = [
    _section('record_and_scope', 'record and scope', [
        'title',
        _field('record_type', 'record type', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['record_type']]),
        _field('process_state', 'process state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['process_state']]),
        'accountable_party',
        'customer_scope',
        'offer_scope',
        'version_scope',
        'service_outcome',
        'customer_acceptance',
        _field('acceptance_state', 'acceptance state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['acceptance_state']]),
        'acceptance_criteria',
        'acceptance_approver',
        'acceptance_scope',
        'acceptance_origin',
        _field('acceptance_on', 'acceptance on', kind='date'),
        _field('acceptance_until', 'acceptance until', kind='date'),
    ]),
    _section('onboarding_and_adoption', 'onboarding and adoption', [
        'onboarding',
        'implementation',
        'configuration',
        'training',
        'customer_education',
        'implementation_steps',
        'entry_conditions',
        'exit_conditions',
        'handoff_owner',
        'handoff_context',
        _field('starts_on', 'starts on', kind='date'),
        _field('target_on', 'target on', kind='date'),
        'activation',
        _field('activation_state', 'activation state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['activation_state']]),
        'activation_criteria',
        'activation_observation',
        _field('activation_on', 'activation on', kind='date'),
        'adoption',
        _field('adoption_state', 'adoption state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['adoption_state']]),
        'adoption_criteria',
        'adoption_observation',
        _field('adoption_on', 'adoption on', kind='date'),
    ]),
    _section('service_and_issues', 'service and issues', [
        'support',
        'service_desk',
        'service_levels',
        'complaint_management',
        'incident_communication',
        'service_recovery',
        'service_target',
        'service_scope',
        'service_measurement_window',
        'service_measurement_method',
        'service_observation',
        _field('issue_state', 'issue state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['issue_state']]),
        'issue_observation',
        'issue_impact',
        _field('issue_on', 'issue on', kind='date'),
        'response_plan',
        'response_owner',
        'communication_scope',
    ]),
    _section('relationship_and_health', 'relationship and health', [
        'customer_success_plans',
        'health_scores',
        'retention',
        'renewal',
        'churn_prevention',
        'upselling_and_cross_selling',
        'feedback',
        'customer_advocacy',
        'reference_customers',
        'health_criteria',
        'health_window',
        'health_method',
        'health_assumptions',
        _field('renewal_state', 'renewal state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['renewal_state']]),
        'renewal_observation',
        _field('renewal_on', 'renewal on', kind='date'),
        'relationship_scope',
        'advocacy_scope',
        'permission_basis',
        'permission_origin',
    ]),
    _section('offboarding_and_privacy', 'offboarding and privacy', [
        'offboarding',
        _field('offboarding_state', 'offboarding state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['offboarding_state']]),
        'offboarding_scope',
        'offboarding_owner',
        'offboarding_observation',
        _field('offboarding_on', 'offboarding on', kind='date'),
        'data_export_and_deletion',
        _field('privacy_state', 'privacy state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['privacy_state']]),
        _field('privacy_request_kind', 'privacy request kind', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CUSTOMER_SUCCESS_CHOICES['privacy_request_kind']]),
        'privacy_scope',
        'privacy_owner',
        'privacy_basis',
        'privacy_observation',
        _field('privacy_on', 'privacy on', kind='date'),
    ]),
    _section('review_and_connections', 'review and connections', [
        'observed_progress',
        'observation_limits',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'),
        *OBSERVATION_FIELDS]),
]
VALUE_STREAMS_CHOICES = {
    'record_type': ('unknown', 'value_stream', 'process'),
    'process_category': ('unknown', 'customer_facing', 'management', 'support', 'mixed'),
    'document_state': ('unknown', 'draft', 'reported_reviewed', 'reported_in_use', 'superseded', 'retired'),
    'automation_state': ('unknown', 'manual', 'planned', 'reported_automated', 'mixed'),
    'control_state': ('unknown', 'planned', 'reported_tested', 'reported_effective', 'reported_failed', 'mixed'),
    'exception_state': ('unknown', 'not_observed', 'observed', 'mixed'),
    'improvement_state': ('unknown', 'proposed', 'in_test', 'reported_result', 'withdrawn'),
}
VALUE_STREAMS_SECTIONS = [
    _section('scope_and_ownership', 'scope and ownership', [
        'title',
        _field('record_type', 'record type', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in VALUE_STREAMS_CHOICES['record_type']]),
        _field('process_category', 'process category', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in VALUE_STREAMS_CHOICES['process_category']]),
        'accountable_party',
        'recipient',
        'value_outcome',
        'start_boundary',
        'end_boundary',
        'variant_scope',
        'end_to_end_value_streams',
        'customer_facing_processes',
        'management_processes',
        'support_processes',
        'process_owners',
    ]),
    _section('flow_and_handoffs', 'flow and handoffs', [
        'inputs_and_outputs',
        'input_description',
        'input_origin',
        'input_acceptance',
        'output_description',
        'output_recipient',
        'output_acceptance',
        'activities',
        'activity_sequence',
        'hand_offs',
        'handoff_sender',
        'handoff_receiver',
        'handoff_condition',
        'handoff_observation',
    ]),
    _section('decisions_and_exceptions', 'decisions and exceptions', [
        'decision_points',
        'decision_owner',
        'decision_criterion',
        'alternative_paths',
        'decision_observation',
        'dependencies',
        'business_rules',
        'exceptions',
        _field('exception_state', 'exception state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in VALUE_STREAMS_CHOICES['exception_state']]),
        'exception_trigger',
        'exception_route',
        'exception_observation',
        _field('exception_observed_on', 'exception observed on', kind='date'),
        'response_owner',
    ]),
    _section('controls_and_documentation', 'controls and documentation', [
        'process_controls',
        _field('control_state', 'control state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in VALUE_STREAMS_CHOICES['control_state']]),
        'control_purpose',
        'control_scope',
        'control_owner',
        'control_method',
        'expected_control_condition',
        'control_observation',
        _field('control_observed_on', 'control observed on', kind='date'),
        'standard_operating_procedures',
        'process_documentation',
        _field('document_state', 'document state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in VALUE_STREAMS_CHOICES['document_state']]),
        'version_label',
        'document_reference',
        'document_owner',
        'document_reviewer',
        'review_basis',
        'review_scope',
        _field('document_reviewed_on', 'document reviewed on', kind='date'),
        _field('effective_on', 'effective on', kind='date'),
        _field('ends_on', 'ends on', kind='date'),
    ]),
    _section('automation_and_improvement', 'automation and improvement', [
        'process_automation',
        _field('automation_state', 'automation state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in VALUE_STREAMS_CHOICES['automation_state']]),
        'automation_scope',
        'automation_system',
        'prerequisite_permissions',
        'human_review_boundary',
        'failure_condition',
        'fallback_owner',
        'process_improvement',
        _field('improvement_state', 'improvement state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in VALUE_STREAMS_CHOICES['improvement_state']]),
        'proposed_change',
        'expected_effect',
        'proposed_test',
        'change_owner',
        'rollback_plan',
        'improvement_result',
        _field('improvement_observed_on', 'improvement observed on', kind='date'),
    ]),
    _section('review_and_connections', 'review and connections', [
        'process_metrics',
        'observed_activity',
        'observed_outcome',
        'measurement_definition',
        'measurement_window',
        'measurement_unit',
        'measurement_method',
        'observation_limits',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'),
        *OBSERVATION_FIELDS]),
]
OPERATIONS_CHOICES = {
    'record_type': ('unknown', 'arrangement', 'delivery_case'),
    'resource_state': ('unknown', 'planned', 'reported_available', 'limited', 'unavailable'),
    'delivery_state': ('unknown', 'planned', 'in_progress', 'reported_delivered', 'failed', 'cancelled'),
    'acceptance_state': ('unknown', 'pending', 'reported_accepted', 'rejected', 'disputed'),
    'maintenance_state': ('unknown', 'planned', 'reported_completed', 'overdue'),
    'control_state': ('unknown', 'planned', 'reported_tested', 'reported_effective', 'reported_failed', 'mixed'),
    'improvement_state': ('unknown', 'proposed', 'in_test', 'reported_result', 'withdrawn'),
}
OPERATIONS_QUANTITIES = ('demand_units', 'capacity_units', 'observed_output_units', 'observed_work_hours')
OPERATIONS_DATES = ('starts_on', 'ends_on', 'resource_observed_on', 'delivery_on', 'acceptance_on',
    'maintenance_on', 'maintenance_due_on', 'control_observed_on', 'improvement_on', 'observed_on', 'review_on')

def _operations_fields(keys):
    return [_field(key, key.replace('_', ' '), kind='select', options=[(value, value.replace('_', ' ').capitalize())
                for value in OPERATIONS_CHOICES[key]]) if key in OPERATIONS_CHOICES else
            _field(key, key.replace('_', ' '), kind='date') if key in OPERATIONS_DATES else key for key in keys]

OPERATIONS_SECTIONS = [
    _section('scope_and_output', 'scope and output', _operations_fields([
        'title', 'record_type', 'accountable_party', 'work_scope', 'output_unit', 'recipient',
        'production', 'service_delivery', 'fulfilment', 'starts_on', 'ends_on'])),
    _section('resources_and_planning', 'resources and planning', _operations_fields([
        'scheduling', 'capacity', 'demand_planning', 'resource_planning', 'work_allocation', 'facilities', 'equipment',
        'inventory', 'logistics', 'resource_state', 'resource_scope', 'resource_owner', 'resource_limits',
        'resource_observation', 'resource_observed_on', 'reporting_window', 'demand_basis', 'planning_assumptions',
        'demand_units', 'capacity_units'])),
    _section('delivery_and_acceptance', 'delivery and acceptance', _operations_fields([
        'delivery_confirmation', 'delivery_state', 'delivery_scope', 'delivery_owner', 'delivery_observation', 'delivery_on',
        'acceptance_state', 'acceptance_criteria', 'acceptance_party', 'acceptance_scope', 'acceptance_observation', 'acceptance_on'])),
    _section('maintenance_and_controls', 'maintenance and controls', _operations_fields([
        'maintenance', 'maintenance_state', 'maintenance_scope', 'maintenance_owner', 'maintenance_plan',
        'maintenance_observation', 'maintenance_on', 'maintenance_due_on', 'operational_controls', 'control_state',
        'control_scope', 'control_owner', 'control_method', 'control_condition', 'control_observation', 'control_observed_on',
        'exception_handling', 'exception_trigger', 'exception_observation', 'response_plan', 'response_owner',
        'operational_documentation', 'document_reference', 'version_label'])),
    _section('performance_and_improvement', 'performance and improvement', _operations_fields([
        'productivity', 'cost_control', 'operational_performance', 'observed_output_units', 'observed_work_hours',
        'measurement_method', 'observation_limits', 'continuous_improvement', 'improvement_state', 'proposed_change',
        'expected_effect', 'change_owner', 'rollback_plan', 'improvement_observation', 'improvement_on'])),
    _section('review_and_connections', 'review and connections', [
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'),
        *OBSERVATION_FIELDS]),
]
SUPPLY_CHAIN_CHOICES = {
    'record_type': ('unknown', 'sourcing_arrangement', 'partner_relationship', 'delivery_case'),
    'selection_state': ('unknown', 'evaluating', 'reported_selected', 'rejected', 'withdrawn'),
    'contract_state': ('unknown', 'proposed', 'reported_agreed', 'restricted', 'terminated'),
    'onboarding_state': ('unknown', 'planned', 'in_progress', 'reported_completed', 'blocked'),
    'delivery_state': ('unknown', 'planned', 'in_progress', 'reported_delivered', 'failed', 'cancelled'),
    'acceptance_state': ('unknown', 'pending', 'reported_accepted', 'rejected', 'disputed'),
    'offboarding_state': ('unknown', 'planned', 'in_progress', 'reported_completed', 'disputed'),
    'disruption_state': ('unknown', 'not_observed', 'observed', 'mixed'),
    'recovery_state': ('unknown', 'planned', 'reported_tested', 'reported_recovered', 'failed', 'mixed'),
}
SUPPLY_CHAIN_AREA_FIELDS = {
    'selection': ('selection_criteria', 'alternatives_considered', 'selection_reason', 'selection_owner'),
    'contract': ('terms_reference', 'terms_version', 'terms_scope', 'terms_reviewer', 'responsibility_split'),
    'onboarding': ('onboarding_scope', 'onboarding_owner', 'onboarding_prerequisites'),
    'delivery': ('delivery_scope', 'delivery_owner', 'handoff_condition'),
    'acceptance': ('acceptance_party', 'acceptance_scope', 'acceptance_criteria'),
    'offboarding': ('offboarding_scope', 'offboarding_owner', 'exit_conditions'),
    'disruption': ('disruption_condition', 'disruption_impact', 'response_plan', 'response_owner'),
    'recovery': ('fallback_plan', 'fallback_owner', 'recovery_criteria', 'recovery_limits'),
    'ethical': ('ethical_claim', 'ethical_scope', 'ethical_origin', 'ethical_method', 'ethical_window', 'ethical_limitations'),
    'performance': ('performance_scope', 'performance_window', 'performance_method', 'performance_limits'),
    'risk': ('risk_scope', 'risk_method', 'risk_window', 'risk_limits', 'risk_owner'),
}
SUPPLY_CHAIN_AREA_TOPICS = {
    'selection': ('sourcing_strategy', 'supplier_selection'),
    'contract': ('procurement', 'purchasing', 'supplier_contracts', 'partner_contracts', 'service_providers', 'outsourcing'),
    'onboarding': ('vendor_onboarding',),
    'delivery': ('materials', 'inventory', 'warehousing', 'transportation', 'distribution', 'reverse_logistics'),
    'acceptance': (), 'offboarding': ('partner_onboarding_and_offboarding',),
    'disruption': ('partner_dependencies',), 'recovery': ('supply_chain_resilience',),
    'ethical': ('ethical_sourcing',), 'performance': ('supplier_performance',),
    'risk': ('supplier_concentration', 'third_party_risk'),
}
SUPPLY_CHAIN_CONTEXT_FIELDS = ('title', 'accountable_party', 'counterparty', 'work_scope', 'intended_output', 'recipient',
    'retained_responsibility', 'outsourcing_scope', 'concentration_scope', 'concentration_measure',
    'concentration_denominator', 'concentration_limits', 'inventory_scope', 'logistics_scope', 'dependency_condition')
SUPPLY_CHAIN_DATES = ('starts_on', 'ends_on', 'contract_until', 'observed_on', 'review_on',
    *(area + '_on' for area in SUPPLY_CHAIN_AREA_FIELDS))
SUPPLY_CHAIN_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in SUPPLY_CHAIN_AREA_FIELDS)

# Founder-facing quality views; QA/QC and improvement lenses remain internal.
QUALITY_TOPICS = {
    'direction': ('quality_policy', 'quality_objectives', 'customer_requirements', 'product_service_standards', 'acceptance_criteria'),
    'assurance': ('quality_assurance', 'testing', 'verification', 'validation', 'supplier_quality'),
    'control': ('quality_control', 'defect_management', 'customer_complaints', 'quality_records'),
    'improvement': ('corrective_action', 'preventive_action', 'root_cause_analysis', 'continuous_improvement'),
    'oversight': ('quality_audits', 'management_review'),
}
QUALITY_CONTEXT_FIELDS = ('title', 'quality_scope', 'accountable_owner', 'customer_requirement', 'standard_reference')
QUALITY_AREA_FIELDS = {
    'direction': ('quality_intent', 'objective_measure', 'applicable_standard', 'acceptance_method'),
    'assurance': ('process_controls', 'test_plan', 'verification_method', 'validation_context', 'supplier_quality_scope'),
    'control': ('inspection_method', 'defect_definition', 'complaint_route', 'record_location'),
    'improvement': ('corrective_action_plan', 'preventive_action_plan', 'cause_method', 'proposed_improvement'),
    'oversight': ('audit_scope', 'review_cadence', 'review_participants', 'review_decisions'),
}
QUALITY_STATES = ('unknown', 'planned', 'reported_effective', 'needs_change', 'mixed', 'not_applicable')
QUALITY_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in QUALITY_TOPICS)
QUALITY_DATES = ('observed_on', 'review_on', *(area + '_on' for area in QUALITY_TOPICS))
QUALITY_SECTIONS = [
    _section('direction_and_requirements', 'direction and requirements', [*QUALITY_CONTEXT_FIELDS, *QUALITY_TOPICS['direction'],
        _field('direction_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in QUALITY_STATES]),
        *QUALITY_AREA_FIELDS['direction'], 'direction_observation', _field('direction_on', kind='date'), _field('direction_evidence_links', kind='scoped_evidence_links')]),
    _section('prevent_and_assure', 'prevent and assure', [*QUALITY_TOPICS['assurance'],
        _field('assurance_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in QUALITY_STATES]),
        *QUALITY_AREA_FIELDS['assurance'], 'assurance_observation', _field('assurance_on', kind='date'), _field('assurance_evidence_links', kind='scoped_evidence_links')]),
    _section('check_and_respond', 'check and respond', [*QUALITY_TOPICS['control'],
        _field('control_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in QUALITY_STATES]),
        *QUALITY_AREA_FIELDS['control'], 'control_observation', _field('control_on', kind='date'), _field('control_evidence_links', kind='scoped_evidence_links')]),
    _section('learn_and_improve', 'learn and improve', [*QUALITY_TOPICS['improvement'],
        _field('improvement_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in QUALITY_STATES]),
        *QUALITY_AREA_FIELDS['improvement'], 'improvement_observation', _field('improvement_on', kind='date'), _field('improvement_evidence_links', kind='scoped_evidence_links')]),
    _section('review_and_connections', 'review and connections', [*QUALITY_TOPICS['oversight'],
        _field('oversight_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in QUALITY_STATES]),
        *QUALITY_AREA_FIELDS['oversight'], 'oversight_observation', _field('oversight_on', kind='date'), _field('oversight_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# Performance learning is about the venture's decisions and aggregate results,
# not individual employee appraisal. A declared outcome remains a report.
PERFORMANCE_CONTEXT_FIELDS = (
    'title', 'intended_use', 'decision_question', 'intended_users', 'indicator_name',
    'intended_change', 'operational_definition', 'unit_or_signal', 'population_scope', 'comparison_scope',
    'reporting_period', 'data_source', 'collection_method', 'review_cadence',
    'quality_limitations', 'privacy_boundary', 'next_action', 'action_owner',
)
PERFORMANCE_SECTIONS = [
    _section('purpose_and_question', 'purpose and decision', [
        _field('title', 'Working name for this measure'), 'intended_use', 'decision_question', 'intended_users']),
    _section('define_the_measure', 'define what will be observed', [
        'intended_change', 'indicator_name', 'operational_definition', 'unit_or_signal', 'population_scope', 'comparison_scope', 'reporting_period']),
    _section('source_and_review', 'source, method and limitations', [
        'data_source', 'collection_method', 'review_cadence', 'quality_limitations', 'privacy_boundary']),
    _section('reported_observation_and_follow_up', 'reported observation and follow-up', [
        'reported_value', *OBSERVATION_FIELDS, 'next_action', 'action_owner',
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links')]),
]

RISK_CONTEXT_FIELDS = (
    'risk_statement', 'affected_scope', 'possible_consequences', 'uncertainty_and_drivers',
    'existing_controls', 'control_owner_role', 'early_warning_signal',
    'response_or_contingency', 'residual_uncertainty', 'risk_boundary',
    'observed_condition', 'observed_on', 'review_on',
)
RISK_SECTIONS = [
    _section('risk_and_scope', 'risk and scope', [
        _field('title', 'Working name'), 'risk_statement', 'affected_scope',
        'possible_consequences', 'uncertainty_and_drivers']),
    _section('controls_and_response', 'controls and response', [
        'existing_controls', 'control_owner_role', 'early_warning_signal',
        'response_or_contingency', 'residual_uncertainty', 'risk_boundary']),
    _section('reported_condition_and_review', 'reported condition and review', [
        'observed_condition', _field('observed_on', 'Date of reported observation', kind='date'),
        'finding', 'finding_reason', _field('review_on', 'Review again by', kind='date'),
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'),
        *OBSERVATION_FIELDS]),
]
PERFORMANCE_EVIDENCE_FIELDS = ()

SECURITY_RECORD_TYPES = ('plan', 'reported_event', 'reported_exercise')
SECURITY_PRIVACY_FIELDS = (
    'record_type', 'protection_scope', 'information_or_service', 'security_objective',
    'planned_safeguards', 'accountable_role', 'warning_signal', 'response_and_recovery',
    'observed_condition', 'observed_on', 'finding', 'finding_reason', 'review_on',
)
SECURITY_PRIVACY_SECTIONS = [
    _section('scope_and_expectation', 'scope and expectation', [
        _field('title', 'Working name'),
        _field('record_type', 'What are you recording?', kind='select',
               options=[(value, {'plan': 'Plan or design', 'reported_event': 'Reported event',
                                 'reported_exercise': 'Reported exercise or test'}[value])
                        for value in SECURITY_RECORD_TYPES]),
        'protection_scope', 'information_or_service', 'security_objective', 'accountable_role']),
    _section('safeguards_and_recovery', 'safeguards and recovery', [
        'planned_safeguards', 'warning_signal', 'response_and_recovery',
        _field('review_on', 'Review again by', kind='date')]),
    _section('reported_observation_and_links', 'reported observation and links', [
        'observed_condition', _field('observed_on', 'Date of reported observation', kind='date'),
        'finding', 'finding_reason',
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'),
        *OBSERVATION_FIELDS]),
]

OWNERSHIP_RECORD_TYPES = ('plan', 'reported_arrangement', 'reported_change')
OWNERSHIP_STATES = ('unknown', 'being_discussed', 'proposed', 'reported_agreed', 'under_review', 'disputed', 'ended')
OWNERSHIP_FIELDS = (
    'record_type', 'ownership_state', 'venture_scope', 'parties_or_roles',
    'contribution_summary', 'economic_rights_summary', 'decision_rights_summary',
    'change_and_transfer_terms', 'accountable_role', 'observed_condition',
    'observed_on', 'finding_reason', 'review_on',
)
OWNERSHIP_SECTIONS = [
    _section('arrangement_and_scope', 'Arrangement and scope', [
        _field('title', 'Working name'),
        _field('record_type', 'What are you recording?', kind='select',
               options=[(value, {'plan': 'Plan or proposal', 'reported_arrangement': 'Reported arrangement',
                                 'reported_change': 'Reported change'}[value])
                        for value in OWNERSHIP_RECORD_TYPES]),
        _field('ownership_state', 'Reported or planned status', kind='select',
               options=[(value, {'unknown': 'Not yet known', 'being_discussed': 'Being discussed',
                                 'proposed': 'Proposed', 'reported_agreed': 'Reported as agreed',
                                 'under_review': 'Under review', 'disputed': 'Reported as disputed',
                                 'ended': 'Reported as ended'}[value])
                        for value in OWNERSHIP_STATES]),
        'venture_scope', 'parties_or_roles']),
    _section('contributions_and_rights', 'Contributions and rights described', [
        'contribution_summary', 'economic_rights_summary', 'decision_rights_summary',
        'change_and_transfer_terms', 'accountable_role']),
    _section('reported_change_and_review', 'Reported changes and review', [
        'observed_condition', _field('observed_on', 'Date of reported arrangement or change', kind='date'),
        'finding', 'finding_reason', _field('review_on', 'Review again by', kind='date'),
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'),
        *OBSERVATION_FIELDS]),
]

PHYSICAL_RECORD_TYPES = ('plan', 'reported_observation', 'reported_change')
PHYSICAL_STATES = ('unknown', 'considering', 'planned', 'reported_active', 'changed', 'disrupted', 'paused', 'ended')
PHYSICAL_SETTINGS = ('unknown', 'remote_or_distributed', 'shared_workspace', 'leased_workspace',
                     'owned_workspace', 'partner_or_supplier_site', 'customer_or_delivery_locations',
                     'mobile_or_temporary', 'other_declared')
PHYSICAL_CONTROL_CONTEXTS = ('unknown', 'venture_control', 'shared_control', 'third_party_control', 'not_applicable')
PHYSICAL_FOOTPRINT_FIELDS = (
    'record_type', 'footprint_state', 'setting_type', 'operating_scope', 'geographic_scope',
    'site_reference', 'control_context', 'work_pattern', 'access_and_inclusion',
    'resource_needs', 'energy_and_utilities', 'materials_and_waste', 'physical_continuity',
    'community_or_environment_context', 'accountable_role', 'observed_condition',
    'observed_on', 'finding_reason', 'review_on',
)
PHYSICAL_FOOTPRINT_SECTIONS = [
    _section('place_and_scope', 'Place and operating scope', [
        _field('title', 'Working name'),
        _field('record_type', 'What are you recording?', kind='select', options=[
            (value, {'plan': 'Plan or proposal', 'reported_observation': 'Reported observation',
                     'reported_change': 'Reported change'}[value]) for value in PHYSICAL_RECORD_TYPES]),
        _field('footprint_state', 'Planned or reported state', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PHYSICAL_STATES]),
        _field('setting_type', 'What kind of physical setting is in scope?', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PHYSICAL_SETTINGS]),
        'operating_scope', 'geographic_scope', 'site_reference',
        _field('control_context', 'Who controls or provides this setting?', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PHYSICAL_CONTROL_CONTEXTS]),
    ]),
    _section('work_and_access', 'Work pattern, access and resources', [
        'work_pattern', 'access_and_inclusion', 'resource_needs',
    ]),
    _section('operations_and_effects', 'Utilities, materials and continuity', [
        'energy_and_utilities', 'materials_and_waste', 'physical_continuity',
        'community_or_environment_context', 'accountable_role',
    ]),
    _section('observations_and_review', 'Reported observations and review', [
        'observed_condition', _field('observed_on', 'Date of reported observation', kind='date'),
        'finding', 'finding_reason', _field('review_on', 'Review again by', kind='date'),
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'),
        *OBSERVATION_FIELDS,
    ]),
]

SCALING_RECORD_TYPES = ('plan', 'reported_transition', 'reported_review')
SCALING_PHASES = ('unknown', 'exploring', 'starting', 'operating', 'growing', 'established', 'adapting', 'pausing', 'transitioning', 'winding_down')
SCALING_INTENTS = ('unknown', 'grow', 'maintain', 'pivot', 'pause', 'recover', 'transfer_or_succeed', 'wind_down', 'close_or_exit', 'not_applicable')
SCALING_STATES = ('unknown', 'considering', 'proposed', 'planned', 'reported_in_progress', 'reported_completed', 'reported_deferred', 'reported_cancelled')
SCALING_LIFECYCLE_FIELDS = (
    'record_type', 'lifecycle_phase', 'transition_intent', 'transition_state', 'venture_scope',
    'desired_change', 'reason_and_opportunity', 'decision_triggers', 'horizon_and_sequence',
    'capacity_and_investment', 'operating_model_changes', 'dependencies_and_constraints',
    'affected_stakeholders', 'quality_and_impact_guardrails', 'continuity_and_handover',
    'accountable_role', 'observed_change', 'observed_on', 'finding_reason', 'review_on',
)
SCALING_LIFECYCLE_SECTIONS = [
    _section('direction_and_scope', 'Direction and venture scope', [
        _field('title', 'Working name'),
        _field('record_type', 'What are you recording?', kind='select', options=[(value, {'plan': 'Plan or option', 'reported_transition': 'Reported transition', 'reported_review': 'Reported review'}[value]) for value in SCALING_RECORD_TYPES]),
        _field('lifecycle_phase', 'Founder-described operating phase', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SCALING_PHASES]),
        _field('transition_intent', 'Direction being considered', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SCALING_INTENTS]),
        _field('transition_state', 'Planned or reported state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in SCALING_STATES]),
        'venture_scope', 'desired_change', 'reason_and_opportunity',
    ]),
    _section('decision_and_sequence', 'Decision conditions and sequence', [
        'decision_triggers', 'horizon_and_sequence', 'capacity_and_investment',
        'operating_model_changes', 'dependencies_and_constraints',
    ]),
    _section('people_and_safeguards', 'People, continuity and safeguards', [
        'affected_stakeholders', 'quality_and_impact_guardrails', 'continuity_and_handover',
        'accountable_role', _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'),
    ]),
    _section('reported_transition_and_review', 'Reported transition and next review', [
        'observed_change', _field('observed_on', 'Date of reported change or review', kind='date'),
        'finding', 'finding_reason', _field('review_on', 'Review again by', kind='date'),
    ]),
]

LEGAL_RECORD_TYPES = ('plan', 'reported_obligation', 'reported_review')
LEGAL_REQUIREMENT_AREAS = ('unknown', 'entity_and_registration', 'tax_and_accounting', 'employment_and_work',
    'permits_and_sector_rules', 'products_and_consumers', 'contracts_and_partners', 'data_and_privacy',
    'intellectual_property', 'environment_and_safety', 'trade_and_cross_border', 'governance_and_reporting', 'other')
LEGAL_APPLICABILITY = ('unknown', 'potentially_relevant', 'confirmed_by_responsible_human',
    'not_applicable_by_responsible_human', 'disputed_or_unclear')
LEGAL_STATES = ('unknown', 'researching', 'planned', 'in_progress', 'reported_complete', 'changed', 'overdue_reported', 'disputed')
LEGAL_COMPLIANCE_FIELDS = (
    'record_type', 'requirement_area', 'declared_applicability', 'declared_state', 'venture_and_activity_scope',
    'jurisdiction_scope', 'authority_or_source', 'obligation_or_question', 'planned_response', 'accountable_role',
    'due_on', 'observed_obligation_or_change', 'observed_on', 'finding_reason', 'review_on',
)
LEGAL_COMPLIANCE_SECTIONS = [
    _section('obligation_scope', 'Requirement and venture scope', [
        _field('title', 'Working name'),
        _field('record_type', 'What are you recording?', kind='select', options=[(value, {'plan': 'Plan or question', 'reported_obligation': 'Reported obligation or change', 'reported_review': 'Reported review'}[value]) for value in LEGAL_RECORD_TYPES]),
        _field('requirement_area', 'Which area may be relevant?', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in LEGAL_REQUIREMENT_AREAS]),
        _field('declared_applicability', 'What has a responsible human concluded about applicability?', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in LEGAL_APPLICABILITY]),
        _field('declared_state', 'Planned or reported status', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in LEGAL_STATES]),
        'venture_and_activity_scope', 'jurisdiction_scope', 'authority_or_source', 'obligation_or_question',
    ]),
    _section('response_and_ownership', 'Response and accountable role', [
        'planned_response', 'accountable_role', _field('due_on', 'Declared or reported due date', kind='date'),
    ]),
    _section('reported_obligation_and_review', 'Reported obligation and next review', [
        'observed_obligation_or_change', _field('observed_on', 'Date of reported obligation or change', kind='date'),
        'finding', 'finding_reason', _field('review_on', 'Review again by', kind='date'),
    ]),
]

ETHICS_RECORD_TYPES = ('plan', 'reported_concern', 'reported_review', 'reported_outcome')
ETHICS_FOCUS_AREAS = ('unknown', 'people_and_rights', 'environment_and_community', 'products_and_services',
    'suppliers_and_partners', 'access_and_inclusion', 'claims_and_measurement', 'other')
ETHICS_APPLICABILITY = ('unknown', 'potentially_relevant', 'declared_by_responsible_human', 'disputed_or_unclear')
ETHICS_STATES = ('unknown', 'planned', 'in_progress', 'reported_addressed', 'changed', 'unresolved', 'mixed')
ETHICS_IMPACT_FIELDS = (
    'record_type', 'focus_area', 'declared_relevance', 'declared_state', 'venture_activity_scope', 'affected_groups',
    'potential_or_observed_effect', 'input_and_perspectives', 'response_or_safeguard', 'accountable_role',
    'intended_outcome', 'measure_and_baseline', 'observed_change', 'observed_on', 'finding_reason', 'review_on',
)
ETHICS_IMPACT_SECTIONS = [
    _section('people_and_effects', 'People, place and possible effects', [
        _field('title', 'Working name'),
        _field('record_type', 'What are you recording?', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ETHICS_RECORD_TYPES]),
        _field('focus_area', 'Which area should be considered?', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ETHICS_FOCUS_AREAS]),
        _field('declared_relevance', 'How does a responsible person describe its relevance?', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ETHICS_APPLICABILITY]),
        _field('declared_state', 'Planned or reported status', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ETHICS_STATES]),
        'venture_activity_scope', 'affected_groups', 'potential_or_observed_effect', 'input_and_perspectives',
    ]),
    _section('response_and_learning', 'Response, learning and review', [
        'response_or_safeguard', 'accountable_role', 'intended_outcome', 'measure_and_baseline',
        'observed_change', _field('observed_on', 'Date of reported information', kind='date'),
        'finding', 'finding_reason', _field('review_on', 'Review again by', kind='date'),
    ]),
]

# This is a routing register, not a library of sector rules. Industry-specific
# requirements remain in the linked legal/risk registers and require human
# review against current, authoritative sources.
INDUSTRY_RECORD_TYPES = ('plan', 'reported_review')
INDUSTRY_STATES = ('unknown', 'potentially_relevant', 'needs_specialist_review',
    'routed_to_legal_or_risk', 'not_relevant_by_responsible_human', 'disputed_or_unclear')
INDUSTRY_MODULE_FIELDS = (
    'record_type', 'industry_or_sector', 'geography_scope', 'activity_scope', 'specialist_question',
    'reference_source', 'declared_state', 'accountable_role', 'specialist_role', 'review_on',
    'reported_decision', 'observed_on', 'finding_reason',
)
INDUSTRY_MODULE_SECTIONS = [
    _section('sector_and_activity', 'Sector, geography and activity', [
        _field('title', 'Working name'),
        _field('record_type', 'What are you recording?', kind='select', options=[('plan', 'Question or plan'), ('reported_review', 'Reported specialist review')]),
        _field('declared_state', 'What needs attention?', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in INDUSTRY_STATES]),
        'industry_or_sector', 'geography_scope', 'activity_scope', 'specialist_question',
    ]),
    _section('source_and_human_review', 'Source, specialist and next review', [
        'reference_source', 'accountable_role', 'specialist_role', _field('review_on', 'Review again by', kind='date'),
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'),
    ]),
    _section('reported_review', 'Reported specialist review (not a verified determination)', [
        'reported_decision', _field('observed_on', 'Date of reported review', kind='date'), 'finding', 'finding_reason',
    ]),
]

# Organization-level plans only. Never model individual personnel records,
# compensation, health, performance or other person-identifying information.
ORGANISATION_PEOPLE_TOPICS = {
    'structure': ('organisation_design', 'teams_and_units', 'roles', 'responsibilities', 'job_architecture'),
    'workforce_plan': ('capacity_needs', 'hiring_approach', 'engagement_models', 'contractor_approach', 'onboarding', 'offboarding', 'succession_continuity'),
    'development': ('learning_and_development', 'performance_approach', 'recognition_approach', 'reward_principles'),
    'culture_and_care': ('engagement', 'inclusion', 'wellbeing_principles', 'psychological_safety', 'internal_communication', 'culture', 'leadership', 'conflict_routes', 'employee_relations'),
    'review': ('workforce_analytics',),
}
ORGANISATION_PEOPLE_STATES = ('unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable')
ORGANISATION_PEOPLE_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in ORGANISATION_PEOPLE_TOPICS)
ORGANISATION_PEOPLE_DATES = ('observed_on', 'review_on', *(('reviewed_on' if area == 'review' else area + '_on') for area in ORGANISATION_PEOPLE_TOPICS))
ORGANISATION_PEOPLE_SECTIONS = [
    _section('structure_and_roles', 'Structure and responsibilities', ['title', 'organisation_scope', 'accountable_role', *ORGANISATION_PEOPLE_TOPICS['structure'],
        _field('structure_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ORGANISATION_PEOPLE_STATES]),
        'structure_observation', _field('structure_on', kind='date'), _field('structure_evidence_links', kind='scoped_evidence_links')]),
    _section('capacity_and_transitions', 'Capacity and team transitions', [*ORGANISATION_PEOPLE_TOPICS['workforce_plan'],
        _field('workforce_plan_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ORGANISATION_PEOPLE_STATES]),
        'workforce_plan_observation', _field('workforce_plan_on', kind='date'), _field('workforce_plan_evidence_links', kind='scoped_evidence_links')]),
    _section('learning_and_recognition', 'Learning and recognition', [*ORGANISATION_PEOPLE_TOPICS['development'],
        _field('development_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ORGANISATION_PEOPLE_STATES]),
        'development_observation', _field('development_on', kind='date'), _field('development_evidence_links', kind='scoped_evidence_links')]),
    _section('culture_and_care', 'Culture and ways of working', [*ORGANISATION_PEOPLE_TOPICS['culture_and_care'],
        _field('culture_and_care_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ORGANISATION_PEOPLE_STATES]),
        'culture_and_care_observation', _field('culture_and_care_on', kind='date'), _field('culture_and_care_evidence_links', kind='scoped_evidence_links')]),
    _section('review_and_connections', 'Review and connections', [*ORGANISATION_PEOPLE_TOPICS['review'],
        _field('review_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in ORGANISATION_PEOPLE_STATES]),
        'review_observation', _field('reviewed_on', 'Date of reported review', kind='date'), _field('review_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# Venture-level capability and asset planning. These are decision prompts,
# not valuations, accounting classifications, purchasing or ownership advice.
CAPABILITIES_ASSETS_TOPICS = {
    'capability_direction': ('capability_needs', 'distinctive_capabilities', 'capability_dependencies', 'capability_evolution'),
    'resource_access': ('time_and_capacity', 'knowledge_and_skills', 'technology_and_tools', 'data_and_information', 'cash_and_funding_context', 'physical_resources', 'partner_and_network_access'),
    'assets_and_rights': ('tangible_assets', 'intangible_assets', 'asset_control_basis', 'asset_access_limits', 'asset_condition_and_continuity'),
    'gaps_and_options': ('capability_gaps', 'resource_gaps', 'develop_or_acquire_options', 'shared_or_partner_options', 'dependency_constraints'),
    'review': ('resource_sufficiency_review', 'capability_learning_review', 'asset_retirement_or_transition'),
}
CAPABILITIES_ASSETS_STATES = ('unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable')
CAPABILITIES_ASSETS_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in CAPABILITIES_ASSETS_TOPICS)
CAPABILITIES_ASSETS_DATES = ('observed_on', 'review_on', *(('reviewed_on' if area == 'review' else area + '_on') for area in CAPABILITIES_ASSETS_TOPICS))
CAPABILITIES_ASSETS_SECTIONS = [
    _section('capability_direction', 'Capabilities needed', ['title', 'venture_scope', 'accountable_role', *CAPABILITIES_ASSETS_TOPICS['capability_direction'],
        _field('capability_direction_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CAPABILITIES_ASSETS_STATES]),
        'capability_direction_observation', _field('capability_direction_on', kind='date'), _field('capability_direction_evidence_links', kind='scoped_evidence_links')]),
    _section('resource_access', 'Resources and access', [*CAPABILITIES_ASSETS_TOPICS['resource_access'],
        _field('resource_access_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CAPABILITIES_ASSETS_STATES]),
        'resource_access_observation', _field('resource_access_on', kind='date'), _field('resource_access_evidence_links', kind='scoped_evidence_links')]),
    _section('assets_and_rights', 'Assets and usage rights', [*CAPABILITIES_ASSETS_TOPICS['assets_and_rights'],
        _field('assets_and_rights_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CAPABILITIES_ASSETS_STATES]),
        'assets_and_rights_observation', _field('assets_and_rights_on', kind='date'), _field('assets_and_rights_evidence_links', kind='scoped_evidence_links')]),
    _section('gaps_and_options', 'Gaps and options', [*CAPABILITIES_ASSETS_TOPICS['gaps_and_options'],
        _field('gaps_and_options_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CAPABILITIES_ASSETS_STATES]),
        'gaps_and_options_observation', _field('gaps_and_options_on', kind='date'), _field('gaps_and_options_evidence_links', kind='scoped_evidence_links')]),
    _section('review_and_connections', 'Review and connections', [*CAPABILITIES_ASSETS_TOPICS['review'],
        _field('review_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in CAPABILITIES_ASSETS_STATES]),
        'review_observation', _field('reviewed_on', 'Date of reported review', kind='date'), _field('review_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# Technology planning stays at venture decision level. It does not configure
# infrastructure, approve an architecture, or attest security or resilience.
TECHNOLOGY_ARCHITECTURE_TOPICS = {
    'purpose_and_scope': ('technology_outcomes', 'system_scope', 'users_and_service_boundaries', 'technical_constraints'),
    'design_and_dependencies': ('system_components', 'architecture_choices', 'design_rationale', 'technical_standards', 'critical_dependencies'),
    'data_and_integration': ('system_integrations', 'data_flows_and_boundaries', 'information_responsibilities', 'interoperability_needs', 'technology_partners'),
    'delivery_and_operation': ('hosting_and_environment_choices', 'release_and_change_approach', 'operational_observability', 'support_and_maintenance', 'continuity_assumptions'),
    'review_and_connections': ('technology_cost_context', 'technical_debt_and_tradeoffs', 'technology_risks_and_constraints', 'architecture_review_triggers'),
}
TECHNOLOGY_ARCHITECTURE_STATES = ('unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable')
TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in TECHNOLOGY_ARCHITECTURE_TOPICS)
TECHNOLOGY_ARCHITECTURE_DATES = ('observed_on', 'review_on', *(('reviewed_on' if area == 'review_and_connections' else area + '_on') for area in TECHNOLOGY_ARCHITECTURE_TOPICS))
TECHNOLOGY_ARCHITECTURE_SECTIONS = [
    _section('purpose_and_scope', 'Purpose and scope', ['title', 'venture_scope', 'accountable_role', *TECHNOLOGY_ARCHITECTURE_TOPICS['purpose_and_scope'],
        _field('purpose_and_scope_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in TECHNOLOGY_ARCHITECTURE_STATES]),
        'purpose_and_scope_observation', _field('purpose_and_scope_on', kind='date'), _field('purpose_and_scope_evidence_links', kind='scoped_evidence_links')]),
    _section('design_and_dependencies', 'Design choices and dependencies', [*TECHNOLOGY_ARCHITECTURE_TOPICS['design_and_dependencies'],
        _field('design_and_dependencies_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in TECHNOLOGY_ARCHITECTURE_STATES]),
        'design_and_dependencies_observation', _field('design_and_dependencies_on', kind='date'), _field('design_and_dependencies_evidence_links', kind='scoped_evidence_links')]),
    _section('data_and_integration', 'Information and integration', [*TECHNOLOGY_ARCHITECTURE_TOPICS['data_and_integration'],
        _field('data_and_integration_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in TECHNOLOGY_ARCHITECTURE_STATES]),
        'data_and_integration_observation', _field('data_and_integration_on', kind='date'), _field('data_and_integration_evidence_links', kind='scoped_evidence_links')]),
    _section('delivery_and_operation', 'Delivery and operation', [*TECHNOLOGY_ARCHITECTURE_TOPICS['delivery_and_operation'],
        _field('delivery_and_operation_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in TECHNOLOGY_ARCHITECTURE_STATES]),
        'delivery_and_operation_observation', _field('delivery_and_operation_on', kind='date'), _field('delivery_and_operation_evidence_links', kind='scoped_evidence_links')]),
    _section('review_and_connections', 'Review and connections', [*TECHNOLOGY_ARCHITECTURE_TOPICS['review_and_connections'],
        _field('review_and_connections_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in TECHNOLOGY_ARCHITECTURE_STATES]),
        'review_and_connections_observation', _field('reviewed_on', 'Date of reported review', kind='date'), _field('review_and_connections_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# Venture data planning captures descriptive metadata and governance choices,
# never raw datasets or person-level records.
DATA_KNOWLEDGE_TOPICS = {
    'purpose_and_boundaries': ('data_asset_scope', 'intended_data_use', 'decision_and_user_needs', 'use_boundaries'),
    'ownership_and_stewardship': ('data_owner_role', 'data_steward_role', 'data_decision_rights', 'shared_data_responsibilities'),
    'meaning_and_structure': ('data_definitions', 'data_model_scope', 'reference_and_master_data', 'metadata_description', 'authoritative_source'),
    'quality_and_traceability': ('quality_requirements', 'known_quality_limits', 'data_lineage', 'change_and_provenance_record', 'evidence_relationships'),
    'lifecycle_and_review': ('data_creation_and_collection', 'storage_and_access_arrangement', 'sharing_and_reuse', 'retention_and_disposition', 'knowledge_capture', 'review_triggers'),
}
DATA_KNOWLEDGE_STATES = ('unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable')
DATA_KNOWLEDGE_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in DATA_KNOWLEDGE_TOPICS)
DATA_KNOWLEDGE_DATES = ('observed_on', 'review_on', *(('reviewed_on' if area == 'lifecycle_and_review' else area + '_on') for area in DATA_KNOWLEDGE_TOPICS))
DATA_KNOWLEDGE_SECTIONS = [
    _section('purpose_and_boundaries', 'Purpose and boundaries', ['title', 'venture_scope', 'accountable_role', *DATA_KNOWLEDGE_TOPICS['purpose_and_boundaries'],
        _field('purpose_and_boundaries_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in DATA_KNOWLEDGE_STATES]),
        'purpose_and_boundaries_observation', _field('purpose_and_boundaries_on', kind='date'), _field('purpose_and_boundaries_evidence_links', kind='scoped_evidence_links')]),
    _section('ownership_and_stewardship', 'Ownership and stewardship', [*DATA_KNOWLEDGE_TOPICS['ownership_and_stewardship'],
        _field('ownership_and_stewardship_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in DATA_KNOWLEDGE_STATES]),
        'ownership_and_stewardship_observation', _field('ownership_and_stewardship_on', kind='date'), _field('ownership_and_stewardship_evidence_links', kind='scoped_evidence_links')]),
    _section('meaning_and_structure', 'Meaning and structure', [*DATA_KNOWLEDGE_TOPICS['meaning_and_structure'],
        _field('meaning_and_structure_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in DATA_KNOWLEDGE_STATES]),
        'meaning_and_structure_observation', _field('meaning_and_structure_on', kind='date'), _field('meaning_and_structure_evidence_links', kind='scoped_evidence_links')]),
    _section('quality_and_traceability', 'Quality and traceability', [*DATA_KNOWLEDGE_TOPICS['quality_and_traceability'],
        _field('quality_and_traceability_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in DATA_KNOWLEDGE_STATES]),
        'quality_and_traceability_observation', _field('quality_and_traceability_on', kind='date'), _field('quality_and_traceability_evidence_links', kind='scoped_evidence_links')]),
    _section('lifecycle_and_review', 'Lifecycle and review', [*DATA_KNOWLEDGE_TOPICS['lifecycle_and_review'],
        _field('lifecycle_and_review_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in DATA_KNOWLEDGE_STATES]),
        'lifecycle_and_review_observation', _field('reviewed_on', 'Date of reported review', kind='date'), _field('lifecycle_and_review_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# IP and innovation planning captures venture decisions, never confidential
# invention disclosures, legal advice or claims of ownership/protection.
IP_INNOVATION_TOPICS = {
    'innovation_direction': ('innovation_goal', 'innovation_opportunity', 'intended_beneficiary', 'commercial_use_context'),
    'knowledge_and_rights': ('intangible_asset_types', 'creation_and_contribution_roles', 'existing_rights_context', 'third_party_material_use', 'open_source_or_open_content_use'),
    'development_and_collaboration': ('development_work_scope', 'partner_and_contributor_context', 'access_and_use_arrangements', 'confidentiality_and_disclosure_controls'),
    'protection_and_exposure': ('protection_options_for_expert_review', 'jurisdiction_and_market_context', 'search_or_clearance_questions', 'disclosure_timing_and_risks'),
    'commercialisation_and_review': ('commercialisation_path', 'licensing_or_sharing_intent', 'cost_and_resource_assumptions', 'review_triggers', 'next_expert_question'),
}
IP_INNOVATION_STATES = ('unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable')
IP_INNOVATION_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in IP_INNOVATION_TOPICS)
IP_INNOVATION_DATES = ('observed_on', 'review_on', *(('reviewed_on' if area == 'commercialisation_and_review' else area + '_on') for area in IP_INNOVATION_TOPICS))
IP_INNOVATION_SECTIONS = [
    _section('innovation_direction', 'Innovation direction', ['title', 'venture_scope', 'accountable_role', *IP_INNOVATION_TOPICS['innovation_direction'],
        _field('innovation_direction_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in IP_INNOVATION_STATES]),
        'innovation_direction_observation', _field('innovation_direction_on', kind='date'), _field('innovation_direction_evidence_links', kind='scoped_evidence_links')]),
    _section('knowledge_and_rights', 'Knowledge and rights context', [*IP_INNOVATION_TOPICS['knowledge_and_rights'],
        _field('knowledge_and_rights_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in IP_INNOVATION_STATES]),
        'knowledge_and_rights_observation', _field('knowledge_and_rights_on', kind='date'), _field('knowledge_and_rights_evidence_links', kind='scoped_evidence_links')]),
    _section('development_and_collaboration', 'Development and collaboration', [*IP_INNOVATION_TOPICS['development_and_collaboration'],
        _field('development_and_collaboration_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in IP_INNOVATION_STATES]),
        'development_and_collaboration_observation', _field('development_and_collaboration_on', kind='date'), _field('development_and_collaboration_evidence_links', kind='scoped_evidence_links')]),
    _section('protection_and_exposure', 'Protection and exposure questions', [*IP_INNOVATION_TOPICS['protection_and_exposure'],
        _field('protection_and_exposure_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in IP_INNOVATION_STATES]),
        'protection_and_exposure_observation', _field('protection_and_exposure_on', kind='date'), _field('protection_and_exposure_evidence_links', kind='scoped_evidence_links')]),
    _section('commercialisation_and_review', 'Commercialisation and review', [*IP_INNOVATION_TOPICS['commercialisation_and_review'],
        _field('commercialisation_and_review_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in IP_INNOVATION_STATES]),
        'commercialisation_and_review_observation', _field('reviewed_on', 'Date of reported review', kind='date'), _field('commercialisation_and_review_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# Initiative planning connects strategy to intended benefits and later
# observations without turning a plan into approval, execution, or proof.
PLANNING_CHANGE_TOPICS = {
    'purpose_and_benefit': ('core_need', 'intended_beneficiary', 'intended_outcome', 'expected_benefit', 'benefit_measure'),
    'scope_and_output': ('intended_deliverables', 'in_scope', 'out_of_scope', 'acceptance_conditions', 'operational_handoff'),
    'dependencies_and_capacity': ('priority_rationale', 'capacity_assumptions', 'sequence_and_timing', 'dependency_consequences'),
    'adoption_and_change': ('affected_stakeholders', 'needed_behaviour_change', 'adoption_support', 'readiness_signals', 'accessibility_and_safeguards'),
    'review_and_benefit_follow_up': ('decision_rights', 'benefit_owner_after_handoff', 'benefit_observation_plan', 'change_triggers', 'lessons_and_next_action'),
}
PLANNING_CHANGE_STATES = ('unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable')
PLANNING_CHANGE_REPORTED_STATES = ('unknown', 'proposed', 'selected', 'active', 'paused', 'handed_off', 'closed', 'withdrawn')
PLANNING_CHANGE_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in PLANNING_CHANGE_TOPICS)
PLANNING_CHANGE_DATES = ('observed_on', 'review_on', 'benefit_observed_on',
    *(('reviewed_on' if area == 'review_and_benefit_follow_up' else area + '_on') for area in PLANNING_CHANGE_TOPICS))
PLANNING_CHANGE_SECTIONS = [
    _section('purpose_and_benefit', 'Purpose and intended benefit', [
        'title', 'venture_scope', 'accountable_role', *PLANNING_CHANGE_TOPICS['purpose_and_benefit'],
        _field('initiative_state', 'Reported initiative status', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PLANNING_CHANGE_REPORTED_STATES]),
        _field('purpose_and_benefit_state', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PLANNING_CHANGE_STATES]),
        'purpose_and_benefit_observation', _field('purpose_and_benefit_on', kind='date'),
        _field('purpose_and_benefit_evidence_links', kind='scoped_evidence_links')]),
    _section('scope_and_output', 'Scope, outputs and hand-off', [
        *PLANNING_CHANGE_TOPICS['scope_and_output'],
        _field('scope_and_output_state', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PLANNING_CHANGE_STATES]),
        'scope_and_output_observation', _field('scope_and_output_on', kind='date'),
        _field('scope_and_output_evidence_links', kind='scoped_evidence_links')]),
    _section('dependencies_and_capacity', 'Dependencies and capacity assumptions', [
        *PLANNING_CHANGE_TOPICS['dependencies_and_capacity'],
        _field('dependencies_and_capacity_state', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PLANNING_CHANGE_STATES]),
        'dependencies_and_capacity_observation', _field('dependencies_and_capacity_on', kind='date'),
        _field('dependencies_and_capacity_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links')]),
    _section('adoption_and_change', 'People, adoption and change', [
        *PLANNING_CHANGE_TOPICS['adoption_and_change'],
        _field('adoption_and_change_state', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PLANNING_CHANGE_STATES]),
        'adoption_and_change_observation', _field('adoption_and_change_on', kind='date'),
        _field('adoption_and_change_evidence_links', kind='scoped_evidence_links')]),
    _section('review_and_benefit_follow_up', 'Review and benefit follow-up', [
        *PLANNING_CHANGE_TOPICS['review_and_benefit_follow_up'],
        _field('review_and_benefit_follow_up_state', kind='select', options=[
            (value, value.replace('_', ' ').capitalize()) for value in PLANNING_CHANGE_STATES]),
        'review_and_benefit_follow_up_observation', _field('reviewed_on', 'Date of reported review', kind='date'),
        _field('review_and_benefit_follow_up_evidence_links', kind='scoped_evidence_links'),
        'benefit_observation', _field('benefit_observed_on', 'Date of reported benefit observation', kind='date'),
        _field('benefit_evidence_links', 'Sources for reported benefit observation', kind='scoped_evidence_links'),
        'closure_observation', _field('closed_on', 'Reported closure date', kind='date'),
        _field('closure_evidence_links', 'Closure sources', kind='scoped_evidence_links'), *OBSERVATION_FIELDS]),
]

# Stakeholder records focus on affected groups and decision-relevant input. They
# deliberately avoid named-person dossiers, influence scoring and consent claims.
STAKEHOLDER_TOPICS = {
    'group_and_effect': ('stakeholder_group', 'venture_relationship', 'possible_effect', 'uncertainty_and_gaps'),
    'participation_plan': ('input_needed', 'participation_method', 'accessibility_and_safety', 'groups_not_yet_heard'),
    'reported_engagement': ('engagement_method', 'limitations_and_absence', 'response_to_input'),
    'follow_up_and_review': ('accountable_role', 'follow_up_action', 'follow_up_due_on', 'review_question'),
}
STAKEHOLDER_STATES = ('unknown', 'planned', 'reported', 'not_started', 'not_applicable')
STAKEHOLDER_REPORTED_STATES = ('unknown', 'not_started', 'planned', 'reported')
STAKEHOLDER_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in STAKEHOLDER_TOPICS)
STAKEHOLDER_DATES = ('observed_on', 'review_on', 'follow_up_due_on',
    'group_and_effect_on', 'participation_plan_on', 'engagement_on')
STAKEHOLDER_SECTIONS = [
    _section('group_and_effect', 'People and groups who may be affected', [
        'title', 'stakeholder_group', 'venture_relationship', 'possible_effect', 'uncertainty_and_gaps',
        _field('group_and_effect_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in STAKEHOLDER_STATES]),
        'group_and_effect_observation', _field('group_and_effect_on', kind='date'),
        _field('group_and_effect_evidence_links', kind='scoped_evidence_links')]),
    _section('participation_plan', 'How to invite relevant input', [
        *STAKEHOLDER_TOPICS['participation_plan'],
        _field('participation_plan_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in STAKEHOLDER_STATES]),
        'participation_plan_observation', _field('participation_plan_on', kind='date'),
        _field('participation_plan_evidence_links', kind='scoped_evidence_links')]),
    _section('reported_engagement', 'What people have reportedly shared', [
        *STAKEHOLDER_TOPICS['reported_engagement'],
        _field('engagement_state', 'Reported engagement status', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in STAKEHOLDER_REPORTED_STATES]),
        'reported_input', _field('engagement_on', 'Date of reported input', kind='date'),
        _field('reported_engagement_evidence_links', kind='scoped_evidence_links')]),
    _section('follow_up_and_review', 'Response and next review', [
        *STAKEHOLDER_TOPICS['follow_up_and_review'], _field('follow_up_due_on', kind='date'),
        _field('follow_up_and_review_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in STAKEHOLDER_STATES]),
        'follow_up_observation', _field('follow_up_on', 'Date of reported follow-up', kind='date'),
        _field('follow_up_and_review_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# External relationship accounts describe organization-to-organization
# collaboration and institutional links, not affected-person registers or the
# specific procurement/delivery cases owned by the supply-chain component.
EXTERNAL_RELATIONSHIP_TOPICS = {
    'scope_and_objective': ('counterparty_context', 'counterparty_role', 'venture_objective', 'relationship_scope', 'geographic_scope'),
    'contributions_and_governance': ('venture_contribution', 'counterparty_contribution', 'complementary_capabilities', 'shared_assets_and_knowledge', 'decision_rights', 'review_and_escalation'),
    'arrangements_and_boundaries': ('arrangement_scope', 'responsibilities', 'commitments_and_conditions', 'information_and_ip_boundaries', 'access_and_authority_limits'),
    'dependence_and_responsible_conduct': ('dependency_and_alternatives', 'criticality_and_exit_constraints', 'possible_adverse_impacts', 'safeguards_and_response', 'knowledge_gaps_and_uncertainty', 'alternative_if_no_agreement'),
    'review_and_transition': ('outcome_intent', 'milestones_and_deliverables', 'performance_observation', 'change_or_exit_triggers', 'transition_and_offboarding', 'accountable_role', 'follow_up_action'),
}
EXTERNAL_RELATIONSHIP_TYPES = ('unknown', 'strategic_alliance', 'public_institution', 'research_or_education', 'joint_delivery', 'distribution', 'funding_or_investment', 'industry_network', 'community_or_civil_society', 'other')
EXTERNAL_RELATIONSHIP_STATES = ('unknown', 'planned', 'reported', 'not_applicable', 'disputed')
EXTERNAL_RELATIONSHIP_LIFECYCLE = ('unknown', 'proposed', 'selected', 'active_reported', 'paused_reported', 'ended_reported', 'not_pursued')
EXTERNAL_ARRANGEMENT_STATES = ('unknown', 'not_started', 'planned', 'reported_in_effect', 'reported_changed', 'reported_ended')
EXTERNAL_RELATIONSHIP_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in EXTERNAL_RELATIONSHIP_TOPICS)
EXTERNAL_RELATIONSHIP_DATES = ('observed_on', 'review_on', 'agreement_on', 'agreement_until', 'ended_on', 'follow_up_due_on',
    *(('reviewed_on' if area == 'review_and_transition' else area + '_on') for area in EXTERNAL_RELATIONSHIP_TOPICS))
EXTERNAL_RELATIONSHIP_SECTIONS = [
    _section('scope_and_objective', 'Relationship scope and purpose', [
        'title', _field('relationship_type', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_RELATIONSHIP_TYPES]),
        'counterparty_context', 'counterparty_role', 'venture_objective', 'relationship_scope', 'geographic_scope',
        _field('relationship_state', 'Reported relationship status', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_RELATIONSHIP_LIFECYCLE]),
        _field('scope_and_objective_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_RELATIONSHIP_STATES]),
        'scope_and_objective_observation', _field('scope_and_objective_on', kind='date'),
        _field('scope_and_objective_evidence_links', kind='scoped_evidence_links')]),
    _section('contributions_and_governance', 'Contributions and decision arrangements', [
        *EXTERNAL_RELATIONSHIP_TOPICS['contributions_and_governance'],
        _field('contributions_and_governance_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_RELATIONSHIP_STATES]),
        'contributions_and_governance_observation', _field('contributions_and_governance_on', kind='date'),
        _field('contributions_and_governance_evidence_links', kind='scoped_evidence_links')]),
    _section('arrangements_and_boundaries', 'Reported arrangements and boundaries', [
        *EXTERNAL_RELATIONSHIP_TOPICS['arrangements_and_boundaries'],
        _field('agreement_status', 'Reported arrangement status', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_ARRANGEMENT_STATES]),
        'agreement_observation', _field('agreement_on', 'Date of reported arrangement observation', kind='date'),
        _field('agreement_until', 'Reported arrangement end or review date', kind='date'),
        _field('arrangements_and_boundaries_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_RELATIONSHIP_STATES]),
        'arrangements_and_boundaries_observation', _field('arrangements_and_boundaries_on', kind='date'),
        _field('arrangements_and_boundaries_evidence_links', kind='scoped_evidence_links')]),
    _section('dependence_and_responsible_conduct', 'Dependencies and possible effects', [
        *EXTERNAL_RELATIONSHIP_TOPICS['dependence_and_responsible_conduct'],
        _field('alternative_if_no_agreement', 'If no agreement is reached, what is your best alternative?'),
        _field('dependence_and_responsible_conduct_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_RELATIONSHIP_STATES]),
        'dependence_and_responsible_conduct_observation', _field('dependence_and_responsible_conduct_on', kind='date'),
        _field('dependence_and_responsible_conduct_evidence_links', kind='scoped_evidence_links')]),
    _section('review_and_transition', 'Review, change and transition', [
        *EXTERNAL_RELATIONSHIP_TOPICS['review_and_transition'], _field('follow_up_due_on', kind='date'),
        _field('review_and_transition_state', kind='select', options=[(value, value.replace('_', ' ').capitalize()) for value in EXTERNAL_RELATIONSHIP_STATES]),
        'review_and_transition_observation', _field('reviewed_on', 'Date of reported review or transition', kind='date'),
        _field('ended_on', 'Date of reported relationship end', kind='date'),
        _field('review_and_transition_evidence_links', kind='scoped_evidence_links'),
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]

# This is a role-based, founder-reported governance account. It deliberately
# avoids named persons, board/legal templates, authority scores and compliance
# findings; local legal authority must be checked outside the product.
GOVERNANCE_TOPICS = {
    'scope_and_principles': ('governance_purpose', 'venture_scope', 'decision_bodies', 'governing_roles', 'governance_principles', 'stakeholder_interests'),
    'authority_and_decisions': ('decision_domains', 'decision_rights', 'delegated_authority', 'reserved_decisions', 'decision_criteria', 'decision_owner', 'consultation_path', 'escalation_path'),
    'oversight_and_accountability': ('reporting_expectations', 'oversight_rhythm', 'risk_and_control_review', 'conflict_of_interest_handling', 'accountability_owner', 'recordkeeping_practice'),
    'decision_record': ('decision_question', 'decision_scope', 'authorized_role', 'alternatives_considered', 'decision_rationale', 'conditions_and_assumptions', 'decision_record'),
    'implementation_observation': ('implementation_scope', 'observed_effects_and_limits'),
    'review_and_learning': ('governance_review_question', 'governance_change_trigger', 'governance_change_report', 'lessons_and_learning', 'governance_review_owner', 'follow_up_action'),
}
GOVERNANCE_STATES = ('unknown', 'planned', 'reported', 'not_applicable', 'disputed')
GOVERNANCE_DECISION_STATES = ('unknown', 'proposed', 'made_reported', 'implemented_reported', 'deferred_reported', 'withdrawn_reported', 'superseded_reported')
GOVERNANCE_EVIDENCE_FIELDS = tuple(area + '_evidence_links' for area in GOVERNANCE_TOPICS)
GOVERNANCE_DATES = ('observed_on', 'review_on', 'decision_on', 'follow_up_due_on',
    *(('reviewed_on' if area == 'review_and_learning' else area + '_on') for area in GOVERNANCE_TOPICS))


def _governance_observation_key(area):
    return 'implementation_observation' if area == 'implementation_observation' else area + '_observation'


def _governance_date_key(area):
    return 'reviewed_on' if area == 'review_and_learning' else area + '_on'


def _governance_area(area, extra=()):
    return [*GOVERNANCE_TOPICS[area], *extra,
        _field(area + '_state', area.replace('_', ' ') + ' state', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in GOVERNANCE_STATES]),
        _governance_observation_key(area), _field(_governance_date_key(area), area.replace('_', ' ') + ' observation date', kind='date'),
        _field(area + '_evidence_links', area.replace('_', ' ') + ' sources', kind='scoped_evidence_links')]

GOVERNANCE_DECISION_SECTIONS = [
    _section('scope_and_principles', 'Scope and guiding principles', [
        'title', *_governance_area('scope_and_principles')]),
    _section('authority_and_decisions', 'Decision authority and escalation', [
        *_governance_area('authority_and_decisions')]),
    _section('oversight_and_accountability', 'Oversight and accountability', [
        *_governance_area('oversight_and_accountability')]),
    _section('decision_record', 'A decision record', [
        _field('decision_status', 'Reported decision status', kind='select',
            options=[(value, value.replace('_', ' ').capitalize()) for value in GOVERNANCE_DECISION_STATES]),
        _field('decision_on', 'Date of reported decision', kind='date'),
        *_governance_area('decision_record')]),
    _section('implementation_observation', 'Implementation observations', [
        *_governance_area('implementation_observation')]),
    _section('review_and_learning', 'Review, change and learning', [
        *_governance_area('review_and_learning'), _field('review_on', 'Next governance review date', kind='date'),
        _field('follow_up_due_on', 'Planned follow-up date', kind='date'),
        _field('dependency_relation_ids', 'Related venture components', kind='component_relation_links'), *OBSERVATION_FIELDS[:3]]),
]


def _supply_fields(keys):
    return [_field(key, key.replace('_', ' '), kind='select', options=[(value, value.replace('_', ' ').capitalize())
                for value in SUPPLY_CHAIN_CHOICES[key]]) if key in SUPPLY_CHAIN_CHOICES else
            _field(key, key.replace('_', ' '), kind='date') if key in SUPPLY_CHAIN_DATES else key for key in keys]

def _supply_area(area):
    return _supply_fields([*SUPPLY_CHAIN_AREA_TOPICS[area],
        *([area + '_state'] if area + '_state' in SUPPLY_CHAIN_CHOICES else []),
        *SUPPLY_CHAIN_AREA_FIELDS[area], area + '_observation', area + '_on']) + [
        _field(area + '_evidence_links', area.replace('_', ' ') + ' sources', kind='scoped_evidence_links')]

SUPPLY_CHAIN_SECTIONS = [
    _section('scope_and_selection', 'scope and selection', [*_supply_fields([
        *SUPPLY_CHAIN_CONTEXT_FIELDS[:6], 'record_type', 'starts_on', 'ends_on']), *_supply_area('selection')]),
    _section('terms_and_responsibility', 'terms and responsibility', [*_supply_area('contract'),
        *_supply_fields(['contract_until', 'retained_responsibility', 'outsourcing_scope'])]),
    _section('onboarding_and_exit', 'onboarding and exit', [*_supply_area('onboarding'), *_supply_area('offboarding')]),
    _section('flow_and_delivery', 'flow and delivery', [*_supply_area('delivery'), *_supply_area('acceptance'),
        'inventory_scope', 'logistics_scope']),
    _section('dependence_and_continuity', 'dependence and continuity', [*_supply_area('disruption'), *_supply_area('recovery'),
        *_supply_area('risk'), 'concentration_scope', 'concentration_measure', 'concentration_denominator',
        'concentration_limits', 'dependency_condition', *_supply_area('ethical')]),
    _section('review_and_connections', 'review and connections', [*_supply_area('performance'),
        _field('dependency_relation_ids', 'Existing component connections', kind='component_relation_links'), *OBSERVATION_FIELDS]),
]
COMPONENT_KINDS = {'problem_opportunity': 'problem', 'customer_system': 'customer', 'value_proposition': 'value',
                   'offering_portfolio': 'offering', 'business_model': 'business_model', 'market_demand': 'market',
                   'competition_ecosystem': 'competition', 'external_environment': 'environment', 'strategic_choices': 'strategy',
                   'competitive_advantage': 'advantage', 'economic_model': 'economic', 'brand_narrative': 'brand',
                   'marketing_demand': 'marketing', 'channels_distribution': 'channels', 'sales_operations': 'sales', 'customer_success': 'customer_success', 'value_streams': 'value_streams', 'operations_delivery': 'operations', 'supply_chain': 'supply_chain', 'quality_management': 'quality_management', 'organisation_people': 'organisation_people', 'capabilities_assets': 'capabilities_assets'}
REGISTER_KEYS = {'problem': 'problem_register', 'customer': 'customer_register', 'value': 'value_register',
                 'offering': 'offering_register', 'business_model': 'business_model_register', 'market': 'market_register',
                 'competition': 'competition_register', 'environment': 'environment_register', 'strategy': 'strategy_register',
                 'advantage': 'advantage_register', 'economic': 'economic_register', 'brand': 'brand_register',
                 'marketing': 'marketing_register', 'channels': 'channels_register', 'sales': 'sales_register', 'customer_success': 'customer_success_register', 'value_streams': 'value_streams_register', 'operations': 'operations_register', 'supply_chain': 'supply_chain_register', 'quality_management': 'quality_management_register', 'organisation_people': 'organisation_people_register', 'capabilities_assets': 'capabilities_assets_register'}
REGISTER_LABELS = {'problem': 'Problems and opportunities', 'customer': 'Customers, users and beneficiaries',
                   'value': 'Value promises and positioning', 'offering': 'Offerings and portfolio',
                   'business_model': 'Business model and value exchanges', 'market': 'Markets, categories and demand',
                   'competition': 'Competition, alternatives and ecosystem', 'environment': 'External context and warning signals',
                   'strategy': 'Strategic choices and decision conditions', 'advantage': 'Advantage claims and durability',
                   'economic': 'Pricing, payment and funding arrangements', 'brand': 'Brand, claims, material and reputation records',
                   'marketing': 'Marketing activities and reported demand observations', 'channels': 'Channels, distribution and access arrangements',
                   'sales': 'Sales processes and reported opportunities', 'customer_success': 'Customer care processes, relationships and reported service cases', 'value_streams': 'Value streams, processes and reported work', 'operations': 'Operational arrangements and reported delivery', 'supply_chain': 'Sourcing, partner relationships and reported deliveries', 'quality_management': 'Quality requirements, checks and reported improvements', 'organisation_people': 'Organisation-level people and culture plans', 'capabilities_assets': 'Capability, resource and asset plans'}
SECTIONS = {'problem': PROBLEM_SECTIONS, 'customer': CUSTOMER_SECTIONS, 'value': VALUE_SECTIONS,
            'offering': OFFERING_SECTIONS, 'business_model': BUSINESS_MODEL_SECTIONS, 'market': MARKET_SECTIONS,
            'competition': COMPETITION_SECTIONS, 'environment': ENVIRONMENT_SECTIONS, 'strategy': STRATEGY_SECTIONS,
            'advantage': ADVANTAGE_SECTIONS, 'economic': ECONOMIC_SECTIONS, 'brand': BRAND_SECTIONS, 'marketing': MARKETING_SECTIONS,
            'channels': CHANNEL_SECTIONS, 'sales': SALES_SECTIONS, 'customer_success': CUSTOMER_SUCCESS_SECTIONS, 'value_streams': VALUE_STREAMS_SECTIONS, 'operations': OPERATIONS_SECTIONS, 'supply_chain': SUPPLY_CHAIN_SECTIONS, 'quality_management': QUALITY_SECTIONS, 'organisation_people': ORGANISATION_PEOPLE_SECTIONS,
                   'capabilities_assets': CAPABILITIES_ASSETS_SECTIONS}
COMPONENT_KINDS['technology_architecture'] = 'technology_architecture'
REGISTER_KEYS['technology_architecture'] = 'technology_architecture_register'
REGISTER_LABELS['technology_architecture'] = 'Technology systems and architecture plans'
SECTIONS['technology_architecture'] = TECHNOLOGY_ARCHITECTURE_SECTIONS
COMPONENT_KINDS['data_knowledge'] = 'data_knowledge'
REGISTER_KEYS['data_knowledge'] = 'data_knowledge_register'
REGISTER_LABELS['data_knowledge'] = 'Data, information, records and knowledge plans'
SECTIONS['data_knowledge'] = DATA_KNOWLEDGE_SECTIONS
COMPONENT_KINDS['ip_innovation'] = 'ip_innovation'
REGISTER_KEYS['ip_innovation'] = 'ip_innovation_register'
REGISTER_LABELS['ip_innovation'] = 'Innovation and intellectual-property plans'
SECTIONS['ip_innovation'] = IP_INNOVATION_SECTIONS
COMPONENT_KINDS['planning_projects_change'] = 'planning_change'
REGISTER_KEYS['planning_change'] = 'planning_change_register'
REGISTER_LABELS['planning_change'] = 'Initiatives, dependencies and intended benefits'
SECTIONS['planning_change'] = PLANNING_CHANGE_SECTIONS
COMPONENT_KINDS['stakeholder_system'] = 'stakeholders'
REGISTER_KEYS['stakeholders'] = 'stakeholder_register'
REGISTER_LABELS['stakeholders'] = 'People and groups affected by the venture'
SECTIONS['stakeholders'] = STAKEHOLDER_SECTIONS
COMPONENT_KINDS['external_relationships'] = 'external_relationships'
REGISTER_KEYS['external_relationships'] = 'external_relationship_register'
REGISTER_LABELS['external_relationships'] = 'External collaborations and institutional relationships'
SECTIONS['external_relationships'] = EXTERNAL_RELATIONSHIP_SECTIONS
COMPONENT_KINDS['governance_decisions'] = 'governance_decisions'
REGISTER_KEYS['governance_decisions'] = 'governance_decisions_register'
REGISTER_LABELS['governance_decisions'] = 'Decision roles, oversight and venture governance records'
SECTIONS['governance_decisions'] = GOVERNANCE_DECISION_SECTIONS
COMPONENT_KINDS['venture_identity'] = 'venture_identity'
REGISTER_KEYS['venture_identity'] = 'venture_identity_register'
REGISTER_LABELS['venture_identity'] = 'Venture identity and working scope'
SECTIONS['venture_identity'] = [
    _section('venture_description', 'What this venture is', [
        _field('title', 'Working name or identifier'), 'venture_description',
        'intended_beneficiaries', 'intended_outcome']),
    _section('venture_boundaries', 'What is inside and outside the scope', [
        'included_scope', 'excluded_scope', 'geographic_scope', 'operating_context']),
    _section('identity_evidence', 'Observations and sources', [*OBSERVATION_FIELDS]),
]
COMPONENT_KINDS['purpose_mission_vision'] = 'purpose_direction'
REGISTER_KEYS['purpose_direction'] = 'purpose_direction_register'
REGISTER_LABELS['purpose_direction'] = 'Direction and intended change'
SECTIONS['purpose_direction'] = [
    _section('why_this_matters', 'Why this matters', [
        _field('title', 'Working title'),
        _field('purpose_statement', 'Why does this venture need to exist?'),
        _field('intended_beneficiaries', 'Who is this intended to benefit?'),
    ]),
    _section('change_and_direction', 'The change this venture is working toward', [
        _field('intended_change', 'What meaningful change is it working toward?'),
        _field('future_direction', 'What would a better future look like?'),
        _field('time_horizon', 'Over what time horizon?'),
    ]),
    _section('guiding_choices', 'How this guides choices', [
        _field('guiding_principles', 'What principles should guide important choices?'),
        _field('trade_offs', 'What would this venture choose not to pursue?'),
    ]),
    _section('direction_evidence', 'Observations and sources', [*OBSERVATION_FIELDS]),
]
COMPONENT_KINDS['founder_readiness'] = 'build_capacity'
REGISTER_KEYS['build_capacity'] = 'build_capacity_register'
REGISTER_LABELS['build_capacity'] = 'Build capacity and support needs'
SECTIONS['build_capacity'] = [
    _section('build_scope', 'What capacity does this venture need?', [
        _field('title', 'Working title'),
        _field('build_scope', 'What work or stage are you planning for?'),
        _field('current_capacity', 'What time, skills or resources are currently available?'),
        _field('capacity_constraints', 'What practical constraints should the plan account for?'),
    ]),
    _section('support_and_gaps', 'What would help?', [
        _field('capability_gaps', 'What capability or knowledge still needs to be developed or found?'),
        _field('available_support', 'What support, collaborators or resources are already available?'),
        _field('support_needed', 'What support would make the next step more manageable?'),
    ]),
    _section('readiness_conditions', 'Conditions for a sustainable next step', [
        _field('readiness_conditions', 'What needs to be true before taking the next step?'),
    ]),
    _section('capacity_evidence', 'Observations and sources', [*OBSERVATION_FIELDS]),
]
COMPONENT_KINDS['performance_learning'] = 'performance_learning'
REGISTER_KEYS['performance_learning'] = 'performance_learning_register'
REGISTER_LABELS['performance_learning'] = 'Performance measures and learning reviews'
SECTIONS['performance_learning'] = PERFORMANCE_SECTIONS
COMPONENT_KINDS['risk_control_audit'] = 'risk_control_audit'
REGISTER_KEYS['risk_control_audit'] = 'risk_control_audit_register'
REGISTER_LABELS['risk_control_audit'] = 'Risk, controls and response plans'
SECTIONS['risk_control_audit'] = RISK_SECTIONS
COMPONENT_KINDS['security_privacy_resilience'] = 'security_privacy_resilience'
REGISTER_KEYS['security_privacy_resilience'] = 'security_privacy_resilience_register'
REGISTER_LABELS['security_privacy_resilience'] = 'Information, service protection and continuity plans'
SECTIONS['security_privacy_resilience'] = SECURITY_PRIVACY_SECTIONS
COMPONENT_KINDS['ownership_rights'] = 'ownership_rights'
REGISTER_KEYS['ownership_rights'] = 'ownership_rights_register'
REGISTER_LABELS['ownership_rights'] = 'Ownership arrangements and rights described'
SECTIONS['ownership_rights'] = OWNERSHIP_SECTIONS
COMPONENT_KINDS['physical_footprint'] = 'physical_footprint'
REGISTER_KEYS['physical_footprint'] = 'physical_footprint_register'
REGISTER_LABELS['physical_footprint'] = 'Physical places, resources and continuity plans'
SECTIONS['physical_footprint'] = PHYSICAL_FOOTPRINT_SECTIONS
COMPONENT_KINDS['scaling_lifecycle'] = 'scaling_lifecycle'
REGISTER_KEYS['scaling_lifecycle'] = 'scaling_lifecycle_register'
REGISTER_LABELS['scaling_lifecycle'] = 'Growth, change and continuity choices'
SECTIONS['scaling_lifecycle'] = SCALING_LIFECYCLE_SECTIONS
COMPONENT_KINDS['legal_compliance'] = 'legal_compliance'
REGISTER_KEYS['legal_compliance'] = 'legal_compliance_register'
REGISTER_LABELS['legal_compliance'] = 'Legal and regulatory obligations to review'
SECTIONS['legal_compliance'] = LEGAL_COMPLIANCE_SECTIONS
COMPONENT_KINDS['ethics_impact_sustainability'] = 'ethics_impact_sustainability'
REGISTER_KEYS['ethics_impact_sustainability'] = 'ethics_impact_register'
REGISTER_LABELS['ethics_impact_sustainability'] = 'People, environment and intended impact'
SECTIONS['ethics_impact_sustainability'] = ETHICS_IMPACT_SECTIONS
COMPONENT_KINDS['industry_modules'] = 'industry_modules'
REGISTER_KEYS['industry_modules'] = 'industry_modules_register'
REGISTER_LABELS['industry_modules'] = 'Industry context and specialist review'
SECTIONS['industry_modules'] = INDUSTRY_MODULE_SECTIONS
TEXT_FIELDS = {kind: {field['key'] for section in sections for field in section['fields']
                     if field['kind'] not in {'exchange_flows', 'market_estimate', 'alternative_comparisons', 'early_warning_signals',
                                              'decision_options', 'decision_conditions', 'component_relation_links', 'scoped_evidence_links'}} | {'id'}
               for kind, sections in SECTIONS.items()}


def public_input(kind):
    return {'key': REGISTER_KEYS[kind], 'label': REGISTER_LABELS[kind], 'required': kind != 'economic',
            'kind': 'discovery_register', 'register_type': kind, 'sections': deepcopy(SECTIONS[kind])}
