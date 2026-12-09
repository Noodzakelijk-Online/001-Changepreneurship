from concurrent.futures import ThreadPoolExecutor
from inspect import unwrap
from threading import Event, local
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
from flask import Flask, request
from sqlalchemy import event, select, text

from src.models.assessment import User, db
from src.models.business_pillars import (
    BusinessPillarsBlueprint,
    BusinessPillarsData,
)
from src.models.market_research import MarketValidityReport
from src.models.venture_record import VentureRecord
from src.models.vos_records import AssumptionRecord
from src.routes import phase3, phase4
from src.services.data_privacy_service import DataPrivacyService
from tests.concurrency_probe import wait_for_concurrency_boundary
from tests.postgres_runtime import require_disposable_postgres_runtime_url

ASSUMPTION_TEXT = 'Pricing willingness remains untested with real customers.'


@pytest.fixture
def postgres_phase_app():
    app = Flask(f'postgres-phase-assumption-{uuid4().hex}')
    app.config.update(
        SQLALCHEMY_DATABASE_URI=require_disposable_postgres_runtime_url(),
        SQLALCHEMY_ENGINE_OPTIONS={
            'connect_args': {
                'options': '-c lock_timeout=5000 -c statement_timeout=10000',
            },
        },
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY='postgres-phase-assumption-test-secret',
        INVITATION_LOOKUP_KEY='postgres-phase-assumption-invitation-test-key',
        TESTING=True,
    )
    db.init_app(app)
    tracked_user_ids = []
    with app.app_context():
        assert db.engine.dialect.name == 'postgresql'

    yield app, tracked_user_ids

    with app.app_context():
        db.session.remove()
        for user_id in tracked_user_ids:
            user = db.session.get(User, user_id)
            if user is not None and user.password_hash != 'DELETED':
                receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
                assert receipt['is_complete'] is True
                db.session.remove()
        db.engine.dispose()


def _seed_phase_scope(app, tracked_user_ids, phase):
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f'phase-{phase}-dedup-{suffix}',
            email=f'phase-{phase}-dedup-{suffix}@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        prior_venture = VentureRecord(
            user_id=user.id,
            version=1,
            is_active=False,
            venture_type='FORPROFIT',
            status='CLARIFIED',
        )
        current_venture = VentureRecord(
            user_id=user.id,
            version=2,
            is_active=True,
            venture_type='FORPROFIT',
            status='CLARIFIED',
        )
        db.session.add_all((prior_venture, current_venture))
        db.session.flush()

        source_version = (
            'phase3_validation_gap_rule_v1'
            if phase == 3
            else 'phase4_blueprint_gap_rule_v1'
        )
        previous_source_version = f'previous_{source_version}'
        db.session.add_all((
            AssumptionRecord(
                user_id=user.id,
                venture_id=prior_venture.id,
                phase=phase,
                assumption_text=ASSUMPTION_TEXT,
                assumption_type='HYPOTHESIS',
                status='UNTESTED',
                provenance='SYSTEM_RULE',
                source_version=source_version,
            ),
            AssumptionRecord(
                user_id=user.id,
                venture_id=current_venture.id,
                phase=phase,
                assumption_text=ASSUMPTION_TEXT,
                assumption_type='HYPOTHESIS',
                status='UNTESTED',
                provenance='SYSTEM_RULE',
                source_version=previous_source_version,
            ),
        ))
        db.session.add(MarketValidityReport(
            user_id=user.id,
            venture_id=current_venture.id,
            report_data={},
        ))
        if phase == 4:
            db.session.add(BusinessPillarsData(
                user_id=user.id,
                venture_id=current_venture.id,
                pillars={'value_proposition': 'A focused founder workflow'},
            ))
        db.session.commit()
        tracked_user_ids.append(user.id)
        return (
            user.id,
            prior_venture.id,
            current_venture.id,
            source_version,
            previous_source_version,
        )


