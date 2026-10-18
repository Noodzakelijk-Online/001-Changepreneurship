"""Original compact teaching entries with source provenance for goal decisions."""
_OECD = 'https://www.oecd.org/content/dam/oecd/en/publications/reports/2023/06/glossary-of-key-terms-in-evaluation-and-results-based-management-for-sustainable-development-second-edition_2767e14e/632da462-en-fr-es.pdf'
GOAL_SOURCES = {
    'goal_setting': {'title': 'OpenStax: Goals or Outcome Statements', 'url': 'https://openstax.org/books/principles-management/pages/17-4-goals-or-outcome-statements', 'checked_on': '2026-09-06'},
    'results_terms': {'title': 'OECD 2023 results-management glossary: baseline p21, objective p44, KPI p47, target p59', 'url': _OECD, 'checked_on': '2026-09-06'},
    'milestones': {'title': 'PMI: Time management, milestone glossary', 'url': 'https://www.pmi.org/learning/library/time-management-9094', 'checked_on': '2026-09-06'},
    'variance_review': {'title': 'OpenStax: How companies use variance analysis', 'url': 'https://openstax.org/books/principles-managerial-accounting/pages/8-5-describe-how-companies-use-variance-analysis', 'checked_on': '2026-09-06'},
    'management_control': {'title': 'OpenStax: Planning, implementation and controlling', 'url': 'https://openstax.org/books/principles-management/pages/17-2-the-planning-process', 'checked_on': '2026-09-06'},
}


def _entry(identity, name, definition, question, example, prerequisites, related, source, formula=None, scope=None):
    return {'knowledge_id': identity, 'concept': name, 'definition': definition,
            'formula': formula, 'formula_status': 'applicable' if formula else 'not_applicable',
            'formula_scope': scope or 'A management construct, not a universal mathematical formula.',
            'diagnostic_question': question, 'venture_phase': 'foundation', 'example': example,
            'prerequisites': prerequisites, 'related_concepts': related,
            'components': ['goals_outcomes', 'performance_learning', 'planning_projects_change'],
            'source_ids': [source], 'content_version': 1}


GOAL_CONCEPT_DETAILS = [
    _entry('goal', 'Goal', 'An intended end state that directs organizational effort.',
           'What meaningful change are we pursuing, and what competing priority constrains it?',
           'Make reliable bicycle repairs accessible in the city.', ['Mission'], ['Objective', 'Target'], 'goal_setting',
           scope='Goals may be broad or operationally specific. Non-measurability is not their defining feature.'),
    _entry('objective', 'Objective', 'A stated result that an organization intends to achieve or help bring about.',
           'Does this describe a result rather than merely an activity?',
           'Improve first-time repair outcomes for mobile-workshop customers.', ['Goal'], ['Target', 'Key performance indicator'], 'results_terms'),
    _entry('target', 'Target', 'The intended value of a defined indicator at a specified time.',
           'What value, direction, population and deadline define the intended result?',
           'At least 90 percent successful first-time repairs in December.', ['Key performance indicator'], ['Baseline', 'Objective'], 'results_terms',
           scope='Target setting has no universal formula; record management choices and constraints explicitly.'),
    _entry('key_performance_indicator', 'Key performance indicator', 'An indicator selected as particularly important for monitoring progress toward a goal.',
           'Which decision changes when this number changes, and could the number improve while outcomes worsen?',
           '85 successful repairs among 100 eligible repairs gives an 85 percent first-time success indicator.', ['Goal'], ['Target', 'Baseline'], 'results_terms',
           scope='Each indicator has its own definition and measurement method; a zero eligible population is unavailable, not zero percent success.'),
    _entry('milestone', 'Milestone', 'A significant event or checkpoint marking progress in a project.',
           'Which observable event demonstrates completion, and who accepts its evidence?',
           'Workshop inspection accepted on 15 November, with the inspection record attached.', ['Project'], ['Deliverable', 'Dependency'], 'milestones',
           scope='Record planned date, actual completion date and acceptance evidence; do not invent numerical progress for an event.'),
    _entry('baseline', 'Baseline', 'The observed starting condition used as a reference when assessing subsequent change.',
           'Do later observations use the same definition, population and comparable period?',
           'September first-time repair success was 80 percent from 100 eligible cases.', ['Measurement'], ['Target', 'Key performance indicator'], 'results_terms',
           scope='This is a measurement baseline. Approved schedule or cost baselines in project control are a distinct use of the term.'),
    _entry('variance_analysis', 'Variance analysis', 'Comparison of actual results with a plan or standard, followed by investigation of meaningful differences.',
           'What explains the gap, is the comparison fair, and what supports a corrective action?',
           'Actual repair revenue 18,000 EUR versus 20,000 EUR target gives a signed gap of -2,000 EUR.',
           ['Target', 'Measurement'], ['Management control', 'Root-cause analysis'], 'variance_review',
           formula='signed_deviation = actual - target',
           scope='An explicit register convention, not the only variance convention. Positive is not universally favorable. Percentage indicator gaps are percentage points, not relative percentage changes.'),
    _entry('management_control', 'Management control', 'Comparing activity and results with plans, responding to deviations and feeding learning into subsequent plans.',
           'Who reviews the evidence, what can they decide, and when are the effects checked?',
           'Review repair quality monthly, investigate repeat failures and check the effects of corrective training.',
           ['Objective', 'Accountability'], ['Variance analysis', 'Feedback'], 'management_control'),
]
