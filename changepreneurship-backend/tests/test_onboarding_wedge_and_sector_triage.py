from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from src.models.assessment import Assessment, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.onboarding import OnboardingSnapshot
from src.models.user_action import UserAction
from src.models.venture_record import VentureRecord
from src.models.vos_records import MetricRecord
from src.services.meaningful_activity_service import (
    METRIC_WEDGE_FIRST_VALUE_CLARITY,
    METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE,
    meaningful_activity_service,
)
from src.services.sector_taxonomy import BASE_LAUNCH_TIERS, SECTOR_FAMILIES
from src.services.venture_architecture_service import VentureArchitectureService


def _register(client, username):
    res = client.post(
        '/api/auth/register',
        json={
            'username': username,
            'email': f'{username}@example.test',
            'password': 'Password12345!',
            'password_confirmation': 'Password12345!',
        },
    )
    assert res.status_code == 201
    return res.json


def _headers(reg):
    return {'Authorization': f"Bearer {reg['session_token']}"}


def _base_answers():
    return {
        'q_problem': 'Independent clinics waste four hours weekly chasing manual patient intake forms.',
        'q_who': 'Independent physiotherapy practices in Utrecht with 2-10 clinicians',
        'q_evidence': 'none',
        'q_runway': 'underThreeMonths',
        'q_time': 'fiveToFifteenHours',
        'q_fear': 'Building software nobody pays for',
        'q_regulatory': 'no',
    }


@pytest.mark.parametrize('sector', SECTOR_FAMILIES, ids=lambda item: item['id'])
def test_intake_accepts_all_25_sectors_and_computes_deterministic_tier(app, client, sector):
    reg = _register(client, f"sec-{sector['id'][:18]}")
    res = client.post(
        '/api/v1/onboarding/intake',
        headers=_headers(reg),
        json={
            'starting_point': 'clear_idea',
            'answers': {
                **_base_answers(),
                'q_problem': 'Small accounting firms spend hours reconciling spreadsheet exports every week.',
                'q_who': 'Independent bookkeepers in Rotterdam with 5-20 SME clients',
            },
            'sector_family': sector['id'],
            'entity_track': 'COMMERCIAL',
        },
    )
    assert res.status_code == 201
    data = res.json
    assert data['sector_family'] == sector['id']
    triage = data['sector_triage']
    assert triage['sector_family'] == sector['id']
    assert triage['resolved_tier'] >= BASE_LAUNCH_TIERS[sector['id']]
    if BASE_LAUNCH_TIERS[sector['id']] >= 3:
        assert triage['requires_professional_review'] is True
        assert data['recommended_phase'] == 1
    else:
        assert triage['requires_professional_review'] is False


def test_stichting_track_syncs_venture_record_and_rejects_invalid_triage_inputs(app, client):
    reg = _register(client, 'stichting-wedge-user')
    user_id = reg['user']['id']
    with app.app_context():
        venture = VentureRecord(user_id=user_id, is_active=True, idea_raw='Neighborhood repair hub')
        db.session.add(venture)
        db.session.commit()

    bad_sector = client.post(
        '/api/v1/onboarding/intake',
        headers=_headers(reg),
        json={'starting_point': 'impact', 'answers': _base_answers(), 'sector_family': 'not_a_real_sector'},
    )
    assert bad_sector.status_code == 400

    bad_track = client.post(
        '/api/v1/onboarding/intake',
        headers=_headers(reg),
        json={'starting_point': 'impact', 'answers': _base_answers(), 'entity_track': 'CHARITY_X'},
    )
    assert bad_track.status_code == 400

    res = client.post(
        '/api/v1/onboarding/intake',
        headers=_headers(reg),
        json={
            'starting_point': 'impact',
            'answers': {
                **_base_answers(),
                'q_problem': 'Elderly residents struggle to coordinate neighborhood repairs safely.',
                'q_who': 'Community centers and elderly residents in Haarlem',
            },
            'entity_track': 'STICHTING',
            'sector_family': 'social_impact_nonprofit_civic',
            'persona_context': {
                'constraints': ['low_resource', 'side_hustle'],
                'non_technical': True,
            },
            'time_to_credible_route_seconds': 420,
            'first_value_clarity': 5,
        },
    )
    assert res.status_code == 201
    payload = res.json
    assert payload['entity_track'] == 'STICHTING'
    assert payload['persona_triage']['pacing_mode'] == 'ZERO_COST_VALIDATION'
    assert 'stichting' in payload['recommended_outreach_draft']['message_body'].lower()
    assert payload['wedge_stage'] == 'checkup_completed'
    assert payload['unlocked_component_tiers'] == ['core_wedge']

    with app.app_context():
        snap = OnboardingSnapshot.query.filter_by(user_id=user_id).one()
        assert snap.raw_intake['entity_track'] == 'STICHTING'
        assert snap.raw_intake['sector_family'] == 'social_impact_nonprofit_civic'
        assert all(isinstance(v, str) for v in snap.raw_intake['answers'].values())

        synced_venture = VentureRecord.query.filter_by(user_id=user_id, is_active=True).one()
        assert synced_venture.entity_track == 'STICHTING'
        assert synced_venture.venture_type == 'NONPROFIT'
        assert synced_venture.sector == 'social_impact_nonprofit_civic'

        metrics = MetricRecord.query.filter_by(user_id=user_id).all()
        by_type = {m.metric_type: m for m in metrics}
        assert by_type[METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE].metric_value == 420.0
        assert by_type[METRIC_WEDGE_FIRST_VALUE_CLARITY].metric_value == 100.0
        cohort_key = by_type[METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE].cohort_key
        assert 'stichting-wedge-user' not in cohort_key
        assert 'Haarlem' not in cohort_key

        summary = meaningful_activity_service.get_wedge_telemetry_summary(user_id=user_id)
        assert summary['within_15_min_target'] is True
        assert summary['meets_80_pct_clarity_target'] is True


