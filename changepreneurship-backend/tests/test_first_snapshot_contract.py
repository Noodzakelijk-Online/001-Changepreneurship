import json
from pathlib import Path

import pytest

import src.routes.professional_review as professional_review_routes
from src.models.assessment import db
from src.models.founder_profile import FounderReadinessProfile
from src.models.onboarding import OnboardingSnapshot
from src.models.venture_record import VentureRecord
from src.services.first_snapshot_service import (
    FirstSnapshotService,
    _REGULATED_KEYWORDS,
    _has_problem_statement,
    _has_specific_audience,
)
from src.services.founder_operating_matrix_service import (
    FounderOperatingMatrixService,
)
from src.services.professional_review_service import (
    ProfessionalReviewService,
    _DOMAIN_RULES,
)


BASE_ANSWERS = {
    'q_problem': 'Independent founders lose hours reconciling invoices manually.',
    'q_who': 'Independent service founders with recurring customers.',
    'q_fear': 'Running out of time before proving demand.',
}
REGULATORY_CASES = json.loads(
    Path(__file__).with_name('onboarding_regulatory_cases.json').read_text(
        encoding='utf-8',
    ),
)
READINESS_CASES = json.loads(
    Path(__file__).with_name('onboarding_readiness_cases.json').read_text(
        encoding='utf-8',
    ),
)


def _professional_review_body(size):
    body = json.dumps({'text': 'A general workflow tool.'}).encode('utf-8')
    assert len(body) <= size
    return body + (b' ' * (size - len(body)))


def _professional_review_headers(client, suffix):
    registration = client.post('/api/auth/register', json={
        'username': f'professional-review-{suffix}',
        'email': f'professional-review-{suffix}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).json
    return {
        'Authorization': f"Bearer {registration['session_token']}",
        'Content-Type': 'application/json',
    }


@pytest.mark.parametrize('regulatory', ['yes', 'unsure'])
def test_regulatory_select_choices_fail_closed(regulatory):
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'validated',
            'q_runway': 'sixPlusMonths',
            'q_time': 'fifteenPlusHours',
            'q_regulatory': regulatory,
        },
    )

    assert snapshot['is_regulated'] is True
    assert snapshot['initial_phase_route'] == 1
    assert snapshot['regulatory_caution']


@pytest.mark.parametrize(
    'case',
    READINESS_CASES,
    ids=[case['id'] for case in READINESS_CASES],
)
def test_readiness_boundaries_match_the_frontend_contract(case):
    assert _has_problem_statement(case['problem']) is case['expected_has_problem']
    assert _has_specific_audience(case['audience']) is case['expected_has_who']


@pytest.mark.parametrize(
    'case',
    REGULATORY_CASES,
    ids=[case['id'] for case in REGULATORY_CASES],
)
def test_regulatory_text_uses_exact_normalized_token_contract(case):
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_problem': case['text'],
            'q_regulatory': 'no',
        },
    )

    assert snapshot['is_regulated'] is case['expected']
    assert snapshot['initial_phase_route'] == (1 if case['expected'] else 2)
    assert bool(snapshot['regulatory_caution']) is case['expected']


@pytest.mark.parametrize(
    'case',
    REGULATORY_CASES,
    ids=[f"operating-matrix-{case['id']}" for case in REGULATORY_CASES],
)
def test_operating_matrix_uses_the_same_regulatory_text_contract(case):
    regulated = FounderOperatingMatrixService()._check_regulated({
        'raw_intake': {
            'q_problem': case['text'],
            'q_regulatory': 'no',
        },
    })

    assert regulated is case['expected']


@pytest.mark.parametrize('regulatory', ['yes', 'unsure'])
def test_operating_matrix_respects_explicit_regulatory_choices(regulatory):
    regulated = FounderOperatingMatrixService()._check_regulated({
        'raw_intake': {'q_regulatory': regulatory},
    })

    assert regulated is True


@pytest.mark.parametrize(
    'case',
    REGULATORY_CASES,
    ids=[f"professional-review-{case['id']}" for case in REGULATORY_CASES],
)
def test_professional_review_uses_the_same_normalized_text_contract(case):
    result = ProfessionalReviewService().detect(case['text'])

    assert result['is_regulated'] is case['expected']


def test_onboarding_taxonomy_covers_every_professional_review_keyword():
    professional_keywords = {
        keyword
        for rule in _DOMAIN_RULES
        for keyword in rule['keywords']
    }

    assert professional_keywords <= set(_REGULATED_KEYWORDS)
    assert 'sec' not in professional_keywords
    assert 'sec' not in _REGULATED_KEYWORDS


