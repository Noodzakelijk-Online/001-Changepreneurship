"""Seed the deterministic fully validated fixture used by Playwright."""
from uuid import uuid4

from src.main import app
from src.models.assessment import db, User
from src.models.business_development import VentureEnvironment
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.concept_testing import ConceptTestResult
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.founder_profile import FounderReadinessProfile
from src.models.market_research import CompetitorEntry, MarketContext, MarketValidityReport
from src.models.prototype_testing import PrototypeTestResult
from src.models.venture_record import VentureRecord
from src.services.complete_user_generator import CompleteUserGenerator
from src.services.data_privacy_service import DataPrivacyService
from src.utils.test_fixtures import require_non_production_test_helpers
from werkzeug.security import generate_password_hash


USERNAME = 'demo_full'
EMAIL = 'demo_full@changepreneurship.test'
PASSWORD = 'DemoFull2024!'


def _latest(model, user_id):
    return model.query.filter_by(user_id=user_id).order_by(model.id.desc()).first()


def _update(record, **values):
    for field, value in values.items():
        setattr(record, field, value)
    return record


def _reset_existing_fixture_user():
    """Remove all prior fixture-owned rows before reseeding deterministic data."""
    existing = User.query.filter_by(username=USERNAME).first()
    if existing is None:
        return

    result = DataPrivacyService().delete_account(existing.id, str(uuid4()))
    if not result.get('is_complete'):
        raise RuntimeError(f'Could not reset demo_full fixture: {result.get("error", "unknown error")}')

    # The immutable erasure receipt keeps this tombstone deleted. The generator
    # creates a fresh fixture account under the now-available stable username.


