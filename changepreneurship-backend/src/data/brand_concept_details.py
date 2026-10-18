"""Private brand lenses; declarations are not observed reputation or permission."""

BRAND_SOURCES = {
    'brand_identity_image': {
        'title': 'SAGE Publications: How Brands Work, chapter 1, pp. 7-8',
        'url': 'https://cmn-cdn-001.sagepub.com/books/titles/239024/att_sb1_60288.pdf',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'access', 'example': example,
        'prerequisites': [], 'related_concepts': ['Brand identity', 'Brand image'],
        'components': ['brand_narrative'], 'source_ids': ['brand_identity_image'],
        'content_version': 1,
    }


BRAND_CONCEPT_DETAILS = [
    _entry('brand_identity', 'Brand identity',
           'The identifying characteristics and promises a company gives its brand, distinct from how others perceive it.',
           'Checks the declared audience and intended perception, separately from observed image. It does not establish recognition, ownership, trademark rights or a positive reputation.',
           'What should this brand stand for, for whom, and which parts are still intentions rather than observations?',
           'A synthetic team describes its service as calm and dependable; this remains an intention until separately supported by audience observations.'),
    _entry('brand_image', 'Brand image',
           'The perceptions and associations customers and outside observers hold about a brand.',
           'Checks reported perception against its own source, observation method and limitations. It does not infer population sentiment, reputation scores or permission to publish.',
           'Whose perception was actually observed, by what method, and what can that source not establish?',
           'Two synthetic interviewees call a service confusing; this is recorded as a bounded observation, not a verdict about every customer or permission to quote either person.'),
]
