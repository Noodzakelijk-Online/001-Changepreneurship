"""Private pricing questions; no executable tariffs or payment authorization."""

ECONOMIC_SOURCES = {
    'economic_usage_pricing': {
        'title': 'Stripe: Basic usage-based billing',
        'url': 'https://docs.stripe.com/billing/subscriptions/usage-based',
        'checked_on': '2026-09-20',
    },
    'economic_cost_plus': {
        'title': 'Monash Business School: Cost-Plus Pricing',
        'url': 'https://www.monash.edu/business/marketing/marketing-dictionary/c/cost-plus-pricing',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, source):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'value', 'example': example,
        'prerequisites': [], 'related_concepts': ['Revenue model', 'Contribution margin'],
        'components': ['economic_model'], 'source_ids': [source], 'content_version': 1,
    }


ECONOMIC_CONCEPT_DETAILS = [
    _entry('usage_based_pricing', 'Usage-based pricing',
           'Pricing that relates the charge to the amount of a product or service used.',
           'Checks declared usage and charging units, measurement, conversion and aggregation context. It does not measure consumption, infer an optimal tariff, calculate a bill or require subscriptions.',
           'What is measured, how does it become a chargeable unit, and how are records combined without counting the same usage twice?',
           'A synthetic service describes charging for completed sessions while recording time in minutes; the founder must explain the conversion rather than equate the two units.',
           'economic_usage_pricing'),
    _entry('cost_plus_pricing', 'Cost-plus pricing',
           'Setting a selling price by adding a specified amount or percentage to the cost of one unit.',
           'Checks the declared cost base and meaning of a markup. It does not parse narrative amounts, apply a platform multiplier to a venture, establish demand or certify profitability.',
           'Which costs belong in the base, and does the stated adjustment mean an added amount, a percentage of cost or a total multiplier?',
           'A synthetic founder writes 2.5 times cost and separately specifies the included costs; this is not treated as a 2.5 percent addition or a margin percentage.',
           'economic_cost_plus'),
]
