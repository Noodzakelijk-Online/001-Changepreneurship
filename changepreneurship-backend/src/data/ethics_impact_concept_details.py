"""Source-scoped internal knowledge for responsible business and human impact."""

ETHICS_IMPACT_SOURCES = {
    'oecd_mne_guidelines_2023': {
        'title': 'OECD Guidelines for Multinational Enterprises on Responsible Business Conduct (2023)',
        'url': 'https://www.oecd.org/en/publications/oecd-guidelines-for-multinational-enterprises-on-responsible-business-conduct_81f92357-en.html',
        'checked_on': '2026-10-13',
        'access_scope': 'government_recommendations_for_multinational_enterprises_not_universal_law',
    },
    'oecd_rbc_due_diligence_guidance_2018': {
        'title': 'OECD Due Diligence Guidance for Responsible Business Conduct (2018)',
        'url': 'https://legalinstruments.oecd.org/en/instruments/OECD-LEGAL-0443',
        'checked_on': '2026-10-13',
        'access_scope': 'risk_based_process_guidance_not_a_company_compliance_assessment',
    },
    'oecd_rbc_due_diligence_overview': {
        'title': 'OECD: Due diligence for responsible business conduct',
        'url': 'https://www.oecd.org/en/topics/sub-issues/due-diligence-guidance-for-responsible-business-conduct.html',
        'checked_on': '2026-10-13',
        'access_scope': 'non_exhaustive_overview_of_risk_based_due_diligence',
    },
    'ohchr_un_guiding_principles_business_human_rights': {
        'title': 'OHCHR: Guiding Principles on Business and Human Rights',
        'url': 'https://waps.ohchr.org/sites/default/files/documents/publications/guidingprinciplesbusinesshr_en.pdf',
        'checked_on': '2026-10-13',
        'access_scope': 'international_framework_not_jurisdiction_specific_legal_advice',
    },
}


def _entry(identity, concept, index_id, definition, application, question,
           example, components, sources):
    return {
        'knowledge_id': identity,
        'concept': concept,
        'index_ids': [index_id],
        'definition': definition,
        'formula': None,
        'formula_status': 'not_applicable',
        'formula_scope': application,
        'diagnostic_question': question,
        'venture_phase': 'assurance',
        'example': example,
        'prerequisites': [],
        'related_concepts': [],
        'components': components,
        'source_ids': sources,
        'content_version': 1,
    }


