"""Authenticated, owner-scoped in-app notification endpoints."""
import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from src.models.assessment import db
from src.services.notification_service import NotificationService
from src.utils.auth import verify_session_token
from src.utils.limiter import authenticated_user_or_ip, limiter
from src.utils.pagination import page_args
from src.utils.public_error import public_error_message

notifications_bp = Blueprint("notifications", __name__)
logger = logging.getLogger(__name__)
_REMINDER_VALIDATION_ERRORS = frozenset({
    "due_at must be an ISO-8601 timestamp",
    "due_at must include a timezone",
    "A reminder title is required",
    "Reminder text is too long",
    "A valid due time is required",
    "Reminder due time must be in the future",
    "Reminder recurrence must be between one minute and one year",
    "Reminder data must be an object",
    "Reminder data contains reserved retention fields",
    "Reminder data must be JSON serializable",
})
_REMINDER_CONFLICT_ERRORS = frozenset({
    "Reminder is already being delivered",
    "Only failed reminders can be retried",
})


def _current_user_or_error():
    user, _session, error, status = verify_session_token()
    if error:
        return None, (jsonify(error), status)
    return user, None


@notifications_bp.route("/notifications", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def list_notifications():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    try:
        limit = int(request.args.get("limit", 25))
        before_id = request.args.get("before")
        before_id = int(before_id) if before_id is not None else None
        if not 1 <= limit <= 100 or (before_id is not None and before_id < 1):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "limit must be 1-100 and before must be a positive notification id"}), 400
    notifications, next_cursor = NotificationService.list_page(
        user.id,
        include_dismissed=request.args.get("include_dismissed") == "true",
        unread_only=request.args.get("unread_only") == "true",
        limit=limit,
        before_id=before_id,
    )
    return jsonify({
        "notifications": [notification.to_dict() for notification in notifications],
        "pagination": {"limit": limit, "next_cursor": next_cursor},
    })


@notifications_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def mark_notification_read(notification_id: int):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    notification = NotificationService.mark_read(user.id, notification_id)
    if not notification:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"notification": notification.to_dict()})


@notifications_bp.route("/notifications/<int:notification_id>/dismiss", methods=["POST"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def dismiss_notification(notification_id: int):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    notification = NotificationService.dismiss(user.id, notification_id)
    if not notification:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"notification": notification.to_dict()})


def _parse_due_at(value):
    if not isinstance(value, str):
        raise ValueError("due_at must be an ISO-8601 timestamp")
    try:
        due_at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("due_at must be an ISO-8601 timestamp") from exc
    if due_at.tzinfo is None:
        raise ValueError("due_at must include a timezone")
    return due_at.astimezone(timezone.utc).replace(tzinfo=None)


@notifications_bp.route("/notifications/reminders", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def list_reminders():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    page, per_page = page_args(request.args, default_per_page=50)
    reminders, pagination = NotificationService.list_reminders_page(
        user.id,
        include_inactive=request.args.get("include_inactive") == "true",
        page=page,
        per_page=per_page,
    )
    return jsonify({
        "reminders": [reminder.to_dict() for reminder in reminders],
        "pagination": pagination,
    })


@notifications_bp.route("/notifications/reminders", methods=["POST"])
@limiter.limit("30 per hour", key_func=authenticated_user_or_ip)
def schedule_reminder():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be an object"}), 400
    try:
        reminder = NotificationService.schedule_reminder(
            user.id,
            title=payload.get("title", ""),
            body=payload.get("body"),
            data=payload.get("data"),
            due_at=_parse_due_at(payload.get("due_at")),
            recurrence_seconds=payload.get("recurrence_seconds"),
        )
    except ValueError as exc:
        return jsonify({
            "error": public_error_message(
                exc,
                _REMINDER_VALIDATION_ERRORS,
                "Invalid reminder request",
            ),
            "error_code": "INVALID_REMINDER",
        }), 400
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "Reminder scheduling failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": "Could not schedule reminder",
            "error_code": "REMINDER_SCHEDULING_FAILED",
        }), 500
    return jsonify({"reminder": reminder.to_dict()}), 201


@notifications_bp.route("/notifications/reminders/<int:reminder_id>/cancel", methods=["POST"])
@limiter.limit("30 per hour", key_func=authenticated_user_or_ip)
def cancel_reminder(reminder_id: int):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    try:
        reminder = NotificationService.cancel_reminder(user.id, reminder_id)
    except ValueError as exc:
        return jsonify({
            "error": public_error_message(
                exc,
                _REMINDER_CONFLICT_ERRORS,
                "Reminder cannot be cancelled in its current state",
            ),
            "error_code": "REMINDER_STATE_CONFLICT",
        }), 409
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "Reminder cancellation failed user_id=%s reminder_id=%s error_type=%s",
            user.id,
            reminder_id,
            type(exc).__name__,
        )
        return jsonify({
            "error": "Could not cancel reminder",
            "error_code": "REMINDER_CANCELLATION_FAILED",
        }), 500
    if not reminder:
        return jsonify({"error": "Reminder not found"}), 404
    return jsonify({"reminder": reminder.to_dict()})


@notifications_bp.route("/notifications/reminders/<int:reminder_id>/retry", methods=["POST"])
@limiter.limit("30 per hour", key_func=authenticated_user_or_ip)
def retry_reminder(reminder_id: int):
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    try:
        reminder = NotificationService.retry_reminder(user.id, reminder_id)
    except ValueError as exc:
        return jsonify({
            "error": public_error_message(
                exc,
                _REMINDER_CONFLICT_ERRORS,
                "Reminder cannot be retried in its current state",
            ),
            "error_code": "REMINDER_STATE_CONFLICT",
        }), 409
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "Reminder retry failed user_id=%s reminder_id=%s error_type=%s",
            user.id,
            reminder_id,
            type(exc).__name__,
        )
        return jsonify({
            "error": "Could not retry reminder",
            "error_code": "REMINDER_RETRY_FAILED",
        }), 500
    if not reminder:
        return jsonify({"error": "Reminder not found"}), 404
    return jsonify({"reminder": reminder.to_dict()})
