"""Seed the deterministic draft fixture used by Playwright phase-lock tests."""
from src.main import app
from src.models.assessment import db, User
from src.models.business_development import BusinessDevData, VentureEnvironment
from src.models.business_pillars import BusinessPillarsBlueprint, BusinessPillarsData
from src.models.concept_testing import ConceptTestData, ConceptTestResult
from src.models.ecosystem import EvidenceLedgerEntry, PhaseInvalidationLog, VentureStateSnapshot
from src.models.market_research import CompetitorEntry, MarketContext, MarketValidityReport
from src.models.prototype_testing import PrototypeTestData, PrototypeTestResult
from src.models.user_action import BlockerEvent, UserAction
from src.models.venture_record import EvidenceItem, VentureRecord
from src.services.complete_user_generator import CompleteUserGenerator
from src.utils.test_fixtures import require_non_production_test_helpers
from werkzeug.security import generate_password_hash


USERNAME = 'draft_phase3'
EMAIL = 'draft_phase3@changepreneurship.test'
PASSWORD = 'DraftPhase32024!'


def _clear_validation_artifacts(user_id):
    """Reset canonical outputs so rerunning the fixture stays deterministic.

    The generator intentionally fills every assessment form.  A draft fixture
    differs only in the evidence-backed artifacts: Phase 3 remains form-complete
    but unvalidated, and downstream deliverables/actions must not leak in from a
    previous seed or an earlier browser run.
    """
    for venture in VentureRecord.query.filter_by(user_id=user_id).all():
        venture.status = 'DRAFT'
        venture.deliverable_status = 'DRAFT'
        venture.confidence_score = None
        venture.evidence_count_at_generation = None
        venture.invalidated_at = None
        venture.invalidated_reason = None

    for model in (
        EvidenceLedgerEntry,
        EvidenceItem,
        MarketValidityReport,
        MarketContext,
        CompetitorEntry,
        BusinessPillarsBlueprint,
        BusinessPillarsData,
        ConceptTestResult,
        ConceptTestData,
        VentureEnvironment,
        BusinessDevData,
        PrototypeTestResult,
        PrototypeTestData,
        PhaseInvalidationLog,
        VentureStateSnapshot,
        BlockerEvent,
        UserAction,
    ):
        model.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    # Phase 2 must remain canonically complete so Phase 3 is reachable.  The
    # legacy generator's question IDs cannot populate today's VentureRecord
    # bridge, so keep the minimum deterministic Phase 2 artifact in the fixture.
    ventures = VentureRecord.query.filter_by(user_id=user_id).order_by(
        VentureRecord.version.desc()
    ).all()
    venture = next((record for record in ventures if record.is_active), None)
    venture = venture or (ventures[0] if ventures else None)
    if venture is None:
        venture = VentureRecord(user_id=user_id, version=1, is_active=True)
        db.session.add(venture)
    for record in ventures:
        record.is_active = record is venture
    venture.is_active = True
    venture.idea_raw = 'A coordination workspace for distributed product teams.'
    venture.problem_statement = 'Distributed teams lose time to hidden coordination gaps.'
    venture.target_user_hypothesis = 'Product leaders at distributed SaaS companies.'
    venture.value_proposition = 'Surface delivery risks before they delay execution.'
    venture.status = 'DRAFT'
    venture.deliverable_status = 'DRAFT'
    venture.confidence_score = None
    venture.evidence_count_at_generation = None
    venture.invalidated_at = None
    venture.invalidated_reason = None


def seed_draft_fixture(*, username=USERNAME, email=EMAIL, password=PASSWORD):
    """Create or reset one deterministic draft-shaped E2E founder."""
    require_non_production_test_helpers()
    with app.app_context():
        user_id = CompleteUserGenerator().create_complete_user(
            username=username,
            email=email,
            password=password,
        )
        if user_id is None:
            raise RuntimeError(f'Could not seed {username} fixture')
        user = db.session.get(User, user_id)
        user.email = email
        user.password_hash = generate_password_hash(password)
        _clear_validation_artifacts(user_id)
        db.session.commit()
        print(f'Seeded {username} fixture (user_id={user_id})')


def seed_draft_phase3():
    seed_draft_fixture()


if __name__ == '__main__':
    seed_draft_phase3()
