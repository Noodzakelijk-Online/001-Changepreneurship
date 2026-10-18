"""Private comparison references; no measured advantage or strategy approval."""

COMPETITION_SOURCES = {
    'competition_sba': {
        'title': 'SBA: Plan your business, competitive analysis section',
        'url': 'https://www.sba.gov/counseling/plan-your-business/',
        'checked_on': '2026-09-20',
    },
    'competition_forces': {
        'title': 'Harvard Business School Institute for Strategy and Competitiveness: The Five Forces',
        'url': 'https://www.isc.hbs.edu/strategy/business-strategy/Pages/the-five-forces.aspx',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, related, sources):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'market', 'example': example,
        'prerequisites': [], 'related_concepts': related,
        'components': ['competition_ecosystem'], 'source_ids': sources, 'content_version': 1,
    }


COMPETITION_CONCEPT_DETAILS = [
    _entry('competitor', 'Competitor',
           'An organisation or offering competing to serve a relevant customer need or market segment, directly or indirectly.',
           'Checks the declared scope, alternative types and comparison descriptions. Does not discover competitors, verify their claims or rank superiority.',
           'What alternative is compared, for which stakeholder outcome, under what criterion and with what dated source and limitations?',
           'A synthetic rota service compares its proposed scheduling process with an existing supplier on coordinator effort; the entered descriptions remain claims.',
           ['Threat of substitutes', 'Porter’s Five Forces'], ['competition_sba']),
    _entry('threat_of_substitutes', 'Threat of substitutes',
           'Competitive pressure from a different way of meeting the same underlying need, whose attractiveness depends on trade-offs and switching conditions.',
           'Checks described alternatives and their stakeholder context. Internal solutions and doing nothing are additional Changepreneurship investigation categories, not automatically verified substitutes or measured threats.',
           'Could the stakeholder meet the underlying need differently, and what would make changing worthwhile or difficult?',
           'The founder records a spreadsheet and keeping the current manual process as distinct possibilities to investigate, not as proof of equivalent outcomes.',
           ['Competitor', 'Switching costs'], ['competition_forces']),
    _entry('porters_five_forces', 'Porter’s Five Forces',
           'A way to examine industry structure through rivalry, potential entry, substitutes and the bargaining power of suppliers and buyers.',
           'Checks presence and context of declared structural conditions. Does not execute a complete industry analysis, quantify force strength, calculate profitability or certify an attractive market.',
           'Which participants and conditions explain the reported pressures, and what observations could contradict the account?',
           'An account distinguishes dependence on one data supplier from a customer’s negotiating position rather than averaging them into an attractiveness score.',
           ['Threat of substitutes', 'Switching costs', 'Competitor'], ['competition_forces']),
    _entry('switching_costs', 'Switching costs',
           'The money, time, effort or other burdens a stakeholder faces when changing from one supplier or solution to another.',
           'Checks declared stakeholder and comparison scope for reported switching conditions. Does not measure costs, infer retention or approve restrictive practices.',
           'Who bears the burden of changing, which burden is observed, and which is only assumed?',
           'A synthetic customer may need to migrate schedules and train coordinators; these activities are recorded without inventing a euro value or retention rate.',
           ['Threat of substitutes', 'Competitor'], ['competition_forces']),
]
