"""Owner-submitted institutional pricing requests and restricted review API."""

from datetime import datetime
from urllib.parse import urlsplit

from flask import Blueprint, current_app, jsonify, request

from src.models.assessment import db
from src.models.credits import (
    INSTITUTIONAL_TYPES,
    MARKUP_MULTIPLIER,
    InstitutionalVerificationRequest,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter


institutional_verification_bp = Blueprint(
    'institutional_verification', __name__,
)


def _authenticated_user():
    user, _session, error, status_code = verify_session_token()
    if error:
        return None, (jsonify(error), status_code)
    return user, None


def _reviewer_user():
    user, error_response = _authenticated_user()
    if error_response:
        return None, error_response
    reviewer_ids = current_app.config.get(
        'INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS', frozenset(),
    )
    if not reviewer_ids:
        return None, (jsonify({
            'error': 'Institutional verification review is not configured.',
            'error_code': 'INSTITUTIONAL_REVIEW_UNAVAILABLE',
        }), 503)
    if user.id not in reviewer_ids:
        return None, (jsonify({
            'error': 'Institutional verification reviewer access is required.',
            'error_code': 'INSTITUTIONAL_REVIEW_FORBIDDEN',
        }), 403)
    return user, None


def _latest_request(user_id: int):
    return (
        InstitutionalVerificationRequest.query
        .filter_by(user_id=user_id)
        .order_by(
            InstitutionalVerificationRequest.submitted_at.desc(),
            InstitutionalVerificationRequest.id.desc(),
        )
        .first()
    )


def _valid_official_website(value):
    if not isinstance(value, str) or len(value) > 500:
        return False
    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        return bool(
            parsed.scheme == 'https'
            and hostname
            and '.' in hostname
            and not parsed.username
            and not parsed.password
        )
    except ValueError:
        return False


@institutional_verification_bp.route(
    '/credits/institutional-verification', methods=['GET', 'POST'],
)
@limiter.limit('20 per hour')
def own_institutional_verification():
    user, error_response = _authenticated_user()
    if error_response:
        return error_response

    if request.method == 'GET':
        latest = _latest_request(user.id)
        return jsonify({
            'request': latest.to_dict() if latest else None,
            # Keep the legacy status field as a standard-pricing alias, while
            # exposing the organization's review state independently.
            'pricing_status': 'STANDARD',
            'verification_status': latest.status if latest else 'NOT_SUBMITTED',
            'markup_multiplier': MARKUP_MULTIPLIER,
        }), 200

    payload = request.get_json(silent=True)
    if (
        not isinstance(payload, dict)
        or set(payload) != {
            'institution_type', 'organization_name', 'official_website',
        }
    ):
        return jsonify({
            'error': 'Provide institution_type, organization_name, and official_website.',
            'error_code': 'INVALID_INSTITUTIONAL_REQUEST',
        }), 400

    institution_type = payload.get('institution_type')
    organization_name = payload.get('organization_name')
    official_website = payload.get('official_website')
    if not isinstance(institution_type, str) or institution_type not in INSTITUTIONAL_TYPES:
        return jsonify({
            'error': 'institution_type must be UNIVERSITY, INCUBATOR, or NONPROFIT.',
            'error_code': 'INVALID_INSTITUTIONAL_TYPE',
        }), 400
    if (
        not isinstance(organization_name, str)
        or not organization_name.strip()
        or len(organization_name.strip()) > 200
    ):
        return jsonify({
            'error': 'organization_name must contain 1 to 200 characters.',
            'error_code': 'INVALID_ORGANIZATION_NAME',
        }), 400
    if not _valid_official_website(official_website):
        return jsonify({
            'error': 'official_website must be a public HTTPS website.',
            'error_code': 'INVALID_OFFICIAL_WEBSITE',
        }), 400

    latest = _latest_request(user.id)
    if latest and latest.status == 'PENDING':
        return jsonify({
            'error': 'An institutional verification request is already pending.',
            'error_code': 'INSTITUTIONAL_REQUEST_PENDING',
        }), 409
    if latest and latest.status == 'VERIFIED':
        return jsonify({
            'error': 'This account already has verified organization status.',
            'error_code': 'INSTITUTIONAL_ACCOUNT_ALREADY_VERIFIED',
        }), 409

    verification = InstitutionalVerificationRequest(
        user_id=user.id,
        institution_type=institution_type,
        organization_name=organization_name.strip(),
        official_website=official_website.strip(),
        status='PENDING',
    )
    db.session.add(verification)
    db.session.commit()
    return jsonify({'request': verification.to_dict()}), 201


@institutional_verification_bp.route(
    '/admin/institutional-verifications', methods=['GET'],
)
@limiter.limit('60 per hour')
def list_institutional_verification_requests():
    reviewer, error_response = _reviewer_user()
    if error_response:
        return error_response
    pending = (
        InstitutionalVerificationRequest.query
        .filter_by(status='PENDING')
        .order_by(
            InstitutionalVerificationRequest.submitted_at.asc(),
            InstitutionalVerificationRequest.id.asc(),
        )
        .limit(100)
        .all()
    )
    return jsonify({
        'requests': [
            {**item.to_dict(), 'user_id': item.user_id}
            for item in pending
        ],
        'reviewer_user_id': reviewer.id,
    }), 200


@institutional_verification_bp.route(
    '/admin/institutional-verifications/<int:request_id>/decision',
    methods=['POST'],
)
@limiter.limit('60 per hour')
def decide_institutional_verification(request_id: int):
    reviewer, error_response = _reviewer_user()
    if error_response:
        return error_response
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {'decision', 'review_note'}:
        return jsonify({
            'error': 'Provide decision and review_note.',
            'error_code': 'INVALID_INSTITUTIONAL_DECISION',
        }), 400

    decision = payload.get('decision')
    note = payload.get('review_note')
    if not isinstance(decision, str) or decision not in {'VERIFIED', 'REJECTED', 'REVOKED'}:
        return jsonify({
            'error': 'decision must be VERIFIED, REJECTED, or REVOKED.',
            'error_code': 'INVALID_INSTITUTIONAL_DECISION',
        }), 400
    if not isinstance(note, str) or len(note.strip()) > 500:
        return jsonify({
            'error': 'review_note must be a string of at most 500 characters.',
            'error_code': 'INVALID_REVIEW_NOTE',
        }), 400

    verification = (
        InstitutionalVerificationRequest.query
        .filter_by(id=request_id)
        .with_for_update()
        .first()
    )
    if verification is None:
        return jsonify({
            'error': 'Institutional verification request not found.',
            'error_code': 'INSTITUTIONAL_REQUEST_NOT_FOUND',
        }), 404
    if verification.user_id == reviewer.id:
        return jsonify({
            'error': 'Reviewers cannot decide their own institutional request.',
            'error_code': 'SELF_REVIEW_NOT_ALLOWED',
        }), 403
    if decision == 'REVOKED':
        if verification.status != 'VERIFIED':
            return jsonify({
                'error': 'Only a verified request can be revoked.',
                'error_code': 'INSTITUTIONAL_REQUEST_STATE_CONFLICT',
            }), 409
    elif verification.status != 'PENDING':
        return jsonify({
            'error': 'Only a pending request can be approved or rejected.',
            'error_code': 'INSTITUTIONAL_REQUEST_STATE_CONFLICT',
        }), 409
    if decision in {'REJECTED', 'REVOKED'} and not note.strip():
        return jsonify({
            'error': 'A reason is required for rejection or revocation.',
            'error_code': 'REVIEW_REASON_REQUIRED',
        }), 400

    verification.status = decision
    verification.reviewed_at = datetime.utcnow()
    verification.reviewer_user_id = reviewer.id
    verification.review_note = note.strip() or None
    db.session.commit()
    return jsonify({'request': verification.to_dict()}), 200
