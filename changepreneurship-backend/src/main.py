"""Main Flask application - Changepreneurship Platform API"""
import json
import os
import sys
import importlib
import pkgutil
import click
from http import HTTPStatus
from urllib.parse import urlsplit
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_migrate import Migrate
from sqlalchemy import and_, func, inspect, or_, text
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from src.models.assessment import db
import src.models as models_package

# Keep SQLAlchemy's registry complete before development/test create_all calls.
for _model_module in pkgutil.iter_modules(models_package.__path__):
    importlib.import_module(f'{models_package.__name__}.{_model_module.name}')

from src.models.benchmark_data import BenchmarkData  # noqa: F401 ΓÇö register with SQLAlchemy
from src.models.external_connection import ExternalConnection  # noqa: F401
from src.models.data_consent_log import DataConsentLog  # noqa: F401
from src.models.venture import Venture  # noqa: F401
from src.models.market_research import CompetitorEntry, MarketContext, MarketValidityReport  # noqa: F401
from src.models.ecosystem import VentureStateSnapshot, PhaseInvalidationLog, EvidenceLedgerEntry  # noqa: F401 Sprint E1
from src.models.sandbox_execution_log import SandboxExecutionLog  # noqa: F401 P2-2
from src.models.sandbox_receipt import SandboxReceipt  # noqa: F401 P2-2
from src.models.email_send_log import EmailSendLog  # noqa: F401 Sprint 3
from src.utils.api_auth_contract import anonymous_access_reason
from src.utils.auth import get_session_token
from src.utils.limiter import limiter
from src.utils.operator_safety_stop import operator_safety_stop_status
from src.utils.production_config import is_production_environment, validate_production_environment
from src.utils.redis_client import get_redis_client
from src.services.upload_malware_scanner import UploadMalwareScanner
from src.routes.user import user_bp
from src.routes.auth import auth_bp
from src.routes.assessment import assessment_bp
from src.routes.analytics import analytics_bp
from src.routes.purpose_discovery import purpose_discovery_bp
from src.routes.mind_mapping import mind_mapping_bp  # LEGACY — /api/mind-mapping/* kept for backward compat only; canonical is /api/v1/mind-map
from src.routes.value_zone_validator import value_zone_bp  # LEGACY — /api/value-zone/* kept for backward compat only; canonical is /api/v1/value-zone
from src.routes.ai_adoption_roadmap import ai_adoption_bp
from src.routes.enhanced_assessment import enhanced_assessment_bp
from src.routes.dashboard import dashboard_bp
from src.routes.ai_recommendations import ai_recommendations_bp
from src.routes.ai_routes import ai_bp
from src.routes.data_import import data_import_bp
from src.routes.phase1 import phase1_bp
from src.routes.phase2 import phase2_bp
from src.routes.phase3 import phase3_bp
from src.routes.phase4 import phase4_bp
from src.routes.phase5 import phase5_bp
from src.routes.phase6 import phase6_bp
from src.routes.phase7 import phase7_bp
from src.routes.venture_profile import venture_profile_bp
from src.routes.account import account_bp
from src.routes.routing import routing_bp
from src.routes.actions import actions_bp
from src.routes.commitment_gate import commitment_gate_bp
from src.routes.progress import progress_bp
from src.routes.safety import safety_bp
from src.routes.venture_outcomes import venture_outcomes_bp
from src.routes.venture_state import venture_state_bp  # Sprint E2
from src.routes.evidence import evidence_bp  # Sprint E3
from src.routes.deliverables import deliverables_bp  # Sprint P2
from src.routes.graduation import graduation_bp  # Sprint P5
from src.routes.post_journey import post_journey_bp  # P0 post-journey
from src.routes.value_zone_v1 import value_zone_v1_bp  # Sprint S2
from src.routes.mind_map_v1 import mind_map_v1_bp  # Sprint S2
from src.routes.onboarding_v1 import onboarding_v1_bp  # Sprint S3
from src.routes.vos import vos_bp  # Sprint S4-2
from src.routes.venture_cockpit import venture_cockpit_bp  # P3-1
from src.routes.venture_changes import venture_changes_bp  # P3-2
from src.routes.metrics import metrics_bp  # P7-1
from src.routes.billing import billing_bp  # TASK-17
from src.routes.venture_builder import venture_builder_bp
from src.routes.credits import credits_bp  # Sprint 2 — Venture Credits ledger
from src.routes.project_resources import project_resources_bp
from src.routes.institutional_verification import institutional_verification_bp
from src.routes.professional_review import professional_review_bp  # S8-2
from src.routes.privacy import privacy_bp  # S11-1
from src.routes.mvp_infrastructure import mvp_bp
from src.routes.mvp_logic import mvp_logic_bp
from src.routes.mvp_success_metrics import prevented_harm_bp
from src.routes.mentor_sources import mentor_sources_bp
from src.routes.notifications import notifications_bp
from src.routes.review_queue import review_queue_bp
from src.routes.workspaces import workspaces_bp
from src.routes.project_resources import project_resources_bp

