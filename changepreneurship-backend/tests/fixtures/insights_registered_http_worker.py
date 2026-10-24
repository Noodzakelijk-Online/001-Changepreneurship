"""Fixed test-only SDK loopback and disclosure faults; never a production switch."""
import os
from pathlib import Path
import runpy
import sys

worker, parent, port, mode, control_path = sys.argv[1:]
backend = Path(__file__).resolve().parents[2]
if (Path(worker).resolve() != backend / 'src/services/insights_http_worker.py'
        or mode not in ('success', 'invalid-quote', 'missing-ack', 'backend-loss',
            'raw-rebegin', 'close-mutation', 'redis-lease-loss', 'settlement-ack-loss',
            'resolution-ack-loss', 'erasure-preparation', 'erasure-sdk-exited',
            'erasure-resolution')):
    raise SystemExit(2)
sys.path.insert(0, str(backend))
from src.services import ai_native_runtime as native
from src.services import insights_preparation_service as preparation


def assert_founder_hydration_after_binding(_session, instance):
    from src.models.assessment import User, UserSession
    if isinstance(instance, (User, UserSession)):
        from src.services.insights_owned_operation import _invocation
        invocation = _invocation()
        assert invocation.outer_binding is not None
        assert invocation.authentication is not None and invocation.authentication[2] == 200
        owner = instance.id if isinstance(instance, User) else instance.user_id
        assert owner == invocation.authentication[0]


original_model_app = preparation._create_insights_model_app


def model_app_with_hydration_observer(configuration):
    # Production reaches this fixed factory only after its genuine OS guard,
    # configuration handshake and environment setup. Observe before invoking
    # it, including any accidental startup hydration; never fake an early ACK.
    from sqlalchemy import event
    from sqlalchemy.orm import Session
    if not event.contains(Session, 'loaded_as_persistent', assert_founder_hydration_after_binding):
        event.listen(Session, 'loaded_as_persistent', assert_founder_hydration_after_binding)
    app = original_model_app(configuration)
    install_mode_faults()  # after real model setup, still before warm ACK/input
    return app


preparation._create_insights_model_app = model_app_with_hydration_observer

scripts = backend.parent / 'scripts/diagnostics'
native._worker_command = lambda: [sys.executable, '-I', '-B', '-u',
    str(scripts / 'ai_worker_loopback_wrapper.py'),
    str(backend / 'src/services/ai_network_worker.py'), str(os.getpid()), port,
    'success', 'unused-synthetic-marker']

