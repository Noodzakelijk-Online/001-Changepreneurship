"""Owner-only read access to the Changepreneurship project resource catalogue."""
import json
import os
import re
from urllib.parse import urlsplit

from flask import Blueprint, jsonify, make_response

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.services.project_resource_catalog import PROJECT_RESOURCE_CATALOG

project_resources_bp = Blueprint("project_resources", __name__)

_RESOURCE_HOSTS = frozenset({"docs.google.com", "drive.google.com", "sites.google.com", "github.com"})
_RESOURCE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
_RESOURCE_FIELDS = ("id", "title", "description", "category", "kind", "status", "url")
_OPTIONAL_RESOURCE_FIELDS = ("title_en", "description_en", "category_nl")


def _is_safe_resource_url(value):
    if not isinstance(value, str) or not value or len(value) > 2048:
        return False
    if any(ord(char) <= 32 or ord(char) == 127 for char in value):
        return False
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.hostname in _RESOURCE_HOSTS
        and not parsed.username
        and not parsed.password
        and (port is None or port == 443)
    )


def _catalogue_from_environment():
    raw = os.getenv("PROJECT_RESOURCES_CATALOG_JSON", "").strip()
    if not raw:
        return [dict(item) for item in PROJECT_RESOURCE_CATALOG]
    try:
        items = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(items, list) or not items or len(items) > 100:
        return None

    validated = []
    seen_ids = set()
    for item in items:
        if not isinstance(item, dict) or not all(isinstance(item.get(key), str) and item[key].strip() for key in _RESOURCE_FIELDS):
            return None
        resource_id = item["id"].strip()
        if not _RESOURCE_ID.fullmatch(resource_id) or resource_id in seen_ids:
            return None
        if item["status"] not in {"current", "archive"} or not _is_safe_resource_url(item["url"]):
            return None
        if any(len(item[key]) > limit for key, limit in (("title", 180), ("description", 500), ("category", 80), ("kind", 80))):
            return None
        seen_ids.add(resource_id)
        output = {key: item[key].strip() for key in _RESOURCE_FIELDS}
        for key in _OPTIONAL_RESOURCE_FIELDS:
            if key in item:
                if not isinstance(item[key], str) or not item[key].strip() or len(item[key]) > 500:
                    return None
                output[key] = item[key].strip()
        validated.append(output)
    return validated


@project_resources_bp.get("/project-resources")
@limiter.limit("30 per minute")
def list_project_resources():
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    # Exact allow-list match: usernames are unique in the application database.
    configured_usernames = os.getenv("PROJECT_RESOURCES_ALLOWED_USERNAMES")
    allowed_usernames = {
        value.strip()
        for value in (configured_usernames if configured_usernames is not None else "Noodzakelijk Online").split(",")
        if value.strip()
    }
    if not user or user.username not in allowed_usernames:
        return jsonify({"error": "Project resource access is not available for this account"}), 403

    resources = _catalogue_from_environment()
    if resources is None:
        return jsonify({"error": "Project resource catalogue is not configured"}), 503

    response = make_response(jsonify({"resources": resources}), 200)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Cookie, Authorization"
    return response
