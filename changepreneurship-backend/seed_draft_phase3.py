#!/usr/bin/env python3
"""
Seed draft_phase3 test user for action-lifecycle E2E tests.

User state:
  - Phases 1-3 COMPLETED assessments
  - Phase 4 has market_research IN_PROGRESS (gives a next_required_action)
  - Some EXECUTED actions in history (for Suite 5)
  - MarketContext + evidence items seeded

Run inside backend container:
  docker exec changepreneurship-backend python /app/seed_draft_phase3.py

Idempotent: re-running resets the user to known state.
"""
import sys, os
sys.path.insert(0, '/app')

os.environ.setdefault('FLASK_ENV', 'production')
os.environ.setdefault('DATABASE_URL', os.getenv('DATABASE_URL', ''))

from datetime import datetime
from src.main import app
from src.models.assessment import db, Assessment, AssessmentResponse, User, UserSession
from src.models.founder_profile import FounderReadinessProfile, PhaseGate
from src.models.market_research import MarketContext, CompetitorEntry
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.venture_record import VentureRecord
from src.models.user_action import UserAction
from werkzeug.security import generate_password_hash
import secrets

USERNAME = 'draft_phase3'
PASSWORD = 'DraftPhase32024!'
EMAIL    = 'draft_phase3@changepreneurship.test'

# Only phases 1-3 have complete answers; phase 4 is absent (DRAFT → NRA emitted)
COMPLETED_PHASES = [
    {
        'id': 'self_discovery', 'name': 'Self Discovery', 'order': 1,
        'questions': [
            ('primary-motivation',  'motivation',   'solve-problems', 'multiple-choice'),
            ('success-vision',      'motivation',   'Build a SaaS company.', 'textarea'),
            ('risk-tolerance',      'motivation',   '7', 'scale'),
            ('life-satisfaction',   'life-impact',
             '{"Health":7,"Money":6,"Family":8,"Friends":7,"Career":6,"Growth":8,"Recreation":5,"Environment":7}',
             'multiple-scale'),
            ('top-values',          'values',
             '["financial-success","personal-freedom","making-difference","learning","security","family-time","adventure","recognition"]',
             'ranking'),
            ('ten-year-vision',     'vision',       'Build a useful product.', 'textarea'),
            ('vision-confidence',   'confidence',   '7', 'scale'),
        ],
    },
    {
        'id': 'idea_discovery', 'name': 'Idea Discovery', 'order': 2,
        'questions': [
            ('problem-experiences', 'problem-identification',
             'Experienced fragmented tooling pain firsthand.', 'textarea'),
            ('ideal-customer',      'customer-definition',
             'Early-stage founders who need structured guidance.', 'textarea'),
            ('market-opportunity',  'market-sizing',
             'Large and growing market in emerging markets.', 'textarea'),
        ],
    },
    {
        'id': 'market_research', 'name': 'Market Research', 'order': 3,
        'questions': [
            ('interviews-conducted', 'validation-method',
             'Conducted 8 customer discovery interviews.', 'textarea'),
            ('key-findings',         'validation-results',
             'Confirmed WTP of ~80 EUR/month with 6 of 8 founders.', 'textarea'),
        ],
    },
]


