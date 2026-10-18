"""Source-scoped internal context for external relationship decisions."""

EXTERNAL_RELATIONSHIP_SOURCES = {
    'relational_view_research': {
        'title': 'Huang, Rosca, Bals and Tate: The Relational View',
        'url': 'https://research.cbs.dk/en/publications/the-relational-view/',
        'checked_on': '2026-10-14', 'access_scope': 'peer_reviewed_chapter_abstract',
    },
    'dyer_singh_relational_view': {
        'title': 'Dyer and Singh: The Relational View',
        'url': 'https://openurl.ebsco.com/contentitem/doi:10.2307/259056',
        'checked_on': '2026-10-14', 'access_scope': 'peer_reviewed_article_abstract',
    },
    'oecd_business_relationships': {
        'title': 'OECD: Due diligence for responsible business conduct',
        'url': 'https://www.oecd.org/en/topics/sub-issues/due-diligence-guidance-for-responsible-business-conduct.html',
        'checked_on': '2026-10-14', 'access_scope': 'official_government_guidance',
    },
}


EXTERNAL_RELATIONSHIP_CONCEPT_DETAILS = [{
    'knowledge_id': 'venture_relational_view',
    'concept': 'Strategic alliance',
    'index_ids': [
        'valuation_mergers_and_corporate_development__strategic_alliance',
        'strategy__strategic_alliance',
        'international_business_and_cross_cultural_management__strategic_alliance',
    ],
    'definition': 'A relationship between independent organizations can combine complementary resources and capabilities, relationship-specific assets, knowledge-sharing routines and governance; whether these exist or create value is context-dependent.',
    'formula': None,
    'formula_status': 'not_applicable',
    'formula_scope': 'No relationship-value, trust, partner-quality or competitive-advantage score is calculated. These concepts are prompts for founder-reported scope, contributions, boundaries, governance and review.',
    'diagnostic_question': 'What does each organization contribute, what is genuinely shared or relationship-specific, and how are decisions and changes handled?',
    'venture_phase': 'evolution',
    'example': 'A hypothetical research collaboration records the distinct contributions each organization reports, its information boundary, decision route and review date without claiming that the arrangement is effective or legally complete.',
    'prerequisites': [],
    'related_concepts': [],
    'components': ['external_relationships'],
    'source_ids': ['relational_view_research', 'dyer_singh_relational_view'],
    'content_version': 1,
}]
