"""Source-bounded prompts for human-owned legal and regulatory review."""

LEGAL_COMPLIANCE_SOURCES = {
    'eu_your_europe_business_obligations': {
        'title': 'Your Europe: registration, permits and licences for EU businesses',
        'url': 'https://europa.eu/youreurope/business/lifecycle/starting/registration-permits-licences/index_en.htm',
        'checked_on': '2026-10-14',
        'access_scope': 'official_eu_country_specific_information_and_points_of_single_contact_not_legal_determination',
    },
    'businessgov_nl_regulations': {
        'title': 'Business.gov.nl: regulations and permits for Dutch businesses',
        'url': 'https://business.gov.nl/regulations/',
        'checked_on': '2026-10-14',
        'access_scope': 'official_netherlands_topic_and_sector_information_not_venture_specific_legal_advice',
    },
    'oecd_responsible_business_due_diligence': {
        'title': 'OECD: Due diligence for responsible business conduct',
        'url': 'https://www.oecd.org/en/topics/sub-issues/due-diligence-guidance-for-responsible-business-conduct.html',
        'checked_on': '2026-10-14',
        'access_scope': 'cross_sector_context_for_human_review_not_legal_applicability_or_compliance_finding',
    },
}

LEGAL_COMPLIANCE_CONCEPT_DETAILS = [
    {
        'knowledge_id': 'venture_regulatory_context', 'concept': 'Regulatory compliance',
        'index_ids': ['governance_business_law_compliance_and_taxation__regulatory_compliance'],
        'definition': 'A founder-maintained inventory of potentially relevant requirements, their declared scope, the source and jurisdiction, and the human role responsible for review.',
        'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': 'The Brain does not decide whether a law applies, interpret it, verify compliance or grant permission to operate.',
        'diagnostic_question': 'Which authoritative source and qualified human can confirm whether this requirement applies to the declared activities and jurisdictions?',
        'venture_phase': 'assurance',
        'example': 'Record a possible permit question, its official information source, relevant activity and jurisdiction, responsible role and review date without asserting that a permit is required or obtained.',
        'prerequisites': [], 'related_concepts': ['Legal due diligence', 'Corporate governance'],
        'components': ['legal_compliance'], 'source_ids': ['eu_your_europe_business_obligations', 'businessgov_nl_regulations'], 'content_version': 1,
    },
    {
        'knowledge_id': 'venture_legal_source_review_context', 'concept': 'Legal due diligence',
        'index_ids': ['valuation_mergers_and_corporate_development__legal_due_diligence'],
        'definition': 'A prompt to identify documents, authoritative information and specialist review needed before a material venture decision.',
        'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': 'No legal document is interpreted, due diligence performed, contract reviewed or legal risk cleared.',
        'diagnostic_question': 'What authoritative material or qualified review remains necessary before relying on this venture record?',
        'venture_phase': 'assurance',
        'example': 'Record a question for qualified review and link the relevant official source, keeping the system from expressing a legal conclusion.',
        'prerequisites': [], 'related_concepts': ['Regulatory compliance'],
        'components': ['legal_compliance'], 'source_ids': ['eu_your_europe_business_obligations', 'oecd_responsible_business_due_diligence'], 'content_version': 1,
    },
    {
        'knowledge_id': 'venture_governance_obligation_context', 'concept': 'Corporate governance',
        'index_ids': ['governance_business_law_compliance_and_taxation__corporate_governance'],
        'definition': 'A prompt to make the accountable role, escalation path and human review for an obligation visible within the venture.',
        'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': 'No legal entity, board structure, fiduciary duty, authority or compliance status is determined.',
        'diagnostic_question': 'Which role owns this review, who must be consulted and when should the question be escalated?',
        'venture_phase': 'assurance',
        'example': 'Record the role responsible for obtaining jurisdiction-specific advice and the next review date.',
        'prerequisites': [], 'related_concepts': ['Regulatory compliance'],
        'components': ['legal_compliance'], 'source_ids': ['oecd_responsible_business_due_diligence'], 'content_version': 1,
    },
]
