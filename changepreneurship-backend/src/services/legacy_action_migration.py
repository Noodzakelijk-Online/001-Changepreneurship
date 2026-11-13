"""Pure, fail-closed conversion contract for historical MVP actions.

This module deliberately performs no database writes. It is the mapping layer
for a future owner-scoped backfill; callers must persist a durable unique
legacy-to-canonical mapping in the same transaction as the converted row.
"""

import json
import hashlib
import re
from datetime import datetime
from typing import Any, Mapping

from sqlalchemy import select

from src.models.assessment import db
from src.models.legacy_action_migration import LegacyActionMigrationMap
from src.models.mvp_logic import (
    ActionOutcome as LegacyActionOutcome,
    ActionPermissionPolicy as LegacyActionPermissionPolicy,
)
from src.models.mvp_infrastructure import UserAction as LegacyUserAction
from src.models.user_action import UserAction as CanonicalUserAction


class LegacyActionMappingError(ValueError):
    """A legacy action cannot be converted without losing or guessing data."""


_STATUS_MAP = {
    'proposed': 'PROPOSED',
    'edited': 'PROPOSED',
    'approved': 'APPROVED',
    'executing': 'FAILED',  # ambiguous external completion must never be replayed
    'completed': 'EXECUTED',
    'failed': 'FAILED',
    'rejected': 'CANCELLED',
    'cancelled': 'CANCELLED',
}


def _json_value(value: Any, *, field: str, fallback: Any) -> Any:
    if value is None:
        return fallback
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str):
        raise LegacyActionMappingError(f'{field} must be JSON text or a decoded value')
    try:
        return json.loads(value)
    except (TypeError, ValueError) as exc:
        raise LegacyActionMappingError(f'{field} contains malformed JSON') from exc


def _timestamp(value: Any, *, field: str) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError as exc:
            raise LegacyActionMappingError(f'{field} is not a valid timestamp') from exc
    raise LegacyActionMappingError(f'{field} must be a timestamp')


