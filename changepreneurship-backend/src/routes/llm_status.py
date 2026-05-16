"""TASK-2: LLM provider status endpoint."""
from flask import Blueprint, jsonify
from src.utils.auth import verify_session_token
from src.services.llm_client import LLMClient

llm_status_bp = Blueprint("llm_status", __name__)


@llm_status_bp.route("/llm/status", methods=["GET"])
def llm_status():
    """Return provider chain health. Auth required."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({"error": error}), status_code

    client = LLMClient()
    data = client.get_provider_status()
    return jsonify(data), 200
