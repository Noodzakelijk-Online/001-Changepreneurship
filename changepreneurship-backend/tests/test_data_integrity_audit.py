from datetime import datetime

from src.models.assessment import Assessment, User, db
from src.models.user_action import UserAction
from src.models.workspace import Workspace, WorkspaceMembership


def test_integrity_audit_is_read_only_and_reports_actionable_aggregate_issues(app):
    with app.app_context():
        owner = User(username='integrity-owner', email='integrity-owner@example.com', password_hash='hashed')
        other = User(username='integrity-other', email='integrity-other@example.com', password_hash='hashed')
        db.session.add_all([owner, other])
        db.session.flush()
        db.session.add(Assessment(
            user_id=owner.id,
            phase_id='phase-1',
            phase_name='Phase one',
            is_completed=True,
            progress_percentage=140,
        ))
        workspace = Workspace(name='Integrity workspace', owner_id=owner.id)
        db.session.add(workspace)
        db.session.flush()
        db.session.add(WorkspaceMembership(
            workspace_id=workspace.id,
            user_id=other.id,
            role='owner',
        ))
        db.session.add_all([
            UserAction(
                user_id=owner.id,
                workspace_id=workspace.id,
                action_type='DRAFT_DOCUMENT',
                approval_status='UNKNOWN',
            ),
            UserAction(
                user_id=owner.id,
                action_type='SEND_OUTREACH',
                approval_status='EXECUTING',
            ),
        ])
        db.session.commit()

    result = app.test_cli_runner().invoke(args=['audit-data-integrity'])

    assert result.exit_code != 0
    assert 'integrity_audit: read_only' in result.output
    assert 'assessment_state_issues: 1' in result.output
    assert 'workspace_missing_owner_memberships: 1' in result.output
    assert 'workspace_owner_role_mismatches: 1' in result.output
    assert 'action_invalid_states: 1' in result.output
    assert 'action_timestamp_issues: 1' in result.output
    assert 'workspace_review_action_issues: 1' in result.output
    assert 'integrity-owner' not in result.output
    assert 'integrity-other@example.com' not in result.output
    with app.app_context():
        assert UserAction.query.filter_by(approval_status='UNKNOWN').count() == 1


def test_integrity_audit_passes_when_no_issues_exist(app):
    result = app.test_cli_runner().invoke(args=['audit-data-integrity'])

    assert result.exit_code == 0
    assert 'integrity_audit: read_only' in result.output
    assert 'status: ok' in result.output
