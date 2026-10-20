"""Source-checked organization concepts with privacy-first, non-classifying use."""

ORGANISATION_PEOPLE_SOURCES = {
    'cipd_employee_engagement': {
        'title': 'CIPD, Employee engagement and motivation',
        'url': 'https://www.cipd.org/en/knowledge/factsheets/engagement-factsheet/',
        'checked_on': '2026-09-23', 'access_scope': 'public_factsheet',
    },
    'cipd_workforce_planning': {
        'title': 'CIPD, Workforce planning',
        'url': 'https://www.cipd.org/en/knowledge/factsheets/workforce-planning-factsheet/',
        'checked_on': '2026-09-23', 'access_scope': 'public_factsheet',
    },
    'cipd_people_analytics': {
        'title': 'CIPD, People analytics',
        'url': 'https://www.cipd.org/en/knowledge/factsheets/analytics-factsheet/',
        'checked_on': '2026-09-23', 'access_scope': 'public_factsheet',
    },
    'edmondson_1999_psychological_safety': {
        'title': 'Amy Edmondson, Psychological Safety and Learning Behavior in Work Teams',
        'url': 'https://dash.harvard.edu/entities/publication/13a7b031-0fdd-45ec-a7e0-2b80e2bc679f',
        'checked_on': '2026-09-23', 'access_scope': 'research_record',
    },
}


def _entry(identity, name, index_ids, definition, scope, question, example, source_ids):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': index_ids,
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'enablers', 'example': example,
        'prerequisites': [], 'related_concepts': [],
        'components': ['organisation_people'], 'source_ids': source_ids,
        'content_version': 1,
    }


ORGANISATION_PEOPLE_CONCEPT_DETAILS = [
    _entry('organisation_structure', 'Organizational structure', [
        'organizational_behaviour_and_organizational_design__organizational_structure',
    ], 'Organizational structure describes how roles and units are arranged and connected to support the work of an organization.',
        'Use as a contextual lens for team and role plans; no structure is declared universally optimal and no individual employee data is needed.',
        'Do responsibilities and decision paths fit the venture’s current work and stage?',
        'A synthetic venture clarifies which team role owns an important hand-off before adding another unit.',
        ['cipd_workforce_planning']),
    _entry('employee_engagement', 'Employee engagement', [
        'organizational_behaviour_and_organizational_design__employee_engagement',
        'human_resource_management_and_people_analytics__employee_engagement',
    ], 'Employee engagement is a people-management concept without one universally agreed definition; its meaning and context should be made explicit.',
        'Use only as a lens for organisation-level listening and working conditions. Do not infer an individual’s feelings, health, commitment or performance.',
        'What anonymous, voluntary and appropriately aggregated input could help the team review how work is organised?',
        'A team agrees to review an anonymous summary of recurring themes; no individual response or score is retained here.',
        ['cipd_employee_engagement']),
    _entry('psychological_safety', 'Psychological safety', [
        'organizational_behaviour_and_organizational_design__psychological_safety',
    ], 'A team-level belief about the interpersonal safety of taking risks such as speaking up or asking for help; the cited study examined its relationship with team learning behaviour.',
        'A discussion lens for team practices, not a clinical assessment, guarantee, individual diagnosis or claim that one factor causes performance.',
        'What team-level conditions make it easier or harder to raise concerns and learn from mistakes?',
        'A team discusses whether meetings invite questions; the discussion does not rate members or certify psychological safety.',
        ['edmondson_1999_psychological_safety']),
    _entry('strategic_workforce_planning', 'Strategic workforce planning', [
        'human_resource_management_and_people_analytics__strategic_workforce_planning',
    ], 'An iterative process for aligning changing organisational needs and people capabilities with the organisation’s direction.',
        'Keep planning proportional to the venture stage and grounded in capabilities, roles and team-level needs. No formula produces a universally correct plan.',
        'Which capabilities and responsibilities may need to change for the next venture stage, and what assumptions need review?',
        'A synthetic venture notes a future capability gap and reviews whether learning, role redesign or hiring could address it; no hiring action is taken.',
        ['cipd_workforce_planning']),
    _entry('people_analytics', 'People analytics', [
        'human_resource_management_and_people_analytics__people_analytics',
    ], 'Use of people-related information to explore organisational questions; context, purpose and data limitations matter.',
        'This component accepts no personal HR data and calculates no workforce metrics. It supports only a qualitative review of anonymous, aggregated signals; it does not infer causation, predict individuals or prescribe employment decisions.',
        'What decision would an anonymous, aggregated signal inform, and what privacy and interpretation limits apply?',
        'A team records that several anonymous feedback themes merit discussion without storing counts, identities or individual responses.',
        ['cipd_people_analytics']),
    _entry('workforce_analytics', 'Workforce analytics', [
        'human_resource_management_and_people_analytics__workforce_analytics',
    ], 'Use of workforce information to inform organisational questions; the purpose, context and limits of evidence must remain clear.',
        'This component calculates no workforce metrics and processes no person-level records. Use only anonymous, aggregated qualitative context; no individual prediction, causal claim or employment decision is made.',
        'What organisation-level question is this signal intended to inform, and what cannot be concluded from it?',
        'A synthetic venture notes an anonymous theme for discussion without retaining individual feedback or calculating a score.',
        ['cipd_people_analytics']),
]
