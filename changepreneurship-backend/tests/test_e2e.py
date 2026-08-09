"""
End-to-End Test Suite
Tests complete user journeys from registration to completion
"""
import pytest
import time

from src.models.assessment import Assessment, AssessmentResponse, db
from src.models.owner_audit_event import OwnerAuditEvent
from src.models.venture_record import VentureRecord
from tests.assessment_test_data import (
    authoritative_phase1_payload,
    complete_phase_responses,
    phase1_headers,
)


def _submit_current_phase(client, headers, phase_id):
    response = client.post(
        f'/api/assessment/{phase_id}/submit',
        headers=headers,
        json={'responses': complete_phase_responses(phase_id)},
    )
    assert response.status_code == 201, response.json
    return response


def _save_and_generate_dedicated_phase(
    client,
    headers,
    *,
    save_endpoint,
    submit_endpoint,
    phase_id,
    generated_status=201,
):
    responses = complete_phase_responses(phase_id)
    saved = client.patch(
        save_endpoint,
        headers=headers,
        json={'responses': responses},
    )
    assert saved.status_code == 200, saved.json
    generated = client.post(submit_endpoint, headers=headers)
    assert generated.status_code == generated_status, generated.json
    return generated


def _save_partial_assessment_response(client, headers, question_id, value):
    started = client.post(
        '/api/assessment/start/self_discovery',
        headers=headers,
    )
    assert started.status_code == 200
    return client.post(
        f"/api/assessment/{started.json['assessment']['id']}/response",
        headers=headers,
        json={
            'section_id': 'general',
            'question_id': question_id,
            'question_text': question_id,
            'response_type': 'json',
            'response_value': value,
        },
    )


def _assert_successful_deterministic_recommendations(response, user_id):
    assert response.status_code == 200, response.json
    payload = response.json
    assert payload['success'] is True

    recommendation_data = payload['data']
    assert recommendation_data['user_id'] == user_id
    assert recommendation_data['generation'] == {
        'mode': 'deterministic',
        'external_processing': False,
        'provider_insights_url': '/api/ai/insights-report',
    }
    assert recommendation_data['recommendations']
    assert all(
        isinstance(item.get('title'), str)
        and item['title'].strip()
        and isinstance(item.get('description'), str)
        and item['description'].strip()
        for item in recommendation_data['recommendations']
    )
    assert recommendation_data['next_steps']
    assert all(
        isinstance(item.get('action'), str)
        and item['action'].strip()
        and isinstance(item.get('description'), str)
        and item['description'].strip()
        for item in recommendation_data['next_steps']
    )


