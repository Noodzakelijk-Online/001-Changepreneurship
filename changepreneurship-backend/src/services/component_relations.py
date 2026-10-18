"""Bounded, declared component connections; unchanged is not independently true.

The graph contains founder declarations, not inferred semantic contradictions.
Reads derive attention without rewriting another component or executing actions.
"""
from collections import Counter
from copy import deepcopy
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import re
from src.services.component_history import _public_value


RELATION_TYPES = frozenset({'depends_on', 'informed_by', 'conflicts_with'})
FIELDS = frozenset({'id', 'type', 'target_component_id', 'rationale', 'review_on', 'reviewed_basis'})
MARKER = {'kind': 'component_relation', 'schema_version': 1}
MAX_RELATIONS = 50
IDENTIFIER = re.compile(r'^[A-Za-z0-9_-]{1,80}$')
DIGEST = re.compile(r'^[a-f0-9]{64}$')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$', re.ASCII)
BUSINESS_SECTIONS = ('contributors', 'boundaries', 'assumptions', 'evidence', 'inputs',
    'stakeholders', 'capabilities_resources', 'processes', 'activities', 'resources',
    'policies', 'business_rules', 'data_systems', 'financial_effects', 'metrics',
    'metric_thresholds', 'risks_controls', 'obligations', 'decisions', 'actions')


class ComponentRelationsError(ValueError):
    pass


class ComponentRelationConflict(ValueError):
    pass


def is_typed(value):
    return isinstance(value, dict) and value.get('kind') == 'component_relation'


def validate_relation(value, source_id, allowed_ids=None, *, stored=False):
    expected = FIELDS | set(MARKER) if stored else FIELDS
    if not isinstance(value, dict) or set(value) != expected:
        raise ComponentRelationsError('Invalid connection fields')
    if stored and (value.get('kind') != MARKER['kind']
                   or type(value.get('schema_version')) is not int or value['schema_version'] != 1):
        raise ComponentRelationsError('Unknown connection schema')
    for field in ('id', 'target_component_id'):
        if not isinstance(value[field], str) or not IDENTIFIER.fullmatch(value[field]):
            raise ComponentRelationsError('Invalid connection identifier')
    if not isinstance(value['type'], str) or value['type'] not in RELATION_TYPES:
        raise ComponentRelationsError('Invalid connection type')
    if value['target_component_id'] == source_id or (allowed_ids is not None and value['target_component_id'] not in allowed_ids):
        raise ComponentRelationsError('Connection target unavailable')
    if not isinstance(value['rationale'], str) or not value['rationale'].strip() or len(value['rationale']) > 2000:
        raise ComponentRelationsError('Explain the connection')
    if not isinstance(value['reviewed_basis'], str) or not DIGEST.fullmatch(value['reviewed_basis']):
        raise ComponentRelationsError('Invalid reviewed content version')
    review = value['review_on']
    if not isinstance(review, str):
        raise ComponentRelationsError('Invalid connection review date')
    if review:
        if not DATE.fullmatch(review):
            raise ComponentRelationsError('Invalid connection review date')
        try:
            date.fromisoformat(review)
        except ValueError as exc:
            raise ComponentRelationsError('Invalid connection review date') from exc
    return {key: value[key] for key in sorted(FIELDS)}


def _raw_section(record, section, fallback):
    if record is None:
        return deepcopy(fallback)
    raw = getattr(record, section + '_json')
    try:
        return json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        # Only used in hashes, never exposed; preserve corrupt-content identity.
        return {'unreadable_legacy_value': raw}


def split_dependencies(record, source_id):
    raw = _raw_section(record, 'dependencies', [])
    if not isinstance(raw, list):
        return {'valid': [], 'preserved': [], 'legacy_count': 0, 'malformed_count': 1, 'writable': False}
    candidates, preserved, malformed = [], [], 0
    legacy = sum(not is_typed(item) for item in raw)
    for item in raw:
        if not is_typed(item):
            preserved.append(item)
            continue
        try:
            candidates.append((item, validate_relation(item, source_id, stored=True)))
        except ComponentRelationsError:
            preserved.append(item)
            malformed += 1
    ids = Counter(item['id'] for _, item in candidates)
    pairs = Counter((item['type'], item['target_component_id']) for _, item in candidates)
    valid = []
    for original, item in candidates:
        if ids[item['id']] > 1 or pairs[(item['type'], item['target_component_id'])] > 1 or len(valid) >= MAX_RELATIONS:
            preserved.append(original)
            malformed += 1
        else:
            valid.append(item)
    return {'valid': valid, 'preserved': preserved, 'legacy_count': legacy,
            'malformed_count': malformed, 'writable': True}


