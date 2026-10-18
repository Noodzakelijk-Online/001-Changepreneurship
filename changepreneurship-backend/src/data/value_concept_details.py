"""Concise source-checked concepts and original, bounded venture applications.

No source diagrams or templates are reproduced. The sources explain the methods;
the authored questions and checks do not certify a founder's claims or outcomes.
"""

VALUE_SOURCES = {
    'value_promise': {
        'title': 'OpenStax Principles of Marketing 1.1: customer-oriented value propositions',
        'url': 'https://openstax.org/books/principles-marketing/pages/1-1-marketing-and-the-marketing-process',
        'checked_on': '2026-09-20',
    },
    'value_mapping': {
        'title': 'Strategyzer: the Value Proposition Canvas, customer profile and value map',
        'url': 'https://www.strategyzer.com/library/the-value-proposition-canvas',
        'checked_on': '2026-09-20',
    },
    'value_positioning': {
        'title': 'OpenStax Principles of Marketing 5.6: product positioning and positioning statements',
        'url': 'https://openstax.org/books/principles-marketing/pages/5-6-product-positioning',
        'checked_on': '2026-09-20',
    },
    'value_comparison': {
        'title': 'Harvard Business Review: publisher summary of Three Questions You Need to Ask About Your Brand',
        'url': 'https://store.hbr.org/product/three-questions-you-need-to-ask-about-your-brand/R0209F',
        'checked_on': '2026-09-20',
    },
    'value_testing': {
        'title': 'Strategyzer, Alex Osterwalder: Validate your ideas with the Test Card',
        'url': 'https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, prerequisites, related, source):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'value', 'example': example,
        'prerequisites': prerequisites, 'related_concepts': related,
        'components': ['value_proposition'], 'source_ids': [source], 'content_version': 1,
    }


VALUE_CONCEPT_DETAILS = [
    _entry('value_proposition', 'Value proposition',
           'A stated promise of benefits for an identified customer or stakeholder.',
           'No universal equation. The application records a proposed promise, not delivered value, verified demand or permission to publish claims.',
           'Who should benefit, what outcome is promised, and why would that matter to them?',
           'A volunteer coordinator is promised fewer unfilled shifts; delivery still needs observation.',
           ['Customer discovery'], ['Value Proposition Canvas', 'Positioning'], 'value_promise'),
    _entry('value_proposition_canvas', 'Value Proposition Canvas',
           'A method connecting customer jobs, difficulties and desired gains with an offering and its proposed improvements.',
           'No universal equation. Structured descriptions and reviewed customer links are only a starting point; matching text does not prove fit.',
           'Which customer difficulty or desired gain does this promise address, and what remains untested?',
           'A replacement rota may reduce phone calls, but volunteers still need to test whether that is their main difficulty.',
           ['Jobs to Be Done'], ['Value proposition', 'Customer pain point', 'Customer gain'], 'value_mapping'),
    _entry('positioning', 'Positioning',
           'The intended understanding of an offering in the target audience, relative to relevant alternatives.',
           'No universal equation. A positioning statement is an intended message, not measured audience perception or established superiority.',
           'Against which alternatives should this stakeholder understand the promise, and why believe it?',
           'A coordinator compares a shared rota with phone calls; describe the comparison without claiming every coordinator prefers it.',
           ['Value proposition'], ['Points of parity', 'Points of difference'], 'value_positioning'),
    _entry('points_of_parity', 'Points of parity',
           'Shared or expected characteristics needed to be considered within a chosen comparison category.',
           'No universal equation. Recording an expected feature does not establish actual equivalent performance.',
           'Which basic expectations must the offering meet before this stakeholder considers it?',
           'A shared rota still needs dependable access even if easier shift exchange is its proposed distinction.',
           ['Positioning'], ['Points of difference'], 'value_comparison'),
    _entry('points_of_difference', 'Points of difference',
           'Distinctive characteristics that an audience finds relevant and credible against alternatives.',
           'No universal equation. A founder-reported distinction is not independently verified uniqueness or durable advantage.',
           'Which difference matters to this stakeholder, compared with what, and with which support?',
           'A coordinator reports faster replacements; compare observed times before relying on the promised benefit.',
           ['Positioning'], ['Points of parity'], 'value_comparison'),
    _entry('assumption_testing', 'Assumption testing',
           'Investigating a stated belief through a declared test, measurement and decision criterion.',
           'No universal equation. A planned test is not an observation; recording a result does not prove causation or statistical reliability.',
           'What belief is being tested, how will it be observed, and what result would change the decision?',
           'Before a pilot, state what counts as a filled shift and what outcome would prompt revising the promise.',
           ['Value proposition'], ['Experiment', 'Sampling bias'], 'value_testing'),
]
