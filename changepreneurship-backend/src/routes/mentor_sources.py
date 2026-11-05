"""Mentor source routing API.

Provides a first-class way for Changepreneurship to recommend free or low-cost
mentor platforms as the next logical step, without implementing external OAuth/API
connections yet.
"""

from flask import Blueprint, jsonify, request

from src.models.mvp_infrastructure import Venture, VentureReadinessSnapshot
from src.services.mentor_source_router import MentorSourceRouter
from src.services.user_action_service import UserActionService, UserFitActionBlocked
from src.utils.auth import verify_session_token

mentor_sources_bp = Blueprint("mentor_sources", __name__)


def _current_user_or_error():
    user, session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


@mentor_sources_bp.route("/sources", methods=["GET"])
def list_sources():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    country = request.args.get("country")
    region = request.args.get("region")
    return jsonify({
        "success": True,
        "mentor_sources": MentorSourceRouter().list_sources(country=country, region=region),
    })


@mentor_sources_bp.route("/connection-config/<selected_source_key>", methods=["GET"])
def get_connection_config(selected_source_key):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    return jsonify({
        "success": True,
        "connection_config": MentorSourceRouter().connection_config(selected_source_key),
    })


@mentor_sources_bp.route("/recommend", methods=["POST"])
def recommend_sources():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    venture_id = data.get("venture_id")
    profile = None
    if venture_id is not None:
        profile = VentureReadinessSnapshot.query.filter_by(user_id=user.id, venture_id=venture_id).first()

    result = MentorSourceRouter().recommend(
        profile=profile,
        country=data.get("country"),
        region=data.get("region"),
        venture_type=data.get("venture_type"),
        founder_type=data.get("founder_type"),
        mentor_need=data.get("mentor_need"),
        female_founder=bool(data.get("female_founder", False)),
        age=data.get("age"),
        underprivileged_founder=bool(data.get("underprivileged_founder", False)),
        max_results=int(data.get("max_results") or 5),
    )
    return jsonify({"success": True, "mentor_recommendation": result})


@mentor_sources_bp.route("/propose-outreach", methods=["POST"])
def propose_mentor_outreach():
    """Create a non-sending mentor-preparation action in the canonical lifecycle."""
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response

    data = request.get_json() or {}
    venture_id = data.get('venture_id')
    if venture_id is not None:
        if isinstance(venture_id, bool) or not isinstance(venture_id, int):
            return jsonify({'error': 'Venture not found'}), 404
        venture = Venture.query.filter_by(id=venture_id, user_id=user.id).first()
        if not venture:
            return jsonify({'error': 'Venture not found'}), 404

    selected_source_key = data.get("selected_source_key") or "micromentor"
    payload = MentorSourceRouter().outreach_payload(
        selected_source_key=selected_source_key,
        user_goal=data.get("user_goal"),
    )

    action_data = {
        'mentor_outreach': payload,
    }
    if venture_id is not None:
        action_data['mvp_venture_id'] = venture_id
    service = UserActionService()
    try:
        action = service.propose_action(
            user_id=user.id,
            action_type='PREPARE_MENTOR_OUTREACH',
            action_data=action_data,
            rationale='Prepare a mentor outreach draft for the founder to review and send manually.',
            title=f"Prepare outreach via {payload['mentor_source_name']}",
            external_platform=payload['mentor_source_key'],
            source='mvp_mentor',
        )
        status_code = 201
    except UserFitActionBlocked:
        return jsonify({
            'error': 'This action is paused by your current venture guidance.',
            'error_code': 'USER_FIT_ACTION_BLOCKED',
        }), 409
    except ValueError:
        action = service.find_retry_action(
            user.id, 'PREPARE_MENTOR_OUTREACH', action_data,
        )
        if not action:
            return jsonify({'error': 'Mentor action could not be prepared'}), 409
        status_code = 200
    return jsonify({
        'success': True,
        'action': action.to_dict(),
        'mentor_payload': payload,
    }), status_code
