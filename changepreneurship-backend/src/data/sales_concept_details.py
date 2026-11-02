"""Short sourced definitions with original, non-executing sales applications."""

SALES_SOURCES = {
    'sales_process_and_qualification': {
        'title': 'OpenStax Principles of Marketing: Steps in the Personal Selling Process',
        'url': 'https://openstax.org/books/principles-marketing/pages/15-3-steps-in-the-personal-selling-process',
        'checked_on': '2026-09-20',
    },
    'sales_forecast': {
        'title': 'Monash Business School: Sales Forecast',
        'url': 'https://www.monash.edu/business/marketing/marketing-dictionary/s/sales-forecast',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, source):
    return {
        'knowledge_id': identity, 'concept': name,
        'index_ids': ['sales_revenue_operations_and_customer_success__' + identity],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'access', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['sales_operations'],
        'source_ids': [source], 'content_version': 1,
    }


SALES_CONCEPT_DETAILS = [
    _entry('sales_process', 'Sales process',
           'A sequence of commercial activities connecting prospective buyers, an offering and a potential agreement, with follow-up after a sale.',
           'Checks whether a record describes a repeatable process or one opportunity, its scope and declared progress conditions. It does not impose a universal sequence, create a sale or execute contact, contracting or onboarding.',
           'Is this a repeatable way of selling or one potential agreement, and what conditions support its stated progress?',
           'A synthetic self-service process has no salesperson; describing its renewal handoff does not mark any customer renewed or onboarded.',
           'sales_process_and_qualification'),
    _entry('lead_qualification', 'Lead qualification',
           'Assessing whether a potential buyer fits an offering using stated criteria, such as needs and ability or authority to buy.',
           'Checks declared qualification criteria and record-specific dated observations. It does not score a person, establish contact permission or infer demand, identity or buying authority.',
           'What criteria support the reported fit, what was observed, and what is still unknown?',
           'A synthetic inquiry matches a service need but has no reported contact basis; the fit claim never authorizes sending a proposal.',
           'sales_process_and_qualification'),
    _entry('forecasting', 'Forecasting',
           'In this commercial context, estimating sales for a future period using a stated basis and unit.',
           'Checks a declared commercial forecast for scope, method and assumptions. It does not calculate weighted pipeline values, assign probabilities, recognize revenue or treat expected sales as received cash.',
           'Which future period and sales unit does this estimate cover, and which assumptions and method support it?',
           'A synthetic EUR quarterly forecast stays separate from a reported USD payment; neither currency nor period is silently combined.',
           'sales_forecast'),
]
