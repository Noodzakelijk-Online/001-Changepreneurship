"""Fixed synthetic teardown stall; no production fault/configuration switch."""
from pathlib import Path
import runpy
import socket
import sys
from time import sleep

worker, parent, port, *options = sys.argv[1:]
mode = options[0] if options else 'teardown-stall'
if mode not in ('teardown-stall', 'deny-side-effects'):
    raise SystemExit(2)
backend = Path(__file__).resolve().parents[2]
if Path(worker).resolve() != backend / 'src/services/insights_http_worker.py':
    raise SystemExit(2)
sys.path.insert(0, str(backend))
from flask import Flask

original = Flask.do_teardown_appcontext


def teardown(self, *args, **kwargs):
    with socket.socket() as connection:
        connection.connect(('127.0.0.1', int(port)))
        connection.sendall(b'1')
    sleep(10)  # Owned process must end before this returns.
    return original(self, *args, **kwargs)


if mode == 'teardown-stall':
    Flask.do_teardown_appcontext = teardown
else:
    from src.services import insights_http_app
    original_factory = insights_http_app.create_insights_http_app

    def factory(configuration):
        app = original_factory(configuration)
        from src.routes import ai_routes
        from src.services import credit_service
        attempts = []

        def denied(*args, **kwargs):
            attempts.append(True)
            raise AssertionError('Unintegrated transport attempted legacy work')

        ai_routes.InsightsReportService = denied
        ai_routes.collect_assessment_data = denied
        for name in ('charge', 'settle_quote', 'refund', 'get_reconciliation_attempt'):
            if hasattr(credit_service, name):
                setattr(credit_service, name, denied)

        @app.teardown_appcontext
        def verify_no_side_effect(_error):
            assert attempts == []
        return app

    insights_http_app.create_insights_http_app = factory
sys.argv = [worker, parent]
runpy.run_path(worker, run_name='__main__')