_flask_env = os.getenv("FLASK_ENV", "development").strip().lower()
_test_helpers_enabled = os.getenv("ENABLE_TEST_HELPERS", "false").lower() in ("1", "true", "yes")
_sandbox_executor_enabled = os.getenv(
    "SANDBOX_EXECUTOR_ENABLED", "false"
).lower() in ("1", "true", "yes")
if _flask_env == "production" and _test_helpers_enabled:
    raise RuntimeError(
        "ENABLE_TEST_HELPERS must not be enabled when FLASK_ENV=production. "
        "Use a non-production environment for deterministic E2E fixtures."
    )

if _flask_env == "production":
    _production_config_errors = validate_production_environment()
    if _production_config_errors:
        raise RuntimeError("Invalid production configuration: " + "; ".join(_production_config_errors))

if _sandbox_executor_enabled or _test_helpers_enabled:
    from src.utils.sandbox_signing import sandbox_signing_secret  # noqa: E402

    sandbox_signing_secret()
    from src.routes.sandbox import sandbox_bp as _sandbox_bp  # noqa: E402
if _test_helpers_enabled:
    from src.routes.test_helpers import test_helpers_bp as _test_helpers_bp  # noqa: E402

app = Flask(__name__, static_folder=None)
# Trust exactly 1 proxy (Caddy) so get_remote_address returns the real client IP
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Configuration ΓÇö SECRET_KEY must be set via environment variable in production
_secret_key = os.getenv("SECRET_KEY")
if not _secret_key:
    if _flask_env == "production":
        raise RuntimeError("SECRET_KEY environment variable must be set in production")
    _secret_key = "dev-only-insecure-key-do-not-use-in-production"
    print("[WARNING] SECRET_KEY not set - using insecure dev key. Set SECRET_KEY in production!")
app.config["SECRET_KEY"] = _secret_key
# Invitation recipient lookups must survive SECRET_KEY rotation. Production
# already requires ENCRYPTION_KEY to remain stable and recoverable.
app.config["INVITATION_LOOKUP_KEY"] = os.getenv("ENCRYPTION_KEY") or _secret_key
app.config["RATELIMIT_ENABLED"] = os.getenv("RATELIMIT_ENABLED", "true").lower() not in ("0", "false", "no")
_reviewer_ids_raw = os.getenv("INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS", "").strip()
try:
    _reviewer_ids = frozenset(
        int(value.strip()) for value in _reviewer_ids_raw.split(",")
        if value.strip()
    )
except ValueError as exc:
    raise RuntimeError(
        "INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS must be comma-separated positive user IDs"
    ) from exc
if any(user_id <= 0 for user_id in _reviewer_ids):
    raise RuntimeError(
        "INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS must contain only positive user IDs"
    )
app.config["INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS"] = _reviewer_ids
app.config["UPLOAD_MALWARE_SCANNER"] = os.getenv("UPLOAD_MALWARE_SCANNER", "disabled").strip().lower()
app.config["UPLOAD_MALWARE_SCANNER_HOST"] = os.getenv("UPLOAD_MALWARE_SCANNER_HOST", "").strip()
app.config["UPLOAD_MALWARE_SCANNER_PORT"] = os.getenv("UPLOAD_MALWARE_SCANNER_PORT", "3310").strip()
app.config["UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS"] = os.getenv("UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS", "5").strip()

# CORS Configuration
if _flask_env == "production":
    DEFAULT_ORIGINS = ""  # in production, ALLOWED_ORIGINS must be explicitly set
else:
    DEFAULT_ORIGINS = "http://localhost:5173,http://localhost:5174,http://localhost:5175"
def _canonicalize_allowed_origin(value):
    """Match the serialization browsers use for the Origin header.

    An origin never contains a path, so browsers serialize the site root
    without a trailing slash. Production validation permits the equivalent
    root URL form (``https://example.test/``); normalize it before passing the
    allowlist to Flask-CORS and the CSRF origin check.
    """
    value = value.strip()
    return value[:-1] if value.endswith("/") else value


origins = [
    _canonicalize_allowed_origin(o)
    for o in os.getenv("ALLOWED_ORIGINS", DEFAULT_ORIGINS).split(",")
    if o.strip()
]

if _flask_env == "production" and not origins:
    raise RuntimeError("ALLOWED_ORIGINS environment variable must be set in production")

print(f"[Startup] CORS ALLOWED_ORIGINS => {origins}")

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": origins,
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "Idempotency-Key",
            ],
            "supports_credentials": True,
        }
    },
)


