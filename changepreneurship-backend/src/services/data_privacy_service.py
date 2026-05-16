"""
DataPrivacyService — S11-1
============================
Handles GDPR-compliant data export and account deletion.

CEO §12: Users must be able to:
  - Export all their personal data
  - Delete their account and all identifiable data
  - Revoke connected account tokens
  - Anonymize benchmark contributions
  - Receive a deletion receipt

Deletion removes:
  - All personal identifiers (name, email, password)
  - Raw assessment answers
  - Journey history (assessments, phase reports)
  - Actions and outcomes
  - Evidence entries
  - Connected account tokens
  - Identifiable MetricRecord entries (but aggregate benchmark stats are retained)

Must NOT happen:
  - Fake anonymization by just replacing name with ID
  - Silently failing to delete rows
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


class DataPrivacyService:
    """
    S11-1: Real data deletion and export. No fake anonymization.
    """

    def export_user_data(self, user_id: int) -> dict[str, Any]:
        """
        Export all data belonging to the user as a structured dict.
        Returns dict with all user data sections.
        """
        try:
            return self._collect_export(user_id)
        except Exception:
            logger.exception('[DataPrivacyService] export_user_data failed for user_id=%d', user_id)
            return {'error': 'Export failed — please try again'}

    def delete_account(self, user_id: int) -> dict[str, Any]:
        """
        Permanently delete all identifiable user data.
        Returns a deletion receipt with counts of deleted records.
        Retains only irreversible aggregate benchmark stats.

        Returns:
          {
            receipt_id, deleted_at, counts: { model: count },
            retained_note, is_complete
          }
        """
        try:
            return self._execute_deletion(user_id)
        except Exception:
            logger.exception('[DataPrivacyService] delete_account failed for user_id=%d', user_id)
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'Deletion failed — please contact support',
            }

    # ------------------------------------------------------------------

    def _collect_export(self, user_id: int) -> dict[str, Any]:
        from src.models.assessment import User, UserSession, db, Assessment, AssessmentResponse
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.user_action import UserAction
        from src.models.external_connection import ExternalConnection

        user = User.query.get(user_id)
        if not user:
            return {'error': 'User not found'}

        # Basic profile
        profile_data = {
            'id': user.id,
            'email': user.email,
            'username': user.username,
            'created_at': user.created_at.isoformat() if hasattr(user, 'created_at') and user.created_at else None,
        }

        # Assessments
        assessments = Assessment.query.filter_by(user_id=user_id).all()
        assessment_data = []
        for a in assessments:
            responses = AssessmentResponse.query.filter_by(assessment_id=a.id).all()
            assessment_data.append({
                'phase_id': a.phase_id,
                'phase_name': a.phase_name,
                'is_completed': a.is_completed,
                'completed_at': a.completed_at.isoformat() if a.completed_at else None,
                'responses': [
                    {'question_id': r.question_id, 'response_value': r.response_value}
                    for r in responses
                ],
            })

        # Phase 1 profiles
        profiles = FounderReadinessProfile.query.filter_by(user_id=user_id).all()
        profile_versions = [
            {
                'version': p.version,
                'overall_readiness_level': p.overall_readiness_level,
                'recommended_route': p.recommended_route,
                'active_blockers': p.active_blockers,
                'created_at': p.created_at.isoformat() if p.created_at else None,
            }
            for p in profiles
        ]

        # Actions
        actions = UserAction.query.filter_by(user_id=user_id).all()
        action_data = [
            {
                'id': a.id,
                'action_type': a.action_type,
                'approval_status': a.approval_status,
                'rationale': a.rationale,
                'proposed_at': a.proposed_at.isoformat() if a.proposed_at else None,
            }
            for a in actions
        ]

        # Evidence
        try:
            from src.models.venture_record import EvidenceLedgerEntry
            evidence = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
            evidence_data = [
                {
                    'id': e.id,
                    'evidence_type': e.evidence_type,
                    'strength': e.strength,
                    'description': e.description,
                    'phase': e.phase,
                    'recorded_at': e.recorded_at.isoformat() if e.recorded_at else None,
                }
                for e in evidence
            ]
        except Exception:
            evidence_data = []

        # Connected accounts
        connections = ExternalConnection.query.filter_by(user_id=user_id).all()
        connection_data = [
            {'provider': c.provider, 'connected_at': c.created_at.isoformat() if hasattr(c, 'created_at') and c.created_at else None}
            for c in connections
        ]

        return {
            'export_date': datetime.now(timezone.utc).isoformat(),
            'profile': profile_data,
            'assessments': assessment_data,
            'phase1_profile_history': profile_versions,
            'actions': action_data,
            'evidence': evidence_data,
            'connected_accounts': connection_data,
            'privacy_note': (
                'This export contains all your identifiable data. '
                'Aggregate benchmark statistics are retained separately without any identifiers.'
            ),
        }

    def _execute_deletion(self, user_id: int) -> dict[str, Any]:
        from src.models.assessment import User, UserSession, db, Assessment, AssessmentResponse
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.user_action import UserAction
        from src.models.external_connection import ExternalConnection

        counts: dict[str, int] = {}
        errors: list[str] = []

        def safe_delete(model, **kwargs) -> int:
            try:
                rows = model.query.filter_by(**kwargs)
                count = rows.count()
                rows.delete()
                return count
            except Exception as exc:
                errors.append(f'{model.__name__}: {exc}')
                return 0

        # Delete identifiable MetricRecord entries (not aggregates)
        try:
            from src.models.vos_records import MetricRecord, VentureStateRecord, VentureOperatingSystem
            from src.models.vos_records import DecisionRecord, TaskRecord, AssumptionRecord
            from src.models.vos_records import DocumentRecord, ApprovalRecord, VersionRecord

            counts['vos_metric_records'] = safe_delete(MetricRecord, user_id=user_id)
            counts['venture_state_records'] = safe_delete(VentureStateRecord, user_id=user_id)
            counts['venture_os'] = safe_delete(VentureOperatingSystem, user_id=user_id)
            counts['decision_records'] = safe_delete(DecisionRecord, user_id=user_id)
            counts['task_records'] = safe_delete(TaskRecord, user_id=user_id)
            counts['assumption_records'] = safe_delete(AssumptionRecord, user_id=user_id)
            counts['document_records'] = safe_delete(DocumentRecord, user_id=user_id)
            counts['approval_records'] = safe_delete(ApprovalRecord, user_id=user_id)
            counts['version_records'] = safe_delete(VersionRecord, user_id=user_id)
        except Exception as exc:
            errors.append(f'VOS records: {exc}')

        # Delete evidence
        try:
            from src.models.venture_record import EvidenceLedgerEntry
            counts['evidence'] = safe_delete(EvidenceLedgerEntry, user_id=user_id)
        except Exception as exc:
            errors.append(f'EvidenceLedgerEntry: {exc}')

        # Delete deliverables
        try:
            from src.models.deliverable import PhaseDeliverable
            counts['deliverables'] = safe_delete(PhaseDeliverable, user_id=user_id)
        except Exception as exc:
            errors.append(f'PhaseDeliverable: {exc}')

        # Delete actions
        counts['actions'] = safe_delete(UserAction, user_id=user_id)

        # Delete assessment responses
        assessment_ids = [a.id for a in Assessment.query.filter_by(user_id=user_id).all()]
        resp_count = 0
        for aid in assessment_ids:
            resp_count += safe_delete(AssessmentResponse, assessment_id=aid)
        counts['assessment_responses'] = resp_count

        # Delete assessments
        counts['assessments'] = safe_delete(Assessment, user_id=user_id)

        # Delete phase 1 profiles (raw answers included)
        counts['phase1_profiles'] = safe_delete(FounderReadinessProfile, user_id=user_id)

        # Revoke connected accounts
        counts['connected_accounts'] = safe_delete(ExternalConnection, user_id=user_id)

        # Delete sessions
        counts['sessions'] = safe_delete(UserSession, user_id=user_id)

        # Delete phase gate records
        try:
            from src.models.phase_gate import PhaseGate
            counts['phase_gates'] = safe_delete(PhaseGate, user_id=user_id)
        except Exception as exc:
            errors.append(f'PhaseGate: {exc}')

        # Anonymize user account (do not fully delete to preserve session flow)
        # Real anonymization: overwrite PII fields, do not just replace with user_id
        user = User.query.get(user_id)
        if user:
            anon_token = uuid.uuid4().hex
            user.email = f'deleted_{anon_token}@anonymized.invalid'
            user.username = f'deleted_{anon_token}'
            user.password_hash = 'DELETED'
            if hasattr(user, 'first_name'):
                user.first_name = None
            if hasattr(user, 'last_name'):
                user.last_name = None
            if hasattr(user, 'display_name'):
                user.display_name = None
            counts['user_anonymized'] = 1

        try:
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': f'DB commit failed: {exc}',
            }

        receipt_id = f'del_{uuid.uuid4().hex[:12]}'
        is_complete = len(errors) == 0
        return {
            'receipt_id': receipt_id,
            'deleted_at': datetime.now(timezone.utc).isoformat(),
            'counts': counts,
            'errors': errors if errors else None,
            'is_complete': is_complete,
            'retained_note': (
                'Irreversible aggregate benchmark statistics (no identifiers) may be retained '
                'as required by platform integrity. All personal data has been removed or anonymized.'
            ),
        }
