"""Source-checked market concepts, not forecasts or proof of realised demand."""

MARKET_SOURCES = {
    'market_research': {
        'title': 'SBA: Plan your business, market research and competitive analysis',
        'url': 'https://www.sba.gov/counseling/plan-your-business/',
        'checked_on': '2026-09-20',
    },
    'market_size': {
        'title': 'DARPA Transition and Commercialization Support Program: Determining Market Size',
        'url': 'https://www.darpa.mil/sites/default/files/attachment/2024-12/TCSP-Info-Sheet-Determining-Market-Size-082124.pdf',
        'checked_on': '2026-09-20',
    },
    'discerning_demand': {
        'title': 'USAID CII: Discerning Demand (2023), sections 1.1-1.2; original report hosted by BEAM Exchange',
        'url': 'https://beamexchange.org/documents/5832/2303_Discerning-Demand_A-Guide-to-Scale-driven-Product-Development-and-Introduction.pdf',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, related, sources):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'market', 'example': example,
        'prerequisites': [], 'related_concepts': related, 'components': ['market_demand'],
        'source_ids': sources, 'content_version': 1,
    }


MARKET_CONCEPT_DETAILS = [
    _entry('total_addressable_market', 'Total Addressable Market',
           'The estimated full opportunity for an offer within a declared market definition, before restricting it to what one venture can serve or obtain.',
           'No universal size equation. Checks declared scope; optional entered estimates share a stated unit, population, geography and period. Does not infer actual demand, revenue or profitability.',
           'What is included in the overall opportunity, in which unit and period, and what source supports that boundary?',
           'A synthetic estimate describes 1,000 organisations in one region for 2027, not 1,000 confirmed purchasers.',
           ['Serviceable Available Market', 'Market potential'], ['market_size', 'discerning_demand']),
    _entry('serviceable_available_market', 'Serviceable Available Market',
           'The estimated part of a defined overall opportunity that can be served under stated reach and delivery constraints.',
           'No universal size equation. Checks reach context and, when complete, entered subset ordering and arithmetic shares. Does not verify that distribution access or delivery capability exists.',
           'Which constraints narrow the opportunity to the group that the venture could serve?',
           'Language and delivery limits narrow a synthetic 1,000-organisation opportunity to 400; these remain assumptions to investigate.',
           ['Total Addressable Market', 'Serviceable Obtainable Market'], ['market_size', 'discerning_demand']),
    _entry('serviceable_obtainable_market', 'Serviceable Obtainable Market',
           'The estimated part of the serviceable opportunity a venture might obtain in a stated period, considering uptake and operational constraints.',
           'No universal forecast equation. Checks the declared obtainable scope and optional arithmetic consistency; does not turn a chosen share into observed sales or a defensible forecast.',
           'What adoption, competition and capacity assumptions support the part you expect to obtain?',
           'A synthetic target of 40 out of 400 reachable organisations is a 10 percent assumed share, not 40 contracts.',
           ['Serviceable Available Market', 'Market potential'], ['discerning_demand']),
    _entry('market_segmentation', 'Market segmentation',
           'Separating a market into groups with relevant differences in needs, behaviour or access so that research and decisions can be more specific.',
           'No universal equation. Checks a declared segment and reviewed customer context, not statistical segmentation quality or segment attractiveness.',
           'Which group is included, which is excluded, and how does that distinction affect access or need?',
           'A rota service examines volunteer-led groups separately from staffed agencies rather than treating their budgets and purchase decisions as identical.',
           ['Market potential', 'Serviceable Available Market'], ['market_research', 'market_size']),
    _entry('market_potential', 'Market potential',
           'An estimate of the opportunity that may exist under defined market conditions, distinct from observed uptake or one venture\'s realised results.',
           'No universal equation. Checks whether opportunity claims, access conditions and observed-demand accounts have stated context and limits; does not establish causal demand, growth or forecast accuracy.',
           'Which parts of this opportunity are estimated, and which behaviours have actually been observed?',
           'Interview interest may justify a trial but is recorded separately from paid orders or sustained use.',
           ['Total Addressable Market', 'Market segmentation'], ['market_research', 'discerning_demand']),
]