def _iso_timestamp(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def convert_legacy_action(row: Mapping[str, Any]) -> dict[str, Any]:
    """Convert one legacy row to canonical columns without enabling execution.

    The original source values, including the complete historical audit log,
    are retained under ``action_data.legacy_mvp_action``. Invalid records raise
    before the caller can persist a partial result.
    """
    if not isinstance(row, Mapping):
        raise LegacyActionMappingError('legacy action must be a mapping')
    legacy_id = row.get('id')
    user_id = row.get('user_id')
    if isinstance(legacy_id, bool) or not isinstance(legacy_id, int) or legacy_id < 1:
        raise LegacyActionMappingError('legacy action id must be a positive integer')
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id < 1:
        raise LegacyActionMappingError('legacy action owner must be a positive integer')

    raw_status = row.get('status')
    if not isinstance(raw_status, str) or raw_status.lower() not in _STATUS_MAP:
        raise LegacyActionMappingError('legacy action status is not recognized')
    canonical_status = _STATUS_MAP[raw_status.lower()]
    proposed = _json_value(
        row.get('proposed_content'), field='proposed_content', fallback={},
    )
    approved = _json_value(
        row.get('approved_content'), field='approved_content', fallback=None,
    )
    audit_log = _json_value(row.get('audit_log'), field='audit_log', fallback=[])
    raw_outcomes = row.get('outcomes', [])
    raw_permission_policies = row.get('permission_policies', [])
    if not isinstance(proposed, dict) or (approved is not None and not isinstance(approved, dict)):
        raise LegacyActionMappingError('legacy action content must be JSON objects')
    if not isinstance(audit_log, list):
        raise LegacyActionMappingError('legacy action audit_log must be a JSON array')
    if not isinstance(raw_outcomes, list):
        raise LegacyActionMappingError('legacy action outcomes must be an array')
    if not isinstance(raw_permission_policies, list):
        raise LegacyActionMappingError('legacy permission policies must be an array')

    outcomes = []
    for outcome in raw_outcomes:
        if not isinstance(outcome, Mapping):
            raise LegacyActionMappingError('legacy action outcome must be an object')
        outcome_id = outcome.get('id')
        if isinstance(outcome_id, bool) or not isinstance(outcome_id, int) or outcome_id < 1:
            raise LegacyActionMappingError('legacy outcome id must be a positive integer')
        outcome_action_id = outcome.get('action_id')
        outcome_user_id = outcome.get('user_id')
        if (
            isinstance(outcome_action_id, bool)
            or not isinstance(outcome_action_id, int)
            or outcome_action_id != legacy_id
            or isinstance(outcome_user_id, bool)
            or not isinstance(outcome_user_id, int)
            or outcome_user_id != user_id
        ):
            raise LegacyActionMappingError('legacy outcome owner or action does not match')
        outcome_venture_id = outcome.get('venture_id')
        if outcome_venture_id is not None and (
            isinstance(outcome_venture_id, bool)
            or not isinstance(outcome_venture_id, int)
            or outcome_venture_id < 1
        ):
            raise LegacyActionMappingError('legacy outcome venture id is invalid')
        if outcome_venture_id != row.get('venture_id'):
            raise LegacyActionMappingError('legacy outcome venture does not match its action')
        outcome_status = outcome.get('outcome_status')
        if not isinstance(outcome_status, str) or not outcome_status.strip():
            raise LegacyActionMappingError('legacy outcome status is required')
        outcomes.append({
            'legacy_outcome_id': outcome_id,
            'action_id': legacy_id,
            'user_id': user_id,
            'venture_id': outcome.get('venture_id'),
            'outcome_status': outcome_status,
            'outcome_summary': outcome.get('outcome_summary'),
            'next_follow_up_at': _iso_timestamp(_timestamp(
                outcome.get('next_follow_up_at'), field='outcome.next_follow_up_at',
            )),
            'next_recommended_action_type': outcome.get('next_recommended_action_type'),
            'created_at': _iso_timestamp(_timestamp(
                outcome.get('created_at'), field='outcome.created_at',
            )),
            'updated_at': _iso_timestamp(_timestamp(
                outcome.get('updated_at'), field='outcome.updated_at',
            )),
        })

    permission_policies = []
    for policy in raw_permission_policies:
        if not isinstance(policy, Mapping):
            raise LegacyActionMappingError('legacy permission policy must be an object')
        policy_id = policy.get('id')
        policy_action_id = policy.get('action_id')
        policy_user_id = policy.get('user_id')
        if isinstance(policy_id, bool) or not isinstance(policy_id, int) or policy_id < 1:
            raise LegacyActionMappingError('legacy permission policy id must be a positive integer')
        if (
            isinstance(policy_action_id, bool)
            or not isinstance(policy_action_id, int)
            or policy_action_id != legacy_id
            or isinstance(policy_user_id, bool)
            or not isinstance(policy_user_id, int)
            or policy_user_id != user_id
        ):
            raise LegacyActionMappingError('legacy permission policy owner or action does not match')
        permission_scope = policy.get('permission_scope')
        execution_mode = policy.get('execution_mode')
        if not isinstance(permission_scope, str) or not isinstance(execution_mode, str):
            raise LegacyActionMappingError('legacy permission policy scope and mode must be strings')
        requires_external_effect = policy.get('requires_external_effect')
        requires_explicit_approval = policy.get('requires_explicit_approval')
        if type(requires_external_effect) is not bool or type(requires_explicit_approval) is not bool:
            raise LegacyActionMappingError('legacy permission policy flags must be booleans')
        allowed_operations = _json_value(
            policy.get('allowed_operations_json'),
            field='permission_policy.allowed_operations',
            fallback=[],
        )
        if not isinstance(allowed_operations, list):
            raise LegacyActionMappingError('legacy permission policy operations must be an array')
        permission_policies.append({
            'legacy_permission_policy_id': policy_id,
            'action_id': legacy_id,
            'user_id': user_id,
            'permission_scope': permission_scope,
            'execution_mode': execution_mode,
            'requires_external_effect': requires_external_effect,
            'requires_explicit_approval': requires_explicit_approval,
            'allowed_operations': allowed_operations,
            'created_at': _iso_timestamp(_timestamp(
                policy.get('created_at'), field='permission_policy.created_at',
            )),
            'updated_at': _iso_timestamp(_timestamp(
                policy.get('updated_at'), field='permission_policy.updated_at',
            )),
            'record_type': 'historical_source_snapshot_not_active_authorization',
        })

    raw_type = row.get('action_type')
    if not isinstance(raw_type, str) or not raw_type.strip():
        raise LegacyActionMappingError('legacy action type is required')
    safe_type = re.sub(r'[^A-Z0-9_]+', '_', raw_type.upper()).strip('_')[:60] or 'UNKNOWN'

    legacy_record = {
        'legacy_id': legacy_id,
        'venture_id': row.get('venture_id'),
        'status': raw_status,
        'action_type': raw_type,
        'description': row.get('description'),
        'proposed_content': proposed,
        'approved_content': approved,
        'approval_required': row.get('approval_required'),
        'external_platform': row.get('external_platform'),
        'external_account_id': row.get('external_account_id'),
        'estimated_cost': row.get('estimated_cost'),
        'actual_cost': row.get('actual_cost'),
        'error_message': row.get('error_message'),
        'audit_log': audit_log,
        'created_at': _iso_timestamp(_timestamp(row.get('created_at'), field='created_at')),
        'proposed_at': _iso_timestamp(_timestamp(row.get('proposed_at'), field='proposed_at')),
        'approved_at': _iso_timestamp(_timestamp(row.get('approved_at'), field='approved_at')),
        'executed_at': _iso_timestamp(_timestamp(row.get('executed_at'), field='executed_at')),
        'updated_at': _iso_timestamp(_timestamp(row.get('updated_at'), field='updated_at')),
        'outcomes': outcomes,
        'permission_policies': permission_policies,
    }
    action_data = {
        'mvp_venture_id': row.get('venture_id'),
        'legacy_mvp_action': legacy_record,
        'founder_review_content': approved if approved is not None else proposed,
    }
    result_data = None
    failure_reason = None
    rejection_reason = None
    execution_is_mock = canonical_status == 'EXECUTED'
    if raw_status.lower() == 'executing':
        result_data = {
            'requires_manual_resolution': True,
            'delivery_status': 'AMBIGUOUS',
            'legacy_execution_state': 'executing',
        }
        failure_reason = 'Legacy action was executing during migration; resolve manually before retrying.'
    elif raw_status.lower() == 'failed':
        failure_reason = row.get('error_message') or 'Legacy action had failed before migration.'
    elif raw_status.lower() == 'rejected':
        rejection_reason = row.get('error_message')

    return {
        'user_id': user_id,
        'action_type': f'LEGACY_MVP_{safe_type}',
        'title': row.get('title') or f'Historical action {legacy_id}',
        'source': 'legacy_mvp_migration',
        'external_platform': row.get('external_platform'),
        'external_account_id': (
            str(row['external_account_id'])
            if row.get('external_account_id') is not None else None
        ),
        'approval_status': canonical_status,
        'proposed_at': _timestamp(
            legacy_record['proposed_at'] or legacy_record['created_at'],
            field='proposed_at',
        ),
        'approved_at': _timestamp(legacy_record['approved_at'], field='approved_at'),
        'executed_at': _timestamp(legacy_record['executed_at'], field='executed_at'),
        'execution_is_mock': execution_is_mock,
        'result_data': result_data,
        'failure_reason': failure_reason,
        'rejection_reason': rejection_reason,
        'cost_credits': 0,
        'action_data': action_data,
        'outcome_data': {'legacy_mvp_outcomes': outcomes} if outcomes else None,
        'outcome_summary': outcomes[-1]['outcome_summary'] if outcomes else None,
        'outcome_recorded_at': _timestamp(
            outcomes[-1]['updated_at'] or outcomes[-1]['created_at'],
            field='outcome.updated_at',
        ) if outcomes else None,
        'rationale': row.get('description') or '',
        'audit_trail': audit_log,
    }


def _legacy_fingerprint(
    row: LegacyUserAction, *, outcomes=None, permission_policies=None,
) -> str:
    encoded = json.dumps(
        _legacy_source_mapping(
            row, outcomes=outcomes, permission_policies=permission_policies,
        ),
        sort_keys=True,
        separators=(',', ':'),
        default=str,
    )
    return hashlib.sha256(encoded.encode('utf-8')).hexdigest()


def _legacy_source_mapping(
    row: LegacyUserAction, *, outcomes=None, permission_policies=None,
) -> dict[str, Any]:
    """Read raw persisted JSON so malformed data cannot hide behind model fallbacks."""
    source = {
        key: getattr(row, key)
        for key in (
            'id', 'user_id', 'venture_id', 'action_type', 'status', 'title',
            'description', 'proposed_content', 'approved_content',
            'approval_required', 'external_platform', 'external_account_id',
            'estimated_cost', 'actual_cost', 'audit_log', 'error_message',
            'created_at', 'proposed_at', 'approved_at', 'executed_at', 'updated_at',
        )
    }
    source['outcomes'] = outcomes if outcomes is not None else []
    source['permission_policies'] = (
        permission_policies if permission_policies is not None else []
    )
    return source


def _load_legacy_children(
    action_ids: list[int], *, lock: bool = False,
) -> tuple[dict[int, list[dict[str, Any]]], dict[int, list[dict[str, Any]]]]:
    outcomes_by_action: dict[int, list[dict[str, Any]]] = {}
    policies_by_action: dict[int, list[dict[str, Any]]] = {}
    if not action_ids:
        return outcomes_by_action, policies_by_action

    outcomes_query = (
        LegacyActionOutcome.query
        .filter(LegacyActionOutcome.action_id.in_(action_ids))
        .order_by(
            LegacyActionOutcome.action_id,
            LegacyActionOutcome.created_at,
            LegacyActionOutcome.id,
        )
    )
    if lock:
        outcomes_query = outcomes_query.with_for_update()
    for outcome in outcomes_query.all():
        outcomes_by_action.setdefault(outcome.action_id, []).append({
            key: getattr(outcome, key)
            for key in (
                'id', 'action_id', 'user_id', 'venture_id', 'outcome_status',
                'outcome_summary', 'next_follow_up_at',
                'next_recommended_action_type', 'created_at', 'updated_at',
            )
        })

    policies_query = (
        LegacyActionPermissionPolicy.query
        .filter(LegacyActionPermissionPolicy.action_id.in_(action_ids))
        .order_by(
            LegacyActionPermissionPolicy.action_id,
            LegacyActionPermissionPolicy.created_at,
            LegacyActionPermissionPolicy.id,
        )
    )
    if lock:
        policies_query = policies_query.with_for_update()
    for policy in policies_query.all():
        policies_by_action.setdefault(policy.action_id, []).append({
            key: getattr(policy, key)
            for key in (
                'id', 'action_id', 'user_id', 'permission_scope',
                'execution_mode', 'requires_external_effect',
                'requires_explicit_approval', 'allowed_operations_json',
                'created_at', 'updated_at',
            )
        })
    return outcomes_by_action, policies_by_action


def backfill_legacy_actions(*, apply: bool = False, limit: int = 100) -> dict[str, Any]:
    """Convert one bounded, restartable batch; dry-run is the default.

    A batch is validated completely before any writes. Canonical rows and their
    unique provenance rows commit together, so a crash cannot leave an
    unmapped duplicate eligible for a later retry.
    """
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError('limit must be an integer from 1 through 1000')

    already_mapped = select(LegacyActionMigrationMap.legacy_action_id).scalar_subquery()
    rows = (
        LegacyUserAction.query
        .filter(~LegacyUserAction.id.in_(already_mapped))
        .order_by(LegacyUserAction.id.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
        .all()
    )
    outcomes_by_action, policies_by_action = _load_legacy_children(
        [row.id for row in rows], lock=True,
    )
    converted_rows = []
    errors = []
    for row in rows:
        try:
            source = _legacy_source_mapping(
                row,
                outcomes=outcomes_by_action.get(row.id, []),
                permission_policies=policies_by_action.get(row.id, []),
            )
            converted_rows.append((row, source, convert_legacy_action(source)))
        except LegacyActionMappingError as exc:
            errors.append({
                'legacy_action_id': row.id,
                'error_code': exc.args[0] if exc.args else 'invalid legacy action',
            })

    if errors:
        db.session.rollback()
        return {
            'scanned': len(rows),
            'eligible': 0,
            'migrated': 0,
            'errors': errors,
        }
    if not apply:
        db.session.rollback()
        return {
            'scanned': len(rows),
            'eligible': len(converted_rows),
            'migrated': 0,
            'errors': [],
        }

    now = datetime.utcnow()
    try:
        for source_row, source, converted in converted_rows:
            converted['content_hash'] = CanonicalUserAction.compute_content_hash(
                converted['action_type'], converted['action_data'],
            )
            converted['audit_trail'] = [
                *converted['audit_trail'],
                {
                    'event': 'MIGRATED_FROM_LEGACY_MVP',
                    'at': now.isoformat(),
                    'by': 'migration',
                    'data': {'legacy_action_id': source_row.id},
                },
            ]
            canonical = CanonicalUserAction(**converted)
            db.session.add(canonical)
            db.session.flush()
            db.session.add(LegacyActionMigrationMap(
                legacy_action_id=source_row.id,
                canonical_action_id=canonical.id,
                user_id=source_row.user_id,
                legacy_fingerprint=_legacy_fingerprint(
                    source_row,
                    outcomes=source['outcomes'],
                    permission_policies=source['permission_policies'],
                ),
            ))
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        'scanned': len(rows),
        'eligible': len(converted_rows),
        'migrated': len(converted_rows),
        'errors': [],
    }


_OPEN_LEGACY_STATUSES = frozenset({'proposed', 'edited', 'approved', 'executing'})


def reconcile_migrated_legacy_actions(*, apply: bool = False, limit: int = 100) -> dict[str, Any]:
    """Reconcile post-backfill legacy outcomes/policies into mapped canonical actions.

    Idempotent and owner-scoped: compares the persisted ``legacy_fingerprint``
    against the current legacy action + outcomes + permission policies and
    updates canonical history/provenance without deleting or rewriting legacy rows.
    """
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError('limit must be an integer from 1 through 1000')

    mapped_rows = (
        db.session.query(LegacyActionMigrationMap, LegacyUserAction, CanonicalUserAction)
        .join(
            LegacyUserAction,
            LegacyUserAction.id == LegacyActionMigrationMap.legacy_action_id,
        )
        .join(
            CanonicalUserAction,
            CanonicalUserAction.id == LegacyActionMigrationMap.canonical_action_id,
        )
        .order_by(LegacyActionMigrationMap.legacy_action_id.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
        .all()
    )
    outcomes_by_action, policies_by_action = _load_legacy_children(
        [legacy_row.id for _, legacy_row, _ in mapped_rows], lock=True,
    )

    to_reconcile = []
    errors = []
    for mapping, legacy_row, canonical_row in mapped_rows:
        if (
            mapping.user_id != legacy_row.user_id
            or canonical_row.user_id != legacy_row.user_id
        ):
            errors.append({
                'legacy_action_id': legacy_row.id,
                'error_code': 'legacy migration ownership mismatch',
            })
            continue
        row_outcomes = outcomes_by_action.get(legacy_row.id, [])
        row_policies = policies_by_action.get(legacy_row.id, [])
        current_fp = _legacy_fingerprint(
            legacy_row,
            outcomes=row_outcomes,
            permission_policies=row_policies,
        )
        if current_fp == mapping.legacy_fingerprint:
            continue
        try:
            source = _legacy_source_mapping(
                legacy_row,
                outcomes=row_outcomes,
                permission_policies=row_policies,
            )
            converted = convert_legacy_action(source)
            to_reconcile.append((mapping, legacy_row, canonical_row, converted, current_fp))
        except LegacyActionMappingError as exc:
            errors.append({
                'legacy_action_id': legacy_row.id,
                'error_code': exc.args[0] if exc.args else 'invalid legacy action',
            })

    if errors:
        db.session.rollback()
        return {
            'scanned': len(mapped_rows),
            'stale': 0,
            'reconciled': 0,
            'errors': errors,
        }
    if not apply:
        db.session.rollback()
        return {
            'scanned': len(mapped_rows),
            'stale': len(to_reconcile),
            'reconciled': 0,
            'errors': [],
        }

    now = datetime.utcnow()
    try:
        for mapping, legacy_row, canonical_row, converted, current_fp in to_reconcile:
            action_data = dict(canonical_row.action_data or {})
            action_data['legacy_mvp_action'] = converted['action_data']['legacy_mvp_action']
            canonical_row.action_data = action_data

            if converted['outcome_data']:
                outcome_data = dict(canonical_row.outcome_data or {})
                outcome_data['legacy_mvp_outcomes'] = (
                    converted['outcome_data']['legacy_mvp_outcomes']
                )
                canonical_row.outcome_data = outcome_data
                canonical_row.outcome_summary = converted['outcome_summary']
                canonical_row.outcome_recorded_at = converted['outcome_recorded_at']

            audit_trail = list(canonical_row.audit_trail or [])
            audit_trail.append({
                'event': 'RECONCILED_FROM_LEGACY_MVP',
                'at': now.isoformat(),
                'by': 'migration',
                'data': {'legacy_action_id': legacy_row.id},
            })
            canonical_row.audit_trail = audit_trail
            mapping.legacy_fingerprint = current_fp
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        'scanned': len(mapped_rows),
        'stale': len(to_reconcile),
        'reconciled': len(to_reconcile),
        'errors': [],
    }


def assess_legacy_action_migration_gates() -> dict[str, Any]:
    """Evaluate Gate 1 (outcome visibility/reconciliation) and Gate 2 (open-action policy parity)."""
    legacy_rows = LegacyUserAction.query.order_by(LegacyUserAction.id.asc()).all()
    if not legacy_rows:
        return {
            'total_legacy_actions': 0,
            'unmigrated_actions': 0,
            'stale_migrated_actions': 0,
            'open_legacy_actions': 0,
            'open_actions_without_equivalent_policy': 0,
            'gates_satisfied': True,
        }

    action_ids = [row.id for row in legacy_rows]
    outcomes_by_action, policies_by_action = _load_legacy_children(action_ids, lock=False)
    mappings_by_legacy_id = {
        mapping.legacy_action_id: mapping
        for mapping in LegacyActionMigrationMap.query.filter(
            LegacyActionMigrationMap.legacy_action_id.in_(action_ids)
        ).all()
    }
    canonical_ids = [m.canonical_action_id for m in mappings_by_legacy_id.values()]
    canonical_by_id = (
        {
            row.id: row
            for row in CanonicalUserAction.query.filter(
                CanonicalUserAction.id.in_(canonical_ids)
            ).all()
        }
        if canonical_ids else {}
    )

    unmigrated_actions = 0
    stale_migrated_actions = 0
    open_legacy_actions = 0
    open_actions_without_equivalent_policy = 0

    for row in legacy_rows:
        is_open = str(row.status or '').lower() in _OPEN_LEGACY_STATUSES
        if is_open:
            open_legacy_actions += 1

        mapping = mappings_by_legacy_id.get(row.id)
        if mapping is None:
            unmigrated_actions += 1
            if is_open:
                open_actions_without_equivalent_policy += 1
            continue

        row_outcomes = outcomes_by_action.get(row.id, [])
        row_policies = policies_by_action.get(row.id, [])
        current_fp = _legacy_fingerprint(
            row, outcomes=row_outcomes, permission_policies=row_policies,
        )
        if current_fp != mapping.legacy_fingerprint:
            stale_migrated_actions += 1

        if is_open:
            canonical = canonical_by_id.get(mapping.canonical_action_id)
            legacy_snapshot = (
                (canonical.action_data or {}).get('legacy_mvp_action')
                if canonical is not None else None
            )
            snapshot_policies = (
                legacy_snapshot.get('permission_policies', [])
                if isinstance(legacy_snapshot, dict) else []
            )
            if (
                canonical is None
                or canonical.user_id != row.user_id
                or canonical.approval_status not in {'PROPOSED', 'APPROVED', 'FAILED'}
                or len(snapshot_policies) != len(row_policies)
            ):
                open_actions_without_equivalent_policy += 1

    return {
        'total_legacy_actions': len(legacy_rows),
        'unmigrated_actions': unmigrated_actions,
        'stale_migrated_actions': stale_migrated_actions,
        'open_legacy_actions': open_legacy_actions,
        'open_actions_without_equivalent_policy': open_actions_without_equivalent_policy,
        'gates_satisfied': (
            unmigrated_actions == 0
            and stale_migrated_actions == 0
            and open_actions_without_equivalent_policy == 0
        ),
    }
