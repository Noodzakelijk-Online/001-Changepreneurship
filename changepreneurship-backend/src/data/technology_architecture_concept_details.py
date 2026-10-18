"""Source-scoped internal lenses for technology and architecture decisions."""

TECHNOLOGY_ARCHITECTURE_SOURCES = {
    'nist_systems_security_engineering': {
        'title': 'NIST SP 800-160 Vol. 1, Systems Security Engineering',
        'url': 'https://csrc.nist.gov/pubs/sp/800/160/v1/upd2/final',
        'checked_on': '2026-09-23', 'access_scope': 'public_publication_page',
    },
    'aws_well_architected_pillars': {
        'title': 'AWS Well-Architected Framework: The pillars',
        'url': 'https://docs.aws.amazon.com/wellarchitected/2024-06-27/framework/the-pillars-of-the-framework.html',
        'checked_on': '2026-09-23', 'access_scope': 'official_documentation',
    },
    'aws_well_architected_definitions': {
        'title': 'AWS Well-Architected Framework: Definitions',
        'url': 'https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/definitions.html',
        'checked_on': '2026-09-23', 'access_scope': 'official_documentation',
    },
}


def _entry(identity, name, index_id, definition, application, question, source_ids):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': application, 'diagnostic_question': question,
        'venture_phase': 'enablers', 'example': 'A hypothetical venture records the decision, the condition it depends on and the evidence it still needs.',
        'prerequisites': [], 'related_concepts': [],
        'components': ['technology_architecture'], 'source_ids': source_ids,
        'content_version': 1,
    }


TECHNOLOGY_ARCHITECTURE_CONCEPT_DETAILS = [
    _entry('venture_systems_integration', 'Systems integration',
        'information_systems_digital_business_and_ai__systems_integration',
        'The planned or existing connection through which separate information systems exchange or coordinate information.',
        'Surface system boundaries, information responsibilities, failure dependencies and review needs; do not assume an integration is operational or authorized.',
        'Which systems exchange information, for what purpose, and what happens if that connection changes or fails?',
        ['nist_systems_security_engineering']),
    _entry('venture_it_governance', 'IT governance',
        'information_systems_digital_business_and_ai__it_governance',
        'The decision rights, accountability and oversight used to guide technology choices toward venture objectives and obligations.',
        'Make decision ownership, constraints and review triggers explicit; this is not a governance certification or approval.',
        'Who owns this technology decision, what constraints apply and which change requires it to be reviewed?',
        ['nist_systems_security_engineering', 'aws_well_architected_pillars']),
    _entry('venture_technical_debt', 'Technical debt',
        'entrepreneurship_and_venture_building__technical_debt',
        'A current technology or design compromise that can create future work, constraint or risk if left unresolved.',
        'Record the compromise, consequence, affected decision and reconsideration trigger; do not estimate a universal debt score or presume it must be eliminated.',
        'Which deliberate compromise could constrain a future venture choice, and what would make it worth addressing?',
        ['aws_well_architected_definitions']),
]
