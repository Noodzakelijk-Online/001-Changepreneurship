"""Fresh-process-only HTTP app factory; no listener or executor activation.

Call only after the owned worker's OS guard and private configuration handshake.
This does not itself establish guard readiness, a request deadline or safe
registered execution. Never construct this in Gunicorn's preloaded parent.
"""
import os
import sys
from threading import Lock
from urllib.parse import urlsplit

_startup_lock = Lock()
_startup_claimed = False


def validate_http_configuration(configuration):
    """Validate private startup data without claiming or mutating a process."""
    from src.services.insights_preparation_runtime import CONFIG_KEYS, validate_configuration
    if (not isinstance(configuration, dict)
            or set(configuration) != CONFIG_KEYS | {'allowed_origins', 'invitation_lookup_key'}):
        raise ValueError('Invalid private HTTP configuration')
    config = {key: configuration[key] for key in CONFIG_KEYS}
    validate_configuration(config)
    origins = configuration['allowed_origins']
    invitation_key = configuration['invitation_lookup_key']
    if (not isinstance(origins, (list, tuple)) or not origins
            or any(not isinstance(value, str) or len(value) > 2048 for value in origins)
            or not isinstance(invitation_key, str) or not 32 <= len(invitation_key) <= 8192
            or len(config['secret_key']) < 32 or config['provider'] != 'groq'):
        raise ValueError('Invalid private HTTP policy configuration')
    origins = tuple(value.strip().removesuffix('/') for value in origins)
    try:
        redis = urlsplit(config['redis_url'])
        if redis.scheme not in ('redis', 'rediss') or not redis.hostname or redis.port == 0:
            raise ValueError
        for origin in origins:
            parsed = urlsplit(origin)
            if ('*' in origin or parsed.scheme != 'https' or not parsed.netloc
                    or parsed.path or parsed.query or parsed.fragment):
                raise ValueError
    except ValueError:
        raise ValueError('Explicit Redis and HTTPS origins are required') from None
    return config, origins, invitation_key


def create_insights_http_app(configuration):
    """Create actual insights routes with the shared policy and enabled Redis.

    One startup attempt per fresh process; failure poisons the owner. No DB
    query, schema, migration, main import, SDK call or HTTP bind occurs.
    """
    config, origins, invitation_key = validate_http_configuration(configuration)
    global _startup_claimed
    with _startup_lock:
        if _startup_claimed or any(name in sys.modules for name in (
                'src.main', 'src.utils.limiter', 'src.routes.ai_routes')):
            raise RuntimeError('Fresh HTTP worker process required')
        _startup_claimed = True
    # Everything below is startup, outside admitted request execution. Imports
    # freeze the global Limiter/decorators, so configuration MUST precede them.
    from src.services.insights_preparation_service import (
        _configure_insights_environment, _create_insights_model_app,
    )
    os.environ['FLASK_ENV'] = 'production'
    _configure_insights_environment(config, request_mode=True)
    app = _create_insights_model_app(config)
    app.config.update(INVITATION_LOOKUP_KEY=invitation_key, RATELIMIT_ENABLED=True,
        RATELIMIT_STORAGE_URI=config['redis_url'], RATELIMIT_SWALLOW_ERRORS=False,
        RATELIMIT_IN_MEMORY_FALLBACK_ENABLED=False)
    from src.utils.api_policy import configure_api_policy
    from src.utils.limiter import init_limiter, limiter
    from src.routes.ai_routes import ai_bp
    configure_api_policy(app, allowed_origins=origins)
    app.register_blueprint(ai_bp, url_prefix='/api/ai')
    from src.services.insights_owned_auth import install_owned_authentication
    install_owned_authentication(app)  # after origin policy, before quota SQL
    init_limiter(app)
    if limiter.enabled is not True:
        raise RuntimeError('HTTP rate limiter was not enabled')
    return app
