"""Source-scoped internal guidance for initiative and benefit reviews."""

PLANNING_CHANGE_SOURCES = {
    'pmi_benefits_realization': {
        'title': 'PMI: Benefits Realization Management',
        'url': 'https://www.pmi.org/es-es/standards/benefits-realization',
        'checked_on': '2026-10-14', 'access_scope': 'official_professional_guidance',
    },
    'pmi_governance': {
        'title': 'PMI: Governance of Portfolios, Programs, and Projects',
        'url': 'https://www.pmi.org/standards/governance',
        'checked_on': '2026-10-14', 'access_scope': 'official_professional_guidance',
    },
    'pmi_benefit_lifecycle': {
        'title': 'PMI: Delivering project benefits—a practical plan for success',
        'url': 'https://www.pmi.org/learning/library/delivering-project-benefits-model-overview-6904',
        'checked_on': '2026-10-14', 'access_scope': 'official_professional_article',
    },
}


def _entry(identity, concept, index_id, definition, application, question, source_ids):
    return {
        'knowledge_id': identity, 'concept': concept, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': application, 'diagnostic_question': question,
        'venture_phase': 'evolution',
        'example': 'A hypothetical venture records an intended change, accountable role, review condition and later observation without claiming execution or verified impact.',
        'prerequisites': [], 'related_concepts': [],
        'components': ['planning_projects_change'], 'source_ids': source_ids,
        'content_version': 1,
    }


PLANNING_CHANGE_CONCEPT_DETAILS = [
    _entry('venture_initiative', 'Initiative',
        'general_management_and_business_fundamentals__initiative',
        'A bounded change effort with an accountable role and intended venture outcome, distinct from the longer-term goal and the tasks used to deliver it.',
        'Connect a stated purpose to a time-bounded initiative record; the Brain does not assign delivery work or claim completion.',
        'What venture outcome is this bounded effort intended to move, and who is accountable for reviewing it?',
        ['pmi_benefits_realization', 'pmi_governance']),
    _entry('venture_project_charter', 'Project charter',
        'project_programme_and_process_management__project_charter',
        'A governance record that frames a change effort, its intended outcomes, scope, roles and decision conditions.',
        'Keep purpose, expected outputs, exclusions and hand-off visible as founder-authored planning; do not certify a complete charter.',
        'What is in scope, what is explicitly out, and what condition would make the intended output acceptable?',
        ['pmi_governance']),
    _entry('venture_project_portfolio', 'Strategic portfolio management',
        'strategy__strategic_portfolio_management',
        'Coordinating change investments and initiatives in relation to strategy, constraints and expected outcomes.',
        'Surface priority rationale, dependencies and capacity assumptions without ranking initiatives or allocating resources.',
        'Which strategic outcome and capacity constraint explain this initiative’s priority relative to other work?',
        ['pmi_governance', 'pmi_benefits_realization']),
    _entry('venture_project_governance', 'Project governance',
        'project_programme_and_process_management__project_governance',
        'Decision rights, accountability and review arrangements that guide a change effort through its lifecycle.',
        'Record who may review and decide; the system grants no authority or approval.',
        'Who is accountable for the next review, and who has authority to make the associated decision?',
        ['pmi_governance', 'pmi_benefit_lifecycle']),
    _entry('venture_benefits_realization', 'Benefits realization',
        'project_programme_and_process_management__benefits_realization',
        'Managing intended benefits from strategic rationale through delivery and post-handoff observation, with measures and accountable ownership.',
        'Keep expected benefit, delivered output, reported outcome and later benefit observation separate; no benefit is inferred or independently verified.',
        'Who will own the benefit after hand-off, what will be observed, and when could evidence change the conclusion?',
        ['pmi_benefits_realization', 'pmi_benefit_lifecycle']),
    _entry('venture_change_management', 'Change management',
        'leadership_and_change_management__change_management',
        'Organized support for people and groups adapting to a proposed or delivered change.',
        'Prompt consideration of affected stakeholders, needed behavior changes and adoption support without assessing individuals.',
        'Whose work or behavior may change, and what support or feedback route is needed?',
        ['pmi_benefit_lifecycle']),
    _entry('venture_change_readiness', 'Change readiness',
        'leadership_and_change_management__change_readiness',
        'Context-specific conditions that may enable or constrain adoption of a proposed change.',
        'Capture declared readiness signals and uncertainty for human review; do not calculate a readiness score.',
        'What observable signal would indicate that affected groups can or cannot adopt the change?',
        ['pmi_benefit_lifecycle']),
    _entry('venture_stakeholder_adoption', 'Stakeholder adoption',
        'leadership_and_change_management__stakeholder_adoption',
        'Reported uptake of a change by affected stakeholders, distinct from delivery of the change itself.',
        'Keep planned support separate from dated adoption observations and their own sources; do not infer adoption from launch.',
        'What behavior would count as adoption in this context, and what direct observation would support that report?',
        ['pmi_benefit_lifecycle']),
]
