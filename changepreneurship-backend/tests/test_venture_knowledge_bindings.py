"""Runtime knowledge bindings must point to documented, source-checked scope."""

from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE


def test_every_application_scope_has_a_documented_concept_for_that_component():
    component_ids = {spec[0] for spec in VENTURE_COMPONENT_SPECS}
    invalid = [
        (component_id, identity)
        for component_id, scopes in APPLICATION_SCOPES.items()
        for identity in scopes
        if component_id not in component_ids
        or identity not in DOCUMENTED_KNOWLEDGE
        or component_id not in DOCUMENTED_KNOWLEDGE.get(identity, {}).get('components', [])
    ]
    assert invalid == []
