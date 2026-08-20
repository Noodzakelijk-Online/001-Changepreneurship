import ast
import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.routes import (
    actions,
    billing,
    deliverables,
    mvp_infrastructure,
    mvp_logic,
    notifications,
    venture_builder,
)
from src.services.action_engine import ActionStateError
from src.services.llm_client import LLMClient
from src.services.stripe_checkout_service import StripeCheckoutError
from src.services.venture_guidance_service import VentureGuidanceService
from src.utils.api_auth_contract import anonymous_access_reason
from src.utils.public_error import public_error_message


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PRIVACY_SOURCE_EXCLUSIONS = frozenset()
PRIVACY_SOURCES = tuple(
    sorted(
        relative_path
        for directory in ("src/routes", "src/services", "src/utils")
        for path in (BACKEND_ROOT / directory).glob("*.py")
        if (
            relative_path := path.relative_to(BACKEND_ROOT).as_posix()
        ) not in PRIVACY_SOURCE_EXCLUSIONS
    )
)
PUBLIC_ERROR_ALLOWLISTS = (
    actions._AMBIGUOUS_DELIVERY_ERRORS,
    billing._CREDIT_VALIDATION_ERRORS,
    mvp_logic._PERMISSION_POLICY_ERRORS,
    mvp_logic._SPENDING_CAP_ERRORS,
    mvp_logic._PROFESSIONAL_REVIEW_ERRORS,
    notifications._REMINDER_VALIDATION_ERRORS,
    notifications._REMINDER_CONFLICT_ERRORS,
    venture_builder._UNKNOWN_COMPONENT_ERRORS,
    venture_builder._COMPONENT_UPDATE_ERRORS,
)
PRIVATE_DETAIL = "provider-token=private founder-plan=private"
INVALID_TOKEN_ERRORS = frozenset({
    "Invalid or expired session",
    "Unauthorized",
})


def _authenticated(monkeypatch, module, user_id=42):
    monkeypatch.setattr(
        module,
        "verify_session_token",
        lambda: (
            SimpleNamespace(id=user_id, email="founder@example.test"),
            object(),
            None,
            200,
        ),
    )


def _fail(error):
    def raising(*_args, **_kwargs):
        raise error

    return raising


def _rule_path(rule):
    values = {}
    for argument, converter in rule._converters.items():
        converter_name = type(converter).__name__
        values[argument] = 1 if converter_name == "IntegerConverter" else "probe"

    return re.sub(
        r"<(?:[^:<>]+:)?([^<>]+)>",
        lambda match: str(values[match.group(1)]),
        rule.rule,
    )


def _anonymous_inventory(app):
    routes = []
    protected_method_count = 0
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        methods = sorted(rule.methods.difference({"HEAD", "OPTIONS"}))
        if not methods:
            continue
        reason = anonymous_access_reason(rule.endpoint, testing=app.testing)
        if reason:
            routes.append({
                "endpoint": rule.endpoint,
                "path": rule.rule,
                "methods": methods,
                "reason": reason,
            })
        else:
            protected_method_count += len(methods)
    return (
        sorted(
            routes,
            key=lambda route: (
                route["path"],
                route["endpoint"],
                route["methods"],
            ),
        ),
        protected_method_count,
    )


def _raw_exception_sinks(source):
    sinks = []
    tree = ast.parse(source)
    for handler in (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.ExceptHandler) and node.name
    ):
        body = ast.Module(body=handler.body, type_ignores=[])
        for node in ast.walk(body):
            if isinstance(node, ast.Call):
                function_name = (
                    node.func.attr
                    if isinstance(node.func, ast.Attribute)
                    else node.func.id
                    if isinstance(node.func, ast.Name)
                    else ""
                )
                if function_name == "exception":
                    sinks.append((node.lineno, "logger.exception"))
                if (
                    function_name
                    in {"debug", "info", "warning", "error", "critical", "print"}
                    and any(
                        isinstance(argument, ast.Name)
                        and argument.id == handler.name
                        for argument in node.args
                    )
                ):
                    sinks.append((node.lineno, "direct log argument"))
                if (
                    function_name == "str"
                    and node.args
                    and isinstance(node.args[0], ast.Name)
                    and node.args[0].id == handler.name
                ):
                    sinks.append((node.lineno, "str(exception)"))
            if isinstance(node, ast.JoinedStr) and any(
                isinstance(value, ast.FormattedValue)
                and isinstance(value.value, ast.Name)
                and value.value.id == handler.name
                for value in node.values
            ):
                sinks.append((node.lineno, "f-string exception"))
    return sorted(set(sinks))


