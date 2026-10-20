"""Original, bounded applications of source-checked business-model concepts.

No publisher canvas, diagram, commercial case or paid playbook is reproduced.
Reference selection does not establish execution or financial viability.
"""

BUSINESS_MODEL_SOURCES = {
    'business_model_structure': {
        'title': 'Strategyzer: What is a business model? (Alex Osterwalder)',
        'url': 'https://www.strategyzer.com/library/what-is-a-business-model',
        'checked_on': '2026-09-20',
    },
    'business_model_canvas': {
        'title': 'Strategyzer: The Business Model Canvas, public overview',
        'url': 'https://www.strategyzer.com/library/the-business-model-canvas',
        'checked_on': '2026-09-20',
    },
    'platform_model': {
        'title': 'OECD Going Digital: Understanding digital transformation, section 1.6',
        'url': 'https://www.oecd.org/en/publications/going-digital-shaping-policies-improving-lives_9789264312012-en/full-report/component-6.html',
        'checked_on': '2026-09-20',
    },
    'platform_network_effects': {
        'title': 'OECD The Digital Transformation of SMEs: SMEs in the online platform economy',
        'url': 'https://www.oecd.org/en/publications/the-digital-transformation-of-smes_bdb9256a-en/full-report/component-7.html',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, related, source):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'value', 'example': example,
        'prerequisites': ['Value proposition'], 'related_concepts': related,
        'components': ['business_model'], 'source_ids': [source], 'content_version': 1,
    }


BUSINESS_MODEL_CONCEPT_DETAILS = [
    _entry('value_creation', 'Value creation',
           'How activities and resources produce a proposed benefit for a stakeholder.',
           'No universal equation. Checks declared creation logic and supporting activities and resources, not whether the benefit occurs or is valued.',
           'What work and resources are needed to produce the promised benefit?',
           'A community rota service proposes to save coordinator effort using shift data and a review process; the saving still needs observation.',
           ['Value delivery', 'Value capture'], 'business_model_canvas'),
    _entry('value_delivery', 'Value delivery',
           'How a proposed benefit reaches its intended recipients through channels, relationships and delivery arrangements.',
           'No universal equation. Checks delivery context, responsibilities and declared flows; does not execute delivery or verify partner capability.',
           'Who is responsible for getting the offer to its recipients, and through which channel?',
           'A coordinator receives a weekly rota through a named channel; recording the hand-off does not mean a rota was delivered.',
           ['Value creation', 'Business Model Canvas'], 'business_model_canvas'),
    _entry('value_capture', 'Value capture',
           'How an organisation retains returns from the value it helps create and deliver.',
           'No universal equation. Checks the declared capture and funding logic separately from costs; does not establish profitability or financial sustainability. Non-commercial support is an explicit project extension, not sales revenue.',
           'What return or committed support keeps this arrangement going, and under what conditions?',
           'A foundation proposes grant support for free rota assistance; a description of that support is not an awarded grant.',
           ['Revenue model', 'Value creation'], 'business_model_canvas'),
    _entry('business_model_canvas', 'Business Model Canvas',
           'A nine-part representation connecting customers and value propositions with delivery arrangements, resources, activities, partners, costs and revenue.',
           'No universal equation. Uses bounded structure and source-condition checks, not a reproduced canvas, full workshop method, semantic consistency proof or permission to operate.',
           'Which part of this proposed arrangement must be reconsidered if the linked offer changes?',
           'When an assisted rota offer is withdrawn, its linked business model requires review; existing partner and funding answers are retained.',
           ['Value creation', 'Value delivery', 'Value capture'], 'business_model_structure'),
    _entry('revenue_model', 'Revenue model',
           'The arrangement of revenue streams through which a business intends to earn money.',
           'No universal equation. Separates declared sales and non-commercial funding and checks stated conditions; does not book revenue, calculate cash sufficiency or approve financing.',
           'Who is expected to pay or fund delivery, for what, and under which conditions?',
           'A rota service records customer fees separately from a proposed grant, without treating either as cash received.',
           ['Value capture', 'Cash budget'], 'business_model_structure'),
    _entry('multi_sided_platform', 'Multi-sided platform',
           'An arrangement that enables interactions between distinct, interdependent groups of participants.',
           'No universal equation. Checks declared participant sides, interaction mechanics and incentives when supplied; does not require every venture to be a platform or establish sufficient participation.',
           'Which different groups interact, what do they exchange, and why would each participate?',
           'A proposed rota marketplace distinguishes organizations seeking cover from coordinators offering assistance; neither side is assumed to be active.',
           ['Network effects', 'Revenue model'], 'platform_model'),
    _entry('network_effects', 'Network effects',
           'Changes in the value of participation as the number or composition of participants on the same or another side changes; effects may be positive or negative.',
           'No universal equation. Checks whether a stated effect has participant and interaction context, not its measured direction, strength, defensibility or profitability.',
           'Who benefits or faces friction when more participants join, and what observations would distinguish those effects?',
           'More coordinators might improve rota matching but also increase competition; both remain hypotheses until observed.',
           ['Multi-sided platform'], 'platform_network_effects'),
]