@pytest.mark.parametrize(
    ('text', 'expected_domain'),
    (
        ('Hospitals need scheduling support.', 'MEDICAL_HEALTH'),
        ('Contracts for early-stage startups.', 'LEGAL'),
        ('Payment processing for independent shops.', 'FINANCE_REGULATED'),
        ('Public service scheduling for residents.', 'PUBLIC_SECTOR'),
    ),
)
def test_professional_review_keeps_domain_safeguards_for_inflections(
    text,
    expected_domain,
):
    result = ProfessionalReviewService().detect(text)

    assert result['is_regulated'] is True
    assert result['domain'] == expected_domain
    assert result['review_pack']
    assert result['compliance_notes']


def test_professional_review_get_uses_owner_canonical_venture_only(app, client):
    owner_headers = _professional_review_headers(client, 'get-owner')
    other_headers = _professional_review_headers(client, 'get-other')
    owner_token = owner_headers['Authorization'].removeprefix('Bearer ')
    other_token = other_headers['Authorization'].removeprefix('Bearer ')

    with app.app_context():
        from src.models.assessment import UserSession

        owner_id = UserSession.query.filter_by(session_token=owner_token).one().user_id
        other_id = UserSession.query.filter_by(session_token=other_token).one().user_id
        db.session.add_all((
            VentureRecord(
                user_id=owner_id,
                idea_raw='A medical diagnosis app for hospital patients.',
            ),
            VentureRecord(
                user_id=other_id,
                idea_raw='A general project planning tool.',
            ),
        ))
        db.session.commit()

    owner_response = client.get(
        '/api/v1/professional-review',
        headers=owner_headers,
    )
    other_response = client.get(
        '/api/v1/professional-review',
        headers=other_headers,
    )

    assert owner_response.status_code == 200
    assert owner_response.json['is_regulated'] is True
    assert owner_response.json['domain'] == 'MEDICAL_HEALTH'
    assert owner_response.json['external_ready_blocked'] is True
    assert other_response.status_code == 200
    assert other_response.json['is_regulated'] is False
    assert other_response.json['external_ready_blocked'] is False


