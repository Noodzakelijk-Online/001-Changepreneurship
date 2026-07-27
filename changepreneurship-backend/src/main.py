"""Main Flask application - Changepreneurship Platform API"""
import os
import sys
import importlib
import pkgutil
import click
from urllib.parse import urlsplit
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Flask, send_from_directory, jsonify, request
from flask_cors import CORS
from flask_migrate import Migrate
from sqlalchemy import inspect, text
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
from src.utils.limiter import limiter
from src.utils.production_config import is_production_environment, validate_production_environment
from src.routes.user import user_bp
from src.routes.auth import auth_bp
from src.routes.assessment import assessment_bp
from src.routes.analytics import analytics_bp
from src.routes.principles import principles_bp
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
from src.routes.progress import progress_bp
from src.routes.safety import safety_bp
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
from src.routes.growth_strategy import growth_strategy_bp
from src.routes.venture_builder import venture_builder_bp
from src.routes.credits import credits_bp  # Sprint 2 — Venture Credits ledger
from src.routes.professional_review import professional_review_bp  # S8-2
from src.routes.privacy import privacy_bp  # S11-1
from src.routes.llm_status import llm_status_bp  # TASK-2 LLM fallback
from src.routes.mvp_infrastructure import mvp_bp
from src.routes.mvp_logic import mvp_logic_bp
from src.routes.mentor_sources import mentor_sources_bp
from src.routes.notifications import notifications_bp
from src.routes.review_queue import review_queue_bp
from src.routes.workspaces import workspaces_bp

_flask_env = os.getenv("FLASK_ENV", "development").strip().lower()
_test_helpers_enabled = os.getenv("ENABLE_TEST_HELPERS", "false").lower() in ("1", "true", "yes")
if _flask_env == "production" and _test_helpers_enabled:
    raise RuntimeError(
        "ENABLE_TEST_HELPERS must not be enabled when FLASK_ENV=production. "
        "Use a non-production environment for deterministic E2E fixtures."
    )

if _flask_env == "production":
    _production_config_errors = validate_production_environment()
    if _production_config_errors:
        raise RuntimeError("Invalid production configuration: " + "; ".join(_production_config_errors))

if os.getenv('SANDBOX_EXECUTOR_ENABLED', 'false').lower() in ('1', 'true', 'yes') or \
        _test_helpers_enabled:
    from src.routes.sandbox import sandbox_bp as _sandbox_bp  # noqa: E402
if _test_helpers_enabled:
    from src.routes.test_helpers import test_helpers_bp as _test_helpers_bp  # noqa: E402

app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), "static"))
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
app.config["RATELIMIT_ENABLED"] = os.getenv("RATELIMIT_ENABLED", "true").lower() not in ("0", "false", "no")
app.config["UPLOAD_MALWARE_SCANNER"] = os.getenv("UPLOAD_MALWARE_SCANNER", "disabled").strip().lower()
app.config["UPLOAD_MALWARE_SCANNER_HOST"] = os.getenv("UPLOAD_MALWARE_SCANNER_HOST", "").strip()
app.config["UPLOAD_MALWARE_SCANNER_PORT"] = os.getenv("UPLOAD_MALWARE_SCANNER_PORT", "3310").strip()
app.config["UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS"] = os.getenv("UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS", "5").strip()

# CORS Configuration
if _flask_env == "production":
    DEFAULT_ORIGINS = ""  # in production, ALLOWED_ORIGINS must be explicitly set
else:
    DEFAULT_ORIGINS = "http://localhost:5173,http://localhost:5174,http://localhost:5175"
origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]

if _flask_env == "production" and not origins:
    raise RuntimeError("ALLOWED_ORIGINS environment variable must be set in production")

print(f"[Startup] CORS ALLOWED_ORIGINS => {origins}")

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": origins,
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
            "supports_credentials": True,
        }
    },
)


@app.after_request
def set_security_headers(response):
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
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


_SENSITIVE_PATHS = ('/api/auth/', '/api/users')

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
app.register_blueprint(principles_bp, url_prefix="/api")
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
app.register_blueprint(progress_bp, url_prefix="/api/v1")
app.register_blueprint(safety_bp, url_prefix="/api/v1")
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
app.register_blueprint(growth_strategy_bp, url_prefix="/api/v1")
app.register_blueprint(venture_builder_bp, url_prefix="/api/v1")
app.register_blueprint(credits_bp, url_prefix="/api/v1")  # Sprint 2 — Venture Credits ledger
app.register_blueprint(llm_status_bp, url_prefix="/api/v1")  # TASK-2 LLM fallback
app.register_blueprint(mvp_bp, url_prefix="/api/mvp")
app.register_blueprint(mvp_logic_bp, url_prefix="/api/mvp/logic")
app.register_blueprint(mentor_sources_bp, url_prefix="/api/mvp/mentor-sources")
app.register_blueprint(notifications_bp, url_prefix="/api/v1")
app.register_blueprint(review_queue_bp, url_prefix="/api/v1")
app.register_blueprint(workspaces_bp, url_prefix="/api/v1")
if os.getenv('SANDBOX_EXECUTOR_ENABLED', 'false').lower() in ('1', 'true', 'yes') or \
        _test_helpers_enabled:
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
    """Check local database reachability and unsafe production test configuration."""
    problems = []
    try:
        db.session.execute(text('SELECT 1'))
        click.echo('database: ok')
    except Exception as exc:
        problems.append('database is unreachable')
        click.echo(f'database: failed ({type(exc).__name__})')

    if _flask_env == 'production' and _test_helpers_enabled:
        problems.append('test helpers are enabled in production')
        click.echo('test_helpers: unsafe')
    else:
        click.echo('test_helpers: safe')

    if problems:
        raise click.ClickException('; '.join(problems))
    click.echo('status: ok')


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
                # status as authoritative and add the magnitude either way.
                expected_balance += abs(entry.billed_credits)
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
        app.logger.warning('Readiness database check failed: %s', type(exc).__name__)
        return jsonify({'status': 'not_ready'}), 503
    return jsonify({'status': 'ready'})