class TestFullUserJourney:
    """Test complete user journey from start to finish"""
    
    def test_new_user_complete_flow(self, client):
        """
        Complete the real Phase 1-7 gate chain and view the dashboard.

        This journey deliberately uses the same evidence and deliverable
        approval boundaries as production. It must never patch out phase
        authorization.
        """
        register_response = client.post('/api/auth/register', json={
            'username': 'journey_user',
            'email': 'journey@test.com',
            'password': 'SecurePass123!',
            'password_confirmation': 'SecurePass123!'
        })
        assert register_response.status_code == 201
        assert 'session_token' in register_response.json
        token = register_response.json['session_token']
        user_id = register_response.json['user']['id']
        headers = {'Authorization': f'Bearer {token}'}

        dashboard = client.get('/api/analytics/dashboard/overview', headers=headers)
        assert dashboard.status_code == 200
        assert dashboard.json['data']['overall_progress'] == 0
        assert dashboard.json['data']['completed_phases'] == 0

        phase1 = client.post('/api/v1/phase1/submit',
            headers=phase1_headers(token), json=authoritative_phase1_payload())
        assert phase1.status_code == 200

        phase2 = _submit_current_phase(client, headers, 'idea_discovery')
        assert phase2.json['bridge']['bridged'] is True

        phase3 = _submit_current_phase(client, headers, 'market_research')
        assert phase3.json['bridge']['bridged'] is True

        market_data = client.patch(
            '/api/v1/phase3/market-data',
            headers=headers,
            json={
                'target_segment': 'Founder-led service teams',
                'pain_intensity': 'HIGH',
                'willingness_to_pay': True,
                'estimated_price_range': '$49-$89/month',
                'market_timing': 'Teams are replacing manual workflows',
                'market_size_note': 'A reachable founder-led segment',
            },
        )
        assert market_data.status_code == 200, market_data.json
        competitor = client.post(
            '/api/v1/phase3/competitors',
            headers=headers,
            json={
                'name': 'Manual spreadsheets',
                'description': 'The incumbent workaround',
                'strengths': 'Flexible and familiar',
                'weaknesses': 'Error-prone and difficult to scale',
                'positioning': 'Low-cost substitute',
                'is_direct': False,
            },
        )
        assert competitor.status_code == 201, competitor.json

        for evidence in (
            {
                'evidence_type': 'INTERVIEW',
                'strength': 'DIRECT',
                'description': (
                    'A founder interview confirmed the recurring workflow pain.'
                ),
            },
            {
                'evidence_type': 'SIGNUP',
                'strength': 'BEHAVIORAL',
                'description': (
                    'A qualified founder joined the workflow pilot.'
                ),
            },
        ):
            added = client.post(
                '/api/v1/phase3/evidence',
                headers=headers,
                json=evidence,
            )
            assert added.status_code == 201, added.json

        authoritative_report = client.post(
            '/api/v1/phase3/submit',
            headers=headers,
        )
        assert authoritative_report.status_code == 200, authoritative_report.json
        assert authoritative_report.json['report'] is not None

        blueprint = _save_and_generate_dedicated_phase(
            client,
            headers,
            save_endpoint='/api/v1/phase4/pillars',
            submit_endpoint='/api/v1/phase4/submit',
            phase_id='business_pillars',
            generated_status=200,
        )
        assert blueprint.json['blueprint']['ready_for_concept_testing'] is True
        _submit_current_phase(client, headers, 'business_pillars')
        approved_blueprint = client.post(
            '/api/v1/deliverables/phase_4/approve',
            headers=headers,
            json={'approval_confirmed': True},
        )
        assert approved_blueprint.status_code == 200, approved_blueprint.json

        concept_result = _save_and_generate_dedicated_phase(
            client,
            headers,
            save_endpoint='/api/v1/phase5/concept-tests',
            submit_endpoint='/api/v1/phase5/submit',
            phase_id='product_concept_testing',
        )
        assert concept_result.json['adoption_signal'] != 'NONE'
        _submit_current_phase(client, headers, 'product_concept_testing')

        environment = _save_and_generate_dedicated_phase(
            client,
            headers,
            save_endpoint='/api/v1/phase6/business-dev',
            submit_endpoint='/api/v1/phase6/submit',
            phase_id='business_development',
        )
        assert environment.json['environment'] is not None
        _submit_current_phase(client, headers, 'business_development')
        approved_environment = client.post(
            '/api/v1/deliverables/phase_6/approve',
            headers=headers,
            json={'approval_confirmed': True},
        )
        assert approved_environment.status_code == 200, approved_environment.json

        prototype_report = _save_and_generate_dedicated_phase(
            client,
            headers,
            save_endpoint='/api/v1/phase7/prototype-test',
            submit_endpoint='/api/v1/phase7/submit',
            phase_id='business_prototype_testing',
        )
        assert prototype_report.json['report'] is not None
        _submit_current_phase(client, headers, 'business_prototype_testing')
        
        final_dashboard = client.get('/api/analytics/dashboard/overview', headers=headers)
        assert final_dashboard.status_code == 200
        final_data = final_dashboard.json['data']
        canonical_response = client.post(
            '/api/v1/venture/state/refresh',
            headers=headers,
        )
        assert canonical_response.status_code == 200, canonical_response.json
        canonical_state = canonical_response.json['venture_state']
        assert canonical_state['validated_complete_phases'] == list(range(1, 8)), (
            canonical_state['phase_gates']
        )
        assert final_data['completed_phases'] == 7, canonical_state['phase_gates']
        assert final_data['validated_completed_phases'] == 7
        assert final_data['form_completed_phases'] == 7
        assert final_data['overall_progress'] == 100.0
        
        profile = client.get('/api/analytics/dashboard/entrepreneur-profile', headers=headers)
        assert profile.status_code == 200
        
        recommendations = client.get(
            f'/api/ai/recommendations/{user_id}',
            headers=headers,
        )
        _assert_successful_deterministic_recommendations(
            recommendations,
            user_id,
        )
        
        responses = client.get('/api/assessment/responses', headers=headers)
        assert responses.status_code == 200
        
        export = client.get('/api/v1/privacy/export', headers=headers)
        assert export.status_code == 200
        assert export.json['profile']['id'] == user_id

        health = client.get('/api/health')
        assert health.status_code == 200
        assert health.json == {'status': 'ok'}


