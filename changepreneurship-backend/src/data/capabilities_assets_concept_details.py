"""Source-checked internal lenses for capability, resource and asset planning."""

CAPABILITIES_ASSETS_SOURCES = {
    'barney_1991': {
        'title': 'Jay Barney, Firm Resources and Sustained Competitive Advantage',
        'url': 'https://journals.sagepub.com/doi/10.1177/014920639101700108',
        'checked_on': '2026-09-23', 'access_scope': 'publisher_abstract',
    },
    'teece_pisano_shuen_1997': {
        'title': 'Teece, Pisano and Shuen, Dynamic capabilities and strategic management',
        'url': 'https://sms.onlinelibrary.wiley.com/doi/abs/10.1002/%28sici%291097-0266%28199708%2918%3A7%3C509%3A%3Aaid-smj882%3E3.0.co%3B2-z',
        'checked_on': '2026-09-23', 'access_scope': 'publisher_abstract',
    },
    'oecd_intangible_assets_2012': {
        'title': 'OECD, Intangible Assets, Resource Allocation and Growth',
        'url': 'https://www.oecd.org/content/dam/oecd/en/publications/reports/2012/09/intangible-assets-resource-allocation-and-growth_g17a21ac/5k92s63w14wb-en.pdf',
        'checked_on': '2026-09-23', 'access_scope': 'public_report',
    },
}


def _entry(identity, name, index_id, definition, scope, question, example, source_ids):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'enablers', 'example': example,
        'prerequisites': [], 'related_concepts': [],
        'components': ['capabilities_assets'], 'source_ids': source_ids,
        'content_version': 1,
    }


CAPABILITIES_ASSETS_CONCEPT_DETAILS = [
    _entry('venture_capability', 'Capability',
        'general_management_and_business_fundamentals__capability',
        'An organised ability to perform work that contributes to a defined venture outcome.',
        'Use to connect capabilities to an explicit venture purpose and evidence; do not infer competence or readiness from labels alone.',
        'What work must the venture be able to do for this choice to succeed?',
        'A synthetic team names a capability needed for an upcoming delivery step and identifies the evidence still missing.',
        ['teece_pisano_shuen_1997']),
    _entry('venture_resource', 'Resource',
        'general_management_and_business_fundamentals__resource',
        'An input or asset that a venture can draw on to perform work or pursue an outcome.',
        'Use to make access, constraints, dependencies and assumptions visible; do not treat a planned resource as secured.',
        'Which resources are needed, how can the venture access them and what could interrupt that access?',
        'A synthetic venture notes that a specialist tool is available only through a time-limited partner arrangement.',
        ['barney_1991', 'oecd_intangible_assets_2012']),
    _entry('dynamic_capability', 'Dynamic capability', 'strategy__dynamic_capability',
        'A capability to adapt, integrate or reconfigure skills, resources and processes as conditions change.',
        'Use to prompt a review of learning and change needs; no adaptability score or forecast is produced.',
        'What changed, what must the venture adjust, and what evidence will show the adjustment occurred?',
        'A synthetic venture reviews whether it can reconfigure a delivery process after a material partner change.',
        ['teece_pisano_shuen_1997']),
]