def test_professional_review_get_uses_canonical_blocker_reason(app, client):
    headers = _professional_review_headers(client, 'get-blocker')
    token = headers['Authorization'].removeprefix('Bearer ')

    with app.app_context():
        from src.models.assessment import UserSession

        user_id = UserSession.query.filter_by(session_token=token).one().user_id
        db.session.add(FounderReadinessProfile(
            user_id=user_id,
            active_blockers=[{
                'type': 'professional_review',
                'reason': 'HIPAA review is required for this healthcare workflow.',
                'unlock_condition': 'Obtain qualified medical privacy review.',
            }],
        ))
        db.session.commit()

    response = client.get(
        '/api/v1/professional-review',
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json['is_regulated'] is True
    assert response.json['domain'] == 'MEDICAL_HEALTH'
    assert response.json['external_ready_blocked'] is True


def test_professional_review_endpoint_rejects_non_object_json(
    client,
    monkeypatch,
):
    registration = client.post('/api/auth/register', json={
        'username': 'professional-review-shape-founder',
        'email': 'professional-review-shape-founder@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).json
    monkeypatch.setattr(
        professional_review_routes._review_svc,
        'detect',
        lambda _text: pytest.fail('invalid request reached the review service'),
    )

    response = client.post(
        '/api/v1/professional-review/check',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json=['SEC'],
    )

    assert response.status_code == 400
    assert response.json['error'] == 'Request body must be a JSON object'


@pytest.mark.parametrize(
    ('text_length', 'expected_status'),
    (
        (professional_review_routes.MAX_PROFESSIONAL_REVIEW_TEXT_CHARS, 200),
        (professional_review_routes.MAX_PROFESSIONAL_REVIEW_TEXT_CHARS + 1, 400),
    ),
    ids=('exact-text-limit', 'over-text-limit'),
)
def test_professional_review_endpoint_bounds_text(
    client,
    text_length,
    expected_status,
):
    response = client.post(
        '/api/v1/professional-review/check',
        headers=_professional_review_headers(client, f'text-{text_length}'),
        json={'text': 'x' * text_length},
    )

    assert response.status_code == expected_status


@pytest.mark.parametrize(
    'lengthless',
    (False, True),
    ids=('content-length', 'lengthless'),
)
@pytest.mark.parametrize(
    ('body_size', 'expected_status'),
    (
        (professional_review_routes.MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES, 200),
        (
            professional_review_routes.MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES + 1,
            413,
        ),
    ),
    ids=('exact-body-limit', 'over-body-limit'),
)
def test_professional_review_endpoint_bounds_declared_and_lengthless_bodies(
    client,
    monkeypatch,
    lengthless,
    body_size,
    expected_status,
):
    headers = _professional_review_headers(
        client,
        f'body-{body_size}-{lengthless}',
    )
    if expected_status == 413:
        monkeypatch.setattr(
            professional_review_routes._review_svc,
            'detect',
            lambda _text: pytest.fail(
                'oversized request reached the review service'
            ),
        )
    request_kwargs = {
        'method': 'POST',
        'headers': headers,
        'data': _professional_review_body(body_size),
    }
    if lengthless:
        request_kwargs['environ_overrides'] = {
            'CONTENT_LENGTH': '',
            'wsgi.input_terminated': True,
        }

    response = client.open(
        '/api/v1/professional-review/check',
        **request_kwargs,
    )

    assert response.status_code == expected_status


def test_professional_review_endpoint_rejects_deep_json_without_500(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        professional_review_routes._review_svc,
        'detect',
        lambda _text: pytest.fail('deep request reached the review service'),
    )
    body = ('{"nested":' * 5_000) + 'null' + ('}' * 5_000)
    assert len(body.encode('utf-8')) < (
        professional_review_routes.MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES
    )

    response = client.post(
        '/api/v1/professional-review/check',
        headers=_professional_review_headers(client, 'deep-json'),
        data=body,
    )

    assert response.status_code == 400
    assert response.json['error'] == 'Request body is too deeply nested'


def test_professional_review_depth_check_ignores_braces_inside_text(client):
    response = client.post(
        '/api/v1/professional-review/check',
        headers=_professional_review_headers(client, 'quoted-braces'),
        json={'text': ('{' * 5_000) + ('}' * 5_000)},
    )

    assert response.status_code == 200


def test_low_select_choices_do_not_become_positive_signals():
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'personalExperience',
            'q_runway': 'underThreeMonths',
            'q_time': 'underFiveHours',
            'q_regulatory': 'no',
        },
    )

    assert snapshot['founder_readiness'] == 'MEDIUM'
    assert snapshot['evidence_signal'] == 'NONE'
    assert snapshot['has_evidence'] is False
    assert any('runway' in risk.lower() for risk in snapshot['all_risks'])
    assert any('time' in risk.lower() for risk in snapshot['all_risks'])


def test_positive_select_choices_preserve_validated_evidence():
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'validated',
            'q_runway': 'threeToSixMonths',
            'q_time': 'fiveToFifteenHours',
            'q_regulatory': 'no',
        },
    )

    assert snapshot['founder_readiness'] == 'HIGH'
    assert snapshot['evidence_signal'] == 'EXISTS'
    assert snapshot['has_evidence'] is True
    assert snapshot['is_regulated'] is False


def test_legacy_free_text_intake_remains_supported():
    snapshot = FirstSnapshotService().compute(
        'clear_idea',
        {
            **BASE_ANSWERS,
            'q_evidence': 'Interviewed five customers who confirmed the problem.',
            'q_runway': '6 months',
            'q_time': '10 hours per week',
            'q_regulatory': '',
        },
    )

    assert snapshot['founder_readiness'] == 'HIGH'
    assert snapshot['has_evidence'] is True


def test_intake_persists_the_fail_closed_regulatory_route(app, client):
    registration = client.post('/api/auth/register', json={
        'username': 'regulated-intake-founder',
        'email': 'regulated-intake-founder@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).json

    response = client.post(
        '/api/v1/onboarding/intake',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
        },
        json={
            'starting_point': 'clear_idea',
            'answers': {
                **BASE_ANSWERS,
                'q_evidence': 'validated',
                'q_runway': 'sixPlusMonths',
                'q_time': 'fifteenPlusHours',
                'q_regulatory': 'unsure',
            },
        },
    )

    assert response.status_code == 201
    assert response.json['is_regulated'] is True
    assert response.json['recommended_phase'] == 1
    with app.app_context():
        stored = OnboardingSnapshot.query.one()
        assert stored.recommended_starting_phase == 1
        assert stored.raw_intake['_snapshot']['is_regulated'] is True