class TestPartialJourney:
    """Test partial completion scenarios"""
    
    def test_save_and_resume(self, client):
        """User should be able to save progress and resume later"""
        # Register
        client.post('/api/auth/register', json={
            'username': 'resume_user',
            'email': 'resume@test.com',
            'password': 'Pass1234567!',
            'password_confirmation': 'Pass1234567!'
        })
        
        # Login
        login1 = client.post('/api/auth/login', json={
            'username': 'resume_user',
            'password': 'Pass1234567!'
        })
        token1 = login1.json['session_token']
        headers1 = {'Authorization': f'Bearer {token1}'}
        
        # Complete first phase
        submitted = client.post('/api/v1/phase1/submit',
            headers=phase1_headers(token1),
            json=authoritative_phase1_payload())
        assert submitted.status_code == 200
        
        # Check progress
        progress1 = client.get('/api/analytics/dashboard/overview', headers=headers1)
        initial_progress = progress1.json['data']['overall_progress']
        assert initial_progress > 0
        
        # Logout (simulate)
        client.post('/api/auth/logout', headers=headers1)
        
        # Login again (new session)
        login2 = client.post('/api/auth/login', json={
            'username': 'resume_user',
            'password': 'Pass1234567!'
        })
        token2 = login2.json['session_token']
        headers2 = {'Authorization': f'Bearer {token2}'}
        
        # Progress should be persisted
        progress2 = client.get('/api/analytics/dashboard/overview', headers=headers2)
        resumed_progress = progress2.json['data']['overall_progress']
        assert resumed_progress == initial_progress
        
        print("\n✅ SAVE AND RESUME TEST PASSED")


class TestDataConsistency:
    """Test data consistency across sessions"""
    
    def test_response_consistency(self, client):
        """Responses should be consistent across multiple retrievals"""
        # Setup user
        client.post('/api/auth/register', json={
            'username': 'consistency_test',
            'email': 'consist@test.com',
            'password': 'Pass1234567!',
            'password_confirmation': 'Pass1234567!'
        })
        login = client.post('/api/auth/login', json={
            'username': 'consistency_test',
            'password': 'Pass1234567!'
        })
        token = login.json['session_token']
        headers = {'Authorization': f'Bearer {token}'}
        
        # Submit data
        test_data = {
            'responses': {
                'question_1': 5,
                'question_2': 'test answer',
                'question_3': [1, 2, 3]
            }
        }
        saved = _save_partial_assessment_response(
            client,
            headers,
            'question_1',
            test_data['responses'],
        )
        assert saved.status_code == 200
        
        # Retrieve multiple times
        get1 = client.get('/api/assessment/responses', headers=headers)
        time.sleep(0.1)
        get2 = client.get('/api/assessment/responses', headers=headers)
        time.sleep(0.1)
        get3 = client.get('/api/assessment/responses', headers=headers)
        
        # All should return same data
        assert get1.json == get2.json == get3.json
        
        print("\n✅ DATA CONSISTENCY TEST PASSED")


class TestConcurrentUsers:
    """Test multiple users working simultaneously"""
    
    def test_multiple_users_isolated_data(self, client):
        """Multiple users should have isolated data"""
        # Create user 1
        client.post('/api/auth/register', json={
            'username': 'user1',
            'email': 'user1@test.com',
            'password': 'Pass1234567!',
            'password_confirmation': 'Pass1234567!'
        })
        login1 = client.post('/api/auth/login', json={
            'username': 'user1',
            'password': 'Pass1234567!'
        })
        token1 = login1.json['session_token']
        headers1 = {'Authorization': f'Bearer {token1}'}
        
        # Create user 2
        client.post('/api/auth/register', json={
            'username': 'user2',
            'email': 'user2@test.com',
            'password': 'Pass1234567!',
            'password_confirmation': 'Pass1234567!'
        })
        login2 = client.post('/api/auth/login', json={
            'username': 'user2',
            'password': 'Pass1234567!'
        })
        token2 = login2.json['session_token']
        headers2 = {'Authorization': f'Bearer {token2}'}
        
        # User 1 submits data
        first_saved = _save_partial_assessment_response(
            client,
            headers1,
            'user-data',
            {'user': 'one', 'data': 1},
        )
        
        # User 2 submits different data
        second_saved = _save_partial_assessment_response(
            client,
            headers2,
            'user-data',
            {'user': 'two', 'data': 2},
        )
        assert first_saved.status_code == 200
        assert second_saved.status_code == 200
        
        # Verify isolation
        user1_data = client.get('/api/assessment/responses', headers=headers1)
        user2_data = client.get('/api/assessment/responses', headers=headers2)
        
        # Data should be different
        assert user1_data.json != user2_data.json
        
        print("\n✅ CONCURRENT USERS ISOLATION TEST PASSED")


