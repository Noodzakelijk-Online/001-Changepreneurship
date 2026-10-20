"""Original bounded applications of four source-checked product concepts.

Sources inform concise concept definitions, not copied textbook diagrams,
templates, commercial examples or a claim to implement every method in them.
"""

OFFERING_SOURCES = {
    'offering_line': {
        'title': 'OpenStax Principles of Marketing 9.2: Product Items, Product Lines, and Product Mixes',
        'url': 'https://openstax.org/books/principles-marketing/pages/9-2-product-items-product-lines-and-product-mixes',
        'checked_on': '2026-09-20',
    },
    'offering_portfolio': {
        'title': 'OpenStax Principles of Marketing 2.2: business portfolio definition and planning',
        'url': 'https://openstax.org/books/principles-marketing/pages/2-2-the-role-of-marketing-in-the-strategic-planning-process',
        'checked_on': '2026-09-20',
    },
    'offering_lifecycle': {
        'title': 'OpenStax Principles of Marketing 9.3: The Product Life Cycle',
        'url': 'https://openstax.org/books/principles-marketing/pages/9-3-the-product-life-cycle',
        'checked_on': '2026-09-20',
    },
    'offering_roadmap': {
        'title': 'GOV.UK Service Manual: Developing a roadmap',
        'url': 'https://www.gov.uk/service-manual/agile-delivery/developing-a-roadmap',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, related, source):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'value', 'example': example,
        'prerequisites': ['Value proposition'], 'related_concepts': related,
        'components': ['offering_portfolio'], 'source_ids': [source], 'content_version': 1,
    }


OFFERING_CONCEPT_DETAILS = [
    _entry('product_line', 'Product line',
           'A related set of offerings whose differences and shared characteristics can be considered together.',
           'No universal equation. Declared variants and packages are reviewed for delivery detail, not automatically optimized or checked for unique stock identifiers.',
           'What changes between these variants or packages, and what will each recipient actually receive?',
           'A volunteer-rota service distinguishes a self-managed package from an assisted package and records the deliverables for each.',
           ['Product portfolio'], 'offering_line'),
    _entry('product_portfolio', 'Product portfolio',
           'The collection of product and service offerings considered together when choosing what a venture provides.',
           'No universal equation. Individual offerings and their reviewed value links are organized, not ranked for investment, market attractiveness or profitability.',
           'Which distinct offerings are included, what does each deliver, and which stakeholder promise does it serve?',
           'A rota tool and a coordinator workshop are separate offers; recording both does not prove either should receive investment.',
           ['Product line', 'Product roadmap'], 'offering_portfolio'),
    _entry('product_lifecycle', 'Product lifecycle',
           'A way to consider how a product evolves in its market, including introduction, growth, maturity and decline; the path need not be linear.',
           'No universal equation. Reported operational states such as pilot, active and retired are not inferred market lifecycle stages. Review checks concern recorded support, version and transition conditions, not sales forecasts or retirement execution.',
           'What is the reported state of this offer, and what must recipients know as it changes or is withdrawn?',
           'A founder records a planned withdrawal of an old rota package with support and transition details; the record does not withdraw the service.',
           ['Product portfolio', 'Product roadmap'], 'offering_lifecycle'),
    _entry('product_roadmap', 'Product roadmap',
           'A revisable view of intended product or service development over time, connecting priorities with desired user outcomes.',
           'No universal equation. A recorded roadmap is intent, not evidence that a feature is released, an outcome delivered or a delivery date guaranteed.',
           'Which changes are intended next, and how are those plans distinguished from the version and deliverables currently described?',
           'An assisted rota package is planned after the self-managed pilot; current acceptance criteria refer only to the pilot.',
           ['Product lifecycle'], 'offering_roadmap'),
]
