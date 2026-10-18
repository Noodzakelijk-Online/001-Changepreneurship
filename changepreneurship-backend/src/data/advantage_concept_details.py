"""Private, qualitative resource questions, not a competitive-advantage verdict."""

ADVANTAGE_SOURCES = {
    'advantage_internal_environment': {
        'title': 'OpenStax: Principles of Management, section 8.5 (Bright and Cortes, 2019)',
        'url': 'https://openstax.org/books/principles-management/pages/8-5-the-internal-environment',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, related):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'strategy', 'example': example,
        'prerequisites': [], 'related_concepts': related,
        'components': ['competitive_advantage'],
        'source_ids': ['advantage_internal_environment'], 'content_version': 1,
    }


def _capability_scope(entry):
    """Reuse the existing source-checked concept in the adjacent component."""
    if entry['knowledge_id'] in {'resource_based_view', 'distinctive_capability'}:
        entry['components'].append('capabilities_assets')
    return entry


ADVANTAGE_CONCEPT_DETAILS = [
    _capability_scope(_entry('resource_based_view', 'Resource-Based View',
           'A perspective examining an organisation\'s resources and capabilities as potential foundations for competitive advantage.',
           'Checks the distinction between reported assets and the ability to use them. It does not verify ownership, lawful access, control or durable advantage; this is a bounded qualitative application, not a complete resource-based analysis.',
           'What can you actually do with the resources described here, and which limitations could prevent that use?',
           'A synthetic scheduling venture lists a dataset but records that its team cannot yet maintain it; possession is not treated as a working capability.',
           ['Distinctive capability', 'VRIO framework'])),
    _entry('vrio_framework', 'VRIO framework',
           'Questions about value, rarity, difficulty of imitation and organisational ability when considering a resource or capability.',
           'Checks benefit/comparison, rival availability, replication and organisational context, with a separate substitution challenge. It does not score the answers, prove rarity, establish legal protection or return a defensibility verdict.',
           'Who benefits compared with which alternative, who else can provide it, how could it be copied or bypassed, and can you deliver it?',
           'A synthetic founder describes a specialist skill and also records that an existing service could meet the same need in another way; no winner is inferred.',
           ['Resource-Based View', 'Distinctive capability']),
    _capability_scope(_entry('distinctive_capability', 'Distinctive capability',
           'An organisational ability that meaningfully differentiates what an organisation can do from relevant alternatives.',
           'Checks a described capability against its beneficiary, comparison and reported observations. It does not establish superiority, causation or a lasting advantage, and it does not equate an intended strengthening action with an observed result.',
           'Which ability matters to this beneficiary, and what was observed in the stated comparison rather than merely planned?',
           'A synthetic team plans faster support but has only a small comparison record; the proposed improvement remains separate from the observations.',
           ['Resource-Based View', 'VRIO framework'])),
]
