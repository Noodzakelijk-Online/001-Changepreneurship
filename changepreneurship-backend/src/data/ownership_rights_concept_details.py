"""Source-scoped ownership context for internal venture review only."""

OWNERSHIP_RIGHTS_SOURCES = {
    'oecd_shareholder_rights_2023': {
        'title': 'OECD: G20/OECD Principles of Corporate Governance 2023, Chapter II',
        'url': 'https://www.oecd.org/en/publications/g20-oecd-principles-of-corporate-governance-2023_ed750b30-en/full-report/component-5.html',
        'checked_on': '2026-10-14',
        'access_scope': 'corporate_shareholder_context_not_local_law_or_universal_venture_structure',
    },
}

OWNERSHIP_RIGHTS_CONCEPT_DETAILS = [
    {
        'knowledge_id': 'venture_ownership_arrangement',
        'concept': 'Ownership',
        'index_ids': ['general_management_and_business_fundamentals__ownership'],
        'definition': 'A venture-reported arrangement describing who or which roles contribute to, hold, or benefit from the venture and under what stated terms.',
        'formula': None,
        'formula_status': 'not_applicable',
        'formula_scope': 'No legal-title, share-allocation, dilution, valuation, tax, agreement-validity or ownership-percentage calculation is performed. Treat the account as founder-reported and obtain qualified advice for formal rights.',
        'diagnostic_question': 'What arrangement is being considered or reported, which roles and contributions are in scope, and what rights or unresolved terms need review?',
        'venture_phase': 'governance',
        'example': 'A founder records a proposed arrangement by role, links its current working source, and separately notes which formal terms still require legal and financial review.',
        'prerequisites': [],
        'related_concepts': [],
        'components': ['ownership_rights'],
        'source_ids': ['oecd_shareholder_rights_2023'],
        'content_version': 1,
    },
    {
        'knowledge_id': 'venture_shareholder_rights_context',
        'concept': 'Shareholder rights',
        'index_ids': ['governance_business_law_compliance_and_taxation__shareholder_rights'],
        'definition': 'Rights associated with share ownership in a company, whose legal form and operation depend on applicable company rules and governing documents.',
        'formula': None,
        'formula_status': 'not_applicable',
        'formula_scope': 'The OECD source covers corporate-governance context, not every venture or legal form. The review does not determine entitlement, voting power, transferability, enforceability, compliance or whether a user is a shareholder.',
        'diagnostic_question': 'Which economic, information, decision or transfer terms are stated, and which remain unverified or need advice for this venture form and jurisdiction?',
        'venture_phase': 'governance',
        'example': 'A founder distinguishes a reported economic arrangement from a separately described decision process, then flags the governing document and jurisdiction-specific interpretation for adviser review.',
        'prerequisites': [],
        'related_concepts': [],
        'components': ['ownership_rights'],
        'source_ids': ['oecd_shareholder_rights_2023'],
        'content_version': 1,
    },
]
