"""Component identity is a database invariant, including the default venture."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from flask import Flask
import pytest
import sqlalchemy as sa

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.venture_architecture_service import VentureArchitectureService


@pytest.mark.parametrize('venture_id', [None, 1])
def test_database_rejects_duplicate_component_identity(client, venture_id):
    # The public persistence boundary must protect against every writer, not
    # only the catalogue's usual query-before-insert path.
    first = VentureComponentRecord(user_id=91, venture_id=venture_id,
                                   component_id='goals_outcomes', component_name='Goals', domain='foundation')
    db.session.add(first)
    db.session.commit()
    db.session.add(VentureComponentRecord(user_id=91, venture_id=venture_id,
                                         component_id='goals_outcomes', component_name='Goals', domain='foundation'))
    with pytest.raises(sa.exc.IntegrityError):
        db.session.commit()
    db.session.rollback()


@pytest.mark.parametrize('venture_id', [None, 7])
def test_parallel_catalogue_initialization_retains_one_durable_record_per_component(tmp_path, venture_id):
    app = Flask('component-identity-concurrency')
    app.config.update(SQLALCHEMY_DATABASE_URI='sqlite:///' + (tmp_path / 'component-race.db').as_posix(),
                      SQLALCHEMY_TRACK_MODIFICATIONS=False)
    db.init_app(app)
    with app.app_context():
        db.create_all()
        if venture_id is not None:
            db.session.add(Venture(id=venture_id, user_id=91))
            db.session.commit()
    barrier = Barrier(4)

    def visit():
        with app.app_context():
            barrier.wait(timeout=10)
            result = VentureArchitectureService.catalogue(91, venture_id)
            assert len(result['components']) == 44

    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(lambda _: visit(), range(4)))
    with app.app_context():
        assert VentureComponentRecord.query.filter_by(user_id=91).count() == 44
        result = VentureArchitectureService.compose(91, 'venture_identity', {
            'current_state': 'One saved scope', 'desired_state': 'Validate',
            'accountable_owner': 'Founder', 'key_assumption': 'Demand'}, venture_id, base_version=1)
        assert result['record']['version'] == 2
        db.session.remove()
        loaded = VentureArchitectureService.catalogue(91, venture_id)['components'][0]
        assert loaded['draft_inputs']['current_state'] == 'One saved scope'
