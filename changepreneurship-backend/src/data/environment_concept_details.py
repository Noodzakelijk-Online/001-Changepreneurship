"""Private external-context references; no forecast or automatic risk decision."""

ENVIRONMENT_SOURCES = {
    'environment_cipd': {
        'title': 'CIPD: PESTLE analysis factsheet (21 March 2025)',
        'url': 'https://www.cipd.org/uk/knowledge/factsheets/pestle-analysis-factsheet/',
        'checked_on': '2026-09-20',
    },
    'environment_futures': {
        'title': 'UK Government Office for Science: Futures Toolkit, scenarios',
        'url': 'https://www.gov.uk/government/publications/futures-toolkit-for-policy-makers-and-analysts/the-futures-toolkit-html',
        'checked_on': '2026-09-20',
    },
    'environment_coso': {
        'title': 'COSO: Developing Key Risk Indicators (December 2010), pages 1-7',
        'url': 'https://www.coso.org/_files/ugd/3059fc_6b2928dffbdf481dbf32971b3e9b9c85.pdf',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, related, sources):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'market', 'example': example,
        'prerequisites': [], 'related_concepts': related,
        'components': ['external_environment'], 'source_ids': sources, 'content_version': 1,
    }


ENVIRONMENT_CONCEPT_DETAILS = [
    _entry('pestel_analysis', 'PESTEL analysis',
           'An examination of external political, economic, social, technological, environmental and legal conditions relevant to an organisation and its choices.',
           'Changepreneurship checks declared context, time horizon and observation gaps. It does not complete an environmental scan, verify legal obligations or establish causation. The source uses the alternative ordering PESTLE.',
           'Which external conditions matter in this place and period, what was observed, and what remains uncertain?',
           'A synthetic scheduling venture separates an observed staffing constraint from a possible future change in customer budgets.',
           ['Scenario planning', 'Key risk indicator'], ['environment_cipd']),
    _entry('scenario_planning', 'Scenario planning',
           'Exploring multiple plausible future situations to reconsider choices under uncertainty, rather than predicting one future outcome.',
           'Checks declared drivers, possible consequences and their context. Does not generate complete scenarios, probabilities, forecasts or a tested strategy.',
           'What could change, how might that affect this venture, and which observation would warrant reconsideration?',
           'A founder records possible slower hiring as a scenario driver without presenting it as an observed decline or assigning an invented likelihood.',
           ['PESTEL analysis', 'Key risk indicator'], ['environment_futures']),
    _entry('key_risk_indicator', 'Key risk indicator',
           'A measure or observable condition intended to provide timely information about changes in risk exposure relevant to organisational objectives.',
           'Checks a declared watch condition, owner, review date, response and separately sourced observation. Does not validate predictive power, calculate a risk score, monitor external events or execute a response.',
           'What would prompt review, who will review it, and what dated source supports the reported state?',
           'A synthetic supplier-delay signal has a named reviewer and a possible response; reaching its review date does not mean the delay occurred.',
           ['PESTEL analysis', 'Scenario planning'], ['environment_coso']),
]
