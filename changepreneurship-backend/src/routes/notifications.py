"""Authenticated in-app notification endpoints."""
from flask import Blueprint, jsonify, request

from src.services.notification_service import NotificationService
from src.utils.auth import verify_session_token

notifications_bp = Blueprint("notifications", __name__)


def _current_user_or_error():
    user, _session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


@notifications_bp.route("/notifications", methods=["GET"])
def list_notifications():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    notifications = NotificationService.list_for_user(
        user.id,
        include_dismissed=request.args.get("include_dismissed") == "true",
        unread_only=request.args.get("unread_only") == "true",
    )
    return jsonify({"notifications": [notification.to_dict() for notification in notifications]})


@notifications_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
def mark_notification_read(notification_id: int):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    notification = NotificationService.mark_read(user.id, notification_id)
    if not notification:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"notification": notification.to_dict()})


@notifications_bp.route("/notifications/<int:notification_id>/dismiss", methods=["POST"])
def dismiss_notification(notification_id: int):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    notification = NotificationService.dismiss(user.id, notification_id)
    if not notification:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"notification": notification.to_dict()})
