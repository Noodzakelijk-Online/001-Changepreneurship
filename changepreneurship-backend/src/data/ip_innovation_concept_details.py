"""Source-scoped internal lenses for innovation and IP planning."""

IP_INNOVATION_SOURCES = {
    'wipo_sme_ip_strategy_checklist': {
        'title': 'WIPO: A step-by-step IP Strategy Checklist for SMEs',
        'url': 'https://www.wipo.int/en/web/business/checklist',
        'checked_on': '2026-10-13', 'access_scope': 'official_international_guidance',
    },
    'wipo_ip_business_guides': {
        'title': 'WIPO: Guides - Intellectual Property for Business',
        'url': 'https://www.wipo.int/publications/en/series/index.jsp?id=181',
        'checked_on': '2026-10-13', 'access_scope': 'official_international_guidance',
    },
}


def _entry(identity, name, index_id, definition, application, question, source_ids):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': application, 'diagnostic_question': question,
        'venture_phase': 'enablers',
        'example': 'A hypothetical venture records a high-level decision, accountable role and question for appropriately qualified human review.',
        'prerequisites': [], 'related_concepts': [],
        'components': ['ip_innovation'], 'source_ids': source_ids,
        'content_version': 1,
    }


IP_INNOVATION_CONCEPT_DETAILS = [
    _entry('venture_ip_strategy', 'Intellectual property',
        'innovation_design_and_product_management__intellectual_property',
        'A venture-level approach to identifying, managing and considering the use or protection of intangible assets in relation to business aims.',
        'Surface relevant business choices and expert-review questions; the Brain does not identify legally protectable subject matter or decide ownership.',
        'Which intangible assets matter to this venture, and which decision about their use or protection needs qualified review?',
        ['wipo_sme_ip_strategy_checklist', 'wipo_ip_business_guides']),
    _entry('venture_innovation_strategy', 'Innovation strategy',
        'strategy__innovation_strategy',
        'A set of venture choices about which opportunities to pursue, develop, collaborate on and bring to intended users or markets.',
        'Connect innovation intent to the beneficiary, product direction and evidence; do not score novelty or forecast success.',
        'Which user or market outcome justifies this innovation effort, and what evidence would change its priority?',
        ['wipo_sme_ip_strategy_checklist']),
    _entry('venture_ip_patent_context', 'Patent',
        'innovation_design_and_product_management__patent',
        'A legal right whose availability, scope, duration and territorial effect depend on applicable law and expert assessment.',
        'Record only a high-level question for qualified counsel; do not disclose an invention, determine patentability or advise filing.',
        'Is a confidential expert discussion needed before any disclosure or filing decision?',
        ['wipo_ip_business_guides']),
    _entry('venture_ip_trade_secret_context', 'Trade secret',
        'innovation_design_and_product_management__trade_secret',
        'Confidential business information that may have value from remaining secret, subject to the applicable legal and factual conditions.',
        'Prompt review of disclosure and access controls without storing the secret or deciding whether legal conditions are satisfied.',
        'What non-confidential control question should the accountable role review before sharing sensitive know-how?',
        ['wipo_sme_ip_strategy_checklist', 'wipo_ip_business_guides']),
    _entry('venture_ip_licensing_context', 'Licensing',
        'governance_business_law_compliance_and_taxation__licensing',
        'A potential route for permitting use of an asset under defined terms; specific rights, limits and obligations require agreement and legal review.',
        'Connect a stated commercialisation intention to negotiation and specialist review; do not interpret or approve contract terms.',
        'If access or licensing is contemplated, which rights, scope and responsibilities need review by an authorised specialist?',
        ['wipo_sme_ip_strategy_checklist', 'wipo_ip_business_guides']),
]
