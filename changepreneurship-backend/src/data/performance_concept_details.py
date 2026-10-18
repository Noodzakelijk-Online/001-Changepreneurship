"""Source-checked performance-learning concepts, with bounded applications."""

PERFORMANCE_SOURCES = {
    'cdc_program_evaluation_2024': {
        'title': 'CDC, Program Evaluation Framework, 2024',
        'url': 'https://www.cdc.gov/mmwr/volumes/73/rr/rr7306a1.htm',
        'checked_on': '2026-10-14',
        'access_scope': 'public_framework',
    },
}


def _entry(identity, name, index_id, definition, scope, question, example):
    return {
        'knowledge_id': identity,
        'concept': name,
        'index_ids': [index_id],
        'definition': definition,
        'formula': None,
        'formula_status': 'not_applicable',
        'formula_scope': scope,
        'diagnostic_question': question,
        'venture_phase': 'evolution',
        'example': example,
        'prerequisites': [],
        'related_concepts': [],
        'components': ['performance_learning'],
        'source_ids': ['cdc_program_evaluation_2024'],
        'content_version': 1,
    }


PERFORMANCE_CONCEPT_DETAILS = [
    _entry(
        'measurement', 'Measurement',
        'statistics_analytics_and_decision_science__measurement',
        'A stated way to collect information relevant to a question, including its measure, source and context.',
        'Supports clarity about the measure and data collection approach. It does not verify data quality, '
        'representativeness or whether the measure captures the intended concept.',
        'What information would answer the question, from which source, and under what conditions?',
        'A team defines how it will count service requests during a named period before comparing reports.'),
    _entry(
        'management_control_system', 'Management-control system',
        'managerial_accounting_and_management_control__management_control_system',
        'Venture practices for reviewing information and using it in accountable operating decisions.',
        'Connects a review owner and planned follow-up to the measure. Recording this process does not '
        'establish that a review occurred or that a decision was effective.',
        'Who will review this information, when, and what kind of decision could it inform?',
        'An owner schedules a monthly review and records which reported change would prompt a discussion.'),
]