def seed_demo_full():
    require_non_production_test_helpers()
    with app.app_context():
        _reset_existing_fixture_user()
        user_id = CompleteUserGenerator().create_complete_user(
            username=USERNAME,
            email=EMAIL,
            password=PASSWORD,
        )
        if user_id is None:
            raise RuntimeError('Could not seed demo_full fixture')

        user = db.session.get(User, user_id)
        user.email = EMAIL
        user.password_hash = generate_password_hash(PASSWORD)
        profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id,
            is_latest=True,
        ).first()
        if profile is None:
            profile = FounderReadinessProfile(user_id=user_id)
            db.session.add(profile)
        _update(
            profile,
            financial_readiness_score=85,
            financial_readiness_level=0,
            time_capacity_score=85,
            time_capacity_level=0,
            personal_stability_score=85,
            personal_stability_level=0,
            motivation_quality_score=85,
            motivation_quality_level=0,
            skills_experience_score=85,
            skills_experience_level=0,
            founder_idea_fit_score=85,
            founder_idea_fit_level=0,
            founder_market_fit_score=85,
            founder_market_fit_level=0,
            idea_clarity_score=85,
            idea_clarity_level=0,
            market_validity_score=85,
            market_validity_level=0,
            business_model_score=85,
            business_model_level=0,
            legal_employment_score=85,
            legal_employment_level=0,
            health_energy_score=85,
            health_energy_level=0,
            network_mentorship_score=85,
            network_mentorship_level=0,
            overall_readiness_level=0,
            recommended_route='CONTINUE',
            founder_type='A1',
            active_blockers=[],
            compensation_rules_applied=[],
            deliverable_status='APPROVED',
            confidence_score=85,
            evidence_count_at_generation=2,
        )
        venture = VentureRecord.query.filter_by(user_id=user_id, is_active=True).first()
        if venture is None:
            venture = VentureRecord(user_id=user_id, version=1, is_active=True)
            db.session.add(venture)
        _update(
            venture,
            idea_raw='An AI workspace that prevents coordination failures in remote product teams.',
            idea_clarified='Proactive team intelligence for remote product teams.',
            problem_statement='Remote product teams lose time to hidden blockers and manual status reporting.',
            target_user_hypothesis='Product and engineering leaders at distributed SaaS companies.',
            value_proposition='Detect delivery risks early and reduce coordination overhead.',
            venture_type='FOR_PROFIT',
            founder_motivation_summary='Build a practical operating system for healthy remote teams.',
            assumptions=[{
                'id': 'demo-full-willingness-to-pay',
                'claim': 'Distributed SaaS teams will pay for earlier delivery-risk signals.',
                'status': 'UNTESTED',
            }],
            open_questions=[{
                'id': 'demo-full-buying-owner',
                'question': 'Who owns the budget for delivery-risk tooling?',
            }],
            status='VALIDATED',
            deliverable_status='APPROVED',
            confidence_score=82,
        )
        db.session.flush()

        context = MarketContext.query.filter_by(user_id=user_id).first()
        if context is None:
            context = MarketContext(user_id=user_id, venture_id=venture.id)
            db.session.add(context)
        _update(
            context,
            venture_id=venture.id,
            target_segment='Distributed SaaS product and engineering teams',
            pain_intensity='HIGH',
            willingness_to_pay=True,
            estimated_price_range='$49-$99 per seat per month',
            market_timing='Remote operations teams are consolidating fragmented collaboration tools.',
            market_size_note='Initial beachhead: B2B SaaS teams with 50-250 employees.',
        )

        competitor = _latest(CompetitorEntry, user_id)
        if competitor is None:
            competitor = CompetitorEntry(user_id=user_id, venture_id=venture.id, name='Linear')
            db.session.add(competitor)
        _update(
            competitor,
            venture_id=venture.id,
            name='Linear',
            description='Task tracking alternative used by product teams.',
            strengths='Strong workflow design',
            weaknesses='No proactive coordination intelligence',
            positioning='Modern issue tracking',
            is_direct=True,
        )

        evidence = EvidenceLedgerEntry.query.filter_by(
            user_id=user_id, evidence_type='customer_interview'
        ).first()
        if evidence is None:
            evidence = EvidenceLedgerEntry(
                user_id=user_id,
                venture_id=venture.id,
                phase=3,
                evidence_type='customer_interview',
                strength='DIRECT',
                description='Twenty product leaders confirmed that hidden delivery blockers delay weekly planning.',
            )
            db.session.add(evidence)
        else:
            _update(evidence, venture_id=venture.id, phase=3, strength='DIRECT')

        supporting = EvidenceLedgerEntry.query.filter_by(
            user_id=user_id, evidence_type='market_signal'
        ).first()
        if supporting is None:
            supporting = EvidenceLedgerEntry(
                user_id=user_id,
                venture_id=venture.id,
                phase=3,
                evidence_type='market_signal',
                strength='INDIRECT',
                description='Published remote-work research confirms persistent coordination overhead.',
            )
            db.session.add(supporting)
        else:
            _update(supporting, venture_id=venture.id, phase=3, strength='INDIRECT')

        report = MarketValidityReport.query.filter_by(user_id=user_id, venture_id=venture.id).first()
        if report is None:
            report = MarketValidityReport(user_id=user_id, venture_id=venture.id, report_data={})
            db.session.add(report)
        _update(
            report,
            report_data={
                'validity_score': 82,
                'final_recommendation': 'Proceed With Caution',
                'verdict': 'PROMISING',
                'evidence_score': {'recommendation': 'PROCEED_WITH_CAUTION'},
            },
            deliverable_status='APPROVED',
            confidence_score=82,
            evidence_count_at_generation=2,
        )

        blueprint = _latest(BusinessPillarsBlueprint, user_id)
        if blueprint is None:
            blueprint = BusinessPillarsBlueprint(user_id=user_id, venture_id=venture.id, blueprint_data={})
            db.session.add(blueprint)
        _update(
            blueprint,
            venture_id=venture.id,
            blueprint_data={'summary': 'Coherent subscription business for remote product teams.'},
            coherence_score=82,
            ready_for_concept_testing=True,
            deliverable_status='APPROVED',
            confidence_score=82,
            evidence_count_at_generation=2,
        )

        concept = _latest(ConceptTestResult, user_id)
        if concept is None:
            concept = ConceptTestResult(user_id=user_id, venture_id=venture.id, result_data={})
            db.session.add(concept)
        _update(
            concept,
            venture_id=venture.id,
            result_data={'summary': 'Pilot customers adopted proactive risk alerts.'},
            adoption_signal='STRONG',
            decision='PROCEED',
            ready_for_business_dev=True,
            deliverable_status='APPROVED',
            confidence_score=80,
            evidence_count_at_generation=2,
        )

        environment = _latest(VentureEnvironment, user_id)
        if environment is None:
            environment = VentureEnvironment(user_id=user_id, venture_id=venture.id, environment_data={})
            db.session.add(environment)
        _update(
            environment,
            venture_id=venture.id,
            environment_data={'summary': 'Lean operating environment for a founder-led SaaS pilot.'},
            readiness_score=80,
            operational_ready=True,
            decision='PROCEED',
            deliverable_status='APPROVED',
            confidence_score=80,
            evidence_count_at_generation=2,
        )

        prototype = _latest(PrototypeTestResult, user_id)
        if prototype is None:
            prototype = PrototypeTestResult(user_id=user_id, venture_id=venture.id, result_data={})
            db.session.add(prototype)
        _update(
            prototype,
            venture_id=venture.id,
            result_data={
                'decision': 'SCALE_CAREFULLY',
                'ready_to_scale': True,
                'what_worked': 'Pilot teams used risk alerts during planning.',
                'what_broke': 'Onboarding needs clearer role-specific guidance.',
                'what_must_change': 'Improve first-week activation before expanding pilots.',
            },
            scale_score=78,
            decision='SCALE_CAREFULLY',
            ready_to_scale=True,
            deliverable_status='APPROVED',
            confidence_score=78,
            evidence_count_at_generation=2,
        )

        db.session.commit()
        print(f'Seeded demo_full fixture (user_id={user.id}, venture_id={venture.id})')


if __name__ == '__main__':
    seed_demo_full()