def test_progressive_component_tiers_require_direct_or_behavioral_evidence(app, client):
    reg = _register(client, 'progressive-tiers-founder')
    user_id = reg['user']['id']

    with app.app_context():
        full_cat = VentureArchitectureService.catalogue(user_id)
        assert full_cat['summary']['total'] == 44

        prog_0 = VentureArchitectureService.progressive_catalogue(user_id)
        assert prog_0['summary']['total'] == 5
        assert {c['id'] for c in prog_0['components']} == set(VentureArchitectureService.CORE_WEDGE_COMPONENT_IDS)
        assert prog_0['summary']['unlocked_tiers'] == ['core_wedge']

        # AI_RESEARCH and stale DIRECT evidence must NOT unlock Tier 2
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            phase=3,
            evidence_type='DESK_STUDY',
            strength='AI_RESEARCH',
            description='AI market summary only',
        ))
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            phase=3,
            evidence_type='INTERVIEW',
            strength='DIRECT',
            description='Old stale interview',
            stale_at=datetime.utcnow() - timedelta(days=1),
        ))
        db.session.commit()

        prog_still_0 = VentureArchitectureService.progressive_catalogue(user_id)
        assert prog_still_0['summary']['total'] == 5

        # Override preview unlocks viewing all 44 without altering unlocked_tiers
        prog_override = VentureArchitectureService.progressive_catalogue(user_id, founder_preview_override=True)
        assert prog_override['summary']['total'] == 44
        assert prog_override['summary']['unlocked_tiers'] == ['core_wedge']
        assert prog_override['summary']['founder_preview_override'] is True

        # 1 fresh DIRECT evidence unlocks Tier 2 (validation_and_offer)
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            phase=3,
            evidence_type='INTERVIEW',
            strength='DIRECT',
            description='Interview #1 confirmed weekly manual bottleneck.',
        ))
        db.session.commit()
        prog_1 = VentureArchitectureService.progressive_catalogue(user_id)
        assert prog_1['summary']['total'] == 19
        assert prog_1['summary']['unlocked_tiers'] == ['core_wedge', 'validation_and_offer']

        # 2nd fresh BEHAVIORAL evidence unlocks Tier 3 (all 44)
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            phase=3,
            evidence_type='PILOT',
            strength='BEHAVIORAL',
            description='Signed pilot letter from clinic #2.',
        ))
        db.session.commit()
        prog_2 = VentureArchitectureService.progressive_catalogue(user_id)
        assert prog_2['summary']['total'] == 44
        assert prog_2['summary']['unlocked_tiers'] == ['core_wedge', 'validation_and_offer', 'full_architecture']


def test_draft_complete_assessment_without_direct_evidence_stays_on_core_wedge(app, client):
    reg = _register(client, 'draft-complete-no-bypass')
    user_id = reg['user']['id']

    with app.app_context():
        # DRAFT_COMPLETE questionnaire + AI_RESEARCH evidence must NEVER unlock Tier 2 or Tier 3
        db.session.add(Assessment(
            user_id=user_id,
            phase_id='self_discovery',
            phase_name='Self Discovery',
            is_completed=True,
            progress_percentage=100.0,
        ))
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            phase=3,
            evidence_type='DESK_STUDY',
            strength='AI_RESEARCH',
            description='AI-generated summary without customer validation',
        ))
        db.session.commit()

        assert VentureArchitectureService._has_validated_phase(user_id) is False
        prog = VentureArchitectureService.progressive_catalogue(user_id)
        assert prog['summary']['total'] == 5
        assert prog['summary']['unlocked_tiers'] == ['core_wedge']
        assert {c['id'] for c in prog['components']} == set(VentureArchitectureService.CORE_WEDGE_COMPONENT_IDS)

        state = client.get('/api/v1/onboarding/state', headers=_headers(reg))
        assert state.status_code == 200
        assert state.json['unlocked_component_tiers'] == ['core_wedge']
        assert state.json['unlocked_component_count'] == 5