def _configure_submit(monkeypatch, route_module, user_id, phase):
    monkeypatch.setattr(
        route_module,
        'verify_session_token',
        lambda: (SimpleNamespace(id=user_id), None, None, None),
    )
    monkeypatch.setattr(route_module, 'require_phase_unlocked', lambda *_args: None)
    monkeypatch.setattr(
        route_module,
        '_evaluate_phase_gates',
        lambda *_args, **_kwargs: {
            'required_gates': [],
            'all_required_met': True,
        },
    )
    monkeypatch.setattr(
        'src.utils.action_loop.create_phase_action',
        lambda **_kwargs: None,
    )
    if phase == 3:
        monkeypatch.setattr(
            phase3._svc,
            'generate_market_validity_report',
            lambda **_kwargs: {
                'ready_for_business_pillars': False,
                'validity_score': 20,
                'validation_gaps': [ASSUMPTION_TEXT],
            },
        )
        monkeypatch.setattr(
            'src.routes.venture_state.trigger_state_refresh',
            lambda *_args, **_kwargs: None,
        )
    else:
        monkeypatch.setattr(
            phase4._svc,
            'assess_coherence',
            lambda _pillars: {
                'coherence_score': 20,
                'is_coherent': False,
                'gaps': [],
            },
        )
        monkeypatch.setattr(
            phase4._svc,
            'generate_blueprint',
            lambda **_kwargs: {
                'ready_for_concept_testing': False,
                'pricing_funding_assumptions': ASSUMPTION_TEXT,
                'major_risks': '',
            },
        )


def _assert_database_lock_wait(app, application_name):
    deadline = monotonic() + 10
    with app.app_context():
        try:
            while monotonic() < deadline:
                waiting = db.session.execute(
                    text(
                        '''
                        SELECT EXISTS (
                            SELECT 1
                            FROM pg_catalog.pg_locks AS lock
                            JOIN pg_catalog.pg_stat_activity AS activity
                              ON activity.pid = lock.pid
                            WHERE activity.datname = current_database()
                              AND activity.application_name = :application_name
                              AND lock.granted = false
                              AND activity.wait_event_type = 'Lock'
                        )
                        '''
                    ),
                    {'application_name': application_name},
                ).scalar_one()
                db.session.rollback()
                if waiting:
                    return
                sleep(0.02)
        finally:
            db.session.remove()
    pytest.fail(f'PostgreSQL did not expose a lock waiter for {application_name}')


def _response_status(result):
    return result[1] if isinstance(result, tuple) else result.status_code


