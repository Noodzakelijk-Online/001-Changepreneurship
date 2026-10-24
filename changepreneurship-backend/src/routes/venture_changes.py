"""
Venture Changes API — P3-2
===========================
GET /api/v1/venture/changes

Backend "what changed" feed built from canonical event records.
"""
import logging
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import and_, or_

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.pagination import page_args, paginate_query

logger = logging.getLogger(__name__)

venture_changes_bp = Blueprint('venture_changes', __name__)

# How many change items to return by default
_DEFAULT_LIMIT = 20
_MAX_LIMIT = 50

# Look back this many days by default
_DEFAULT_DAYS_BACK = 30


@venture_changes_bp.route('/venture/changes', methods=['GET'])
@limiter.limit('300 per hour')
def get_venture_changes():
    """
    P3-2: Backend "what changed" feed.

    Returns recent canonical change events ordered by created_at desc.

    Query params:
      limit  — max items (default 20, max 50)
      days   — look-back window in days (default 30)

    Change sources:
      - EvidenceLedgerEntry (new evidence added)
      - UserAction (outcome recorded, action executed)
      - BlockerEvent (blocker activated/resolved)
      - AssumptionRecord from vos_records (tested/validated)
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        limit = min(int(request.args.get('limit', _DEFAULT_LIMIT)), _MAX_LIMIT)
    except (ValueError, TypeError):
        limit = _DEFAULT_LIMIT

    try:
        days_back = min(int(request.args.get('days', _DEFAULT_DAYS_BACK)), 365)
    except (ValueError, TypeError):
        days_back = _DEFAULT_DAYS_BACK

    since = datetime.utcnow() - timedelta(days=days_back)

    changes = _collect_changes(user.id, since=since, limit=limit)

    return jsonify({
        'changes': changes,
        'count': len(changes),
        'since': since.isoformat(),
        'computed_at': datetime.utcnow().isoformat(),
    }), 200


@venture_changes_bp.route('/venture/session-diff', methods=['GET'])
@limiter.limit('120 per hour')
def get_session_diff():
    """Return audited action events since the user's preceding login session."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    from src.models.assessment import UserSession
    from src.services.audit_log_service import AuditLogService

    current_started_at = getattr(session, 'created_at', None) or getattr(user, 'last_login', None)
    if current_started_at is None:
        return jsonify({
            'has_previous_session': False,
            'changes': [],
            'count': 0,
            'since': None,
        }), 200

    previous_session = (
        UserSession.query
        .filter(
            UserSession.user_id == user.id,
            UserSession.id != session.id,
            or_(
                UserSession.created_at < current_started_at,
                and_(
                    UserSession.created_at == current_started_at,
                    UserSession.id < session.id,
                ),
            ),
        )
        .order_by(UserSession.created_at.desc(), UserSession.id.desc())
        .first()
    )
    if previous_session is None or previous_session.created_at is None:
        return jsonify({
            'has_previous_session': False,
            'changes': [],
            'count': 0,
            'since': None,
        }), 200

    since = previous_session.created_at
    changes = AuditLogService().get_user_action_events_since(user.id, since)
    return jsonify({
        'has_previous_session': True,
        'changes': changes,
        'count': len(changes),
        'since': since.isoformat(),
    }), 200


# ---------------------------------------------------------------------------
# Change collector
# ---------------------------------------------------------------------------