class TestErrorRecovery:
    """Test system recovery from errors"""
    
    def test_phase2_bridge_failure_rolls_back_to_persisted_partial_state(
        self,
        app,
        client,
        monkeypatch,
    ):
        """A canonical Phase 2 bridge failure must rollback every new write."""
        registered = client.post('/api/auth/register', json={
            'username': 'rollback_test',
            'email': 'rollback@test.com',
            'password': 'Pass1234567!',
            'password_confirmation': 'Pass1234567!'
        })
        assert registered.status_code == 201
        token = registered.json['session_token']
        user_id = registered.json['user']['id']
        headers = {'Authorization': f'Bearer {token}'}

        phase1 = client.post(
            '/api/v1/phase1/submit',
            headers=phase1_headers(token),
            json=authoritative_phase1_payload(),
        )
        assert phase1.status_code == 200

        started = client.post(
            '/api/assessment/start/idea_discovery',
            headers=headers,
        )
        assert started.status_code == 200
        assessment_id = started.json['assessment']['id']
        original_answer = 'Original persisted founder problem'
        saved = client.post(
            f'/api/assessment/{assessment_id}/response',
            headers=headers,
            json={
                'section_id': 'general',
                'question_id': 'problem-experiences',
                'question_text': 'problem-experiences',
                'response_type': 'text',
                'response_value': original_answer,
            },
        )
        assert saved.status_code == 200

        with app.app_context():
            assessment = db.session.get(Assessment, assessment_id)
            baseline_assessment_state = (
                assessment.is_completed,
                assessment.progress_percentage,
                assessment.completed_at,
                assessment.get_assessment_data(),
            )
            baseline_responses = {
                row.question_id: row.get_response_value()
                for row in AssessmentResponse.query.filter_by(
                    assessment_id=assessment_id
                ).all()
            }
            baseline_venture_ids = [
                venture.id
                for venture in VentureRecord.query.filter_by(
                    user_id=user_id
                ).all()
            ]
            baseline_event_count = OwnerAuditEvent.query.filter_by(
                user_id=user_id
            ).count()

        def fail_phase2_bridge(*_args, **_kwargs):
            raise RuntimeError('forced canonical Phase 2 bridge failure')

        monkeypatch.setattr(
            'src.services.phase2_artifact_service.'
            'Phase2ArtifactService.persist',
            fail_phase2_bridge,
        )
        failed = client.post(
            '/api/assessment/idea_discovery/submit',
            headers=headers,
            json={
                'responses': complete_phase_responses(
                    'idea_discovery',
                    **{
                        'problem-experiences': (
                            'This replacement must be rolled back'
                        ),
                    },
                ),
            },
        )

        assert failed.status_code == 500
        with app.app_context():
            db.session.expire_all()
            assessment = db.session.get(Assessment, assessment_id)
            assert (
                assessment.is_completed,
                assessment.progress_percentage,
                assessment.completed_at,
                assessment.get_assessment_data(),
            ) == baseline_assessment_state
            assert {
                row.question_id: row.get_response_value()
                for row in AssessmentResponse.query.filter_by(
                    assessment_id=assessment_id
                ).all()
            } == baseline_responses == {
                'problem-experiences': original_answer,
            }
            assert [
                venture.id
                for venture in VentureRecord.query.filter_by(
                    user_id=user_id
                ).all()
            ] == baseline_venture_ids
            assert OwnerAuditEvent.query.filter_by(
                user_id=user_id
            ).count() == baseline_event_count


class TestFullStackIntegration:
    """Test full stack integration (backend + database + services)"""
    
    def test_ai_pipeline(self, client):
        """Test AI recommendation pipeline"""
        # Setup completed user
        registration = client.post('/api/auth/register', json={
            'username': 'ai_pipeline',
            'email': 'ai@test.com',
            'password': 'Pass1234567!',
            'password_confirmation': 'Pass1234567!'
        })
        assert registration.status_code == 201
        user_id = registration.json['user']['id']
        login = client.post('/api/auth/login', json={
            'username': 'ai_pipeline',
            'password': 'Pass1234567!'
        })
        token = login.json['session_token']
        headers = {'Authorization': f'Bearer {token}'}
        
        # Submit minimal data to trigger AI
        phase1 = client.post('/api/v1/phase1/submit',
            headers=phase1_headers(token),
            json=authoritative_phase1_payload())
        assert phase1.status_code == 200
        
        # Request AI recommendations
        ai_response = client.get(
            f'/api/ai/recommendations/{user_id}',
            headers=headers,
        )
        _assert_successful_deterministic_recommendations(ai_response, user_id)
        print("\n✅ AI PIPELINE TEST PASSED")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