@app.after_request
def set_security_headers(response):
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    # Blueprint responses carrying private document metadata opt into the
    # stricter policy. The app hook runs afterward and must not weaken it.
    if response.headers.get("Referrer-Policy") != "no-referrer":
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # This process is API-only; the catch-all returns JSON 404s and the SPA is
    # served by the separate frontend/reverse-proxy deployment.
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
    response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=()"
    if is_production_environment():
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


def _default_error_message(status_code):
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return 'Request failed'


def _is_api_path(path):
    return path == '/api' or path.startswith('/api/')


@app.after_request
def normalize_api_error_envelope(response):
    """Add the shared contract to JSON API errors without changing legacy fields."""
    if not _is_api_path(request.path) or response.status_code < 400 or not response.is_json:
        return response

    payload = response.get_json(silent=True)
    normalized = dict(payload) if isinstance(payload, dict) else {'data': payload}
    error = normalized.get('error')
    if not isinstance(error, str) or not error.strip():
        error = next(
            (
                normalized[field]
                for field in ('message', 'detail')
                if isinstance(normalized.get(field), str) and normalized[field].strip()
            ),
            _default_error_message(response.status_code),
        )
    normalized['success'] = False
    normalized['error'] = error
    if response.status_code == 429:
        raw_retry_after = response.headers.get('Retry-After')
        try:
            retry_after_seconds = int(raw_retry_after)
        except (TypeError, ValueError):
            retry_after_seconds = 60
        retry_after_seconds = max(1, min(retry_after_seconds, 86_400))
        normalized['code'] = 'RATE_LIMITED'
        normalized['retry_after_seconds'] = retry_after_seconds
        response.headers['Retry-After'] = str(retry_after_seconds)
    response.set_data(app.json.dumps(normalized) + '\n')
    return response


@app.errorhandler(HTTPException)
def handle_api_http_error(error):
    if not _is_api_path(request.path):
        return error
    return jsonify({'error': error.description or error.name}), error.code or 500


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    app.logger.error(
        'Unhandled exception for %s %s error_type=%s',
        request.method,
        request.path,
        type(error).__name__,
    )
    return jsonify({'error': 'Internal server error'}), 500


_SENSITIVE_PATHS = ('/api/auth/', '/api/users')


@app.before_request
def enforce_anonymous_api_boundary():
    """Reject anonymous registered API requests before route-specific work."""
    if app.testing and not app.config.get(
        'ENFORCE_ANONYMOUS_API_BOUNDARY_IN_TESTS',
        False,
    ):
        return
    if (
        not _is_api_path(request.path)
        or request.endpoint is None
        or request.method == 'OPTIONS'
        or anonymous_access_reason(request.endpoint, testing=app.testing)
    ):
        return
    if not get_session_token():
        return jsonify({'error': 'No session token provided'}), 401


@app.before_request
def audit_log():
    """Log all requests to sensitive auth/user endpoints."""
    if request.path.startswith(_SENSITIVE_PATHS):
        token_present = bool(request.headers.get('Authorization') or request.cookies.get('session_token'))
        app.logger.info(
            f"[AUDIT] {request.method} {request.path} "
            f"ip={request.remote_addr} token={'present' if token_present else 'none'}"
        )


@app.before_request
def csrf_origin_check():
    """In production, reject state-changing requests from unexpected origins."""
    if not is_production_environment():
        return
    if request.method in ('GET', 'HEAD', 'OPTIONS'):
        return
    allowed = set(origins)  # `origins` already defined above in CORS config
    origin = request.headers.get('Origin')
    if not origin and (referer := request.headers.get('Referer')):
        parsed = urlsplit(referer)
        origin = f'{parsed.scheme}://{parsed.netloc}'
    # Bearer-token clients are not susceptible to browser cookie CSRF. A
    # cookie-authenticated state change, however, must prove its browser
    # origin instead of relying on SameSite as the only boundary.
    using_cookie_auth = bool(request.cookies.get('session_token')) and not request.headers.get('Authorization')
    if using_cookie_auth and not origin:
        app.logger.warning('[CSRF] Blocked cookie-authenticated request without Origin or Referer')
        return jsonify({'error': 'Forbidden'}), 403
    if origin and origin not in allowed:
        app.logger.warning(f"[CSRF] Blocked request from origin: {origin}")
        return jsonify({'error': 'Forbidden'}), 403

