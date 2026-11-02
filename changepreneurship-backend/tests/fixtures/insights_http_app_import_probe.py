"""Actual fresh HTTP app/model startup must not import the provider SDK."""
import importlib.abc
import json
from pathlib import Path
import pkgutil
import sys


class NoProviderSDK(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'groq' or fullname.startswith('groq.'):
            raise AssertionError('HTTP app startup imported the provider SDK')


assert not any(name == 'groq' or name.startswith('groq.') for name in sys.modules)
sys.meta_path.insert(0, NoProviderSDK())
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.services.insights_http_app import create_insights_http_app

configuration = {
    'database_url': 'postgresql+psycopg://synthetic@127.0.0.1:1/synthetic_unused',
    'redis_url': 'redis://127.0.0.1:1/0',
    'secret_key': 'synthetic-http-secret-at-least-32-characters',
    'provider': 'groq', 'model': 'synthetic-http-model',
    'api_key': 'synthetic-unused-http-key', 'input_rate': '1', 'output_rate': '1',
    'operator_stop': '', 'allowed_origins': ['https://app.example.test'],
    'invitation_lookup_key': 'synthetic-http-invitation-at-least-32-characters',
}
app = create_insights_http_app(configuration)
import src.models as models

model_names = {f'{models.__name__}.{item.name}' for item in pkgutil.iter_modules(models.__path__)}
assert model_names and model_names <= sys.modules.keys()
assert any(rule.rule == '/api/ai/insights-report' for rule in app.url_map.iter_rules())
assert app.config['RATELIMIT_ENABLED'] is True
assert app.config['RATELIMIT_IN_MEMORY_FALLBACK_ENABLED'] is False
assert not any(name == 'groq' or name.startswith('groq.') for name in sys.modules)
print(json.dumps({'http_app_without_provider_sdk': True, 'complete_model_modules_loaded': True}))