@pytest.mark.parametrize(
    (
        'phase',
        'route_module',
        'handler',
        'endpoint',
        'dedup_owner_lock',
        'dedup_venture_lock',
    ),
    (
        (3, phase3, phase3.submit_phase3, '/api/v1/phase3/submit', 1, 2),
        (4, phase4, phase4.submit_phase4, '/api/v1/phase4/submit', 2, 2),
    ),
    ids=('phase3', 'phase4'),
)
def test_postgres_phase_assumption_dedup_waits_and_stays_venture_scoped(
    postgres_phase_app,
    monkeypatch,
    phase,
    route_module,
    handler,
    endpoint,
    dedup_owner_lock,
    dedup_venture_lock,
):
    app, tracked_user_ids = postgres_phase_app
    (
        user_id,
        prior_venture_id,
        venture_id,
        source_version,
        previous_source_version,
    ) = _seed_phase_scope(app, tracked_user_ids, phase)
    _configure_submit(monkeypatch, route_module, user_id, phase)

    scope_locked = Event()
    release_scope = Event()
    thread_state = local()
    lock_events = {'holder': [], 'waiter': []}
    wait_timed_out = []
    waiting_application_name = f'phase-{phase}-dedup-waiter-{uuid4().hex}'
    original_owner_lock = route_module.lock_user_rows_for_update

    def observed_owner_lock(user_ids, *args, **kwargs):
        application_name = request.headers.get('X-Test-Application-Name')
        if application_name:
            db.session.execute(
                text(
                    "SELECT set_config('application_name', "
                    ':application_name, true)'
                ),
                {'application_name': application_name},
            )
        rows = original_owner_lock(user_ids, *args, **kwargs)
        thread_state.owner_lock_count += 1
        if thread_state.owner_lock_count == dedup_owner_lock:
            lock_events[thread_state.role].append('owner')
        return rows

    def pause_after_dedup_venture_lock(
        _connection,
        _cursor,
        statement,
        _parameters,
        _context,
        _executemany,
    ):
        role = getattr(thread_state, 'role', None)
        if role is None:
            return
        normalized = ' '.join(statement.lower().split())
        if 'from assumption_record' in normalized and 'assumption_text =' in normalized:
            lock_events[role].append('dedup_query')
            return
        if 'from venture_record' not in normalized or 'for update' not in normalized:
            return
        thread_state.venture_lock_count += 1
        if thread_state.venture_lock_count != dedup_venture_lock:
            return
        lock_events[role].append('venture')
        if role == 'holder':
            scope_locked.set()
            if not release_scope.wait(timeout=10):
                wait_timed_out.append(True)

    monkeypatch.setattr(
        route_module,
        'lock_user_rows_for_update',
        observed_owner_lock,
    )
    with app.app_context():
        engine = db.engine
    event.listen(engine, 'after_cursor_execute', pause_after_dedup_venture_lock)

    def submit(*, role, application_name):
        with app.test_request_context(
            endpoint,
            method='POST',
            headers={'X-Test-Application-Name': application_name},
        ):
            thread_state.role = role
            thread_state.owner_lock_count = 0
            thread_state.venture_lock_count = 0
            try:
                db.session.execute(
                    text(
                        "SELECT set_config('application_name', "
                        ':application_name, true)'
                    ),
                    {'application_name': application_name},
                )
                return _response_status(unwrap(handler)())
            finally:
                db.session.remove()
                thread_state.role = None

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(
                submit,
                role='holder',
                application_name=f'phase-{phase}-dedup-holder-{uuid4().hex}',
            )
            try:
                try:
                    wait_for_concurrency_boundary(
                        scope_locked, first, name=f'phase{phase}_dedup_scope', timeout=10,
                    )
                except AssertionError as exc:
                    raise AssertionError(f'{exc}; lock_events={lock_events!r}') from None
                second = executor.submit(
                    submit,
                    role='waiter',
                    application_name=waiting_application_name,
                )
                _assert_database_lock_wait(app, waiting_application_name)
                assert not second.done()
            finally:
                release_scope.set()
            assert first.result(timeout=20) == 200
            assert second.result(timeout=20) == 200
    finally:
        release_scope.set()
        event.remove(engine, 'after_cursor_execute', pause_after_dedup_venture_lock)

    assert wait_timed_out == []
    assert lock_events == {
        'holder': ['owner', 'venture', 'dedup_query'],
        'waiter': ['owner', 'venture', 'dedup_query'],
    }
    with app.app_context():
        matching_records = db.session.scalars(
            select(AssumptionRecord)
            .where(
                AssumptionRecord.user_id == user_id,
                AssumptionRecord.phase == phase,
                AssumptionRecord.assumption_text == ASSUMPTION_TEXT,
                AssumptionRecord.source_version == source_version,
            )
            .order_by(AssumptionRecord.venture_id)
        ).all()
        assert [record.venture_id for record in matching_records] == sorted((
            prior_venture_id,
            venture_id,
        ))
        assert sum(
            record.venture_id == venture_id for record in matching_records
        ) == 1
        assert set(db.session.scalars(
            select(AssumptionRecord.source_version).where(
                AssumptionRecord.user_id == user_id,
                AssumptionRecord.venture_id == venture_id,
                AssumptionRecord.phase == phase,
                AssumptionRecord.assumption_text == ASSUMPTION_TEXT,
            )
        )) == {source_version, previous_source_version}
        if phase == 4:
            assert BusinessPillarsBlueprint.query.filter_by(
                user_id=user_id,
                venture_id=venture_id,
            ).count() == 1