# Register blueprints
app.register_blueprint(user_bp, url_prefix="/api")
app.register_blueprint(user_bp, url_prefix="/api/v1", name="user_v1")
app.register_blueprint(auth_bp, url_prefix="/api/auth")
app.register_blueprint(assessment_bp, url_prefix="/api/assessment")
app.register_blueprint(analytics_bp, url_prefix="/api/analytics")
app.register_blueprint(purpose_discovery_bp, url_prefix="/api/purpose-discovery")
app.register_blueprint(mind_mapping_bp, url_prefix="/api/mind-mapping")  # LEGACY — not called by canonical FE pages
app.register_blueprint(value_zone_bp, url_prefix="/api/value-zone")  # LEGACY — not called by canonical FE pages
app.register_blueprint(ai_adoption_bp, url_prefix="/api/ai-adoption")
app.register_blueprint(enhanced_assessment_bp, url_prefix="/api/enhanced-assessment")
app.register_blueprint(dashboard_bp)
app.register_blueprint(ai_recommendations_bp)
app.register_blueprint(ai_bp, url_prefix="/api/ai")
app.register_blueprint(data_import_bp, url_prefix="/api/data/import")
app.register_blueprint(phase1_bp, url_prefix="/api/v1")
app.register_blueprint(phase2_bp, url_prefix="/api/v1")
app.register_blueprint(phase3_bp, url_prefix="/api/v1")
app.register_blueprint(phase4_bp, url_prefix="/api/v1")
app.register_blueprint(phase5_bp, url_prefix="/api/v1")
app.register_blueprint(phase6_bp, url_prefix="/api/v1")
app.register_blueprint(phase7_bp, url_prefix="/api/v1")
app.register_blueprint(venture_profile_bp, url_prefix="/api/v1")
app.register_blueprint(account_bp, url_prefix="/api/v1")
app.register_blueprint(routing_bp, url_prefix="/api/v1")
app.register_blueprint(actions_bp, url_prefix="/api/v1")
app.register_blueprint(commitment_gate_bp, url_prefix="/api/v1")
app.register_blueprint(progress_bp, url_prefix="/api/v1")
app.register_blueprint(safety_bp, url_prefix="/api/v1")
app.register_blueprint(venture_outcomes_bp, url_prefix="/api/v1")
app.register_blueprint(venture_state_bp, url_prefix="/api/v1")  # Sprint E2
app.register_blueprint(evidence_bp, url_prefix="/api/v1")  # Sprint E3
app.register_blueprint(deliverables_bp, url_prefix="/api/v1")  # Sprint P2
app.register_blueprint(graduation_bp, url_prefix="/api/v1")  # Sprint P5
app.register_blueprint(post_journey_bp, url_prefix="/api/v1")  # P0 post-journey
app.register_blueprint(value_zone_v1_bp, url_prefix="/api/v1")  # Sprint S2
app.register_blueprint(mind_map_v1_bp, url_prefix="/api/v1")  # Sprint S2
app.register_blueprint(onboarding_v1_bp, url_prefix="/api/v1")  # Sprint S3
app.register_blueprint(vos_bp, url_prefix="/api/v1")            # Sprint S4-2
app.register_blueprint(venture_cockpit_bp, url_prefix="/api/v1")  # P3-1
app.register_blueprint(venture_changes_bp, url_prefix="/api/v1")  # P3-2
app.register_blueprint(metrics_bp, url_prefix="/api/v1")  # P7-1
app.register_blueprint(professional_review_bp, url_prefix="/api/v1")  # S8-2
app.register_blueprint(privacy_bp, url_prefix="/api/v1")  # S11-1
app.register_blueprint(billing_bp, url_prefix="/api/v1")  # TASK-17
app.register_blueprint(project_resources_bp, url_prefix="/api/v1")
app.register_blueprint(venture_builder_bp, url_prefix="/api/v1")
app.register_blueprint(credits_bp, url_prefix="/api/v1")  # Sprint 2 — Venture Credits ledger
app.register_blueprint(institutional_verification_bp, url_prefix="/api/v1")
app.register_blueprint(mvp_bp, url_prefix="/api/mvp")
app.register_blueprint(mvp_logic_bp, url_prefix="/api/mvp/logic")
app.register_blueprint(prevented_harm_bp, url_prefix="/api/v1")
app.register_blueprint(mentor_sources_bp, url_prefix="/api/mvp/mentor-sources")
app.register_blueprint(notifications_bp, url_prefix="/api/v1")
app.register_blueprint(review_queue_bp, url_prefix="/api/v1")
app.register_blueprint(workspaces_bp, url_prefix="/api/v1")
app.register_blueprint(project_resources_bp, url_prefix="/api/v1")
if _sandbox_executor_enabled or _test_helpers_enabled:
    try:
        app.register_blueprint(_sandbox_bp, url_prefix='/api/v1')  # P2-2 sandbox executor
    except Exception:
        pass
if _test_helpers_enabled:
    app.register_blueprint(_test_helpers_bp, url_prefix="/api/v1")  # E2E test helpers only

# Database configuration
database_url = os.getenv("DATABASE_URL")
if database_url:
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    # Fallback to SQLite for development without DATABASE_URL
    db_path = os.path.join(os.path.dirname(__file__), "database", "app.db")
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_size": 10,
    "pool_recycle": 300,
    "pool_pre_ping": True,
    "max_overflow": 5,
}
db.init_app(app)
migrate = Migrate(app, db)
limiter.init_app(app)