@pytest.mark.parametrize("relative_path", PRIVACY_SOURCES)
def test_backend_sources_do_not_return_or_log_raw_exception_details(relative_path):
    source = (BACKEND_ROOT / relative_path).read_text(encoding="utf-8")

    assert _raw_exception_sinks(source) == []
    assert "str(exc)" not in source
    assert "str(e)" not in source
    assert "logger.exception" not in source
    assert "exc_info=True" not in source
    assert "{exc}" not in source
    assert "{e}" not in source


def test_public_domain_errors_require_an_exact_finite_allowlist():
    fallback = "stable fallback"
    for allowlist in PUBLIC_ERROR_ALLOWLISTS:
        assert isinstance(allowlist, frozenset)
        assert allowlist
        for message in allowlist:
            assert isinstance(message, str)
            assert message
            assert public_error_message(
                ValueError(message),
                allowlist,
                fallback,
            ) == message
            assert public_error_message(
                ValueError(f"{message} {PRIVATE_DETAIL}"),
                allowlist,
                fallback,
            ) == fallback


def test_unregistered_principles_catalogue_stays_private(app):
    registered_paths = {rule.rule for rule in app.url_map.iter_rules()}
    assert {
        "/api/principles",
        "/api/principles/<int:principle_id>",
        "/api/principles/categories",
        "/api/principles/stages",
        "/api/principles/recommendations",
    }.isdisjoint(registered_paths)

    assert not (BACKEND_ROOT / "src/routes/principles.py").exists()
    frontend_api = (
        BACKEND_ROOT.parent
        / "changepreneurship-enhanced"
        / "src/services/api.js"
    ).read_text(encoding="utf-8")
    assert "/principles" not in frontend_api


def test_action_proposal_fault_does_not_escape(client, monkeypatch, caplog):
    _authenticated(monkeypatch, actions)
    monkeypatch.setattr(
        actions._action_service,
        "propose_action",
        _fail(ValueError(PRIVATE_DETAIL)),
    )
    monkeypatch.setattr(
        actions._action_service,
        "find_retry_action",
        lambda *_args, **_kwargs: None,
    )

    with caplog.at_level(logging.WARNING, logger=actions.__name__):
        response = client.post(
            "/api/v1/actions/propose",
            headers={"Authorization": "Bearer fault-injection"},
            json={"action_type": "TEST"},
        )

    assert response.status_code == 409
    assert response.get_json()["error"] == "Action could not be proposed"
    assert response.get_json()["error_code"] == "ACTION_PROPOSAL_CONFLICT"
    assert PRIVATE_DETAIL not in response.get_data(as_text=True)
    assert PRIVATE_DETAIL not in caplog.text
    assert "ValueError" in caplog.text


def test_checkout_provider_fault_does_not_escape(client, monkeypatch, caplog):
    _authenticated(monkeypatch, billing)
    monkeypatch.setattr(
        billing.StripeCheckoutService,
        "create_session",
        classmethod(_fail(StripeCheckoutError(PRIVATE_DETAIL))),
    )

    with caplog.at_level(logging.WARNING, logger=billing.__name__):
        response = client.post(
            "/api/v1/billing/credit-checkout",
            headers={"Authorization": "Bearer fault-injection"},
            json={"credits": 10},
        )

    assert response.status_code == 503
    assert response.get_json() == {
        "error": "Credit checkout is temporarily unavailable",
        "error_code": "CREDIT_CHECKOUT_UNAVAILABLE",
        "success": False,
    }
    assert PRIVATE_DETAIL not in caplog.text
    assert "StripeCheckoutError" in caplog.text


