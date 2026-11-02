"""Source-scoped internal lenses for venture data, information and knowledge."""

DATA_KNOWLEDGE_SOURCES = {
    'uk_data_ownership_model': {
        'title': 'Data ownership in government: Data ownership model',
        'url': 'https://www.gov.uk/government/publications/data-ownership-in-government/data-ownership-model',
        'checked_on': '2026-09-23', 'access_scope': 'official_public_guidance',
    },
    'uk_data_quality_framework': {
        'title': 'The Government Data Quality Framework',
        'url': 'https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework',
        'checked_on': '2026-09-23', 'access_scope': 'official_public_guidance',
    },
    'uk_metadata_guidance': {
        'title': 'The Government Data Quality Framework: guidance, data quality and metadata',
        'url': 'https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework-guidance',
        'checked_on': '2026-09-23', 'access_scope': 'official_public_guidance',
    },
}


def _entry(identity, name, index_id, definition, application, question, source_ids):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': application, 'diagnostic_question': question,
        'venture_phase': 'enablers',
        'example': 'A hypothetical venture documents the decision, accountable role, known limits and source needed for human review.',
        'prerequisites': [], 'related_concepts': [],
        'components': ['data_knowledge'], 'source_ids': source_ids,
        'content_version': 1,
    }


DATA_KNOWLEDGE_CONCEPT_DETAILS = [
    _entry('venture_data_architecture', 'Data architecture',
        'information_systems_digital_business_and_ai__data_architecture',
        'The documented structure and relationships used to organise data assets, definitions and flows for stated venture needs.',
        'Clarify the scope, meaning and source of information used in a decision; do not infer a complete enterprise design.',
        'Which information is needed for this venture decision, where does it originate, and what boundary must remain clear?',
        ['uk_data_ownership_model', 'uk_metadata_guidance']),
    _entry('venture_data_governance', 'Data governance',
        'information_systems_digital_business_and_ai__data_governance',
        'The assigned roles and decision practices that guide how an organisation defines, manages, protects and changes its data.',
        'Make accountable ownership, stewardship, review and constraints visible; this is not a legal-compliance or governance certification.',
        'Who is accountable for this data area, who maintains its definitions, and which decision needs an explicit owner?',
        ['uk_data_ownership_model']),
    _entry('venture_master_data', 'Master data',
        'information_systems_digital_business_and_ai__master_data',
        'Shared reference information describing core entities that multiple processes or systems use consistently.',
        'Surface whether consistent definitions or references matter across connected work; do not inspect or reconcile records.',
        'Which shared entity or definition is important enough that inconsistent references could alter a venture decision?',
        ['uk_data_ownership_model', 'uk_metadata_guidance']),
    _entry('venture_data_metadata', 'Metadata',
        'information_systems_digital_business_and_ai__metadata',
        'Descriptive information that explains a data asset’s meaning, scope, source, structure, update pattern or known limitations.',
        'Prompt a human to record enough context for interpretation and review; no schema or catalogue is automatically generated.',
        'What context would another person need to interpret this information correctly and understand its limits?',
        ['uk_metadata_guidance', 'uk_data_quality_framework']),
    _entry('venture_data_quality', 'Data quality',
        'information_systems_digital_business_and_ai__data_quality',
        'The degree to which information is fit for a stated use, given its users, context, quality needs and known limitations.',
        'Keep purpose, reported limitations, accountable review and evidence together; no dataset is inspected or scored.',
        'What quality would this decision require, and which known limitation could make the information unsuitable?',
        ['uk_data_quality_framework']),
    _entry('venture_data_lineage', 'Data lineage',
        'information_systems_digital_business_and_ai__data_lineage',
        'A traceable account of where information originated and how it was moved or changed before a stated use.',
        'Identify source and change-history questions that affect interpretation; do not claim end-to-end lineage was verified.',
        'What source or transformation would a reviewer need to understand before relying on this information?',
        ['uk_data_ownership_model', 'uk_metadata_guidance']),
    _entry('venture_data_ownership', 'Data ownership',
        'information_systems_digital_business_and_ai__data_ownership',
        'A defined accountable role for decisions about a data domain or asset; it does not itself confer legal ownership or rights.',
        'Record the venture role accountable for the decision and route unresolved authority questions for human review.',
        'Which role is accountable for changes to this data area, and what authority or permission remains to be confirmed?',
        ['uk_data_ownership_model']),
    _entry('venture_data_stewardship', 'Data stewardship',
        'information_systems_digital_business_and_ai__data_stewardship',
        'The ongoing coordination of data definitions, metadata, quality issues and operational handling by an assigned role.',
        'Clarify the responsible role and follow-up path; do not inspect, correct, transfer or delete data.',
        'Who would maintain the shared definition and raise a quality or lifecycle issue for this information?',
        ['uk_data_ownership_model', 'uk_data_quality_framework']),
]