@app.cli.command('doctor')
def doctor_command():
    """Check runtime dependencies without exposing configuration values."""
    problems = []
    try:
        db.session.execute(text('SELECT 1'))
        click.echo('database: ok')
    except Exception as exc:
        db.session.rollback()
        problems.append('database is unreachable')
        click.echo(f'database: failed ({type(exc).__name__})')

    if _flask_env == 'production':
        try:
            redis_client = get_redis_client()
            if redis_client is None:
                raise RuntimeError('Redis is unavailable')
            redis_client.ping()
            click.echo('redis: ok')
        except Exception as exc:
            problems.append('redis is unreachable')
            click.echo(f'redis: failed ({type(exc).__name__})')

        try:
            UploadMalwareScanner.from_config(app.config).ping()
            click.echo('upload_scanner: ok')
        except Exception as exc:
            problems.append('upload scanner is unreachable')
            click.echo(f'upload_scanner: failed ({type(exc).__name__})')

        if 'redis is unreachable' in problems or 'database is unreachable' in problems:
            problems.append('action worker dependencies are unavailable')
            click.echo('action_worker_dependencies: failed')
        else:
            click.echo('action_worker_dependencies: ok')

    if _flask_env == 'production' and _test_helpers_enabled:
        problems.append('test helpers are enabled in production')
        click.echo('test_helpers: unsafe')
    else:
        click.echo('test_helpers: safe')

    if problems:
        raise click.ClickException('; '.join(problems))
    click.echo('status: ok')


@app.cli.command('operator-safety-stop-status')
def operator_safety_stop_status_command():
    """Report scoped stops without exposing deployment configuration values."""
    status = operator_safety_stop_status()
    active = status['active_capabilities']
    click.echo(f"configuration_valid: {str(status['configuration_valid']).lower()}")
    click.echo(f"active_capabilities: {','.join(active) if active else 'none'}")
    if not status['configuration_valid']:
        raise click.ClickException(
            'configuration is invalid; all outbound capabilities are stopped'
        )


@app.cli.command('support-bundle')
@click.option(
    '--output-directory',
    required=True,
    help='Existing absolute directory outside the repository.',
)
@click.option('--app-version', required=True, help='Deployed release version.')
def support_bundle_command(output_directory: str, app_version: str):
    """Create a consented metadata-only dependency support bundle."""
    from src.services.support_bundle_service import create_support_bundle

    consent_reference = click.prompt('Consent reference', hide_input=True)

    def database_status():
        try:
            db.session.execute(text('SELECT 1'))
        except Exception:
            db.session.rollback()
            return {'status': 'unavailable', 'error_code': 'DATABASE_UNAVAILABLE'}
        db.session.rollback()
        return {'status': 'ready'}

    def redis_status():
        try:
            client = get_redis_client()
            if client is None or not client.ping():
                raise RuntimeError
        except Exception:
            return {'status': 'unavailable', 'error_code': 'REDIS_UNAVAILABLE'}
        return {'status': 'ready'}

    try:
        path = create_support_bundle(
            consent_reference=consent_reference,
            output_directory=output_directory,
            app_version=app_version,
            dependency_checks={
                'database': database_status,
                'redis': redis_status,
            },
        )
    except (TypeError, ValueError) as exc:
        raise click.ClickException(str(exc)) from None
    except Exception:
        raise click.ClickException('Support bundle generation failed.') from None
    click.echo(f'support_bundle: {path}')


@app.cli.command('api-contracts')
def api_contracts_command():
    """Emit a deterministic, operator-only inventory of registered API routes."""
    routes = {}
    anonymous_routes = []
    protected_method_count = 0
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith('/api/'):
            continue
        methods = rule.methods.difference({'HEAD', 'OPTIONS'})
        if methods:
            routes.setdefault(rule.rule, set()).update(methods)
            reason = anonymous_access_reason(rule.endpoint, testing=app.testing)
            if reason:
                anonymous_routes.append({
                    'endpoint': rule.endpoint,
                    'path': rule.rule,
                    'methods': sorted(methods),
                    'reason': reason,
                })
            else:
                protected_method_count += len(methods)

    inventory = {
        'schema_version': 1,
        'error_envelope': {
            'scope': '/api/** JSON responses with status >= 400',
            'required': {'success': False, 'error': 'string'},
        },
        'anonymous_boundary': {
            'allowlist': sorted(
                anonymous_routes,
                key=lambda route: (
                    route['path'],
                    route['endpoint'],
                    route['methods'],
                ),
            ),
            'protected_method_count': protected_method_count,
        },
        'routes': [
            {'path': path, 'methods': sorted(methods)}
            for path, methods in sorted(routes.items())
        ],
    }
    click.echo(json.dumps(inventory, sort_keys=True))


