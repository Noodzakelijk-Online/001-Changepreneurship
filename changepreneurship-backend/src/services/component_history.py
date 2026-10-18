"""Non-mutating public projection of retained component snapshots.

These are post-change snapshots, not a complete event ledger. Legacy malformed
values stay in storage for recovery; this projection never repairs or restores.
"""
from datetime import datetime
import json
import math


HISTORY_LIMIT = 30
PUBLIC_FIELDS = frozenset({
    'id', 'component_id', 'component_name', 'definition', 'domain',
    'applicability', 'lifecycle_status', 'current_state', 'desired_state',
    'maturity_level', 'accountable_owner', 'confidence_level', 'contributors',
    'boundaries', 'assumptions', 'evidence', 'inputs', 'outputs', 'dependencies',
    'stakeholders', 'capabilities_resources', 'processes', 'activities',
    'resources', 'policies', 'business_rules', 'data_systems', 'financial_effects',
    'metrics', 'metric_thresholds', 'risks_controls', 'obligations', 'decisions',
    'actions', 'target_date', 'review_date', 'version', 'created_at', 'updated_at',
})
PRIVATE_KEYS = frozenset({
    'brain_context', 'brain_context_json', 'applied_concepts', 'applied_knowledge',
    'master_concept_ids', 'master_concept_count', 'master_diagnostic_questions',
    'knowledge_unit_ids', 'diagnostic_questions', 'concept_count',
    'catalogue_coverage', 'documented_concepts', 'documented_coverage',
    'internal_methods', 'framework_stack', 'version_history', 'version_history_json',
    'master_id', 'master_ids', 'master_concept_id', 'knowledge_unit_id',
    'internal_context', 'private_context', 'routing_context',
})
EVENTS = frozenset({'component_composed', 'component_record_updated', 'foundation_reported'})


def _public_value(value, depth=0):
    # A corrupt deeply nested legacy record must not crash the endpoint. Normal
    # founder content is copied, not coerced into today's section schema.
    if depth > 64:
        return None
    if isinstance(value, dict):
        return {key: _public_value(child, depth + 1) for key, child in value.items()
                if key.lower() not in PRIVATE_KEYS}
    if isinstance(value, list):
        return [_public_value(child, depth + 1) for child in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _timestamp(value):
    if not isinstance(value, str) or len(value) > 64 or 'T' not in value:
        return None
    try:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    # Legacy naive timestamps have unknown timezone; never relabel them UTC.
    return value


def project_history(record, component_id):
    version = record.version if record is not None else 1
    result = {'component_id': component_id, 'current_version': version,
              'entries': [], 'history_limit': HISTORY_LIMIT, 'omitted_entries': 0,
              'has_earlier_gap': False}
    if record is None:
        return result
    try:
        raw = json.loads(record.version_history_json)
    except (ValueError, TypeError, RecursionError):
        raw = None
    if not isinstance(raw, list):
        result.update(omitted_entries=1, has_earlier_gap=version > 1)
        return result
    entries = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            result['omitted_entries'] += 1
            continue
        number = item.get('version')
        snapshot = item.get('snapshot')
        if (type(number) is not int or not 1 <= number <= version or number in seen
                or not isinstance(snapshot, dict)
                or snapshot.get('component_id') != component_id
                or ('version' in snapshot and (type(snapshot['version']) is not int
                                               or snapshot['version'] != number))):
            result['omitted_entries'] += 1
            continue
        seen.add(number)
        event = item.get('event')
        entries.append({'version': number,
                        'event': event if isinstance(event, str) and event in EVENTS else None,
                        'at': _timestamp(item.get('at')),
                        'snapshot': _public_value({key: value for key, value in snapshot.items()
                                                   if key in PUBLIC_FIELDS})})
    entries.sort(key=lambda item: item['version'], reverse=True)
    result['entries'] = entries[:HISTORY_LIMIT]
    retained = result['entries']
    result['has_earlier_gap'] = (retained[-1]['version'] > 2
                               or retained[0]['version'] < version
                               or any(new['version'] - old['version'] > 1
                                      for new, old in zip(retained, retained[1:]))
                               if retained else version > 1)
    return result
