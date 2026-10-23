"""Model-only preparation factory; never import main or enable HTTP routes.

This is an internal first phase. It does not run WSGI hooks, rate limiting,
CSRF/origin policy, reservation, SDK generation, settlement or publication.
The complete workflow must move under the same owned deadline before routing.
"""
import importlib
import os
import pkgutil
from time import monotonic
from uuid import uuid4


def create_preparation_app(config):
    from src.services.insights_preparation_runtime import validate_configuration
    validate_configuration(config)
    _configure_insights_environment(config, request_mode=False)
    return _create_insights_model_app(config)


def _configure_insights_environment(config, *, request_mode):
    # Fixed, trusted configuration after guard readiness; never inherited user
    # environment, dotenv, test helpers, arbitrary Python paths or commands.
    variables = {'LLM_PROVIDER': 'provider', 'LLM_MODEL': 'model', 'GROQ_API_KEY': 'api_key',
        'LLM_INPUT_EUR_PER_M_TOKEN': 'input_rate', 'LLM_OUTPUT_EUR_PER_M_TOKEN': 'output_rate',
        'OPERATOR_SAFETY_STOP': 'operator_stop', 'REDIS_URL': 'redis_url'}
    for variable, key in variables.items():
        os.environ[variable] = config[key]
    os.environ.update(FLASK_SKIP_DOTENV='1', ENABLE_TEST_HELPERS='false',
        RATELIMIT_ENABLED='true' if request_mode else 'false')


def _create_insights_model_app(config):
    """Shared fixed-model setup after trusted environment has been established."""
    from flask import Flask
    from sqlalchemy.engine import make_url
    from src.models.assessment import db
    import src.models as models
    url = make_url(config['database_url'])
    if (url.drivername != 'postgresql+psycopg' or not url.database
            or set(url.query) - {'sslmode', 'sslrootcert', 'sslcert', 'sslkey', 'channel_binding', 'hostaddr'}):
        raise ValueError('Unsupported preparation database configuration')
    for model in pkgutil.iter_modules(models.__path__):
        importlib.import_module(f'{models.__name__}.{model.name}')
    app = Flask('insights-preparation-' + uuid4().hex)
    app.config.update(SECRET_KEY=config['secret_key'],
        INVITATION_LOOKUP_KEY=config['secret_key'], SQLALCHEMY_DATABASE_URI=config['database_url'],
        SQLALCHEMY_TRACK_MODIFICATIONS=False, SQLALCHEMY_ECHO=False,
        SQLALCHEMY_ENGINE_OPTIONS={'pool_size': 1, 'max_overflow': 0,
            'pool_timeout': 1, 'pool_pre_ping': False, 'connect_args': {
                'connect_timeout': 2, 'application_name': app.name}})
    db.init_app(app)
    # Preload the fixed operation's modules before advertising WARM readiness;
    # no authentication/founder inputs or provider call occurs during startup.
    importlib.import_module('src.routes.ai_routes')
    importlib.import_module('src.utils.assessment_collector')
    return app


def prepare_insights(app, session_token, deadline):
    from src.models.assessment import db
    from src.routes.ai_routes import (
        INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND, _insights_attempt_key, _lock_ai_data_access,
    )
    from src.services.insights_report_service import InsightsReportService
    from src.services.token_pricing import quote
    from src.utils.assessment_collector import collect_assessment_data
    from src.utils.auth import verify_session_token

    def budget():
        if monotonic() >= deadline:
            raise TimeoutError('Preparation execution budget expired')

    with app.test_request_context('/api/ai/insights-report', method='POST',
            headers={'Authorization': 'Bearer ' + session_token} if session_token else {}):
        try:
            budget()
            user, _session, error, status = verify_session_token()
            if error:
                return ('denied' if status in (401, 403, 404) else 'unavailable'), {'status_code': status}
            owner = user.id  # snapshot scalars before any nested canonical commit
            if _lock_ai_data_access(owner, require_ai_processing=True):
                return 'denied', {'status_code': 403}
            budget()
            assessment = collect_assessment_data(owner)
            service = InsightsReportService()
            prompt = service.build_prompt(owner, assessment)
            budget()
            available, cached = service.probe_cached_report(owner, prompt)
            budget()
            usage = quote(prompt.quote_text, service.MAX_OUTPUT_TOKENS,
                framing_tokens=INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND)
            return 'prepared', {'owner_id': owner, 'assessment': assessment,
                'prompt': {'system': prompt.system, 'user': prompt.user,
                    'context': None if prompt.context is None else prompt.context._asdict()},
                'attempt_key': _insights_attempt_key(service, owner, prompt),
                'cache_available': available, 'cached_report': cached,
                'usage_quote': {**usage, 'actual_cost_eur': str(usage['actual_cost_eur'])}}
        finally:
            # Canonical get_or_compute may commit its own persisted snapshot;
            # this is not advertised as a mutation-free preparation transaction.
            db.session.rollback()
            db.session.remove()