def seed():
    with app.app_context():
        now = datetime.utcnow()

        # ── Drop and recreate user ────────────────────────────────────────────
        existing = User.query.filter_by(username=USERNAME).first()
        if existing:
            # Delete associated data in dependency order (children before parents)
            UserSession.query.filter_by(user_id=existing.id).delete()
            UserAction.query.filter_by(user_id=existing.id).delete()
            EvidenceLedgerEntry.query.filter_by(user_id=existing.id).delete()
            MarketContext.query.filter_by(user_id=existing.id).delete()
            CompetitorEntry.query.filter_by(user_id=existing.id).delete()
            VentureRecord.query.filter_by(user_id=existing.id).delete()
            PhaseGate.query.filter_by(user_id=existing.id).delete()
            FounderReadinessProfile.query.filter_by(user_id=existing.id).delete()
            # AssessmentResponse has FK to Assessment — must delete responses first
            for a in Assessment.query.filter_by(user_id=existing.id).all():
                AssessmentResponse.query.filter_by(assessment_id=a.id).delete()
            Assessment.query.filter_by(user_id=existing.id).delete()
            db.session.delete(existing)
            db.session.commit()
            print(f'[seed_draft_phase3] Removed existing user: {USERNAME}')

        user = User(
            username=USERNAME,
            email=EMAIL,
            password_hash=generate_password_hash(PASSWORD),
            created_at=now,
        )
        db.session.add(user)
        db.session.flush()
        uid = user.id
        print(f'[seed_draft_phase3] Created user: {USERNAME}  id={uid}')

        # ── Completed phase gates for phases 1-3 ─────────────────────────────
        for i in range(1, 4):
            db.session.add(PhaseGate(
                user_id=uid,
                phase_number=i,
                status='COMPLETED',
                blockers=[],
                unlock_conditions=[{'condition': f'phase_{i}_completed', 'met': True}],
                unlocked_at=now,
                completed_at=now,
            ))
        # Phase 4 gate: DRAFT (in-progress)
        db.session.add(PhaseGate(
            user_id=uid,
            phase_number=4,
            status='DRAFT',
            blockers=[],
            unlock_conditions=[{'condition': 'phase_4_started', 'met': True}],
            unlocked_at=now,
            completed_at=None,
        ))

        # ── Founder readiness profile ─────────────────────────────────────────
        db.session.add(FounderReadinessProfile(
            user_id=uid,
            version=1,
            is_latest=True,
            financial_readiness_score=70,  financial_readiness_level=2,
            time_capacity_score=65,        time_capacity_level=2,
            personal_stability_score=75,   personal_stability_level=2,
            motivation_quality_score=85,   motivation_quality_level=1,
            skills_experience_score=70,    skills_experience_level=2,
            idea_clarity_score=80,         idea_clarity_level=1,
            founder_idea_fit_score=75,     founder_idea_fit_level=1,
            strategic_position_score=60,   strategic_position_level=2,
            evidence_quality_score=65,     evidence_quality_level=2,
            founder_market_fit_score=72,   founder_market_fit_level=1,
            market_validity_score=68,      market_validity_level=2,
            business_model_score=55,       business_model_level=3,
            network_mentorship_score=58,   network_mentorship_level=2,
            overall_readiness_level=2,
            recommended_route='CONTINUE',
            ai_narrative='Good early-stage founder. Phase 4 market deep-dive needed next.',
            created_at=now,
        ))

        # ── VentureRecord (required for Phase 2 gate: VALIDATED_COMPLETE) ─────
        db.session.add(VentureRecord(
            user_id=uid,
            is_active=True,
            version=1,
            problem_statement='Fragmented tooling causes founders to waste time on admin.',
            target_user_hypothesis='Early-stage founders who need structured guidance.',
            value_proposition='Structured co-founder that guides you to responsible action.',
        ))

        # ── Completed assessments for phases 1-3 ─────────────────────────────
        for phase in COMPLETED_PHASES:
            a = Assessment(
                user_id=uid,
                phase_id=phase['id'],
                phase_name=phase['name'],
                progress_percentage=100.0,
                is_completed=True,
                started_at=now,
                completed_at=now,
            )
            db.session.add(a)
            db.session.flush()
            for (qid, sec, val, rtype) in phase['questions']:
                db.session.add(AssessmentResponse(
                    assessment_id=a.id,
                    question_id=qid,
                    section_id=sec,
                    response_value=val,
                    response_type=rtype,
                    question_text=f'Question: {qid}',
                ))
            print(f'  Phase {phase["order"]}: {phase["name"]:30s}  {len(phase["questions"])} responses')

        # NOTE: No MarketContext / CompetitorEntry / EvidenceLedgerEntry created here.
        # Phase 3 assessment is 100% (DRAFT_COMPLETE) but has zero evidence.
        # Adding evidence would satisfy the Phase 3 gate → VALIDATED_COMPLETE, which
        # would make this user's state WRONG for the @s1-gates tests.

        # ── Pre-seed an EXECUTED action (history for Suite 5 evidence tests) ──
        exec_action = UserAction(
            user_id=uid,
            action_type='VALIDATION_OUTREACH',
            title='Pre-seeded executed validation outreach',
            phase_id='market_research',
            source='venture_state',
            source_version='seed_v0',
            rationale='Initial customer outreach for market validation.',
            approval_status='EXECUTED',
            proposed_at=now,
            approved_at=now,
            executed_at=now,
            executor_type='SEED',
            execution_is_mock=True,
            result_data={
                'artifact_type': 'SEED_VALIDATION_INTERVIEW',
                'message': 'Pre-seeded executed action.',
                'execution_mode': 'SEED',
            },
        )
        db.session.add(exec_action)
        db.session.commit()
        print(f'[seed_draft_phase3] Pre-seeded EXECUTED action id={exec_action.id}')

        # ── Create session token and save to /tmp ─────────────────────────────
        token = secrets.token_urlsafe(32)
        session = UserSession(
            user_id=uid,
            session_token=token,
            expires_at=now.replace(year=now.year + 1),
        )
        db.session.add(session)
        db.session.commit()

        token_file = '/tmp/playwright-draft-token.txt'
        try:
            with open(token_file, 'w') as f:
                f.write(token)
            print(f'[seed_draft_phase3] Token saved to {token_file}')
        except Exception as e:
            print(f'[seed_draft_phase3] WARNING: could not write token file: {e}')

        print(f'[seed_draft_phase3] Done. username={USERNAME} id={uid}')
        return uid


if __name__ == '__main__':
    seed()