def install_mode_faults():
    """Fixed test faults only; never preload ORM before the real OS guard."""
    if mode.startswith('erasure-'):
        import socket

        def hold_outer_owner():
            # Fixed diagnostic only: the original HTTP process stays alive while
            # a separate actual privacy transaction tests deletion eligibility.
            with socket.create_connection(('127.0.0.1', int(control_path)), timeout=8) as control:
                control.sendall((mode + '\n').encode('ascii'))
                if control.recv(32) != b'release\n':
                    raise RuntimeError('Diagnostic owner release is unconfirmed')

        if mode == 'erasure-preparation':
            from src.services import credit_service
            original = credit_service.charge

            def charge(*args, **kwargs):
                hold_outer_owner()  # after real preparation's explicit read rollback
                return original(*args, **kwargs)

            credit_service.charge = charge
        elif mode == 'erasure-sdk-exited':
            from src.services.insights_report_service import InsightsReportService
            original = InsightsReportService.generate_registered_report

            def generate(self, context, assessment, *, prompt, **kwargs):
                result = original(self, context, assessment, prompt=prompt, **kwargs)
                hold_outer_owner()  # real SDK exit; HTTP still owns personal input
                return result

            InsightsReportService.generate_registered_report = generate
        else:
            from src.services.insights_owned_operation import _Disclosure
            original = _Disclosure.finish

            def finish(self, response, frame):
                original(self, response, frame)
                assert self.committed
                hold_outer_owner()  # real resolution commit, before context teardown

            _Disclosure.finish = finish

    if mode in ('raw-rebegin', 'close-mutation'):
        from src.services.insights_owned_operation import _Disclosure
        if mode == 'raw-rebegin':
            original = _Disclosure.accept

            def accept(self, response, frame):
                driver = self.retained.driver
                driver.commit()
                with driver.cursor() as cursor:
                    cursor.execute('BEGIN')
                    cursor.execute('SELECT pg_current_xact_id()')
                    cursor.fetchone()
                Path(control_path).write_text('raw-rebegin', encoding='ascii')
                return original(self, response, frame)

            _Disclosure.accept = accept
        else:
            original = _Disclosure.bind

            def bind(self, response):
                original(self, response)

                def mutate():
                    response.headers.add('X-Synthetic-Late', 'changed')
                    Path(control_path).write_text('close-mutation', encoding='ascii')

                response.call_on_close(mutate)

            _Disclosure.bind = bind

    if mode == 'resolution-ack-loss':
        from src.models.assessment import db
        from src.services.insights_owned_operation import _Disclosure
        original = _Disclosure.finish

        def finish(self, response, frame):
            session = db.session()
            commit = session.commit

            def lost_commit_ack():
                commit()
                Path(control_path).write_text('resolution-ack-loss', encoding='ascii')
                raise OSError('synthetic resolution commit acknowledgement lost')

            session.commit = lost_commit_ack
            try:
                return original(self, response, frame)
            finally:
                session.commit = commit

        _Disclosure.finish = finish

    if mode == 'redis-lease-loss':
        from src.services.insights_report_service import InsightsReportService
        original = InsightsReportService.generate_registered_report

        def generate(self, context, assessment, *, prompt, **kwargs):
            result = original(self, context, assessment, prompt=prompt, **kwargs)
            self._get_redis().delete(self._cache_key(context.user_id, prompt).replace(
                'insights:report:', 'insights:generation:', 1))
            Path(control_path).write_text('redis-lease-loss', encoding='ascii')
            return result

        InsightsReportService.generate_registered_report = generate
    elif mode == 'settlement-ack-loss':
        from src.services import credit_service
        from src.services.insights_report_service import InsightsReportService
        import json
        from time import monotonic
        original = credit_service.settle_quote
        original_generate = InsightsReportService.generate_registered_report

        def generate(self, context, assessment, *, prompt, **generation_kwargs):
            # Observe only typed control metadata, never input/key/provider output.
            # Keep the controller import at the original admitted generation seam.
            from src.services import ai_execution_controller as controller
            call = controller.run_registered_groq

            def observe(*args, **kwargs):
                started = monotonic()
                budget = kwargs['deadline'] - started
                timings = []
                registry_prepare, native_call = controller.RegistryChannel.prepare, controller.run_groq_worker

                def prepared(*args, **kwargs):
                    timings.append(['registry_start', round(monotonic() - started, 3)])
                    result = registry_prepare(*args, **kwargs)
                    timings.append(['registry_prepared', round(monotonic() - started, 3)])
                    return result

                def execute(*args, **kwargs):
                    timings.append(['native_start', round(monotonic() - started, 3)])
                    admit = kwargs['admit']

                    def admitted(deadline):
                        timings.append(['native_ready', round(monotonic() - started, 3)])
                        result = admit(deadline)
                        timings.append(['admission_ack', round(monotonic() - started, 3)])
                        return result

                    kwargs['admit'] = admitted
                    result = native_call(*args, **kwargs)
                    timings.append(['native_end', round(monotonic() - started, 3)])
                    return result

                controller.RegistryChannel.prepare, controller.run_groq_worker = prepared, execute
                try:
                    result = call(*args, **kwargs)
                finally:
                    controller.RegistryChannel.prepare, controller.run_groq_worker = registry_prepare, native_call
                Path(control_path).with_suffix('.execution.json').write_text(json.dumps([
                    result.native.provider_outcome, result.native.reason,
                    result.native.input_attempted, result.registry_confirmed,
                    result.registry_cleanup_confirmed, round(budget, 3), timings]), encoding='ascii')
                return result

            controller.run_registered_groq = observe
            try:
                return original_generate(self, context, assessment, prompt=prompt, **generation_kwargs)
            finally:
                controller.run_registered_groq = call

        InsightsReportService.generate_registered_report = generate

        def settle(*args, **kwargs):
            result = original(*args, **kwargs)
            assert result
            Path(control_path).write_text('settlement-ack-loss', encoding='ascii')
            raise OSError('synthetic settlement acknowledgement lost')

        credit_service.settle_quote = settle

sys.argv = [worker, parent]
runpy.run_path(worker, run_name='__main__')