@app.cli.command('api-usage-audit')
def api_usage_audit_command():
    """Emit a deterministic route-to-caller and orphan-retention inventory."""
    from pathlib import Path

    from src.services.api_usage_audit_service import build_api_usage_inventory

    repository_root = Path(__file__).resolve().parents[2]
    inventory = build_api_usage_inventory(app, repository_root)
    click.echo(json.dumps(inventory, sort_keys=True))


@app.cli.command('reconcile-credits')
@click.option('--apply', is_flag=True, help='Apply ledger-derived balance repairs.')
@click.option('--confirm', default='', help='Required with --apply: RECONCILE_CREDITS')
def reconcile_credits_command(apply: bool, confirm: str):
    """Check, and only with explicit confirmation repair, denormalized credit balances."""
    from src.models.credits import (
        CreditAccount,
        CreditLedgerEntry,
        INTRODUCTORY_CREDITS,
        STATUS_CHARGED,
        STATUS_CREDITED,
    )

    if apply and confirm != 'RECONCILE_CREDITS':
        raise click.UsageError('--apply requires --confirm RECONCILE_CREDITS')

    mismatches = []
    account_query = CreditAccount.query.order_by(CreditAccount.id)
    if apply:
        # Billing mutations acquire the same row lock in credit_service, so an
        # apply run cannot overwrite a charge or replenishment committed after
        # this reconciliation read.
        account_query = account_query.with_for_update()
    accounts = account_query.all()
    for account in accounts:
        expected_balance = INTRODUCTORY_CREDITS
        expected_monthly_spend = 0
        entries = CreditLedgerEntry.query.filter_by(account_id=account.id).all()
        for entry in entries:
            if entry.status == STATUS_CHARGED:
                expected_balance -= entry.billed_credits
            elif entry.status == STATUS_CREDITED:
                # Replenishment receipts historically store a negative
                # ``billed_credits`` value because they fund the account.  A
                # few early imports used a positive value, so treat the
                # status as authoritative and add the magnitude either way,
                # net of durable refund/dispute reversals.
                expected_balance += max(
                    0,
                    abs(entry.billed_credits) - entry.reversed_credits,
                )
            # REFUNDED entries intentionally contribute neither balance nor
            # spend: refund() has already restored both denormalized fields.
            if entry.status == STATUS_CHARGED and (
                account.cycle_started_at is None or entry.created_at >= account.cycle_started_at
            ):
                expected_monthly_spend += entry.billed_credits
        if (account.balance, account.monthly_spend) != (expected_balance, expected_monthly_spend):
            mismatches.append((account, expected_balance, expected_monthly_spend))

    if apply:
        for account, expected_balance, expected_monthly_spend in mismatches:
            account.balance = expected_balance
            account.monthly_spend = expected_monthly_spend
        db.session.commit()
    else:
        # Release the read transaction before a caller handles a mismatch.
        db.session.rollback()

    click.echo(f'credit_accounts: {len(accounts)}')
    click.echo(f'credit_balance_mismatches: {len(mismatches)}')
    if apply:
        click.echo(f'credit_balance_repaired: {len(mismatches)}')
    if mismatches and not apply:
        raise click.ClickException('credit reconciliation required; rerun with explicit confirmation to apply')
    click.echo('status: ok')


@app.cli.command('backfill-stripe-purchase-identities')
@click.option(
    '--apply',
    is_flag=True,
    help='Retrieve and persist verified legacy PaymentIntent/Charge identities.',
)
@click.option(
    '--confirm',
    default='',
    help='Required with --apply: BACKFILL_STRIPE_PURCHASE_IDENTITIES',
)
def backfill_stripe_purchase_identities_command(apply: bool, confirm: str):
    """Fail closed until every settled Stripe purchase has a routing identity."""
    from src.services.stripe_checkout_service import (
        StripeCheckoutError,
        StripeCheckoutService,
    )

    if apply and confirm != 'BACKFILL_STRIPE_PURCHASE_IDENTITIES':
        raise click.UsageError(
            '--apply requires --confirm '
            'BACKFILL_STRIPE_PURCHASE_IDENTITIES'
        )

    before = StripeCheckoutService.legacy_identity_readiness()
    db.session.rollback()
    result = {'attempted': 0, 'backfilled': 0, 'failed': 0}
    if apply and before['missing_provider_identity']:
        try:
            result = StripeCheckoutService.backfill_legacy_purchase_identities()
        except StripeCheckoutError as exc:
            raise click.ClickException(str(exc)) from None

    after = StripeCheckoutService.legacy_identity_readiness()
    db.session.rollback()
    click.echo(
        'stripe_identity_required_purchases: '
        f"{after['identity_required_purchases']}"
    )
    click.echo(
        'stripe_identity_missing_before: '
        f"{before['missing_provider_identity']}"
    )
    if apply:
        click.echo(f"stripe_identity_backfill_attempted: {result['attempted']}")
        click.echo(f"stripe_identity_backfilled: {result['backfilled']}")
        click.echo(f"stripe_identity_backfill_failed: {result['failed']}")
    click.echo(
        'stripe_identity_missing_after: '
        f"{after['missing_provider_identity']}"
    )
    if result['failed'] or not after['ready']:
        raise click.ClickException(
            'legacy Stripe purchase identity reconciliation required; '
            'run the explicitly confirmed backfill before release'
        )
    click.echo('status: ok')