def test_deliverable_model_fault_does_not_escape(client, monkeypatch, caplog):
    _authenticated(monkeypatch, deliverables)
    monkeypatch.setattr(
        deliverables,
        "_load_model",
        _fail(RuntimeError(PRIVATE_DETAIL)),
    )

    with caplog.at_level(logging.ERROR, logger=deliverables.__name__):
        response = client.post(
            "/api/v1/deliverables/phase_1/approve",
            headers={"Authorization": "Bearer fault-injection"},
            json={"approval_confirmed": True},
        )

    assert response.status_code == 500
    assert response.get_json()["error_code"] == "DELIVERABLE_LOOKUP_FAILED"
    assert PRIVATE_DETAIL not in response.get_data(as_text=True)
    assert PRIVATE_DETAIL not in caplog.text
    assert "RuntimeError" in caplog.text


def test_policy_fault_does_not_escape(client, monkeypatch, caplog):
    _authenticated(monkeypatch, mvp_logic)
    monkeypatch.setattr(
        mvp_logic,
        "_action_or_404",
        lambda *_args: (SimpleNamespace(id=1), None),
    )
    monkeypatch.setattr(
        mvp_logic.PermissionPolicyService,
        "create_for_action",
        _fail(ValueError(PRIVATE_DETAIL)),
    )

    with caplog.at_level(logging.WARNING, logger=mvp_logic.__name__):
        response = client.post(
            "/api/mvp/logic/actions/1/permission-policy",
            headers={"Authorization": "Bearer fault-injection"},
            json={},
        )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid permission policy"
    assert PRIVATE_DETAIL not in response.get_data(as_text=True)
    assert PRIVATE_DETAIL not in caplog.text
    assert "ValueError" in caplog.text


def test_action_state_fault_does_not_escape(client, monkeypatch, caplog):
    _authenticated(monkeypatch, mvp_infrastructure)
    monkeypatch.setattr(
        mvp_infrastructure,
        "_get_user_action_or_404",
        lambda *_args: (SimpleNamespace(id=1), None),
    )
    monkeypatch.setattr(
        mvp_infrastructure.ActionEngine,
        "edit_action",
        _fail(ActionStateError(PRIVATE_DETAIL)),
    )

    with caplog.at_level(logging.WARNING, logger=mvp_infrastructure.__name__):
        response = client.post(
            "/api/mvp/actions/1/edit",
            headers={"Authorization": "Bearer fault-injection"},
            json={},
        )

    assert response.status_code == 409
    assert response.get_json()["error_code"] == "ACTION_STATE_CONFLICT"
    assert PRIVATE_DETAIL not in response.get_data(as_text=True)
    assert PRIVATE_DETAIL not in caplog.text
    assert "ActionStateError" in caplog.text


def test_reminder_validation_fault_does_not_escape(client, monkeypatch, caplog):
    _authenticated(monkeypatch, notifications)
    monkeypatch.setattr(
        notifications.NotificationService,
        "schedule_reminder",
        _fail(ValueError(PRIVATE_DETAIL)),
    )

    with caplog.at_level(logging.WARNING, logger=notifications.__name__):
        response = client.post(
            "/api/v1/notifications/reminders",
            headers={"Authorization": "Bearer fault-injection"},
            json={
                "title": "Review evidence",
                "due_at": "2030-01-01T09:00:00Z",
            },
        )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid reminder request"
    assert PRIVATE_DETAIL not in response.get_data(as_text=True)
    assert PRIVATE_DETAIL not in caplog.text


def test_venture_builder_fault_does_not_escape(client, monkeypatch, caplog):
    _authenticated(monkeypatch, venture_builder)
    monkeypatch.setattr(
        venture_builder.VentureArchitectureService,
        "update",
        _fail(ValueError(PRIVATE_DETAIL)),
    )

    with caplog.at_level(logging.WARNING, logger=venture_builder.__name__):
        response = client.put(
            "/api/v1/venture-builder/components/venture_identity",
            headers={"Authorization": "Bearer fault-injection"},
            json={},
        )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid venture component update"
    assert PRIVATE_DETAIL not in response.get_data(as_text=True)
    assert PRIVATE_DETAIL not in caplog.text
    assert "ValueError" in caplog.text