def test_wedge_state_progression_and_hash_locked_validation_outreach(app, client):
    # Anonymous guard
    assert client.post('/api/v1/onboarding/wedge-outreach', json={}).status_code == 401
    assert client.post('/api/v1/onboarding/wedge-preview', json={'founder_preview_override': True}).status_code == 401

    reg = _register(client, 'wedge-flow-founder')
    user_id = reg['user']['id']

    # Pre-onboarding state
    s0 = client.get('/api/v1/onboarding/state', headers=_headers(reg))
    assert s0.status_code == 200
    assert s0.json['completed'] is False
    assert s0.json['wedge_stage'] == 'not_started'

    # Complete checkup
    intake = client.post(
        '/api/v1/onboarding/intake',
        headers=_headers(reg),
        json={
            'starting_point': 'clear_idea',
            'answers': {
                **_base_answers(),
                'q_problem': 'Local bike shops lose bookings because customers wait days for quotes.',
                'q_who': 'Independent bicycle repair shops in Utrecht',
            },
            'sector_family': 'local_services_trades',
            'entity_track': 'COMMERCIAL',
        },
    )
    assert intake.status_code == 201
    s1 = client.get('/api/v1/onboarding/state', headers=_headers(reg))
    assert s1.json['wedge_stage'] == 'checkup_completed'
    assert s1.json['unlocked_component_count'] == 5
    assert s1.json['total_component_count'] == 44

    # Toggle founder preview override via API
    prev_res = client.post(
        '/api/v1/onboarding/wedge-preview',
        headers=_headers(reg),
        json={'founder_preview_override': True},
    )
    assert prev_res.status_code == 200
    assert prev_res.json['founder_preview_override'] is True
    assert prev_res.json['unlocked_component_count'] == 44

    # Queue pre-populated validation email draft
    outreach = client.post(
        '/api/v1/onboarding/wedge-outreach',
        headers=_headers(reg),
        json={
            'recipient_email': 'owner@bikeshop-utrecht.example',
            'subject': intake.json['recommended_outreach_draft']['subject'],
            'message_body': intake.json['recommended_outreach_draft']['message_body'],
        },
    )
    assert outreach.status_code == 201
    action = outreach.json['action']
    assert action['approval_status'] == 'PROPOSED'
    assert action['action_type'] == 'SEND_VALIDATION_OUTREACH'
    assert outreach.json['wedge_stage'] == 'first_outreach_prepared'

    # R2 payload-hash lock: approving without acknowledged_content_hash MUST fail closed
    unacked = client.post(
        f"/api/v1/actions/{action['id']}/approve",
        headers=_headers(reg),
        json={},
    )
    assert unacked.status_code == 409
    assert unacked.json['error_code'] == 'ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED'

    # Approve with exact content_hash
    acked = client.post(
        f"/api/v1/actions/{action['id']}/approve",
        headers=_headers(reg),
        json={'acknowledged_content_hash': action['content_hash']},
    )
    assert acked.status_code == 200
    s2 = client.get('/api/v1/onboarding/state', headers=_headers(reg))
    assert s2.json['wedge_stage'] == 'first_outreach_approved_and_sent'

    # Log 1st direct evidence -> first_evidence_logged
    with app.app_context():
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            phase=3,
            evidence_type='INTERVIEW',
            strength='DIRECT',
            description='Shop owner confirmed 6 missed quotes per week.',
        ))
        db.session.commit()
    s3 = client.get('/api/v1/onboarding/state', headers=_headers(reg))
    assert s3.json['wedge_stage'] == 'first_evidence_logged'
    assert s3.json['unlocked_component_tiers'] == ['core_wedge', 'validation_and_offer']

    # Log 2nd direct evidence -> unlocked_tiers
    with app.app_context():
        db.session.add(EvidenceLedgerEntry(
            user_id=user_id,
            phase=3,
            evidence_type='INTERVIEW',
            strength='BEHAVIORAL',
            description='Shop #2 requested pilot link.',
        ))
        db.session.commit()
    s4 = client.get('/api/v1/onboarding/state', headers=_headers(reg))
    assert s4.json['wedge_stage'] == 'unlocked_tiers'
    assert s4.json['unlocked_component_tiers'] == ['core_wedge', 'validation_and_offer', 'full_architecture']
