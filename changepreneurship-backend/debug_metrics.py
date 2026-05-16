"""Debug user-progress metrics 500."""
import sys
sys.path.insert(0, '/app')
from src.main import app
with app.app_context():
    from src.models.assessment import db
    from sqlalchemy import text
    user_row = db.session.execute(text("SELECT id, email FROM \"user\" ORDER BY id DESC LIMIT 5")).fetchall()
    print("users:", user_row)
    for uid, email in user_row:
        print(f"\nTesting user_id={uid} email={email}")
        try:
            from src.services.meaningful_activity_service import meaningful_activity_service
            result = meaningful_activity_service.get_user_metrics(uid)
            print("  meaningful_activity OK")
            from src.models.founder_profile import FounderReadinessProfile
            profiles = FounderReadinessProfile.query.filter_by(user_id=uid).limit(2).all()
            print(f"  profiles: {len(profiles)}")
            from src.models.user_action import UserAction
            from src.models.phase_gate import PhaseGate
            from datetime import datetime, timedelta
            month_ago = datetime.utcnow() - timedelta(days=30)
            actions_30d = UserAction.query.filter(UserAction.user_id == uid, UserAction.proposed_at >= month_ago).count()
            print(f"  actions_30d: {actions_30d}")
            validated_phase_count = PhaseGate.query.filter_by(user_id=uid, status='VALIDATED_COMPLETE').count()
            print(f"  validated_phase_count: {validated_phase_count}")
            print(f"  FULL metrics OK for {email}")
        except Exception as e:
            import traceback
            print(f"  ERROR for {email}:")
            traceback.print_exc()
        break  # test first user only for now
