"""Source-checked concepts with narrow, original non-executing applications.

The capacity comparison is authored application logic, not an IBM algorithm.
Only labor output per hour is calculated under the broader productivity entry.
No benchmark, paid dataset, forecasting model or operational authority is imported.
"""

OPERATIONS_SOURCES = {
    'operations_capacity_overview': {
        'title': 'IBM: What is capacity planning?',
        'url': 'https://www.ibm.com/think/topics/capacity-planning',
        'checked_on': '2026-09-20', 'access_scope': 'public_article',
    },
    'operations_demand_overview': {
        'title': 'APQC, Marisa Brown: What Is Supply Chain Forecasting?',
        'url': 'https://www.apqc.org/resources/blog/what-supply-chain-forecasting-0',
        'checked_on': '2026-09-20', 'access_scope': 'public_article',
    },
    'operations_labor_productivity': {
        'title': 'U.S. Bureau of Labor Statistics: What is labor productivity?',
        'url': 'https://www.bls.gov/k12/productivity-101/content/what-is-productivity/what-is-labor-productivity.htm',
        'checked_on': '2026-09-20', 'access_scope': 'public_article',
    },
}


def _entry(identity, name, index_id, definition, formula, scope, question, example, source):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': formula,
        'formula_status': 'applicable' if formula else 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'operations', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['operations_delivery'],
        'source_ids': [source], 'content_version': 1,
    }


OPERATIONS_CONCEPT_DETAILS = [
    _entry('capacity', 'Capacity', 'operations_management_and_quality__capacity',
           'The amount of work or output that a stated resource arrangement can accommodate within a specified period and conditions.',
           None,
           'Checks declared output unit, resource scope, period and capacity basis; does not verify actual availability, reserve resources or infer achieved output.',
           'What output can these resources support in this period, and on which assumptions?',
           'A synthetic service team plans 40 appointments per week; this is not evidence of attendance, completed appointments or acceptance.',
           'operations_capacity_overview'),
    _entry('capacity_planning', 'Capacity planning', 'operations_management_and_quality__capacity_planning',
           'Considering the resources and capabilities needed to accommodate expected demand across a stated planning horizon.',
           'planned_shortfall = max(demand_units - capacity_units, 0); planned_load_percent = 100 * demand_units / capacity_units when capacity_units > 0',
           'This original bounded comparison requires the same declared output unit, resource scope and reporting window with planning assumptions. At zero capacity, shortfall remains defined but load percentage is unavailable. It is not actual utilization, a schedule optimizer or guaranteed delivery.',
           'Under the same unit, resources and period, does expected demand exceed planned capacity?',
           'A synthetic week with demand of 50 sessions and capacity of 40 has a planned shortfall of 10 and planned load of 125 percent; no sessions are scheduled.',
           'operations_capacity_overview'),
    _entry('demand_planning', 'Demand planning', 'operations_management_and_quality__demand_planning',
           'Forming and reviewing an account of future demand so that operational choices can consider its timing, assumptions and uncertainty.',
           None,
           'Checks declared horizon, demand basis and planning assumptions. It does not generate a forecast, assign probabilities, equate a forecast with orders or import benchmark targets; linked member research was not accessed.',
           'What supports the expected demand for this period, and what could make it different?',
           'A synthetic estimate based on inquiries remains a planning assumption; confirmed orders and delivered outputs are separate observations.',
           'operations_demand_overview'),
    _entry('productivity', 'Productivity', 'general_management_and_business_fundamentals__productivity',
           'Output considered relative to inputs used; this application is limited to reported output per hour of work.',
           'observed_output_per_hour = observed_output_units / observed_work_hours',
           'Only labor output rate for a shared declared output unit, resource scope and reporting window, with dated source, method and limitations. Work hours must be positive; zero output is valid. This is not total-factor productivity, a national real-output index, quality, causal improvement or worker performance certification.',
           'For the same scope and period, what output and work hours were observed, and how were they measured?',
           'A synthetic report of 12 completed units over 6 work hours gives 2 units per hour; it does not establish recipient acceptance or quality.',
           'operations_labor_productivity'),
]
