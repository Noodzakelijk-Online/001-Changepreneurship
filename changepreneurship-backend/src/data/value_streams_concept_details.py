"""Narrow process concepts and original non-executing venture applications.

Source checking concerns these definitions, not a founder's claims. The SIPOC
source is an accessible abstract only, not the membership-gated full job aid.
No process catalogue, diagram, worksheet or implementation is reproduced.
"""

VALUE_STREAMS_SOURCES = {
    'process_mapping_overview': {
        'title': 'ASQ: Flowchart, process-map overview and boundaries',
        'url': 'https://asq.org/quality-resources/flowchart',
        'checked_on': '2026-09-20', 'access_scope': 'public_article',
    },
    'process_sipoc_abstract': {
        'title': 'Gerald R. Linnins, Kaiser Permanente: SIPOC Job Aid, public abstract on ASQ',
        'url': 'https://asq.org/quality-resources/articles/sipoc-job-aid?id=232019f796fc447dad7cdb2cf242f48a',
        'checked_on': '2026-09-20', 'access_scope': 'public_abstract_only',
    },
    'process_owner_overview': {
        'title': 'APQC, Madison Lundquist: Business Process Owners',
        'url': 'https://www.apqc.org/resources/blog/business-process-owners',
        'checked_on': '2026-09-20', 'access_scope': 'public_article',
    },
}


def _entry(identity, name, index_id, definition, scope, question, example, source):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': [index_id],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'operations', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['value_streams'],
        'source_ids': [source], 'content_version': 1,
    }


VALUE_STREAMS_CONCEPT_DETAILS = [
    _entry('process_mapping', 'Process mapping',
           'operations_management_and_quality__process_mapping',
           'Representing how activities, inputs, outputs and decisions relate within a defined process boundary.',
           'Checks declared boundaries, activities, directional hand-offs and decision context. It does not infer missing sequences, draw a verified map, run business rules, mine events or prove process effectiveness.',
           'Where does this process begin and end, and what explicitly connects the work between those boundaries?',
           'A synthetic request-handling process describes intake and dispatch, but a missing hand-off recipient remains a question rather than an inferred connection.',
           'process_mapping_overview'),
    _entry('sipoc', 'SIPOC',
           'operations_management_and_quality__sipoc',
           'A high-level process description distinguishing suppliers, input requirements, key activities, output requirements and customers.',
           'Based only on the cited public abstract. Checks supplied source, input, output and recipient context; it does not reproduce the full job aid, certify a complete SIPOC model or establish that requirements are met.',
           'Who supplies the needed input, what output is intended, and who receives it under which stated conditions?',
           'A synthetic supplier sends request data; the intended recipient receives a confirmation. Those directional descriptions do not establish that a request was received or accepted.',
           'process_sipoc_abstract'),
    _entry('process_owner', 'Process owner',
           'project_programme_and_process_management__process_owner',
           'A person accountable for a specified process across its scope and for its alignment with intended objectives.',
           'Checks the named accountable party, stated roles, process boundaries, version and applicability. It does not verify authority, confer platform permissions, appoint a worker or approve process execution; document review is separate component logic.',
           'Who is accountable for this process, across which boundaries, version and applicable situation?',
           'A synthetic coordinator is named for a process; recording that name neither assigns account permissions nor establishes authority to approve expenditure.',
           'process_owner_overview'),
]