ETHICS_IMPACT_CONCEPT_DETAILS = [
    _entry(
        'responsible_business_conduct', 'Corporate social responsibility',
        'ethics_corporate_responsibility_and_sustainability__corporate_social_responsibility',
        'A way to consider how a venture’s activities, products, services and business relationships may contribute to progress or be associated with adverse effects on people, the environment and society.',
        'The OECD Guidelines are recommendations addressed by governments to multinational enterprises. This internal lens does not establish that a venture is covered by a legal duty, has met a standard or has positive impact.',
        'Which actual or potential effects of the venture’s activity or business relationships should be understood before describing its conduct as responsible?',
        'A venture records a potential supplier-related harm, who may be affected, what is known and which source or accountable reviewer must be consulted before making a public claim.',
        ['ethics_impact_sustainability', 'purpose_mission_vision', 'stakeholder_system', 'governance_decisions', 'external_relationships'],
        ['oecd_mne_guidelines_2023'],
    ),
    _entry(
        'business_human_rights', 'Human rights',
        'ethics_corporate_responsibility_and_sustainability__human_rights',
        'Internationally recognised rights held by people that may be affected by business activities, products, services or business relationships.',
        'The UN Guiding Principles describe a responsibility to respect internationally recognised human rights. This concept record identifies questions; it does not decide applicable law, identify every right-holder or assess whether a rights impact occurred.',
        'Which people or groups could be affected, what right or lived experience might be involved, and whose informed input is needed to understand it?',
        'A team records an accessibility concern from people who use its service as a potential rights-related impact requiring investigation, not as a completed legal finding.',
        ['ethics_impact_sustainability', 'stakeholder_system', 'legal_compliance', 'industry_modules'],
        ['ohchr_un_guiding_principles_business_human_rights'],
    ),
    _entry(
        'sustainable_supply_chain_due_diligence', 'Sustainable supply chain',
        'ethics_corporate_responsibility_and_sustainability__sustainable_supply_chain',
        'A supply network considered in relation to actual and potential adverse effects connected with the venture’s operations, products, services and business relationships.',
        'Risk-based due diligence can inform supply-chain review, but the concept does not imply complete supplier visibility, verified working conditions or a certified sustainable chain.',
        'Which supply relationship may connect the venture to a significant impact, what evidence supports that concern and who will review the response?',
        'A venture records a critical supplier link, a dated concern, evidence limitations and a follow-up owner rather than treating a signed supplier code as proof of responsible conduct.',
        ['supply_chain', 'ethics_impact_sustainability', 'risk_control_audit', 'external_relationships'],
        ['oecd_mne_guidelines_2023', 'oecd_rbc_due_diligence_guidance_2018'],
    ),
    _entry(
        'impact_measurement_review', 'Impact measurement',
        'ethics_corporate_responsibility_and_sustainability__impact_measurement',
        'The deliberate tracking of a declared impact-related action and its observed results over a stated period, using identified sources and limits.',
        'OECD due-diligence guidance calls for tracking implementation and results. A reported activity or output is not proof of an outcome, attribution, additionality or net positive impact.',
        'What changed for whom, compared with which baseline and period, and what evidence or alternative explanation remains untested?',
        'A venture reports the number of people offered a service separately from evidence that their intended outcome changed, and records what further observation is needed.',
        ['ethics_impact_sustainability', 'goals_outcomes', 'performance_learning', 'assumptions_evidence'],
        ['oecd_rbc_due_diligence_guidance_2018', 'oecd_rbc_due_diligence_overview'],
    ),
    _entry(
        'meaningful_stakeholder_engagement', 'Stakeholder theory',
        'ethics_corporate_responsibility_and_sustainability__stakeholder_theory',
        'For impact review, engagement means seeking relevant input from people or groups who are affected or may be affected, in a way suited to the decision and their circumstances.',
        'This is a narrow application of OECD and UN guidance, not a complete account of stakeholder theory. A contact list, customer interview, survey response or supplier attestation alone does not prove meaningful engagement, consent or representation.',
        'Who may be affected but is not yet heard, how can they participate safely and accessibly, and what will the venture do with conflicting or absent input?',
        'A team records which affected groups it consulted, how, when, what limitations remain and how their input changed or did not change the proposed response.',
        ['stakeholder_system', 'ethics_impact_sustainability', 'governance_decisions', 'external_relationships'],
        ['oecd_rbc_due_diligence_guidance_2018', 'ohchr_un_guiding_principles_business_human_rights'],
    ),
    _entry(
        'responsible_sourcing', 'Responsible sourcing',
        'ethics_corporate_responsibility_and_sustainability__responsible_sourcing',
        'Considering actual and potential adverse impacts connected with the venture’s sourcing choices and supplier relationships, then tracking appropriate responses over time.',
        'Supplier declarations, codes and audits may inform review but do not establish complete supply-chain visibility, prevent harm or certify a supplier. Applicability depends on facts and jurisdiction-specific duties.',
        'Which sourcing relationship or dependency may connect the venture to a significant impact, what evidence supports that concern and who will review the response?',
        'A team documents a critical supplier relationship, a dated concern, the evidence and limitations, and a proportionate follow-up owner rather than treating a signed code as proof of responsible sourcing.',
        ['supply_chain', 'ethics_impact_sustainability', 'external_relationships', 'risk_control_audit'],
        ['oecd_mne_guidelines_2023', 'oecd_rbc_due_diligence_guidance_2018'],
    ),
]
