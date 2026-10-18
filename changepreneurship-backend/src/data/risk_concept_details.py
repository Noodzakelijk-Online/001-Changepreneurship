"""Source-checked risk-management concepts with intentionally bounded use."""

RISK_SOURCES = {
    'iso_31000_2018': {
        'title': 'ISO 31000:2018 — Risk management guidelines (official overview)',
        'url': 'https://www.iso.org/standard/65694.html',
        'checked_on': '2026-10-14',
        'access_scope': 'official_standard_overview_only',
    },
    'nist_rmframework_small_enterprise': {
        'title': 'NIST SP 1314 — Risk Management Framework Small Enterprise Quick Start Guide',
        'url': 'https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.1314.pdf',
        'checked_on': '2026-10-14',
        'access_scope': 'information_security_and_privacy_risk_guidance_only',
    },
}


def _entry(identity, name, index_id, definition, scope, question, example, source_ids=('iso_31000_2018',)):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'assurance', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['risk_control_audit'],
        'source_ids': list(source_ids), 'content_version': 1,
    }


RISK_CONCEPT_DETAILS = [
    _entry('risk_register', 'Risk register', 'risk_crisis_and_resilience_management__risk_register',
        'A scoped record of an uncertain condition, its possible consequences, current responses and review needs.',
        'Connects a founder-described risk to scope, controls, an accountable role, a response and review. It does not rank risks, score likelihood or verify controls.',
        'What uncertainty could affect a stated venture objective, and who will review its response?',
        'A venture records a critical supplier dependency, a fallback question and a review owner.'),
    _entry('risk_assessment', 'Risk assessment', 'risk_crisis_and_resilience_management__risk_assessment',
        'A context-dependent consideration of uncertainty and its possible consequences for stated objectives.',
        'Prompts context, consequences and uncertainty to be made explicit. It does not calculate probability, severity or an aggregate risk score.',
        'What could happen, within which scope, and what remains uncertain about the consequences?',
        'A founder records which customer service may be disrupted and what information is still missing.'),
    _entry('risk_appetite', 'Risk appetite', 'risk_crisis_and_resilience_management__risk_appetite',
        'A venture-specific statement of boundaries that responsible roles want considered when making risk decisions.',
        'Captures a reported boundary for human review. It is not a universal threshold, delegated authority, legal standard or automated accept/reject rule.',
        'Which consequence or condition should trigger review by an accountable decision-maker?',
        'A venture states that any interruption to a critical service requires prompt owner review.'),
    _entry('risk_treatment', 'Risk treatment', 'risk_crisis_and_resilience_management__risk_treatment',
        'A proposed course of action intended to change how an identified uncertainty may affect venture objectives.',
        'Records a response for human review. It does not choose, approve or implement a response, transfer a legal obligation or establish effectiveness.',
        'Which response could be considered, by whom, and what would need to be checked before relying on it?',
        'A founder records a possible alternate supplier and the responsible role that must check its availability.',
        ('iso_31000_2018', 'nist_rmframework_small_enterprise')),
]
