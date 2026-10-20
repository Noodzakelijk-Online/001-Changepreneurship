import sys
from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.venture_record import VentureRecord
from src.routes.deliverables import _PHASE_MAP, _load_model
from src.services.professional_review_service import ProfessionalReviewService


def _register(client):
    response = client.post(
        '/api/auth/register',
        json={
            'username': 'pdf-export-owner',
            'email': 'pdf-export-owner@example.test',
            'password': 'Password12345!',
            'password_confirmation': 'Password12345!',
        },
    )
    assert response.status_code == 201
    return response.json


def _headers(registration):
    return {'Authorization': f"Bearer {registration['session_token']}"}


def _persist_venture(app, registration, value):
    with app.app_context():
        venture = VentureRecord(
            user_id=registration['user']['id'],
            idea_raw=value,
            idea_clarified=value,
            assumptions=[value],
            open_questions=[],
        )
        db.session.add(venture)
        db.session.commit()


def test_all_seven_phase_export_keys_resolve_to_a_model(app):
    with app.app_context():
        assert set(_PHASE_MAP) == {f'phase_{phase}' for phase in range(1, 8)}
        assert all(_load_model(key)[0] is not None for key in _PHASE_MAP)


def test_pdf_export_routes_all_seven_phase_deliverables(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    _persist_venture(app, registration, 'A founder-owned workflow service')
    user_id = registration['user']['id']
    phase_models = {key: _load_model(key)[0] for key in _PHASE_MAP}
    required_payloads = {
        'phase_3': {'report_data': {'summary': 'Synthetic market report'}},
        'phase_4': {'blueprint_data': {'summary': 'Synthetic business blueprint'}},
        'phase_5': {'result_data': {'summary': 'Synthetic concept-test result'}},
        'phase_6': {'environment_data': {'summary': 'Synthetic operating environment'}},
        'phase_7': {'result_data': {'summary': 'Synthetic prototype-test result'}},
    }
    with app.app_context():
        venture = VentureRecord.query.filter_by(user_id=user_id).one()
        db.session.add(phase_models['phase_1'](user_id=user_id))
        for phase_key, payload in required_payloads.items():
            db.session.add(phase_models[phase_key](
                user_id=user_id,
                venture_id=venture.id,
                **payload,
            ))
        db.session.commit()

    rendered = []

    def render(markup):
        rendered.append(markup)
        return b'%PDF-1.7\nfixture-pdf-bytes'

    monkeypatch.setitem(
        sys.modules,
        'src.services.pdf_renderer',
        SimpleNamespace(render_html_pdf=render),
    )

    for phase_key in _PHASE_MAP:
        response = client.get(
            f'/api/v1/export/{phase_key}?format=pdf',
            headers=_headers(registration),
        )

        assert response.status_code == 200, phase_key
        assert response.content_type == 'application/pdf'
        assert response.headers['Content-Disposition'].endswith('.pdf"')
        assert response.data.startswith(b'%PDF-')

    assert len(rendered) == 7
    assert all('CHANGEPRENEURSHIP PLATFORM' in markup for markup in rendered)


def test_export_keeps_html_fallback_and_escapes_founder_content(app, client):
    registration = _register(client)
    attack = '<img src=x onerror="alert(1)"> & <script>alert(2)</script>'
    _persist_venture(app, registration, attack)

    response = client.get(
        '/api/v1/export/phase_2',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.content_type == 'text/html; charset=utf-8'
    assert response.headers['Content-Disposition'].endswith('.html"')
    html = response.get_data(as_text=True)
    assert attack not in html
    assert '<img' not in html
    assert '<script>' not in html
    assert '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;' in html
    assert '&lt;script&gt;alert(2)&lt;/script&gt;' in html


def test_pdf_export_uses_escaped_html_and_returns_pdf_attachment(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    attack = '<svg onload="alert(1)">founder data</svg>'
    _persist_venture(app, registration, attack)
    captured = {}

    def render(markup):
        captured['markup'] = markup
        return b'%PDF-1.7\nfixture-pdf-bytes'

    monkeypatch.setitem(
        sys.modules,
        'src.services.pdf_renderer',
        SimpleNamespace(render_html_pdf=render),
    )

    response = client.get(
        '/api/v1/export/phase_2?format=pdf',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.content_type == 'application/pdf'
    assert response.headers['Content-Disposition'].endswith('.pdf"')
    assert response.data.startswith(b'%PDF-')
    assert attack not in captured['markup']
    assert '<svg' not in captured['markup']
    assert '&lt;svg onload=&quot;alert(1)&quot;&gt;' in captured['markup']


def test_pdf_renderer_failure_returns_safe_html_fallback_link(
    app,
    client,
    monkeypatch,
    caplog,
):
    registration = _register(client)
    _persist_venture(app, registration, 'A founder venture')

    def fail(_markup):
        raise RuntimeError('private renderer detail')

    monkeypatch.setitem(
        sys.modules,
        'src.services.pdf_renderer',
        SimpleNamespace(render_html_pdf=fail),
    )

    response = client.get(
        '/api/v1/export/phase_2?format=pdf',
        headers=_headers(registration),
    )

    assert response.status_code == 503
    assert response.get_json()['error_code'] == 'PDF_EXPORT_UNAVAILABLE'
    assert response.get_json()['html_fallback_url'] == (
        '/api/v1/export/phase_2?format=html'
    )
    assert b'private renderer detail' not in response.data
    assert 'private renderer detail' not in caplog.text


@pytest.mark.parametrize('output_format', ['html', 'pdf'])
def test_regulated_venture_export_is_blocked_before_rendering(
    app,
    client,
    monkeypatch,
    output_format,
):
    registration = _register(client)
    _persist_venture(app, registration, 'Medical diagnosis for hospital patients')
    monkeypatch.setattr(
        ProfessionalReviewService,
        'detect_for_user',
        lambda _self, _user_id: {
            'is_regulated': True,
            'domain': 'MEDICAL_HEALTH',
            'review_pack': [{'task': 'Obtain qualified medical review'}],
        },
    )

    response = client.get(
        f'/api/v1/export/phase_2?format={output_format}',
        headers=_headers(registration),
    )

    assert response.status_code == 403
    assert response.json['error_code'] == 'PROFESSIONAL_REVIEW_REQUIRED'
    assert response.json['external_ready_blocked'] is True
    assert response.json['domain'] == 'MEDICAL_HEALTH'


def test_professional_review_lookup_failure_fails_closed_for_export(
    app,
    client,
    monkeypatch,
):
    registration = _register(client)
    _persist_venture(app, registration, 'A general workflow tool')

    def unavailable(_self, _user_id):
        raise RuntimeError('private database detail')

    monkeypatch.setattr(ProfessionalReviewService, 'detect_for_user', unavailable)

    response = client.get(
        '/api/v1/export/phase_2?format=pdf',
        headers=_headers(registration),
    )

    assert response.status_code == 503
    assert response.json['error_code'] == 'PROFESSIONAL_REVIEW_CHECK_UNAVAILABLE'
    assert b'private database detail' not in response.data


def test_export_rejects_unknown_format_before_loading_deliverable(app, client):
    registration = _register(client)
    response = client.get(
        '/api/v1/export/phase_2?format=docx',
        headers=_headers(registration),
    )
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'INVALID_EXPORT_FORMAT'
