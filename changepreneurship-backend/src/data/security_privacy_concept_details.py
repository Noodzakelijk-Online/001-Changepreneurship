"""Source-checked security, privacy and continuity context for internal use."""

SECURITY_PRIVACY_SOURCES = {
    'nist_csf_2_0': {
        'title': 'NIST Cybersecurity Framework 2.0 — official publication',
        'url': 'https://www.nist.gov/publications/nist-cybersecurity-framework-csf-20',
        'checked_on': '2026-10-14',
        'access_scope': 'high_level_cybersecurity_outcomes_not_controls_or_certification',
    },
    'nist_privacy_framework_1_0': {
        'title': 'NIST Privacy Framework 1.0 — official overview',
        'url': 'https://www.nist.gov/privacy-framework/privacy-framework',
        'checked_on': '2026-10-14',
        'access_scope': 'voluntary_privacy_risk_context_not_law_or_compliance',
    },
    'nist_sp800_34r1': {
        'title': 'NIST SP 800-34 Rev. 1 — contingency-planning guide',
        'url': 'https://www.nist.gov/publications/contingency-planning-guide-federal-information-systems',
        'checked_on': '2026-10-14',
        'access_scope': 'bounded_legacy_federal_it_contingency_reference_not_current_universal_standard',
    },
}


def _entry(identity, name, index_id, definition, scope, question, example, source_ids):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'assurance', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['security_privacy_resilience'],
        'source_ids': list(source_ids), 'content_version': 1,
    }


SECURITY_PRIVACY_CONCEPT_DETAILS = [
    _entry('cybersecurity', 'Cybersecurity',
        'information_systems_digital_business_and_ai__cybersecurity',
        'Organizational practices and outcomes concerned with managing risks to information and technology systems.',
        'Connects venture-described services, information, responsibilities and safeguards to review. It does not prescribe technical controls, verify implementation or certify security.',
        'Which venture service or information needs protection, and who owns the next review?',
        'A founder scopes a customer-facing service, records its accountable role and notes an access-review question.',
        ('nist_csf_2_0',)),
    _entry('privacy', 'Privacy',
        'governance_business_law_compliance_and_taxation__privacy',
        'Consideration of how data processing may affect people and what responsibilities and choices need review.',
        'Prompts the founder to describe information scope and purpose without collecting personal data in this register. It does not determine lawful basis, consent, notice sufficiency or legal compliance.',
        'What information or processing is in scope, and which privacy question needs a qualified human review?',
        'A founder records that a service processes account data while leaving legal analysis to an adviser.',
        ('nist_privacy_framework_1_0',)),
    _entry('incident_response', 'Incident response',
        'information_systems_digital_business_and_ai__incident_response',
        'A coordinated way for an organization to prepare for, report, review and respond to a security or privacy event.',
        'Separates a reported event from a planned response and keeps dates, sources and interpretation limits visible. It does not receive alerts, contact people, contain incidents or direct technical response.',
        'If an event is reported, what was observed, when, under which scope, and who should review the next action?',
        'A founder records a dated service interruption report without including credentials, exploit details or customer identities.',
        ('nist_csf_2_0',)),
    _entry('business_continuity', 'Business continuity',
        'risk_crisis_and_resilience_management__business_continuity',
        'Planning for how priority venture activities may continue or recover during disruption.',
        'Connects a stated service dependency to a proposed fallback and separately reported exercise. It does not calculate recovery targets, activate a fallback or prove recoverability.',
        'Which service or activity needs continuity, what fallback is proposed, and has any exercise actually been reported?',
        'A team records a planned restoration exercise separately from the later dated result.',
        ('nist_csf_2_0', 'nist_sp800_34r1')),
]
