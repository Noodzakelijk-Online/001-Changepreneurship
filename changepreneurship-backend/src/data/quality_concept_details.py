"""Source-checked quality concepts with bounded, non-certifying applications."""

QUALITY_SOURCES = {
    'asq_quality_assurance_control': {
        'title': 'ASQ, Quality Assurance vs Quality Control',
        'url': 'https://asq.org/quality-resources/quality-assurance-vs-control',
        'checked_on': '2026-09-23', 'access_scope': 'public_article',
    },
}


def _entry(identity, name, definition, scope, question, example):
    return {
        'knowledge_id': identity, 'concept': name,
        'index_ids': ['operations_management_and_quality__' + identity],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'operations', 'example': example,
        'prerequisites': [], 'related_concepts': [],
        'components': ['quality_management'], 'source_ids': ['asq_quality_assurance_control'],
        'content_version': 1,
    }


QUALITY_CONCEPT_DETAILS = [
    _entry('quality_assurance', 'Quality assurance',
        'Planned activities within a quality system intended to provide confidence that stated quality requirements will be fulfilled.',
        'Considers how a process is designed and followed, with the venture’s own declared scope and evidence. It does not certify a system, promise conformity or claim regulatory approval.',
        'Which planned process checks are intended to prevent a quality failure, and what supports the report that they occurred?',
        'A synthetic service documents a peer review before a report is sent; the documented step alone does not show the review was performed or effective.'),
    _entry('quality_control', 'Quality control',
        'Operational techniques and activities used to fulfil quality requirements, including examination or testing against stated criteria.',
        'Keeps the venture’s acceptance criteria, actual observations, complaints and defect reports distinct. It does not invent defect rates, pass results or customer acceptance.',
        'What requirement was checked, what was observed, when, and what limitations remain?',
        'A synthetic product is checked against a declared specification; an unrecorded check is not treated as a pass.'),
]