@app.cli.command('migrate-legacy-mvp-actions')
@click.option(
    '--apply',
    is_flag=True,
    help='Persist one validated batch of historical MVP actions.',
)
@click.option(
    '--confirm',
    default='',
    help='Required with --apply: MIGRATE_LEGACY_MVP_ACTIONS',
)
@click.option(
    '--batch-size',
    type=click.IntRange(1, 1000),
    default=100,
    show_default=True,
)
def migrate_legacy_mvp_actions_command(apply: bool, confirm: str, batch_size: int):
    """Dry-run or migrate one bounded, idempotent legacy-action batch."""
    if apply and confirm != 'MIGRATE_LEGACY_MVP_ACTIONS':
        raise click.UsageError(
            '--apply requires --confirm MIGRATE_LEGACY_MVP_ACTIONS'
        )

    from src.services.legacy_action_migration import backfill_legacy_actions

    try:
        result = backfill_legacy_actions(apply=apply, limit=batch_size)
    except Exception as exc:
        db.session.rollback()
        app.logger.error(
            'Legacy MVP action migration batch failed error_type=%s',
            type(exc).__name__,
        )
        raise click.ClickException(
            f'legacy action batch failed ({type(exc).__name__}); no batch changes were committed'
        ) from None

    click.echo(f"scanned: {result['scanned']}")
    click.echo(f"eligible: {result['eligible']}")
    click.echo(f"migrated: {result['migrated']}")
    click.echo(f"invalid_records: {len(result['errors'])}")
    for error in result['errors']:
        click.echo(
            f"invalid_legacy_action_id: {error['legacy_action_id']} "
            f"reason: {error['error_code']}"
        )
    click.echo(f"mode: {'apply' if apply else 'dry-run'}")
    if result['errors']:
        raise click.ClickException(
            'no records in this batch were migrated; correct or explicitly quarantine invalid source rows first'
        )
    if result['scanned'] == batch_size:
        click.echo('more_records_may_remain: rerun the command to process the next batch')
    click.echo('status: ok')


@app.cli.command('audit-data-integrity')
def audit_data_integrity_command():
    """Report cross-record integrity anomalies without changing founder data."""
    from src.models.assessment import Assessment
    from src.models.user_action import REQUIRES_APPROVAL, VALID_TRANSITIONS, UserAction
    from src.models.workspace import Workspace, WorkspaceMembership

    assessment_issues = Assessment.query.filter(or_(
        Assessment.progress_percentage < 0,
        Assessment.progress_percentage > 100,
        and_(Assessment.is_completed.is_(True), Assessment.completed_at.is_(None)),
        and_(Assessment.is_completed.is_(False), Assessment.completed_at.is_not(None)),
    )).count()

    missing_owner_memberships = (
        db.session.query(Workspace)
        .outerjoin(WorkspaceMembership, and_(
            WorkspaceMembership.workspace_id == Workspace.id,
            WorkspaceMembership.user_id == Workspace.owner_id,
            WorkspaceMembership.revoked_at.is_(None),
        ))
        .filter(WorkspaceMembership.id.is_(None))
        .count()
    )
    owner_role_mismatches = (
        db.session.query(WorkspaceMembership)
        .join(Workspace, WorkspaceMembership.workspace_id == Workspace.id)
        .filter(
            WorkspaceMembership.revoked_at.is_(None),
            WorkspaceMembership.role == 'owner',
            WorkspaceMembership.user_id != Workspace.owner_id,
        )
        .count()
    )
    multiple_owner_memberships = (
        db.session.query(Workspace.id)
        .outerjoin(WorkspaceMembership, and_(
            WorkspaceMembership.workspace_id == Workspace.id,
            WorkspaceMembership.role == 'owner',
            WorkspaceMembership.revoked_at.is_(None),
        ))
        .group_by(Workspace.id)
        .having(func.count(WorkspaceMembership.id) > 1)
        .count()
    )

    invalid_action_states = UserAction.query.filter(
        UserAction.approval_status.notin_(VALID_TRANSITIONS)
    ).count()
    action_timestamp_issues = UserAction.query.filter(or_(
        and_(UserAction.approval_status == 'EXECUTING', UserAction.execution_started_at.is_(None)),
        and_(UserAction.approval_status == 'EXECUTED', UserAction.executed_at.is_(None)),
        and_(UserAction.approval_status == 'OUTCOME_RECORDED', UserAction.outcome_recorded_at.is_(None)),
    )).count()
    workspace_review_issues = (
        db.session.query(UserAction)
        .outerjoin(WorkspaceMembership, and_(
            WorkspaceMembership.workspace_id == UserAction.workspace_id,
            WorkspaceMembership.user_id == UserAction.user_id,
            WorkspaceMembership.revoked_at.is_(None),
        ))
        .filter(
            UserAction.workspace_id.is_not(None),
            or_(
                WorkspaceMembership.id.is_(None),
                UserAction.action_type.notin_(REQUIRES_APPROVAL),
            ),
        )
        .count()
    )

    report = {
        'assessment_state_issues': assessment_issues,
        'workspace_missing_owner_memberships': missing_owner_memberships,
        'workspace_owner_role_mismatches': owner_role_mismatches,
        'workspace_multiple_owner_memberships': multiple_owner_memberships,
        'action_invalid_states': invalid_action_states,
        'action_timestamp_issues': action_timestamp_issues,
        'workspace_review_action_issues': workspace_review_issues,
    }
    click.echo('integrity_audit: read_only')
    for name, count in report.items():
        click.echo(f'{name}: {count}')
    db.session.rollback()
    if any(report.values()):
        click.echo('remediation: operator-reviewed plan required; no non-credit records were changed')
        raise click.ClickException('data integrity review required')
    click.echo('status: ok')


