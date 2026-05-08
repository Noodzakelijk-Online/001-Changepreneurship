import sys
sys.path.insert(0, '/app')
from src.main import app
with app.app_context():
    from src.models.assessment import User
    from src.services.venture_state_service import VentureStateService
    u = User.query.filter_by(email='demo_full@changepreneurship.test').first()
    print('User id:', u.id)
    svc = VentureStateService(u.id)
    state = svc.get_state()
    deliverables = state.get('deliverables', {})
    for k, v in deliverables.items():
        status = v.get('status') if isinstance(v, dict) else v
        print(k + ': ' + str(status))
    print('---')
    print('phase_gates:')
    for k, v in state.get('phase_gates', {}).items():
        print('  ' + k + ': ' + str(v.get('status')))
