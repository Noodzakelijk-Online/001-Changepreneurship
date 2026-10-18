"""
Professional Review API — S8-2
================================
GET  /api/v1/professional-review       — Check if venture idea triggers review
POST /api/v1/professional-review/check — Check arbitrary text for regulated domains

CEO policy: AI must not give legal/tax conclusions.
Platform blocks external-ready output until professional review or redesign.
"""
import logging

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.services.professional_review_service import ProfessionalReviewService

logger = logging.getLogger(__name__)

professional_review_bp = Blueprint('professional_review', __name__)
_review_svc = ProfessionalReviewService()
MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES = 64 * 1024
MAX_PROFESSIONAL_REVIEW_TEXT_CHARS = 20_000
MAX_PROFESSIONAL_REVIEW_JSON_DEPTH = 100


def _json_body_is_too_deep(body: bytes) -> bool:
    depth = 0
    in_string = False
    escaped = False
    for byte in body:
        if in_string:
            if escaped:
                escaped = False
            elif byte == ord('\\'):
                escaped = True
            elif byte == ord('"'):
                in_string = False
            continue
        if byte == ord('"'):
            in_string = True
        elif byte in (ord('{'), ord('[')):
            depth += 1
            if depth > MAX_PROFESSIONAL_REVIEW_JSON_DEPTH:
                return True
        elif byte in (ord('}'), ord(']')) and depth:
            depth -= 1
    return False


def _professional_review_json_object():
    request.max_content_length = MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES
    if (
        request.content_length is not None
        and request.content_length > MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES
    ):
        return None, (jsonify({'error': 'Request body is too large'}), 413)
    try:
        if not request.content_length:
            request.max_content_length = (
                MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES + 1
            )
        body = request.get_data(cache=True)
        if len(body) > MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES:
            return None, (
                jsonify({'error': 'Request body is too large'}),
                413,
            )
        request.max_content_length = MAX_PROFESSIONAL_REVIEW_REQUEST_BYTES
        if _json_body_is_too_deep(body):
            return None, (
                jsonify({'error': 'Request body is too deeply nested'}),
                400,
            )
        data = request.get_json(silent=True)
    except RequestEntityTooLarge:
        return None, (jsonify({'error': 'Request body is too large'}), 413)
    except RecursionError:
        return None, (
            jsonify({'error': 'Request body is too deeply nested'}),
            400,
        )
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return None, (
            jsonify({'error': 'Request body must be a JSON object'}),
            400,
        )
    return data, None


@professional_review_bp.route('/professional-review', methods=['GET'])
@limiter.limit('120 per hour')
def get_professional_review():
    """
    S8-2: Check if the authenticated user's venture idea is in a regulated domain.
    Derives text from the latest Phase 1 profile and/or venture profile.

    Returns:
      - is_regulated (bool)
      - domain / domain_label
      - block_reason — why external-ready output is blocked
      - review_pack — tasks to complete before external-ready
      - compliance_notes — domain-specific warnings
      - cannot_claim — things AI/platform must never assert
      - external_ready_blocked (bool) — convenience flag for frontend
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    try:
        result = _review_svc.detect_for_user(user.id)
    except Exception as exc:
        logger.error(
            'Professional-review lookup failed user_id=%s error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Could not check professional review requirements'}), 503

    return jsonify({
        **result,
        'external_ready_blocked': result['is_regulated'],
        'source_version': 'professional_review_v1',
    }), 200


@professional_review_bp.route('/professional-review/check', methods=['POST'])
@limiter.limit('60 per hour')
def check_text_for_review():
    """
    S8-2: Check arbitrary text (idea description) for regulated domains.
    Used when user enters/updates their idea description.

    Request body: { "text": str }
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    data, error_response = _professional_review_json_object()
    if error_response:
        return error_response
    text = data.get('text', '')
    if not isinstance(text, str) or not text.strip():
        return jsonify({'error': 'text is required'}), 400
    if len(text) > MAX_PROFESSIONAL_REVIEW_TEXT_CHARS:
        return jsonify({
            'error': (
                'text must be at most '
                f'{MAX_PROFESSIONAL_REVIEW_TEXT_CHARS} characters'
            ),
        }), 400

    result = _review_svc.detect(text)

    return jsonify({
        **result,
        'external_ready_blocked': result['is_regulated'],
        'source_version': 'professional_review_v1',
    }), 200
