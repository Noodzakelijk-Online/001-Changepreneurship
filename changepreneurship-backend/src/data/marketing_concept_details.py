"""Private targeting and attribution context, not campaign execution."""

MARKETING_SOURCES = {
    'marketing_targeting': {
        'title': 'Monash Business School: Targeting Strategy',
        'url': 'https://www.monash.edu/business/marketing/marketing-dictionary/t/targeting-strategy',
        'checked_on': '2026-09-20',
    },
    'marketing_attribution': {
        'title': 'Google Analytics Help: Get started with attribution',
        'url': 'https://support.google.com/analytics/answer/10596866',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, index_id, definition, scope, question, example, source):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'access', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['marketing_demand'],
        'source_ids': [source], 'content_version': 1,
    }


MARKETING_CONCEPT_DETAILS = [
    _entry('targeting', 'Targeting', 'marketing__targeting',
           'Selecting the potential customers or segments for which an offering and marketing activity are intended.',
           'Checks the declared audience, activity objective and offering/message context. It does not select people, infer sensitive traits, establish demand or grant contact permission.',
           'Which audience is this activity intended for, what should it help them understand or do, and why is this offer relevant?',
           'A synthetic workshop addresses first-time volunteer coordinators; its intended audience does not establish that coordinators want the workshop or may be contacted.',
           'marketing_targeting'),
    _entry('marketing_attribution', 'Attribution', 'marketing__attribution',
           'Assigning credit for an important user action to interactions along the path leading to that action.',
           'Checks the declared event, reporting period, credit rule and measurement limits. It does not apply an attribution algorithm, prove causality, calculate returns or import analytics.',
           'What event counts, which period and interactions are included, and what rule assigns credit without claiming more than the observations establish?',
           'A synthetic campaign gives the last recorded contact credit for a registration; that convention alone does not prove the registration would not have happened otherwise.',
           'marketing_attribution'),
]
