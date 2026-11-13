"""
DataPrivacyService — S11-1
============================
Handles GDPR-compliant data export and account deletion.

CEO §12: Users must be able to:
  - Export all their personal data
  - Delete their account and direct identifying founder data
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

Deletion retains one narrow exception:
  - Stripe lifecycle identifiers needed for financial reconciliation are
    detached from the account. They remain pseudonymized personal data because
    the controller can re-associate them through its Stripe account.

Must NOT happen:
  - Fake anonymization by just replacing name with ID
  - Calling retained pseudonymized financial identifiers anonymous
  - Silently failing to delete rows
"""
from __future__ import annotations

import logging
import importlib
import hmac
import os
import pkgutil
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from fractions import Fraction
from src.utils.exact_amount import public_amount
from typing import Any

from sqlalchemy import and_, case, select, text
from sqlalchemy.orm import Session

from src.models.credits import public_credit_description

logger = logging.getLogger(__name__)


class DataPrivacyService:
    """
    S11-1: Real data deletion and export. No fake anonymization.
    """

    _SENSITIVE_EXPORT_COLUMN_NAMES = frozenset({
        'password', 'password_hash', 'token', 'token_hash', 'session_token', 'access_token',
        'claim_token',
        'approval_fingerprint',
        'executor_claim_hash', 'executor_incarnation', 'request_fingerprint',
        'binding_claim_hash', 'exit_capability_hash', 'supervisor_incarnation',
        'worker_incarnation', 'request_incarnation', 'outer_operation_id',
        'refresh_token', 'auth_token', 'secret', 'client_secret', 'api_key',
        'credential', 'credentials',
        'checkout_key', 'checkout_intent_id', 'provider_charge_id',
        'provider_event_id', 'provider_object_id',
        'provider_payment_intent_id', 'provider_reference',
        'provider_session_id',
    })
    _SENSITIVE_EXPORT_COLUMN_PREFIXES = ('encrypted_',)
    _REDACTED_COLLABORATION_TABLES = frozenset({
        'workspace', 'workspace_membership', 'workspace_invitation', 'workspace_audit_event',
    })
    _ID_CHUNK_SIZE = 500
    _ERASURE_RETAINED_NOTE = (
        'Irreversible aggregate benchmark statistics (no identifiers) may be retained '
        'as required by platform integrity. Minimal Stripe payment lifecycle identifiers '
        'are detached from the account and retained as pseudonymized financial-reconciliation '
        'data to prevent duplicate credits, lost paid value, or missed reversals. These '
        'identifiers are not anonymous: the data controller can re-associate them through '
        'its Stripe account. Direct account identifiers and founder-provided content have '
        'been removed or anonymized. The controller must document the applicable lawful '
        'basis and approve a retention duration for these financial records; this receipt '
        'does not claim that policy approval. An immutable random receipt ID, deletion '
        'time, and bounded record counts remain as minimal pseudonymized proof of '
        'erasure that the controller can link to the anonymized account record.'
    )
    _ERASURE_RETRY_INSTRUCTION = (
        'Resolve the reported failure and retry account deletion with the same '
        'deletion operation ID. Do not remove the founder-data cache fence manually.'
    )

    @classmethod
    def _receipt_response(cls, receipt) -> dict[str, Any]:
        return {
            **receipt.to_dict(),
            'errors': None,
            'is_complete': True,
            'retained_note': cls._ERASURE_RETAINED_NOTE,
        }

    @classmethod
    def _cache_boundary_failure(cls) -> dict[str, Any]:
        """Describe an initial cache-erasure failure without claiming rollback."""
        return {
            'receipt_id': None,
            'is_complete': False,
            'error': (
                'Deletion could not confirm the founder-data cache boundary. '
                'Cache changes may be partial; retry with the same deletion '
                'operation ID after the cache failure is resolved.'
            ),
            'code': 'deletion_cache_boundary_unconfirmed',
            'failure_code': 'personal_cache_fence_or_purge_failed',
            'cache_state': 'unknown_or_partially_fenced',
            'retry_with_same_operation_id': True,
            'operator_instruction': cls._ERASURE_RETRY_INSTRUCTION,
            'errors': [{
                'resource': 'founder_data_cache',
                'code': 'fence_or_purge_failed',
            }],
        }

    @classmethod
    def _post_fence_failure(
        cls,
        *,
        failure_code: str,
        error: str | None = None,
        errors: list[dict[str, str]] | None = None,
        status_unknown: bool = False,
    ) -> dict[str, Any]:
        """Describe SQL failure truthfully after irreversible cache erasure."""
        result = {
            'receipt_id': None,
            'is_complete': False,
            'error': error or (
                'Deletion did not complete. Account data changes were rolled '
                'back, but founder-data caches remain fenced and purged. Retry '
                'with the same deletion operation ID after the failure is resolved.'
            ),
            'code': (
                'deletion_status_unknown'
                if status_unknown
                else 'deletion_incomplete_cache_fenced'
            ),
            'failure_code': failure_code,
            'cache_state': 'fenced_and_purged',
            'retry_with_same_operation_id': True,
            'operator_instruction': cls._ERASURE_RETRY_INSTRUCTION,
        }
        if errors:
            result['errors'] = errors
        return result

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
        except Exception as exc:
            logger.error(
                '[DataPrivacyService] export_user_data failed for user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {'error': 'Export failed — please try again'}

    def delete_account(
        self,
        user_id: int,
        deletion_operation_id: str,
    ) -> dict[str, Any]:
        """
        Permanently delete all identifiable user data.
        Returns a deletion receipt with counts of deleted records.
        Retains aggregate benchmark statistics plus the documented minimal
        pseudonymized reconciliation and erasure-proof records.

        Returns:
          {
            receipt_id, deleted_at, counts: { model: count },
            retained_note, is_complete
          }
        """
        from src.models.account_erasure_receipt import AccountErasureReceipt

        try:
            operation_hash = AccountErasureReceipt.operation_hash(
                deletion_operation_id
            )
        except ValueError:
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'A valid deletion operation ID is required.',
                'code': 'invalid_deletion_operation',
            }
        try:
            return self._execute_deletion(user_id, operation_hash)
        except Exception as exc:
            logger.error(
                '[DataPrivacyService] delete_account failed for user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'Deletion failed — please contact support',
            }

    def recover_deletion(self, deletion_operation_id: str) -> dict | None:
        """Recover only minimal receipt proof using its high-entropy bearer."""
        from src.models.account_erasure_receipt import AccountErasureReceipt
        from src.models.assessment import db

        try:
            operation_hash = AccountErasureReceipt.operation_hash(
                deletion_operation_id
            )
        except ValueError:
            return None
        receipt = AccountErasureReceipt.query.filter_by(
            operation_token_hash=operation_hash,
        ).first()
        if receipt is None:
            db.session.rollback()
            return None
        response = {
            'receipt_id': receipt.receipt_id,
            'deleted_at': receipt.to_dict()['deleted_at'],
            'is_complete': True,
        }
        db.session.rollback()
        return response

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
        from src.models.workspace import (
            Workspace,
            WorkspaceInvitation,
            WorkspaceMembership,
            invitation_email_digest,
        )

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

        # An invite is addressed to an email before a user record exists.  If
        # that person later deletes their account, remove that retained email
        # even when they do not own the workspace.
        user_email = db.session.scalar(select(User.email).where(User.id == user_id))
        if user_email:
            email_digest = invitation_email_digest(user_email)
            owned_ids[WorkspaceInvitation] = {
                row[0]
                for row in db.session.query(WorkspaceInvitation.id)
                .filter(WorkspaceInvitation.email_digest == email_digest)
                .all()
            }

        # Follow child-only tables such as assessment answers and MVP metrics.
        changed = True
        while changed:
            changed = False
            for child, child_mapper in models_by_table.values():
                child_primary_key = getattr(child, child_mapper.primary_key[0].key)
                for constraint in child_mapper.local_table.foreign_key_constraints:
                    parent_entry = models_by_table.get(constraint.referred_table.fullname)
                    if not parent_entry:
                        continue
                    parent, parent_mapper = parent_entry
                    parent_ids = owned_ids.get(parent, set())
                    if not parent_ids:
                        continue
                    child_ids = set()
                    parent_id_list = sorted(parent_ids)
                    # Stored IDs are the parent's primary-key domain, not every
                    # referenced column's domain. Join the complete constraint
                    # (including composite/non-PK targets) before filtering IDs.
                    # An alias also makes self-referential tables unambiguous.
                    parent_table = parent_mapper.local_table.alias()
                    relation = and_(*(element.parent == parent_table.c[element.column.key]
                        for element in constraint.elements))
                    for parent_chunk in cls._id_chunks(parent_id_list):
                        child_query = db.session.query(child_primary_key).select_from(child).join(
                            parent_table, relation).filter(
                            parent_table.c[parent_mapper.primary_key[0].key].in_(parent_chunk))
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
        if isinstance(value, Fraction):
            return public_amount(value)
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
                    if model.__tablename__ == 'owner_http_operation':
                        exported_rows.append({**row.public_status(), **{
                            name: self._serialize_export_value(getattr(row, name)) for name in
                            ('created_at', 'bound_at', 'stop_requested_at', 'exit_confirmed_at')}})
                        continue
                    record = {}
                    redacted_fields = []
                    for column in model.__table__.columns:
                        if self._is_sensitive_export_column(column.key):
                            redacted_fields.append(column.key)
                            continue
                        value = getattr(row, column.key)
                        if (
                            model.__tablename__ == 'credit_ledger_entry'
                            and column.key == 'description'
                        ):
                            value = public_credit_description(value)
                        record[column.key] = self._serialize_export_value(value)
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
        from src.models.assessment import User, db, Assessment, AssessmentResponse
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.user_action import UserAction
        from src.models.external_connection import ExternalConnection

        user = db.session.get(User, user_id)
        if not user:
            return {'error': 'User not found'}

        # Basic profile
        profile_data = {}
        redacted_profile_fields = []
        for column in User.__table__.columns:
            if self._is_sensitive_export_column(column.key):
                redacted_profile_fields.append(column.key)
                continue
            profile_data[column.key] = self._serialize_export_value(
                getattr(user, column.key)
            )
        if redacted_profile_fields:
            profile_data['_redacted_fields'] = sorted(redacted_profile_fields)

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

    def _execute_deletion(
        self,
        user_id: int,
        operation_hash: str,
    ) -> dict[str, Any]:
        from src.models.account_erasure_receipt import AccountErasureReceipt
        from src.models.assessment import (
            User,
            UserSession,
            db,
            lock_user_erasure_fences,
        )
        from src.models.credits import (
            CHECKOUT_BLOCKING_STATUSES,
            CHECKOUT_STATUS_CREATING,
            CHECKOUT_STATUS_EXPIRED,
            CHECKOUT_STATUS_OPEN,
            CreditCheckoutIntent,
            CreditPurchaseAdjustment,
        )
        from src.models.subscription import UserSubscription
        from src.models.user_action import UserAction
        from src.models.workspace import (
            Workspace,
            WorkspaceAuditEvent,
            WorkspaceInvitation,
            WorkspaceMembership,
        )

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
            except Exception as exc:
                logger.error(
                    '[DataPrivacyService] purge failed for model=%s error_type=%s',
                    model.__tablename__,
                    type(exc).__name__,
                )
                errors.append({'resource': model.__tablename__, 'code': 'delete_failed'})
                return 0

        # Take the erasure/provider-contact fence before the owner row. Sandbox
        # dispatch uses the same PostgreSQL advisory key while its loopback
        # receiver writes a receipt. This ordering lets the receiver take the
        # normal User -> dependent-row locks without deadlocking deletion.
        lock_user_erasure_fences([user_id])
        # PostgreSQL's foreign-key checks take a KEY SHARE lock on the
        # referenced user row, so holding this FOR UPDATE lock until the purge
        # commits prevents a concurrent request from inserting new owner data
        # between discovery and deletion.
        user = User.query.filter_by(id=user_id).with_for_update().first()
        if not user:
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'User not found',
                'code': 'user_not_found',
            }

        existing_receipt = AccountErasureReceipt.query.filter_by(
            anonymized_user_id=user_id,
        ).first()
        if existing_receipt is not None:
            if not AccountErasureReceipt.is_fully_anonymized_identity(user):
                raise RuntimeError(
                    'Account-erasure receipt is linked to an active account'
                )
            if not hmac.compare_digest(
                existing_receipt.operation_token_hash,
                operation_hash,
            ):
                db.session.rollback()
                return {
                    'receipt_id': None,
                    'is_complete': False,
                    'error': 'This account deletion used a different operation ID.',
                    'code': 'deletion_operation_conflict',
                }
            response = self._receipt_response(existing_receipt)
            db.session.rollback()
            return response

        from src.services.ai_execution_service import unresolved_execution_query
        from src.services.owner_http_operation_service import unresolved_outer_query
        from src.models.data_consent_log import (
            CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, record_consent,
        )

        pending_outer = unresolved_outer_query(user_id).first()
        pending_execution = unresolved_execution_query(user_id).first()
        if pending_outer is not None or pending_execution is not None:
            # Do not erase the only durable evidence while its local runtime
            # disposition is unknown. Revocations and stop intents commit
            # together, so returning pending cannot admit new AI work.
            record_consent(user_id, CATEGORY_AI_PROCESSING, False,
                           context={'source': 'account_erasure_pending_ai'})
            record_consent(user_id, CATEGORY_SENSITIVE, False,
                           context={'source': 'account_erasure_pending_ai'})
            local_pending = pending_outer is not None or pending_execution.local_exit_confirmed_at is None
            db.session.commit()
            return {
                'receipt_id': None, 'is_complete': False,
                'code': 'ai_execution_stop_pending' if local_pending else 'ai_execution_reconciliation_pending',
                'error': ('Local AI work is stopping or awaiting confirmation. Account deletion is not complete.'
                          if local_pending else
                          'AI execution has stopped locally, but its provider or billing outcome still needs reconciliation. Account deletion is not complete.'),
                'local_stop_pending': local_pending,
                'reconciliation_pending': True,
                'remote_cancellation_confirmed': False,
            }

        session_tokens = list(
            db.session.scalars(
                select(UserSession.session_token).where(
                    UserSession.user_id == user_id
                )
            ).all()
        )

        subscription = UserSubscription.query.filter_by(user_id=user_id).first()
        if subscription and subscription.stripe_subscription_id and subscription.is_active():
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': 'Cancel the active recurring billing agreement before deleting this account.',
                'code': 'active_subscription',
            }

        checkout_cutoff = datetime.utcnow()
        expired_checkouts = (
            CreditCheckoutIntent.query
            .filter(
                CreditCheckoutIntent.user_id == user_id,
                CreditCheckoutIntent.status.in_((
                    CHECKOUT_STATUS_CREATING,
                    CHECKOUT_STATUS_OPEN,
                )),
                CreditCheckoutIntent.reconciliation_required.is_(False),
                CreditCheckoutIntent.expires_at <= checkout_cutoff,
            )
            .with_for_update()
            .all()
        )
        for checkout in expired_checkouts:
            # The exact timestamp was sent to Stripe when the hosted Session
            # was created. Keep the row for a delayed paid event, which will
            # become a durable reconciliation liability after anonymization.
            checkout.status = CHECKOUT_STATUS_EXPIRED
            checkout.resolved_at = checkout_cutoff

        pending_checkout = (
            CreditCheckoutIntent.query
            .filter(
                CreditCheckoutIntent.user_id == user_id,
                CreditCheckoutIntent.status.in_(CHECKOUT_BLOCKING_STATUSES),
            )
            .with_for_update()
            .first()
        )
        if pending_checkout:
            return {
                'receipt_id': None,
                'is_complete': False,
                'error': (
                    'A credit checkout is still payable or awaiting payment '
                    'reconciliation. Wait for it to complete or expire before '
                    'deleting this account.'
                ),
                'code': 'pending_credit_checkout',
            }

        # Fence the user in Redis while the stable User row lock is held.
        # The persistent fence is intentionally privacy-safe on a later SQL
        # rollback: cache availability may degrade, but a pre-erasure provider
        # result can neither survive nor be republished by an in-flight request.
        try:
            from src.services.insights_report_service import InsightsReportService

            cache_invalidated = InsightsReportService().invalidate_cache(user_id)
        except Exception as exc:
            cache_invalidated = False
            logger.error(
                '[DataPrivacyService] insights cache erasure failed error_type=%s',
                type(exc).__name__,
            )
        if not cache_invalidated:
            db.session.rollback()
            return self._cache_boundary_failure()
        counts['insights_report_cache_invalidated'] = 1

        try:
            if db.session.get_bind().dialect.name == 'postgresql':
                # PostgreSQL enforces both append-only ledgers. Their only
                # deletion exception is this account-erasure transaction,
                # scoped to the already locked owner and reset automatically
                # on commit/rollback.
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'app.data_consent_erasure_user_id', :user_id, true)"
                    ),
                    {'user_id': str(user_id)},
                )
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'app.owner_audit_erasure_user_id', :user_id, true)"
                    ),
                    {'user_id': str(user_id)},
                )
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'app.financial_record_erasure_user_id', :user_id, true)"
                    ),
                    {'user_id': str(user_id)},
                )
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'app.idea_record_erasure_user_id', :user_id, true)"
                    ),
                    {'user_id': str(user_id)},
                )
                db.session.execute(
                    text(
                        "SELECT set_config("
                        "'app.automation_job_erasure_user_id', :user_id, true)"
                    ),
                    {'user_id': str(user_id)},
                )
        except Exception as exc:
            logger.error(
                '[DataPrivacyService] erasure transaction configuration failed '
                'error_type=%s',
                type(exc).__name__,
            )
            db.session.rollback()
            return self._post_fence_failure(
                failure_code='erasure_transaction_configuration_failed',
            )

        try:
            models_by_table, owned_ids = self._owned_model_ids(user_id)
            # Keep the minimal pseudonymized payment lifecycle row after
            # erasure so
            # delayed and duplicate signed Stripe events can never mint twice
            # or silently lose a paid value. Its owner row is anonymized below.
            retained_checkout_ids = owned_ids.pop(
                CreditCheckoutIntent,
                set(),
            )
            retained_adjustment_ids = owned_ids.pop(
                CreditPurchaseAdjustment,
                set(),
            )
            for checkout_id_chunk in self._id_chunks(
                sorted(retained_checkout_ids)
            ):
                for retained_checkout in (
                    CreditCheckoutIntent.query
                    .filter(CreditCheckoutIntent.id.in_(checkout_id_chunk))
                    .with_for_update()
                    .all()
                ):
                    retained_checkout.user_id = None
            for adjustment_id_chunk in self._id_chunks(
                sorted(retained_adjustment_ids)
            ):
                for retained_adjustment in (
                    CreditPurchaseAdjustment.query
                    .filter(
                        CreditPurchaseAdjustment.id.in_(adjustment_id_chunk)
                    )
                    .with_for_update()
                    .all()
                ):
                    retained_adjustment.user_id = None
            counts['credit_checkout_intents_retained'] = len(
                retained_checkout_ids
            )
            # The retained-note defines this table count as detached financial
            # reconciliation evidence, not as owner data left behind.
            counts['credit_purchase_adjustment'] = len(
                retained_adjustment_ids
            )
            workspace_ids = owned_ids.get(Workspace, set())
            # Reviewer decisions belong to the action owner and survive a
            # reviewer's account erasure. Remove only the deleted reviewer's
            # identifier from targeted, row-locked JSON histories.
            redacted_action_trails = 0
            deleted_actor = f'user:{user_id}'
            review_workspace_ids = set(workspace_ids)
            review_workspace_ids.update(
                db.session.scalars(
                    select(WorkspaceMembership.workspace_id).where(
                        WorkspaceMembership.user_id == user_id
                    )
                ).all()
            )
            candidate_action_ids = set()
            # Audit events provide a bounded index-backed path to actions that
            # may no longer be linked to their original review workspace.
            review_events = db.session.execute(
                select(
                    WorkspaceAuditEvent.workspace_id,
                    WorkspaceAuditEvent.payload,
                ).where(
                    (WorkspaceAuditEvent.actor_user_id == user_id)
                    | (WorkspaceAuditEvent.subject_user_id == user_id)
                )
            ).all()
            for event_workspace_id, payload in review_events:
                review_workspace_ids.add(event_workspace_id)
                if isinstance(payload, dict):
                    action_id = payload.get('action_id')
                    if type(action_id) is int and action_id > 0:
                        candidate_action_ids.add(action_id)
            for workspace_chunk in self._id_chunks(sorted(review_workspace_ids)):
                candidate_action_ids.update(
                    db.session.scalars(
                        select(UserAction.id).where(
                            UserAction.user_id != user_id,
                            UserAction.workspace_id.in_(workspace_chunk),
                        )
                    ).all()
                )
            for action_chunk in self._id_chunks(sorted(candidate_action_ids)):
                # Select only scalar values. Assigning to a foreign founder's
                # ORM object would make the deleted-account flush guard request
                # that founder's User lock after this UserAction lock, reversing
                # the normal User -> UserAction order. A Core UPDATE is the
                # intentional privacy-redaction exception and does not create
                # or reassign owner data.
                actions = db.session.execute(
                    select(UserAction.id, UserAction.audit_trail)
                    .where(UserAction.id.in_(action_chunk))
                    .order_by(UserAction.id)
                    .with_for_update()
                ).all()
                for action_id, audit_trail in actions:
                    changed = False
                    trail = []
                    for entry in audit_trail or []:
                        if not isinstance(entry, dict):
                            trail.append(entry)
                            continue
                        redacted = dict(entry)
                        if redacted.get('by') == deleted_actor:
                            redacted['by'] = 'deleted_user'
                            changed = True
                        data = redacted.get('data')
                        if isinstance(data, dict):
                            data = dict(data)
                            for key in (
                                'actor_user_id',
                                'subject_user_id',
                                'reviewer_user_id',
                                'reviewer_id',
                            ):
                                if data.get(key) == user_id:
                                    data[key] = None
                                    changed = True
                            redacted['data'] = data
                        trail.append(redacted)
                    if changed:
                        db.session.execute(
                            UserAction.__table__.update()
                            .where(UserAction.id == action_id)
                            .values(audit_trail=trail)
                        )
                        redacted_action_trails += 1
            counts['user_action_audit_trails_redacted'] = redacted_action_trails
            if workspace_ids:
                cleared_links = 0
                for workspace_chunk in self._id_chunks(sorted(workspace_ids)):
                    cleared_links += UserAction.query.filter(
                        UserAction.workspace_id.in_(workspace_chunk)
                    ).update({UserAction.workspace_id: None}, synchronize_session=False)
                counts['workspace_action_links_cleared'] = cleared_links

            redacted_invitations = WorkspaceInvitation.query.filter(
                (WorkspaceInvitation.invited_by_user_id == user_id)
                | (WorkspaceInvitation.accepted_by_user_id == user_id)
            ).update(
                {
                    WorkspaceInvitation.invited_by_user_id: case(
                        (WorkspaceInvitation.invited_by_user_id == user_id, None),
                        else_=WorkspaceInvitation.invited_by_user_id,
                    ),
                    WorkspaceInvitation.accepted_by_user_id: case(
                        (WorkspaceInvitation.accepted_by_user_id == user_id, None),
                        else_=WorkspaceInvitation.accepted_by_user_id,
                    ),
                },
                synchronize_session=False,
            )
            counts['workspace_invitations_redacted'] = redacted_invitations
            # Audit events remain append-only in normal operation. Account
            # erasure is the deliberate privacy exception: preserve the event
            # while removing the deleted person's identifier.
            redacted_audit_events = WorkspaceAuditEvent.query.filter(
                (WorkspaceAuditEvent.actor_user_id == user_id)
                | (WorkspaceAuditEvent.subject_user_id == user_id)
            ).update(
                {
                    WorkspaceAuditEvent.actor_user_id: case(
                        (WorkspaceAuditEvent.actor_user_id == user_id, None),
                        else_=WorkspaceAuditEvent.actor_user_id,
                    ),
                    WorkspaceAuditEvent.subject_user_id: case(
                        (WorkspaceAuditEvent.subject_user_id == user_id, None),
                        else_=WorkspaceAuditEvent.subject_user_id,
                    ),
                },
                synchronize_session=False,
            )
            counts['workspace_audit_events_redacted'] = redacted_audit_events
            for model in deletion_order(models_by_table, owned_ids):
                ids = owned_ids[model]
                counts[model.__tablename__] = safe_delete(model, ids)
        except Exception as exc:
            logger.error(
                '[DataPrivacyService] owned-record discovery/purge failed error_type=%s',
                type(exc).__name__,
            )
            errors.append({'resource': 'user_owned_records', 'code': 'delete_failed'})

        if errors:
            db.session.rollback()
            return self._post_fence_failure(
                failure_code='user_owned_record_purge_failed',
                errors=errors,
            )

        try:
            # Anonymize user account (do not fully delete to preserve session
            # flow). Real anonymization overwrites PII fields rather than
            # replacing them with the stable user ID.
            anon_token = uuid.uuid4().hex
            user.email = f'deleted_{anon_token}@anonymized.invalid'
            user.username = f'deleted_{anon_token}'
            user.password_hash = 'DELETED'
            user.created_at = None
            user.last_login = None
            user.user_type = None
            user.user_type_detected_at = None
            user.user_type_confirmed = False
            if hasattr(user, 'first_name'):
                user.first_name = None
            if hasattr(user, 'last_name'):
                user.last_name = None
            if hasattr(user, 'display_name'):
                user.display_name = None
            counts['user_anonymized'] = 1

            deleted_at = datetime.now(timezone.utc)
            receipt = AccountErasureReceipt(
                receipt_id=f'del_{uuid.uuid4().hex}',
                anonymized_user_id=user_id,
                deleted_at=deleted_at,
                operation_token_hash=operation_hash,
                counts=AccountErasureReceipt.bounded_counts(counts),
            )

            # Flush the anonymization before the receipt insert so both ORM and
            # PostgreSQL can verify that its sole link is an anonymized account.
            # The following commit still makes the purge, anonymization, and
            # receipt one atomic transaction.
            db.session.flush()
            # The global deleted-owner write fence correctly rejects all ORM
            # children of a tombstoned user. This one minimal post-erasure row
            # is the deliberate exception, inserted through Core only after
            # its strict payload validation and the user anonymization flush.
            db.session.execute(
                AccountErasureReceipt.__table__.insert().values(
                    receipt_id=receipt.receipt_id,
                    anonymized_user_id=receipt.anonymized_user_id,
                    deleted_at=receipt.deleted_at,
                    operation_token_hash=receipt.operation_token_hash,
                    counts=receipt.counts,
                )
            )

            # A configured cache is part of the session-erasure boundary.
            # Evict before SQL commit so an unavailable configured Redis rolls
            # the account purge and receipt back instead of returning partial
            # success. No Redis configuration remains a supported no-cache
            # deployment and therefore needs no eviction.
            from src.utils.redis_client import get_redis

            session_cache_error = None
            try:
                session_cache = get_redis()
                if session_cache is None and os.environ.get('REDIS_URL'):
                    session_cache_error = 'Unavailable'
                elif session_cache is not None:
                    for token in session_tokens:
                        session_cache.delete(f'session:{token}')
            except Exception as exc:
                session_cache_error = type(exc).__name__
            if session_cache_error is not None:
                logger.error(
                    '[DataPrivacyService] configured session cache erasure '
                    'failed error_type=%s',
                    session_cache_error,
                )
                db.session.rollback()
                result = self._post_fence_failure(
                    failure_code='session_cache_eviction_failed',
                    error=(
                        'Deletion did not complete because session invalidation '
                        'failed. Account data changes were rolled back, but '
                        'founder-data caches remain fenced and purged. Retry '
                        'with the same deletion operation ID after the cache '
                        'failure is resolved.'
                    ),
                )
                result['session_cache_state'] = 'unknown_or_partially_evicted'
                return result
        except Exception as exc:
            logger.error(
                '[DataPrivacyService] account erasure finalization failed '
                'before commit for user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            db.session.rollback()
            return self._post_fence_failure(
                failure_code='account_erasure_finalization_failed',
            )

        try:
            db.session.commit()
        except Exception as exc:
            # A dropped commit acknowledgement does not prove rollback. Query
            # the immutable receipt in a fresh transaction before reporting a
            # failure; it is the authoritative commit marker.
            logger.error(
                '[DataPrivacyService] account erasure commit acknowledgement '
                'failed for user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            rollback_succeeded = False
            try:
                db.session.rollback()
                rollback_succeeded = True
            except Exception as rollback_exc:
                logger.error(
                    '[DataPrivacyService] account erasure rollback acknowledgement '
                    'failed error_type=%s',
                    type(rollback_exc).__name__,
                )

            try:
                # The scoped session may be damaged or still have an uncertain
                # transaction state. Recovery therefore uses an independent
                # SQLAlchemy Session bound directly to the application engine.
                with Session(bind=db.engine, expire_on_commit=False) as recovery_session:
                    recovered_receipt = recovery_session.execute(
                        select(AccountErasureReceipt).where(
                            AccountErasureReceipt.anonymized_user_id == user_id,
                            AccountErasureReceipt.operation_token_hash == operation_hash,
                        )
                    ).scalar_one_or_none()
                    if recovered_receipt is not None:
                        return self._receipt_response(recovered_receipt)
            except Exception as recovery_exc:
                logger.error(
                    '[DataPrivacyService] account erasure receipt recovery '
                    'failed error_type=%s',
                    type(recovery_exc).__name__,
                )
                return self._post_fence_failure(
                    failure_code=(
                        'commit_acknowledgement_and_receipt_recovery_failed'
                    ),
                    error=(
                        'Deletion completion could not be confirmed. '
                        'Founder-data caches remain fenced and purged. Retry '
                        'with the same deletion operation ID to recover the '
                        'durable receipt.'
                    ),
                    status_unknown=True,
                )
            if not rollback_succeeded:
                return self._post_fence_failure(
                    failure_code=(
                        'commit_acknowledgement_and_rollback_failed'
                    ),
                    error=(
                        'Deletion completion could not be confirmed. '
                        'Founder-data caches remain fenced and purged. Retry '
                        'with the same deletion operation ID to recover the '
                        'durable receipt.'
                    ),
                    status_unknown=True,
                )
            return self._post_fence_failure(
                failure_code='database_commit_failed',
            )

        return self._receipt_response(receipt)