def test_global_unexpected_error_log_is_type_only(
    app,
    client,
    monkeypatch,
    caplog,
):
    monkeypatch.setitem(
        app.view_functions,
        "health",
        _fail(RuntimeError(PRIVATE_DETAIL)),
    )

    with caplog.at_level(logging.ERROR, logger=app.logger.name):
        response = client.get("/api/health")

    assert response.status_code == 500
    assert response.get_json()["error"] == "Internal server error"
    assert PRIVATE_DETAIL not in response.get_data(as_text=True)
    assert PRIVATE_DETAIL not in caplog.text
    assert "RuntimeError" in caplog.text


def test_llm_provider_failure_logs_and_audits_only_the_error_type(
    monkeypatch,
    caplog,
):
    private_detail = "provider-token=private founder-plan=private"
    captured = {}
    client = LLMClient(provider="mock")
    monkeypatch.setattr(client.cache, "get", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        client.audit_logger,
        "log_request",
        lambda **_kwargs: "privacy-test-request",
    )
    monkeypatch.setattr(
        client.audit_logger,
        "log_response",
        lambda **kwargs: captured.update(kwargs),
    )
    monkeypatch.setattr(
        client,
        "_try_provider",
        _fail(RuntimeError(private_detail)),
    )

    with caplog.at_level(logging.WARNING, logger="src.services.llm_client"):
        assert client.generate("private founder prompt") == ""

    assert captured["error"] == "All LLM providers failed (RuntimeError)"
    assert private_detail not in caplog.text
    assert private_detail not in repr(captured)
    assert "RuntimeError" in caplog.text


def test_venture_guidance_failure_returns_and_logs_only_stable_details(
    monkeypatch,
    caplog,
):
    private_detail = "provider-token=private founder-plan=private"
    service = VentureGuidanceService()
    monkeypatch.setattr(
        service,
        "_build",
        _fail(RuntimeError(private_detail)),
    )

    with caplog.at_level(
        logging.ERROR,
        logger="src.services.venture_guidance_service",
    ):
        result = service.build(42)

    assert result["error"] == "guidance_build_failed"
    assert result["message"] == "Guidance is temporarily unavailable"
    assert private_detail not in repr(result)
    assert private_detail not in caplog.text
    assert "user_id=42" in caplog.text
    assert "RuntimeError" in caplog.text


def test_every_registered_non_allowlisted_api_rule_rejects_anonymous_first(
    app,
    client,
    monkeypatch,
):
    monkeypatch.setitem(
        app.config,
        "ENFORCE_ANONYMOUS_API_BOUNDARY_IN_TESTS",
        True,
    )
    failures = []
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        if anonymous_access_reason(rule.endpoint, testing=app.testing):
            continue
        path = _rule_path(rule)
        for method in sorted(rule.methods.difference({"HEAD", "OPTIONS"})):
            for probe, headers in (
                ("missing", {}),
                (
                    "invalid",
                    {"Authorization": "Bearer invalid-inventory-token"},
                ),
            ):
                response = client.open(
                    path,
                    method=method,
                    headers=headers,
                    json={},
                )
                expected_errors = (
                    frozenset({"No session token provided"})
                    if probe == "missing"
                    else INVALID_TOKEN_ERRORS
                )
                payload = response.get_json(silent=True) or {}
                if (
                    response.status_code != 401
                    or payload.get("error") not in expected_errors
                    or payload.get("success") is not False
                ):
                    failures.append({
                        "endpoint": rule.endpoint,
                        "method": method,
                        "path": path,
                        "probe": probe,
                        "status": response.status_code,
                        "error": payload.get("error"),
                    })

    assert failures == []


def test_cli_auth_inventory_matches_live_url_map(app):
    result = app.test_cli_runner().invoke(args=["api-contracts"])

    assert result.exit_code == 0
    inventory = json.loads(result.output)
    allowlist, protected_method_count = _anonymous_inventory(app)
    assert inventory["anonymous_boundary"] == {
        "allowlist": allowlist,
        "protected_method_count": protected_method_count,
    }