@app.cli.command('retention-cleanup')
@click.option('--apply', 'apply_changes', is_flag=True, help='Delete eligible transient records.')
@click.option('--confirm', default='', help='Required confirmation phrase when --apply is used.')
def retention_cleanup_command(apply_changes: bool, confirm: str):
    """Preview or apply the approved transient-data retention schedule."""
    import json

    from src.services.data_retention_service import (
        DataRetentionService,
        RetentionApplyError,
    )

    if apply_changes and confirm != 'DELETE-EXPIRED-TRANSIENT-DATA':
        raise click.ClickException(
            'rerun with --confirm DELETE-EXPIRED-TRANSIENT-DATA to apply'
        )

    service = DataRetentionService()
    try:
        report = service.apply() if apply_changes else service.preview()
    except RetentionApplyError as error:
        click.echo(json.dumps(error.report, sort_keys=True), err=True)
        raise click.ClickException(str(error)) from None
    click.echo(json.dumps(report, sort_keys=True))

# Auto-create tables for SQLite only. Flask-Migrate imports this module before
# running the requested revision, so disable the development convenience for
# every ``flask ... db ...`` command unless the caller explicitly overrides it.
_running_migration_command = any(argument == "db" for argument in sys.argv[1:])
_auto_create_default = "false" if _running_migration_command else "true"
_auto_create_sqlite_schema = os.getenv("AUTO_CREATE_SQLITE_SCHEMA", _auto_create_default).lower() in ("1", "true", "yes")
with app.app_context():
    try:
        engine_name = db.engine.url.get_backend_name()
        if engine_name == 'sqlite' and _auto_create_sqlite_schema:
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            if not tables:
                print("[Startup] SQLite: No tables found, creating...")
                db.create_all()
            else:
                required = {"user", "entrepreneur_profile", "user_session"}
                missing = required.difference(tables)
                if missing:
                    print(f"[Startup] SQLite: Missing {missing}, creating...")
                    db.create_all()
        elif engine_name != 'sqlite':
            print(f"[Startup] Using {engine_name}, skipping auto-create (use migrations)")
        else:
            print("[Startup] SQLite auto-create disabled; use Flask-Migrate")
    except Exception as e:
        print(f"[Startup] DB init error: {e}")


@app.route("/api/<path:any_path>", methods=["OPTIONS"])
def cors_preflight(any_path):
    """Handle CORS preflight requests"""
    return ("", 204)

@app.get("/", defaults={"path": ""})
@app.get("/<path:path>")
def serve(path):
    # This is an API-only server — no static file serving
    return jsonify({"error": "Not found"}), 404


@app.get('/api/health')
@limiter.exempt
def health():
    return jsonify({"status": "ok"})


@app.get('/api/readiness')
@limiter.limit('60 per minute')
def readiness():
    try:
        db.session.execute(text('SELECT 1'))
    except Exception as exc:
        db.session.rollback()
        app.logger.warning('Readiness database check failed: %s', type(exc).__name__)
        return jsonify({'status': 'not_ready'}), 503
    if _flask_env == 'production':
        try:
            redis_client = get_redis_client()
            if redis_client is None:
                raise RuntimeError('Redis is unavailable')
            redis_client.ping()
            UploadMalwareScanner.from_config(app.config).ping()
        except Exception as exc:
            app.logger.warning('Readiness dependency check failed: %s', type(exc).__name__)
            return jsonify({'status': 'not_ready'}), 503
    stop_status = operator_safety_stop_status()
    if stop_status['active_capabilities']:
        return jsonify({
            'status': 'degraded',
            'operator_safety_stop': stop_status,
        })
    return jsonify({'status': 'ready'})
