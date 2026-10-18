from src.routes import ai_routes
from src.routes.ai_routes import _insights_confidence


def test_insights_confidence_exposes_label_rationale_and_caveats():
    assessment_data = {
        'phases': [{'completed': True} for _ in range(7)],
        'responses': {
            'self_discovery': [
                {
                    'question_id': 'problem_statement',
                    'question_text': 'What problem are you solving?',
                    'response_value': 'Independent founders lose hours every week reconciling invoices manually.',
                }
                for _ in range(10)
            ],
        },
    }

    confidence = _insights_confidence(assessment_data)

    assert confidence['label'] == 'HIGH'
    assert confidence['score'] == 0.89
    assert confidence['rationale']
    assert isinstance(confidence['caveats'], list)
    assert confidence['label'] != 'VERIFIED'


def test_insights_report_returns_confidence_metadata(client, monkeypatch):
    registration = client.post('/api/auth/register', json={
        'username': 'confidence_founder',
        'email': 'confidence_founder@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).json
    consent_response = client.post('/api/v1/consent/grant', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={'categories': ['AI_PROCESSING', 'SENSITIVE_DATA']})
    assert consent_response.status_code == 201

    class Provider:
        groq_key = None
        groq_model = 'test-model'

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def probe_personal_cache_state(self, _user_id):
            return ai_routes.PersonalCacheState.AVAILABLE

        def generate_report(
            self,
            _user_id,
            _assessment_data,
            prompt=None,
            *,
            allow_provider_dispatch=True,
        ):
            return {'entrepreneur': {}, 'venture': {}, 'alignment': {}}

    monkeypatch.setattr(ai_routes, 'InsightsReportService', Provider)
    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: True)
    monkeypatch.setattr(ai_routes, 'collect_assessment_data', lambda _user_id: {
        'phases': [{'completed': True}],
        'responses': {'self_discovery': [{
            'question_id': 'problem_statement',
            'response_value': 'Founders need a faster way to reconcile invoices.',
        }]},
    })

    response = client.post('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    }, json={})

    assert response.status_code == 200, response.get_json()
    assert set(response.json['ai_confidence']) == {'label', 'score', 'rationale', 'can_act_on', 'caveats'}
