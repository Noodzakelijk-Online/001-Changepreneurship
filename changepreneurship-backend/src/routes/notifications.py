"""Authenticated, owner-scoped in-app notification endpoints."""
import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from src.models.assessment import db
from src.services.notification_service import (
    MAX_REMINDER_CURSOR_LENGTH,
    NotificationService,
    ReminderCursorStale,
    ReminderOperationConflict,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import authenticated_user_or_ip, limiter
from src.utils.public_error import public_error_message

notifications_bp = Blueprint("notifications", __name__)
logger = logging.getLogger(__name__)
MAX_REMINDER_REQUEST_BYTES = 64 * 1024
_REMINDER_REQUEST_FIELDS = frozenset({
    "body",
    "data",
    "due_at",
    "operation_id",
    "recurrence_seconds",
    "title",
})
_REMINDER_VALIDATION_ERRORS = frozenset({
    "due_at must be an ISO-8601 timestamp",
    "due_at must include a timezone",
    "operation_id must be a canonical UUID",
    "A reminder title is required",
    "A valid reminder owner is required",
    "Reminder body must be text",
    "Reminder text is too long",
    "A valid due time is required",
    "Reminder due time must be in the future",
    "Reminder recurrence must be between one minute and one year",
    "Reminder data must be an object",
    "Reminder data contains reserved retention fields",
    "Reminder data must be JSON serializable",
    "Reminder data is too large",
    "Reminder data is too deeply nested",
    "Reminder data contains too many items",
})
_REMINDER_CONFLICT_ERRORS = frozenset({
    "Reminder operation ID was already used for different reminder data",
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
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError("due_at must be an ISO-8601 timestamp")
    try:
        due_at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("due_at must be an ISO-8601 timestamp") from exc
    if due_at.tzinfo is None:
        raise ValueError("due_at must include a timezone")
    try:
        return due_at.astimezone(timezone.utc).replace(tzinfo=None)
    except (OverflowError, ValueError) as exc:
        raise ValueError("due_at must be an ISO-8601 timestamp") from exc


def _reminder_json_object():
    request.max_content_length = MAX_REMINDER_REQUEST_BYTES
    if (
        request.content_length is not None
        and request.content_length > MAX_REMINDER_REQUEST_BYTES
    ):
        return None, (jsonify({
            "error": "Reminder request is too large",
            "error_code": "REMINDER_REQUEST_TOO_LARGE",
        }), 413)
    try:
        if not request.content_length:
            # Read one bounded sentinel byte so an exact-size request stays
            # valid while an oversized lengthless request receives a true 413.
            request.max_content_length = MAX_REMINDER_REQUEST_BYTES + 1
            body = request.get_data(cache=True)
            if len(body) > MAX_REMINDER_REQUEST_BYTES:
                return None, (jsonify({
                    "error": "Reminder request is too large",
                    "error_code": "REMINDER_REQUEST_TOO_LARGE",
                }), 413)
            request.max_content_length = MAX_REMINDER_REQUEST_BYTES
        payload = request.get_json(silent=True)
    except RequestEntityTooLarge:
        return None, (jsonify({
            "error": "Reminder request is too large",
            "error_code": "REMINDER_REQUEST_TOO_LARGE",
        }), 413)
    except RecursionError:
        return None, (jsonify({
            "error": "Reminder data is too deeply nested",
            "error_code": "INVALID_REMINDER",
        }), 400)
    if not isinstance(payload, dict):
        return None, (jsonify({"error": "Request body must be an object"}), 400)
    return payload, None


@notifications_bp.route("/notifications/reminders", methods=["GET"])
@limiter.limit("120 per hour", key_func=authenticated_user_or_ip)
def list_reminders():
    user, error_response = _current_user_or_error()
    if error_response:
        return error_response
    allowed_args = {"cursor", "include_failed", "include_inactive", "limit"}
    if set(request.args) - allowed_args or any(
        len(request.args.getlist(name)) != 1
        for name in request.args
    ):
        return jsonify({
            "error": "Only one cursor, include_failed, include_inactive, and limit value is allowed",
            "error_code": "INVALID_REMINDER_CURSOR",
        }), 400
    try:
        limit = int(request.args.get("limit", 50))
        if not 1 <= limit <= 100:
            raise ValueError
        include_inactive_value = request.args.get("include_inactive", "false")
        if include_inactive_value not in {"false", "true"}:
            raise ValueError
        include_failed_value = request.args.get("include_failed", "false")
        if include_failed_value not in {"false", "true"}:
            raise ValueError
        cursor = request.args.get("cursor")
        if cursor is not None and (
            not cursor or len(cursor) > MAX_REMINDER_CURSOR_LENGTH
        ):
            raise ValueError
        reminders, pagination = NotificationService.list_reminders_page(
            user.id,
            include_inactive=include_inactive_value == "true",
            include_failed=include_failed_value == "true",
            cursor=cursor,
            limit=limit,
        )
    except ReminderCursorStale:
        return jsonify({
            "error": "Reminder list changed; refresh from the first page",
            "error_code": "REMINDER_CURSOR_STALE",
        }), 409
    except ValueError:
        return jsonify({
            "error": "Reminder cursor or limit is invalid",
            "error_code": "INVALID_REMINDER_CURSOR",
        }), 400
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
    payload, payload_error = _reminder_json_object()
    if payload_error:
        return payload_error
    if set(payload) - _REMINDER_REQUEST_FIELDS:
        return jsonify({
            "error": "Reminder request contains unsupported fields",
            "error_code": "INVALID_REMINDER",
        }), 400
    try:
        reminder, created = NotificationService.schedule_reminder(
            user.id,
            operation_id=payload.get("operation_id"),
            title=payload.get("title", ""),
            body=payload.get("body"),
            data=payload.get("data"),
            due_at=_parse_due_at(payload.get("due_at")),
            recurrence_seconds=payload.get("recurrence_seconds"),
        )
    except ReminderOperationConflict as exc:
        return jsonify({
            "error": public_error_message(
                exc,
                _REMINDER_CONFLICT_ERRORS,
                "Reminder operation ID conflicts with an earlier request",
            ),
            "error_code": "REMINDER_OPERATION_CONFLICT",
        }), 409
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
    return jsonify({
        "idempotent_replay": not created,
        "reminder": reminder.to_dict(),
    }), 201 if created else 200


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
