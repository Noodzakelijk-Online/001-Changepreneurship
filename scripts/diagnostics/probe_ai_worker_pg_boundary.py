"""Disposable PostgreSQL/SDK lifetime diagnostic, not a production executor.

db-disconnect is an intentional RED contract: a kernel parent-death guard must
not be mistaken for cancellation when only the owner's DB backend disappears.
orderly-cleanup confirms worker exit before explicit owner-transaction release.
The synthetic POST precedes revocation; this does not establish later disclosure.
"""
import argparse
import importlib
import json
import os
from pathlib import Path
import pkgutil
from queue import Queue
import signal
import subprocess
import sys
from threading import Thread
from time import monotonic, sleep
import traceback
from uuid import uuid4

import probe_ai_worker_lifetime as lifetime
from probe_ai_sdk_deadline import local_server


class SDKChildOutlivedRevocation(AssertionError):
    """Specific RED contract, safe to identify without arbitrary error text."""


def application():
    # This diagnostic is deliberately unusable against arbitrary PostgreSQL.
    expected = 'postgresql+psycopg://deadline_ci@127.0.0.1:55432/cp_deadline_ci'
    if (sys.platform != 'linux'
            or os.environ.get('CP_AI_PG_LIFETIME_PROBE') != 'disposable-loopback-only'
            or os.environ.get('POSTGRES_RUNTIME_DATABASE_URL') != expected
            or os.environ.get('POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE') != 'true'):
        raise RuntimeError('Only the explicitly disposable Linux loopback fixture is allowed')
    backend = Path(__file__).resolve().parents[2] / 'changepreneurship-backend'
    sys.path.insert(0, str(backend))
    from flask import Flask
    import src.models as models_package
    from src.models.assessment import db
    from tests.postgres_runtime import require_disposable_postgres_runtime_url

    # Match main.py's model registration, without importing the application
    # bootstrap or starting its services. Late relationships need all models.
    for module in pkgutil.iter_modules(models_package.__path__):
        importlib.import_module(f'{models_package.__name__}.{module.name}')

    app = Flask('synthetic-ai-pg-lifetime')
    app.config.update(
        SECRET_KEY='synthetic-pg-lifetime-only', TESTING=True,
        SQLALCHEMY_DATABASE_URI=require_disposable_postgres_runtime_url(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={'connect_args': {'connect_timeout': 3}},
    )
    db.init_app(app)
    return app


def supervisor(arguments):
    app = application()
    from sqlalchemy import text
    from src.models.assessment import db
    from src.routes.ai_routes import _lock_metered_ai_dispatch

    with app.app_context():
        try:
            db.session.execute(text("SELECT set_config('application_name', :name, true)"),
                               {'name': arguments.owner_name})
            db.session.execute(text("SET LOCAL lock_timeout = '5s'"))
            db.session.execute(text("SET LOCAL statement_timeout = '8s'"))
            assert _lock_metered_ai_dispatch(arguments.user_id) is None
            row = db.session.execute(text(
                'SELECT pid, backend_start::text FROM pg_stat_activity WHERE pid = pg_backend_pid()'
            )).one()
            lifetime.emit(owner_pid=row.pid, owner_backend_start=row.backend_start)
            # Reuse the already native-tested secret-free bootstrap/OS guard.
            # Its network-only child never receives the fixture database URL.
            result = lifetime.supervisor(arguments)
            assert result == -signal.SIGKILL, 'Synthetic SDK child did not exit as requested'
            lifetime.emit(sdk_child_finished=True)
            if sys.stdin.buffer.readline(64) != b'release-owner\n':
                raise RuntimeError('No explicit owner-release acknowledgement')
            db.session.rollback()
            lifetime.emit(owner_released=True)
            return 0
        finally:
            db.session.remove()


def await_owner_blocker(app, owner_pid, revoker_pid):
    from sqlalchemy import text
    from src.models.assessment import db

    with app.app_context():
        try:
            deadline = monotonic() + 5
            while monotonic() < deadline:
                blockers = db.session.execute(
                    text('SELECT pg_blocking_pids(:pid)'), {'pid': revoker_pid},
                ).scalar_one()
                db.session.rollback()
                if owner_pid in blockers:
                    lifetime.emit(real_owner_blocker_confirmed=True)
                    return
                sleep(0.02)
            raise AssertionError('Revocation did not wait on the identified owner backend')
        finally:
            db.session.remove()


def terminate_owned_backend(app, owner, owner_name, revoker_pid):
    from sqlalchemy import text
    from src.models.assessment import db

    with app.app_context():
        try:
            observer_pid = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
            assert owner['owner_pid'] not in (observer_pid, revoker_pid)
            result = db.session.execute(text('''
                SELECT pg_terminate_backend(pid, 2000)
                  FROM pg_stat_activity
                 WHERE pid = :pid AND backend_start = CAST(:started AS timestamptz)
                   AND application_name = :name
                   AND usename = current_user AND datname = current_database()
                   AND datname = 'cp_deadline_ci' AND usename = 'deadline_ci'
            '''), {'pid': owner['owner_pid'], 'started': owner['owner_backend_start'],
                   'name': owner_name}).all()
            assert result == [(True,)], 'Exact disposable owner backend not terminated'
            db.session.commit()
            lifetime.emit(only_identified_disposable_backend_terminated=True)
        finally:
            db.session.remove()


def probe(arguments):
    app = application()
    from sqlalchemy import text
    from src.models.assessment import User, db
    from src.models.data_consent_log import (
        CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, has_consent, record_consent,
    )

    tag = uuid4().hex
    with app.app_context():
        user = User(username='sdk-pg-' + tag, email=tag + '@example.test', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        user_id = user.id
        record_consent(user_id, CATEGORY_AI_PROCESSING, True)
        record_consent(user_id, CATEGORY_SENSITIVE, True)
        db.session.commit()

    events, mutation_events = Queue(), Queue()
    watch = process = reader = mutation = None
    requests = []
    owner_name = 'sdk-pg-owner-' + tag
    with local_server(stall=True, requests=requests, stall_seconds=30) as (port, started):
        try:
            process = subprocess.Popen([
                sys.executable, '-B', str(Path(__file__).resolve()), '--role', 'supervisor',
                '--case', arguments.case, '--user-id', str(user_id), '--owner-name', owner_name,
                '--port', str(port),
            ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                close_fds=True)

            def read_events():
                try:
                    for line in iter(lambda: process.stdout.readline(2048), b''):
                        events.put(json.loads(line))
                finally:
                    events.put(None)

            reader = Thread(target=read_events, name='pg-probe-events', daemon=True)
            reader.start()
            owner = events.get(timeout=15)
            assert owner and set(owner) == {'owner_pid', 'owner_backend_start'}, owner
            child = events.get(timeout=10)
            assert child and set(child) == {'pid'}, child
            watch = lifetime.ProcessWatch(child['pid'])
            process.stdin.write(b'observer-ready\n')
            process.stdin.flush()
            assert events.get(timeout=10) == {'admitted': True}
            assert started.wait(10), 'Real synthetic SDK POST not observed'

            def revoke():
                with app.app_context():
                    try:
                        db.session.execute(text("SET LOCAL lock_timeout = '8s'"))
                        db.session.execute(text("SET LOCAL statement_timeout = '12s'"))
                        pid = db.session.execute(text('SELECT pg_backend_pid()')).scalar_one()
                        mutation_events.put({'revoker_pid': pid})
                        record_consent(user_id, CATEGORY_AI_PROCESSING, False)
                        db.session.commit()
                        mutation_events.put({'revocation_committed': True})
                    except Exception as exc:
                        mutation_events.put({'error_type': type(exc).__name__})
                    finally:
                        db.session.remove()

            mutation = Thread(target=revoke, name='synthetic-consent-revoker', daemon=True)
            mutation.start()
            revoker = mutation_events.get(timeout=10)
            assert set(revoker) == {'revoker_pid'}, revoker
            assert revoker['revoker_pid'] != owner['owner_pid']
            await_owner_blocker(app, owner['owner_pid'], revoker['revoker_pid'])

            if arguments.case == 'db-disconnect':
                terminate_owned_backend(app, owner, owner_name, revoker['revoker_pid'])
            else:
                # Kill/confirm the identity-stable SDK child, then verify that
                # owner locks are STILL held until explicit release below.
                assert not watch.exited(0)
                watch.close()
                watch = None
                lifetime.emit(child_exit_confirmed_before_owner_release=True)
                assert events.get(timeout=5) == {'sdk_child_finished': True}
                await_owner_blocker(app, owner['owner_pid'], revoker['revoker_pid'])
                process.stdin.write(b'release-owner\n')
                process.stdin.flush()
                assert events.get(timeout=5) == {'owner_released': True}
                assert process.wait(timeout=5) == 0

            outcome = mutation_events.get(timeout=10)
            assert outcome == {'revocation_committed': True}, outcome
            with app.app_context():
                assert not has_consent(user_id, CATEGORY_AI_PROCESSING)
                db.session.remove()
            child_still_alive = watch is not None and not watch.exited(0)
            supervisor_still_alive = process.poll() is None
            assert len(requests) == 1
            lifetime.emit(case=arguments.case, revocation_committed=True,
                supervisor_still_alive=supervisor_still_alive, child_still_alive=child_still_alive,
                observed_sdk_posts=len(requests), post_revocation_disclosure_proven=False,
                remote_cancellation_proven=False)
            if arguments.case == 'db-disconnect':
                assert supervisor_still_alive, 'Unexpected OS supervisor exit obscures the DB-only seam'
            if child_still_alive:
                raise SDKChildOutlivedRevocation('SDK child outlived committed consent revocation')
        finally:
            errors = []
            # Child exit and owner release must precede joining the mutator.
            if watch is not None:
                try:
                    watch.close()
                except Exception as exc:
                    errors.append(type(exc).__name__)
            if process is not None:
                try:
                    if process.poll() is None:
                        process.kill()
                    process.wait(timeout=3)
                except Exception as exc:
                    errors.append(type(exc).__name__)
            for thread in (reader, mutation):
                if thread is not None:
                    thread.join(13)
                    if thread.is_alive():
                        errors.append('ThreadCleanupTimeout')
            if process is not None and process.poll() is not None and not (reader and reader.is_alive()):
                for stream in (process.stdin, process.stdout):
                    try:
                        stream.close()
                    except Exception as exc:
                        errors.append(type(exc).__name__)
            with app.app_context():
                db.session.remove()
                db.engine.dispose()
            if errors:
                raise RuntimeError('PG/SDK diagnostic cleanup failed: ' + ','.join(errors))
            lifetime.emit(process_and_mutator_cleanup_confirmed=True)
    lifetime.emit(http_cleanup_confirmed=True)
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=('probe', 'supervisor'), default='probe')
    parser.add_argument('--case', choices=('db-disconnect', 'orderly-cleanup'), required=True)
    parser.add_argument('--user-id', type=int, default=0)
    parser.add_argument('--owner-name', default='')
    parser.add_argument('--port', type=int, default=0)
    arguments = parser.parse_args()
    arguments.guard, arguments.deny = 'kernel', False
    try:
        raise SystemExit({'probe': probe, 'supervisor': supervisor}[arguments.role](arguments))
    except Exception as exc:
        # Error types and source locations only; never serialize application
        # exception text, SQL parameters, URLs, prompts or environment values.
        lifetime.emit(diagnostic_error_type=type(exc).__name__, role=arguments.role,
            frames=[f'{Path(frame.filename).name}:{frame.lineno}'
                    for frame in traceback.extract_tb(exc.__traceback__)])
        raise SystemExit(1) from None
