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
from src.models.mvp_logic import ActionOutcome as LegacyActionOutcome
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
    if not isinstance(proposed, dict) or (approved is not None and not isinstance(approved, dict)):
        raise LegacyActionMappingError('legacy action content must be JSON objects')
    if not isinstance(audit_log, list):
        raise LegacyActionMappingError('legacy action audit_log must be a JSON array')
    if not isinstance(raw_outcomes, list):
        raise LegacyActionMappingError('legacy action outcomes must be an array')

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


def _legacy_fingerprint(row: LegacyUserAction, *, outcomes=None) -> str:
    encoded = json.dumps(
        _legacy_source_mapping(row, outcomes=outcomes),
        sort_keys=True,
        separators=(',', ':'),
        default=str,
    )
    return hashlib.sha256(encoded.encode('utf-8')).hexdigest()


def _legacy_source_mapping(row: LegacyUserAction, *, outcomes=None) -> dict[str, Any]:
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
    return source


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
    outcomes_by_action = {}
    if rows:
        legacy_outcomes = (
            LegacyActionOutcome.query
            .filter(LegacyActionOutcome.action_id.in_([row.id for row in rows]))
            .order_by(
                LegacyActionOutcome.action_id,
                LegacyActionOutcome.created_at,
                LegacyActionOutcome.id,
            )
            .all()
        )
        for outcome in legacy_outcomes:
            outcomes_by_action.setdefault(outcome.action_id, []).append({
                key: getattr(outcome, key)
                for key in (
                    'id', 'action_id', 'user_id', 'venture_id', 'outcome_status',
                    'outcome_summary', 'next_follow_up_at',
                    'next_recommended_action_type', 'created_at', 'updated_at',
                )
            })
    converted_rows = []
    errors = []
    for row in rows:
        try:
            source = _legacy_source_mapping(
                row,
                outcomes=outcomes_by_action.get(row.id, []),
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
