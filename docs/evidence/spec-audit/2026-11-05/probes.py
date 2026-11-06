#!/usr/bin/env python3
"""Read-only, stdlib-only isolated probes. These reproduce defects, not passes.

Run from repository root: python3 docs/evidence/spec-audit/2026-11-05/probes.py .
No Flask app, database, subprocess, provider, browser, installer or self-heal runs.
Scanner runners fail by simulation; host telemetry import is stubbed. The auth
function is extracted from real source and evaluated with request/app doubles.
This does not establish full Flask, Docker, browser or production behavior.
"""
import ast
import __future__
import importlib.util
import importlib
import json
from pathlib import Path
import re
import sys
import types
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else
            '/Users/nikola/GIT/001-Changepreneurship').resolve()
ENGINE = ROOT / 'changepreneurship-backend/src/services/scanner_engine'
results = []


def record(name, condition, observed):
    assert condition, (name, observed)
    results.append({'probe': name, 'defect_reproduced': True, 'observed': observed})


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def forbidden(*args, **kwargs):
    raise AssertionError('Forbidden external execution or network attempt')


package = types.ModuleType('isolated_scanner_audit')
package.__path__ = [str(ENGINE)]
sys.modules[package.__name__] = package

with patch('subprocess.run', forbidden), patch('subprocess.Popen', forbidden), \
     patch('socket.socket', forbidden), patch('socket.create_connection', forbidden):
    models = load('isolated_scanner_audit.models', ENGINE / 'models.py')
    scanners = load('isolated_scanner_audit.code_scanners', ENGINE / 'code_scanners.py')
    calls = []

    def failed_runner(cmd, **kwargs):
        calls.append({'cmd': cmd, **kwargs})
        return -2, '', 'Execution error: simulated missing executable'

    scanners._run_cmd = failed_runner
    for name in ['scan_mypy', 'scan_jscpd', 'scan_hadolint', 'scan_trivy',
                 'scan_gitleaks', 'scan_npm_audit']:
        start = len(calls)
        observed = getattr(scanners, name)()
        result = observed[0] if isinstance(observed, tuple) else observed
        record(name + '_passes_after_runner_failure',
               result.status == models.ScannerStatus.PASSED and len(calls) > start,
               {'simulated_exit': -2, 'status': result.status.value,
                'summary': result.summary})

    # Import only: no psutil APIs are provided, and live monitor is never called.
    with patch.dict(sys.modules, {'psutil': types.ModuleType('psutil')}):
        speed = load('isolated_scanner_audit.speed_profilers', ENGINE / 'speed_profilers.py')
    pure_functions = ['run_lighthouse_ci', 'run_pprof_profiler',
                      'run_opentelemetry_telemetry', 'run_pg_stat_statements',
                      'run_docker_stats', 'run_py_spy_sampling']
    for name in pure_functions:
        output = getattr(speed, name)()
        metrics = output if isinstance(output, list) else [output]
        record(name + '_returns_pass_without_measurement',
               all(m.status == models.ScannerStatus.PASSED for m in metrics),
               [m.to_dict() for m in metrics])

    policy = ROOT / 'changepreneurship-backend/src/utils/api_policy.py'
    tree = ast.parse(policy.read_text())
    boundary = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                    and n.name == 'enforce_anonymous_api_boundary')
    namespace = {
        'current_app': types.SimpleNamespace(testing=False),
        'request': types.SimpleNamespace(path='/api/v1/system/diagnostics/self-heal',
                 endpoint='system_diagnostics.trigger_self_heal', method='POST'),
        '_is_api_path': lambda path: path.startswith('/api/'),
        'anonymous_access_reason': lambda *args, **kwargs: None,
        'get_session_token': lambda: 'invalid-not-a-real-session',
        'jsonify': lambda value: value,
    }
    exec(compile(ast.Module(body=[boundary], type_ignores=[]), str(policy), 'exec'), namespace)
    outcome = namespace['enforce_anonymous_api_boundary']()
    record('global_boundary_accepts_invalid_nonempty_bearer', outcome is None,
           {'boundary_return': outcome, 'testing': False,
            'credential': 'invalid-not-a-real-session'})
    namespace['get_session_token'] = lambda: ''
    missing = namespace['enforce_anonymous_api_boundary']()
    assert missing[1] == 401, missing  # Control: the real missing-token branch.

    route_source = (ROOT / 'changepreneurship-backend/src/routes/system_diagnostics.py').read_text()
    record('diagnostics_has_no_local_identity_or_role_guard',
           not any(s in route_source for s in ['verify_session_token', 'before_request',
                                               'require_admin', '@login_required']),
           'No local authentication/role guard in diagnostics blueprint')
    manifests = list((ROOT / 'changepreneurship-backend').glob('requirements*.txt'))
    manifests += list((ROOT / 'changepreneurship-backend').glob('constraints*.txt'))
    pins = '\n'.join(p.read_text() for p in manifests)
    record('unconditional_psutil_import_absent_from_manifests',
           'import psutil' in (ENGINE / 'speed_profilers.py').read_text()
           and re.search(r'^\s*psutil\b', pins, re.M | re.I) is None,
           {'checked_manifests': [p.name for p in manifests], 'import': 'unconditional'})

    # Real pure routing services; only the ORM type annotation is replaced.
    # Empty __init__.py packages are imported from the actual backend source.
    sys.path.insert(0, str(ROOT / 'changepreneurship-backend'))
    orm_stub = types.ModuleType('src.models.mvp_infrastructure')
    orm_stub.VentureReadinessSnapshot = type('VentureReadinessSnapshot', (), {})
    with patch.dict(sys.modules, {'src.models.mvp_infrastructure': orm_stub}):
        # Host Python 3.9 cannot eagerly evaluate the project's Python 3.12+
        # union annotations. Defer annotations in memory; behavior is unchanged.
        for stem in ['capacity_thresholds', 'venture_priority_order',
                     'contradiction_detector', 'phase1_rule_engine',
                     'overperformance_verification', 'path_decision_engine']:
            module_name = 'src.services.' + stem
            module_path = ROOT / 'changepreneurship-backend/src/services' / (stem + '.py')
            module = types.ModuleType(module_name)
            module.__file__ = str(module_path)
            module.__package__ = 'src.services'
            sys.modules[module_name] = module
            exec(compile(module_path.read_text(), str(module_path), 'exec',
                         flags=__future__.annotations.compiler_flag), module.__dict__)
        routing = importlib.import_module('src.services.path_decision_engine')
        phase1 = importlib.import_module('src.services.phase1_rule_engine')
    crisis = phase1.Phase1RuleEngine().evaluate_financial_readiness(
        0, False, high_debt=True, has_dependants=True)
    assert crisis.level == 5 and crisis.blockers[0]['type'] == 'FINANCIAL_CRISIS'
    engine = routing.PathDecisionEngine()
    healthy_profile = {
        'overall_readiness_level': 5, 'legal_employment_level': 0,
        'financial_level': 0, 'personal_stability_level': 0,
        'idea_clarity_level': 0, 'market_validity_level': 0,
        'business_model_level': 0, 'active_blockers': [],
    }
    crisis_profile = dict(healthy_profile, financial_level=crisis.level,
                          active_blockers=crisis.blockers)
    decision = engine.evaluate_routing(crisis_profile, {}, current_phase=3)
    record('routing_financial_hard_stop_falls_through_to_continue',
           decision.category == 'CONTINUE' and decision.allowed_actions == ['all_actions'],
           {'input_financial_level': crisis.level,
            'real_phase1_blockers': crisis.blockers,
            'category': decision.category, 'allowed_actions': decision.allowed_actions,
            'blocked_actions': decision.blocked_actions})
    stability_profile = dict(healthy_profile, overall_readiness_level=4,
                             personal_stability_level=4)
    decision = engine.evaluate_routing(stability_profile, {}, current_phase=3)
    record('routing_personal_stability_hard_block_falls_through_to_continue',
           decision.category == 'CONTINUE' and decision.allowed_actions == ['all_actions'],
           {'input_stability_level': 4, 'category': decision.category,
            'allowed_actions': decision.allowed_actions,
            'blocked_actions': decision.blocked_actions})
    try:
        engine.evaluate_routing(dict(healthy_profile, market_validity_level=None),
                                {}, current_phase=3)
    except TypeError as error:
        record('routing_nullable_market_validity_raises_type_error', True,
               {'input_market_validity_level': None, 'exception': str(error)})
    else:
        raise AssertionError('Expected real routing engine int(None) TypeError')

    api = (ROOT / 'changepreneurship-enhanced/src/services/api.js').read_text()
    page = (ROOT / 'changepreneurship-enhanced/src/pages/VADashboardPage.jsx').read_text()
    record('va_dashboard_duplicates_api_prefix',
           ": '/api'" in api and '${API_BASE_URL}${endpoint}' in api
           and "apiService.get('/api/v1/system/diagnostics/latest')" in page,
           {'default_base': '/api', 'supplied_endpoint': '/api/v1/system/diagnostics/latest',
            'resulting_url': '/api/api/v1/system/diagnostics/latest'})
    record('va_dashboard_reads_api_envelope_as_payload',
           'return { success: true, data: resultData };' in api
           and 'setReport(latestRes)' in page and 'resRes?.metrics' in page
           and 'newReport.health_score' in page,
           {'actual_envelope': {'success': True, 'data': {'health_score': 80}},
            'page_reads': 'envelope.health_score; correct location is envelope.data.health_score'})

print(json.dumps({'scope': 'isolated simulated boundaries and static source contracts',
                  'full_runtime_verified': False, 'probe_count': len(results),
                  'all_expected_defects_reproduced': True, 'results': results}, indent=2))