def business_basis(record, spec, user_id, venture_id):
    """Stable business-content basis, independent of acknowledgments/history.

    Generated compose actions/decisions and unchanged default catalogue links
    are excluded. Review-only writes therefore cannot make a cycle ping-pong.
    """
    value = {'user_id': user_id, 'venture_id': venture_id, 'component_id': spec['id']}
    defaults = {'definition': spec['definition'], 'applicability': 'unknown',
                'lifecycle_status': 'unknown', 'current_state': None, 'desired_state': None,
                'maturity_level': 'unknown', 'accountable_owner': None, 'confidence_level': 'low'}
    for field, default in defaults.items():
        value[field] = getattr(record, field) if record is not None else default
    value['target_date'] = record.target_date.isoformat() if record is not None and record.target_date else None
    outputs = _raw_section(record, 'outputs', {})
    reports = outputs.get('kernel_claims', {}) if isinstance(outputs, dict) else {}
    value['foundation_reports'] = ({key: {field: entry for field, entry in report.items()
        if field not in {'basis', 'basis_schema', 'recorded_at', 'recorded_by', 'review_on'}}
        if isinstance(report, dict) else report for key, report in reports.items()}
        if isinstance(reports, dict) else reports)
    for section in BUSINESS_SECTIONS:
        content = _raw_section(record, section, {} if section in {'inputs', 'financial_effects'} else [])
        if section in {'decisions', 'actions'} and isinstance(content, list):
            content = [item for item in content if not isinstance(item, dict) or item.get('source') != 'component_composition']
        value[section] = content
    dependencies = _raw_section(record, 'dependencies', [])
    if isinstance(dependencies, list):
        definitions = []
        for item in dependencies:
            if isinstance(item, str) and item in spec['dependencies']:
                continue
            if is_typed(item):
                item = {key: entry for key, entry in item.items() if key not in {'reviewed_basis', 'review_on'}}
            definitions.append(item)
        # Reordering a declaration does not change what it means.
        value['dependencies'] = sorted(definitions, key=lambda item: json.dumps(item, sort_keys=True))
    else:
        value['dependencies'] = dependencies
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def review_snapshot(record, spec):
    fields = {'definition', 'current_state', 'desired_state', 'accountable_owner', 'applicability',
              'lifecycle_status', 'maturity_level', 'confidence_level', 'target_date', *BUSINESS_SECTIONS}
    if record is None:
        return {'definition': spec['definition'], 'applicability': 'unknown', 'maturity_level': 'unknown',
                'confidence_level': 'low', 'current_state': None, 'desired_state': None,
                'accountable_owner': None, 'inputs': {}}
    # Legacy entries are never exported by this new route. Only known relation
    # declarations are reviewable; hidden legacy content stays preserved.
    result = {}
    for key in fields:
        value = record.get_section(key, None) if key in BUSINESS_SECTIONS else getattr(record, key)
        result[key] = value.isoformat() if isinstance(value, (date, datetime)) else value
    outputs = record.get_section('outputs', {})
    if isinstance(outputs, dict) and 'kernel_claims' in outputs:
        result['foundation_reports'] = outputs['kernel_claims']
    result['connections'] = [{key: value for key, value in item.items() if key != 'reviewed_basis'}
                             for item in split_dependencies(record, spec['id'])['valid']]
    return _public_value(result)


def _path_exists(graph, start, destination):
    pending, visited = [start], set()
    while pending:
        current = pending.pop()
        if current == destination:
            return True
        if current not in visited:
            visited.add(current)
            pending.extend(graph.get(current, ()))
    return False


