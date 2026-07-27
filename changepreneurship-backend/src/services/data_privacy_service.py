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
import importlib
import pkgutil
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

logger = logging.getLogger(__name__)


class DataPrivacyService:
    """
    S11-1: Real data deletion and export. No fake anonymization.
    """

    _SENSITIVE_EXPORT_COLUMN_NAMES = frozenset({
        'password', 'password_hash', 'token', 'session_token', 'access_token',
        'refresh_token', 'auth_token', 'secret', 'client_secret', 'api_key',
        'credential', 'credentials',
    })
    _SENSITIVE_EXPORT_COLUMN_PREFIXES = ('encrypted_',)
    _REDACTED_COLLABORATION_TABLES = frozenset({'workspace', 'workspace_membership'})
    _ID_CHUNK_SIZE = 500

    @classmethod
    def _is_sensitive_export_column(cls, column_name: str) -> bool:
        normalized = column_name.casefold()
        return (
            normalized in cls._SENSITIVE_EXPORT_COLUMN_NAMES
            or normalized.startswith(cls._SENSITIVE_EXPORT_COLUMN_PREFIXES)
        )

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

    @staticmethod
    def _import_all_models() -> None:
        """Load every mapped model so privacy coverage cannot silently drift."""
        import src.models as models_package

        for module in pkgutil.iter_modules(models_package.__path__):
            importlib.import_module(f'{models_package.__name__}.{module.name}')

    @classmethod
    def _id_chunks(cls, ids):
        """Yield bounded, deterministic primary-key batches for SQL IN clauses."""
        for start in range(0, len(ids), cls._ID_CHUNK_SIZE):
            yield ids[start:start + cls._ID_CHUNK_SIZE]

    @classmethod
    def _owned_model_ids(cls, user_id: int):
        """Return direct user-owned rows and rows reachable through their foreign keys."""
        from src.models.assessment import User, db

        cls._import_all_models()
        models_by_table = {}
        for mapper in db.Model.registry.mappers:
            model = mapper.class_
            if len(mapper.primary_key) == 1:
                models_by_table[mapper.local_table.fullname] = (model, mapper)

        owned_ids = {}
        for model, mapper in models_by_table.values():
            if model is User or 'user_id' not in mapper.local_table.c:
                continue
            primary_key = getattr(model, mapper.primary_key[0].key)
            owned_ids[model] = {
                row[0]
                for row in db.session.query(primary_key)
                .filter(getattr(model, 'user_id') == user_id)
                .all()
            }

        # Workspaces are owned through ``owner_id``, not ``user_id``.  Include
        # every membership beneath an owned workspace: deleting the workspace
        # must not leave collaborators attached to an anonymized account.
        from src.models.workspace import Workspace, WorkspaceMembership

        workspace_ids = {
            row[0]
            for row in db.session.query(Workspace.id)
            .filter(Workspace.owner_id == user_id)
            .all()
        }
        if workspace_ids:
            owned_ids[Workspace] = workspace_ids
            for workspace_chunk in cls._id_chunks(sorted(workspace_ids)):
                membership_ids = {
                    row[0]
                    for row in db.session.query(WorkspaceMembership.id)
                    .filter(WorkspaceMembership.workspace_id.in_(workspace_chunk))
                    .all()
                }
                owned_ids.setdefault(WorkspaceMembership, set()).update(membership_ids)

        # Follow child-only tables such as assessment answers and MVP metrics.
        changed = True
        while changed:
            changed = False
            for child, child_mapper in models_by_table.values():
                child_primary_key = getattr(child, child_mapper.primary_key[0].key)
                for foreign_key in child_mapper.local_table.foreign_keys:
                    parent_entry = models_by_table.get(foreign_key.column.table.fullname)
                    if not parent_entry:
                        continue
                    parent, _ = parent_entry
                    parent_ids = owned_ids.get(parent, set())
                    if not parent_ids:
                        continue
                    child_ids = set()
                    parent_id_list = sorted(parent_ids)
                    for parent_chunk in cls._id_chunks(parent_id_list):
                        child_query = db.session.query(child_primary_key).filter(
                            getattr(child, foreign_key.parent.key).in_(parent_chunk)
                        )
                        # A child can carry both a parent FK and a direct owner.
                        # Require both to match so corrupt or cross-tenant rows
                        # cannot be pulled into another user's export/deletion.
                        if 'user_id' in child_mapper.local_table.c:
                            child_query = child_query.filter(
                                child_mapper.local_table.c.user_id == user_id
                            )
                        child_ids.update(row[0] for row in child_query.all())
                    known_ids = owned_ids.setdefault(child, set())
                    new_ids = child_ids - known_ids
                    if new_ids:
                        known_ids.update(new_ids)
                        changed = True

        return models_by_table, owned_ids

    @staticmethod
    def _serialize_export_value(value: Any) -> Any:
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, bytes):
            return '[binary data omitted]'
        if isinstance(value, list):
            return [DataPrivacyService._serialize_export_value(item) for item in value]
        if isinstance(value, dict):
            return {
                str(key): DataPrivacyService._serialize_export_value(item)
                for key, item in value.items()
            }
        return value

    def _export_resources(self, user_id: int) -> dict[str, list[dict[str, Any]]]:
        """Export every owned record while excluding authentication and provider secrets."""
        _models_by_table, owned_ids = self._owned_model_ids(user_id)
        resources: dict[str, list[dict[str, Any]]] = {}

        for model, ids in sorted(owned_ids.items(), key=lambda item: item[0].__tablename__):
            if not ids or model.__tablename__ in self._REDACTED_COLLABORATION_TABLES:
                continue
            exported_rows = []
            primary_key = model.__mapper__.primary_key[0]
            for id_chunk in self._id_chunks(sorted(ids)):
                rows = model.query.filter(primary_key.in_(id_chunk)).order_by(primary_key.asc()).all()
                for row in rows:
                    record = {}
                    redacted_fields = []
                    for column in model.__table__.columns:
                        if self._is_sensitive_export_column(column.key):
                            redacted_fields.append(column.key)
                            continue
                        record[column.key] = self._serialize_export_value(getattr(row, column.key))
                    if redacted_fields:
                        record['_redacted_fields'] = sorted(redacted_fields)
                    exported_rows.append(record)
            resources[model.__tablename__] = exported_rows

        return resources

    @staticmethod
    def _export_owned_workspaces(user_id: int) -> list[dict[str, Any]]:
        """Export owner workspaces without exposing other members' identities."""
        from src.models.workspace import Workspace, WorkspaceMembership

        workspaces = Workspace.query.filter_by(owner_id=user_id).order_by(Workspace.id.asc()).all()
        return [
            {
                'id': workspace.id,
                'name': workspace.name,
                'created_at': workspace.created_at.isoformat() if workspace.created_at else None,
                'updated_at': workspace.updated_at.isoformat() if workspace.updated_at else None,
                'memberships': [
                    {
                        'role': membership.role,
                        'is_owner': membership.user_id == user_id,
                        'revoked_at': membership.revoked_at.isoformat() if membership.revoked_at else None,
                        'created_at': membership.created_at.isoformat() if membership.created_at else None,
                    }
                    for membership in WorkspaceMembership.query
                    .filter_by(workspace_id=workspace.id)
                    .order_by(WorkspaceMembership.id.asc())
                    .all()
                ],
            }
            for workspace in workspaces
        ]

    @staticmethod
    def _export_member_workspaces(user_id: int) -> list[dict[str, Any]]:
        """Export the caller's non-owner memberships without collaborator identities."""
        from src.models.workspace import Workspace, WorkspaceMembership

        memberships = (
            WorkspaceMembership.query
            .join(Workspace, WorkspaceMembership.workspace_id == Workspace.id)
            .filter(
                WorkspaceMembership.user_id == user_id,
                Workspace.owner_id != user_id,
            )
            .order_by(WorkspaceMembership.id.asc())
            .all()
        )
        return [
            {
                'workspace': {
                    'id': membership.workspace.id,
                    'name': membership.workspace.name,
                    'created_at': membership.workspace.created_at.isoformat() if membership.workspace.created_at else None,
                    'updated_at': membership.workspace.updated_at.isoformat() if membership.workspace.updated_at else None,
                },
                'membership': {
                    'id': membership.id,
                    'role': membership.role,
                    'revoked_at': membership.revoked_at.isoformat() if membership.revoked_at else None,
                    'created_at': membership.created_at.isoformat() if membership.created_at else None,
                    'updated_at': membership.updated_at.isoformat() if membership.updated_at else None,
                },
            }
            for membership in memberships
        ]

    def _collect_export(self, user_id: int) -> dict[str, Any]:
        from src.models.assessment import User, UserSession, db, Assessment, AssessmentResponse
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.user_action import UserAction
        from src.models.external_connection import ExternalConnection

        user = db.session.get(User, user_id)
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
        from src.models.ecosystem import EvidenceLedgerEntry
        evidence_data = [
            evidence.to_dict()
            for evidence in EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        ]

        # Connected accounts
        connections = ExternalConnection.query.filter_by(user_id=user_id).all()
        connection_data = [
            {'provider': c.platform, 'connected_at': c.connected_at.isoformat() if c.connected_at else None}
            for c in connections
        ]

        # Keep the stable sections above for clients while providing the full
        # record set promised by the privacy export contract.
        resources = self._export_resources(user_id)
        workspaces = self._export_owned_workspaces(user_id)
        member_workspaces = self._export_member_workspaces(user_id)

        return {
            'export_date': datetime.now(timezone.utc).isoformat(),
            'profile': profile_data,
            'assessments': assessment_data,
            'phase1_profile_history': profile_versions,
            'actions': action_data,
            'evidence': evidence_data,
            'connected_accounts': connection_data,
            'owned_workspaces': workspaces,
            'member_workspaces': member_workspaces,
            'resources': resources,
            'privacy_note': (
                'This export contains all retained user-owned records, with authentication '
                'and provider-secret fields redacted. '
                'Aggregate benchmark statistics are retained separately without any identifiers.'
            ),
        }

    def _execute_deletion(self, user_id: int) -> dict[str, Any]:
        from src.models.assessment import User, db
        from src.models.subscription import UserSubscription
        from src.models.user_action import UserAction
        from src.models.workspace import Workspace

        counts: dict[str, int] = {}
        errors: list[dict[str, str]] = []

        def deletion_order(models_by_table, owned_ids):
            """Delete dependants before the rows they reference."""
            children_by_parent = {}
            for child, child_mapper in models_by_table.values():
                if not owned_ids.get(child):
                    continue
                for foreign_key in child_mapper.local_table.foreign_keys:
                    parent_entry = models_by_table.get(foreign_key.column.table.fullname)
                    if parent_entry and owned_ids.get(parent_entry[0]):
                        children_by_parent.setdefault(parent_entry[0], set()).add(child)

            ordered, visiting, visited = [], set(), set()

            def visit(model):
                if model in visited or model in visiting:
                    return
                visiting.add(model)
                for child in sorted(children_by_parent.get(model, ()), key=lambda item: item.__tablename__):
                    visit(child)
                visiting.remove(model)
                visited.add(model)
                ordered.append(model)

            for model in sorted(owned_ids, key=lambda item: item.__tablename__):
                if not owned_ids.get(model):
                    continue
                visit(model)
            return ordered

        def safe_delete(model, ids) -> int:
            if not ids:
                return 0
            try:
                primary_key = model.__mapper__.primary_key[0]
                count = 0
                for id_chunk in self._id_chunks(sorted(ids)):
                    rows = model.query.filter(primary_key.in_(id_chunk))
                    count += rows.count()
                    rows.delete(synchronize_session=False)
                return count
            except Exception:
                logger.exception(
                    '[DataPrivacyService] purge failed for model=%s',
                    model.__tablename__,
                )
                errors.append({'resource': model.__tablename__, 'code': 'delete_failed'})
                return 0

        # Serialize account deletion with owner writes.  PostgreSQL's foreign-key
        # checks take a KEY SHARE lock on the referenced user row, so holding this
        # FOR UPDATE lock until the purge commits prevents a concurrent request
        # from inserting a new user-owned row between discovery and deletion.
        user = User.query.filter_by(id=user_id).with_for_update().first()
        if not user:
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'User not found',
                'code': 'user_not_found',
            }

        subscription = UserSubscription.query.filter_by(user_id=user_id).first()
        if subscription and subscription.stripe_subscription_id and subscription.is_active():
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'Cancel the active recurring billing agreement before deleting this account.',
                'code': 'active_subscription',
            }

        try:
            models_by_table, owned_ids = self._owned_model_ids(user_id)
            workspace_ids = owned_ids.get(Workspace, set())
            if workspace_ids:
                cleared_links = 0
                for workspace_chunk in self._id_chunks(sorted(workspace_ids)):
                    cleared_links += UserAction.query.filter(
                        UserAction.workspace_id.in_(workspace_chunk)
                    ).update({UserAction.workspace_id: None}, synchronize_session=False)
                counts['workspace_action_links_cleared'] = cleared_links
            for model in deletion_order(models_by_table, owned_ids):
                ids = owned_ids[model]
                counts[model.__tablename__] = safe_delete(model, ids)
        except Exception:
            logger.exception('[DataPrivacyService] owned-record discovery/purge failed')
            errors.append({'resource': 'user_owned_records', 'code': 'delete_failed'})

        if errors:
            db.session.rollback()
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'Deletion was not completed; no account data was changed.',
                'errors': errors,
            }

        # Anonymize user account (do not fully delete to preserve session flow)
        # Real anonymization: overwrite PII fields, do not just replace with user_id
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
        except Exception:
            logger.exception('[DataPrivacyService] account anonymization commit failed for user_id=%d', user_id)
            db.session.rollback()
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'Deletion failed while finalizing the account; no account data was changed.',
                'code': 'commit_failed',
            }

        receipt_id = f'del_{uuid.uuid4().hex[:12]}'
        return {
            'receipt_id': receipt_id,
            'deleted_at': datetime.now(timezone.utc).isoformat(),
            'counts': counts,
            'errors': None,
            'is_complete': True,
            'retained_note': (
                'Irreversible aggregate benchmark statistics (no identifiers) may be retained '
                'as required by platform integrity. All personal data has been removed or anonymized.'
            ),
        }