def _collect_changes(user_id: int, since: datetime, limit: int):
    """
    Collect and merge change events from all canonical sources.
    Returns list sorted by created_at desc.
    """
    from src.models.ecosystem import EvidenceLedgerEntry
    from src.models.user_action import UserAction, BlockerEvent
    from src.models.vos_records import AssumptionRecord

    items = []

    # ── Evidence changes ───────────────────────────────────────────
    evidence_entries = (
        EvidenceLedgerEntry.query
        .filter(
            EvidenceLedgerEntry.user_id == user_id,
            EvidenceLedgerEntry.created_at >= since,
        )
        .order_by(EvidenceLedgerEntry.created_at.desc())
        .limit(limit)
        .all()
    )
    for e in evidence_entries:
        items.append({
            'change_type': 'EVIDENCE_ADDED',
            'title': f'New {e.strength} evidence added',
            'summary': (e.description or '')[:200],
            'source_type': 'EvidenceLedgerEntry',
            'source_id': e.id,
            'affected_phase': e.phase,
            'affected_deliverable_id': None,
            'created_at': e.created_at.isoformat() if e.created_at else None,
            'severity': _evidence_severity(e.strength),
            'next_action_hint': _evidence_next_hint(e.strength),
        })

    # ── Action outcomes ────────────────────────────────────────────
    executed_actions = (
        UserAction.query
        .filter(
            UserAction.user_id == user_id,
            UserAction.approval_status.in_(['EXECUTED', 'OUTCOME_RECORDED']),
            UserAction.executed_at >= since,
        )
        .order_by(UserAction.executed_at.desc())
        .limit(limit)
        .all()
    )
    for a in executed_actions:
        items.append({
            'change_type': 'ACTION_EXECUTED',
            'title': f'Action executed: {a.title or a.action_type}',
            'summary': f'Action type {a.action_type} executed via {a.executor_type or "MANUAL"}.',
            'source_type': 'UserAction',
            'source_id': a.id,
            'affected_phase': str(a.phase_id) if a.phase_id else None,
            'affected_deliverable_id': None,
            'created_at': a.executed_at.isoformat() if a.executed_at else None,
            'severity': 'INFO',
            'next_action_hint': 'Record the outcome to advance your venture state.',
        })

    # ── Blocker events ─────────────────────────────────────────────
    blockers = (
        BlockerEvent.query
        .filter(
            BlockerEvent.user_id == user_id,
            BlockerEvent.triggered_at >= since,
        )
        .order_by(BlockerEvent.triggered_at.desc())
        .limit(limit)
        .all()
    )
    for b in blockers:
        resolved = b.resolved_at is not None
        items.append({
            'change_type': 'BLOCKER_RESOLVED' if resolved else 'BLOCKER_ACTIVATED',
            'title': ('Blocker resolved: ' if resolved else 'New blocker: ') + (b.blocker_type or 'Unknown'),
            # BlockerEvent stores the actionable explanation in unlock_condition;
            # there is no `reason` column. Do not stringify trigger_signal JSON:
            # it may contain private implementation details rather than user copy.
            'summary': b.unlock_condition or '',
            'source_type': 'BlockerEvent',
            'source_id': b.id,
            'affected_phase': None,
            'affected_deliverable_id': None,
            'created_at': (b.resolved_at if resolved else b.triggered_at).isoformat() if (b.resolved_at if resolved else b.triggered_at) else None,
            'severity': 'HIGH' if not resolved and (b.severity_level or 0) >= 4 else 'INFO',
            'next_action_hint': (
                'Blocker resolved — check your venture state for updated recommendations.'
                if resolved
                else 'Resolve this blocker before advancing to the next phase.'
            ),
        })

    # ── Assumption record changes ──────────────────────────────────
    assumptions = (
        AssumptionRecord.query
        .filter(
            AssumptionRecord.user_id == user_id,
            AssumptionRecord.updated_at >= since,
            AssumptionRecord.status.in_(['VALIDATED', 'INVALIDATED', 'TESTED']),
        )
        .order_by(AssumptionRecord.updated_at.desc())
        .limit(limit)
        .all()
    )
    for assumption in assumptions:
        items.append({
            'change_type': f'ASSUMPTION_{assumption.status}',
            'title': f'Assumption {assumption.status.lower()}: {(assumption.assumption_text or "")[:80]}',
            'summary': assumption.assumption_text or '',
            'source_type': 'AssumptionRecord',
            'source_id': assumption.id,
            'affected_phase': str(assumption.phase) if assumption.phase else None,
            'affected_deliverable_id': None,
            'created_at': assumption.updated_at.isoformat() if assumption.updated_at else None,
            'severity': 'HIGH' if assumption.status == 'INVALIDATED' else 'INFO',
            'next_action_hint': (
                'An invalidated assumption should trigger venture strategy review.'
                if assumption.status == 'INVALIDATED'
                else 'Record supporting evidence to strengthen this assumption.'
            ),
        })

    # ── Sort by created_at desc, return top N ──────────────────────
    def _sort_key(item):
        ts = item.get('created_at')
        if not ts:
            return ''
        return ts

    items.sort(key=_sort_key, reverse=True)
    return items[:limit]


def _evidence_severity(strength: str) -> str:
    if strength in ('DIRECT', 'BEHAVIORAL'):
        return 'HIGH'
    if strength in ('INDIRECT', 'DESK_RESEARCH', 'AI_RESEARCH'):
        return 'INFO'
    return 'LOW'


def _evidence_next_hint(strength: str) -> str:
    if strength in ('DIRECT', 'BEHAVIORAL'):
        return 'Strong evidence added — review your phase gates for unlock opportunities.'
    if strength == 'BELIEF':
        return 'Belief-level evidence noted — plan outreach to upgrade to DIRECT evidence.'
    return 'Evidence noted — consider linking to a specific phase assumption.'


# P4-2: Public helper so snapshot export can call the change feed
def _build_change_feed(user_id: int, limit: int = 10, days: int = 14):
    """Thin wrapper around _collect_changes for use by other routes (e.g. snapshot export)."""
    since = datetime.utcnow() - timedelta(days=days)
    return _collect_changes(user_id, since=since, limit=limit)


# ---------------------------------------------------------------------------
# TASK-04: Pending Change Impacts
# ---------------------------------------------------------------------------

@venture_changes_bp.route('/venture/pending-impacts', methods=['GET'])
@limiter.limit('120 per hour')
def get_pending_impacts():
    """
    TASK-04: Return unacknowledged change impact records for the current user.
    Impacts are stored as DecisionRecord rows with decision_type='CHANGE_IMPACT'.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    from src.models.vos_records import DecisionRecord
    page, per_page = page_args(request.args, default_per_page=10)
    impacts, pagination = paginate_query(
        DecisionRecord.query
        .filter_by(user_id=user.id, decision_type='CHANGE_IMPACT', status='OPEN')
        .order_by(DecisionRecord.created_at.desc(), DecisionRecord.id.desc()),
        page=page,
        per_page=per_page,
    )
    return jsonify({
        'impacts': [i.to_dict() for i in impacts],
        'count': len(impacts),
        'pagination': pagination,
    }), 200


@venture_changes_bp.route('/venture/impacts/<int:impact_id>/acknowledge', methods=['POST'])
@limiter.limit('120 per hour')
def acknowledge_impact(impact_id):
    """
    TASK-04: Mark a change impact as acknowledged by the user (MADE status).
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    from src.models.vos_records import DecisionRecord
    from src.models.assessment import db
    impact = DecisionRecord.query.filter_by(
        id=impact_id, user_id=user.id, decision_type='CHANGE_IMPACT'
    ).first()
    if not impact:
        return jsonify({'error': 'Impact not found'}), 404

    impact.status = 'MADE'
    impact.decided_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'impact': impact.to_dict()}), 200