class ComponentRelations:
    """One immutable scoped graph snapshot, no database access or side effects."""

    def __init__(self, records, specs, user_id, venture_id, today=None, live_attention=None):
        self.specs = {spec['id']: spec for spec in specs}
        self.records = {}
        for record in records:
            if record.user_id != user_id or record.venture_id != venture_id:
                raise ComponentRelationsError('Component scope mismatch')
            if record.component_id in self.records:
                raise ComponentRelationsError('Duplicate component identity')
            if record.component_id in self.specs:
                self.records[record.component_id] = record
        self.today = today or datetime.now(timezone.utc).date()
        self.live_attention = set(live_attention or ())
        self.parts = {key: split_dependencies(self.records.get(key), key) for key in self.specs}
        self.bases = {key: business_basis(self.records.get(key), spec, user_id, venture_id) for key, spec in self.specs.items()}
        self.rows = self._evaluate()

    def _evaluate(self):
        graph = {key: [row['target_component_id'] for row in part['valid'] if row['type'] == 'depends_on']
                 for key, part in self.parts.items()}
        rows = {}
        for key, part in self.parts.items():
            rows[key] = []
            for relation in part['valid']:
                target = relation['target_component_id']
                issues = []
                basis = self.bases.get(target)
                target_record = self.records.get(target)
                if basis is None:
                    issues.append('target_unavailable')
                elif relation['reviewed_basis'] != basis:
                    issues.append('target_changed')
                applicability = target_record.applicability if target_record else 'unknown'
                if basis is not None and (target_record is None or target_record.maturity_level == 'unknown'
                                          or not target_record.current_state):
                    issues.append('target_undefined')
                if target in self.live_attention:
                    issues.append('target_review_needed')
                if applicability == 'not_applicable':
                    issues.append('target_excluded')
                elif applicability == 'deliberately_deferred':
                    issues.append('target_deferred')
                if relation['review_on'] and date.fromisoformat(relation['review_on']) <= self.today:
                    issues.append('review_due')
                if relation['type'] == 'conflicts_with':
                    issues.append('reported_conflict')
                if relation['type'] == 'depends_on' and _path_exists(graph, target, key):
                    issues.append('dependency_cycle')
                rows[key].append({**relation, 'target_title': self.specs[target]['title'] if target in self.specs else None,
                    'current_basis': basis, 'status': 'needs_review' if issues else 'current', 'issues': issues})
        attention = self.live_attention | {key for key in rows if self.parts[key]['malformed_count'] or any(row['issues'] for row in rows[key])}
        # A reported tension affects both named endpoints, while ownership and
        # storage remain with its declaring source. No reciprocal fact is written.
        attention.update(row['target_component_id'] for relations in rows.values() for row in relations
                         if row['type'] == 'conflicts_with' and row['target_component_id'] in rows)
        # Finite monotone propagation: at most one new component per iteration.
        for _ in range(len(rows)):
            added = {key for key, relations in rows.items() if any(
                row['type'] in {'depends_on', 'informed_by'} and row['target_component_id'] in attention
                for row in relations)} - attention
            if not added:
                break
            attention.update(added)
        for relations in rows.values():
            for row in relations:
                if row['type'] in {'depends_on', 'informed_by'} and row['target_component_id'] in attention:
                    row['issues'].append('upstream_needs_review')
                    row['status'] = 'needs_review'
        return rows

    def project(self, source_id):
        part, rows = self.parts[source_id], self.rows[source_id]
        record = self.records.get(source_id)
        return {'component_id': source_id, 'base_version': record.version if record else 1,
                'relations': deepcopy(rows), 'targets': [
                    {'component_id': key, 'title': spec['title'], 'basis': self.bases[key],
                     'applicability': self.records[key].applicability if key in self.records else 'unknown',
                     'preview': review_snapshot(self.records.get(key), spec)}
                    for key, spec in self.specs.items() if key != source_id],
                'incoming': [{'source_component_id': key, 'source_title': self.specs[key]['title'],
                              'id': row['id'], 'type': row['type'], 'status': row['status'], 'issues': list(row['issues'])}
                             for key, relations in self.rows.items() for row in relations if row['target_component_id'] == source_id],
                'legacy_count': part['legacy_count'], 'malformed_count': part['malformed_count'],
                'writable': part['writable'] and isinstance(_raw_section(record, 'version_history', []), list),
                'summary': {'total': len(rows),
                    'needs_review': sum(row['status'] == 'needs_review' for row in rows),
                    'current': sum(row['status'] == 'current' for row in rows)}, 'launch_authorized': False}

    def replacement(self, source_id, supplied):
        part = self.parts[source_id]
        if not part['writable'] or not isinstance(_raw_section(self.records.get(source_id), 'version_history', []), list):
            raise ComponentRelationsError('Legacy connections need preserving repair')
        if not isinstance(supplied, list) or len(supplied) > MAX_RELATIONS:
            raise ComponentRelationsError('Too many connections')
        checked = [validate_relation(item, source_id, self.specs) for item in supplied]
        ids, pairs = set(), set()
        protected_ids = {item.get('id') for item in part['preserved'] if is_typed(item) and isinstance(item.get('id'), str)}
        protected_pairs = {(item.get('type'), item.get('target_component_id')) for item in part['preserved']
                           if is_typed(item) and isinstance(item.get('type'), str)
                           and isinstance(item.get('target_component_id'), str)}
        for item in checked:
            pair = (item['type'], item['target_component_id'])
            if item['id'] in ids or item['id'] in protected_ids or pair in pairs or pair in protected_pairs:
                raise ComponentRelationsError('Duplicate connection identity')
            ids.add(item['id'])
            pairs.add(pair)
            if item['reviewed_basis'] != self.bases[item['target_component_id']]:
                raise ComponentRelationConflict('Linked component content changed')
        return deepcopy(part['preserved']) + [{**MARKER, **item} for item in checked]


def guard_generic_dependencies(record, value):
    """Generic record writes cannot create, mutate or erase managed relations."""
    existing = _raw_section(record, 'dependencies', [])
    if not isinstance(existing, list):
        raise ComponentRelationsError('Legacy connections need preserving repair')
    if (any(is_typed(item) for item in value)
            or isinstance(existing, list) and any(is_typed(item) for item in existing)) and value != existing:
        raise ComponentRelationsError('Use the component connections review')
