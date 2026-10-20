"""Source-checked definitions with original, scoped non-executing applications.

Only the cited public overview articles were read. Linked research, statistics,
legal assertions, vendor automation and certification claims are not imported.
No concentration ratio, supplier score or resilience calculation is implemented.
"""

SUPPLY_CHAIN_SOURCES = {
    'supply_chain_sourcing_overview': {
        'title': 'IBM, Alexandra Jonker: What is sourcing?',
        'url': 'https://www.ibm.com/think/topics/sourcing',
        'checked_on': '2026-09-22', 'access_scope': 'public_article',
    },
    'supply_chain_resilience_overview': {
        'title': 'IBM, Tom Krantz, Alexandra Jonker and Shari Diaz: What is supply chain resilience?',
        'url': 'https://www.ibm.com/think/topics/supply-chain-resiliency',
        'checked_on': '2026-09-22', 'access_scope': 'public_article',
    },
}


def _entry(identity, name, definition, scope, question, example, source):
    return {
        'knowledge_id': identity, 'concept': name,
        'index_ids': ['supply_chain_logistics_and_procurement__' + identity],
        'definition': definition, 'formula': None,
        'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'operations',
        'example': example, 'prerequisites': [], 'related_concepts': [],
        'components': ['supply_chain'], 'source_ids': [source], 'content_version': 1,
    }


SUPPLY_CHAIN_CONCEPT_DETAILS = [
    _entry('procurement', 'Procurement',
           'Organizing the acquisition of goods or services from external parties, from an identified need through arrangements and continuing performance review.',
           'Checks a declared acquisition scope, responsibility, terms and hand-offs; selection, reported agreement, delivery and acceptance remain separate. Does not place orders, certify contracts, update stock or make payments.',
           'What needs to be obtained, from whom, under which terms and responsibilities, and what has actually been observed?',
           'A synthetic packaging arrangement names the required boxes and receiving party. A reported agreement does not establish that boxes arrived or were accepted.',
           'supply_chain_sourcing_overview'),
    _entry('supplier_selection', 'Supplier selection',
           'Considering candidate suppliers against stated needs and criteria before choosing a proposed source of goods or services.',
           'Checks stated criteria, alternatives, reasons and selection-specific dated observations. Does not rank suppliers, verify their identity or suitability, authorize purchases or imply an agreement.',
           'Which alternatives and criteria informed this choice, and what supports the reported selection?',
           'A synthetic founder prefers a nearby repair provider for response time, but missing availability evidence remains an open selection question.',
           'supply_chain_sourcing_overview'),
    _entry('outsourcing', 'Outsourcing',
           'Arranging for an external party to perform work that could otherwise be handled within the organization.',
           'Checks the external work boundary, retained responsibility and hand-off/dependency context. Does not establish lawful delegation, transfer accountability, calculate savings or grant access to systems.',
           'Which work is external, what responsibility remains inside the venture, and where are the hand-offs?',
           'A synthetic venture proposes external packing while retaining its own release checks; writing this arrangement does not create a contract or dispatch work.',
           'supply_chain_sourcing_overview'),
    _entry('supply_chain_resilience', 'Supply-chain resilience',
           'The ability of a supply network to prepare for disruption, adjust when it occurs and recover its intended functioning.',
           'Checks dependency scope, fallback responsibility, separately sourced disruption and recovery reports, and chronology. Does not derive a resilience score from supplier count or a plan, verify tested capacity, or activate a fallback.',
           'What could interrupt this dependency, who owns the fallback, and which observations distinguish a plan, a test and an actual recovery?',
           'A synthetic alternate courier is a fallback plan. A dated rehearsal can inform it, but is distinct from recovery after an actual failed delivery.',
           'supply_chain_resilience_overview'),
]
