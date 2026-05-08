from src.main import app
from src.models.assessment import db
from sqlalchemy import text

CHECKS = [
    ("evidence_item freshness cols",
     "SELECT column_name FROM information_schema.columns WHERE table_name='evidence_item' AND column_name IN ('collected_at','expires_after_days','stale_at','stale_reason') ORDER BY column_name"),
    ("venture_record deliverable cols",
     "SELECT column_name FROM information_schema.columns WHERE table_name='venture_record' AND column_name IN ('deliverable_status','confidence_score','evidence_count_at_generation','invalidated_at') ORDER BY column_name"),
    ("new tables",
     "SELECT tablename FROM pg_tables WHERE tablename IN ('venture_state_snapshot','phase_invalidation_log','evidence_ledger_entry') ORDER BY tablename"),
    ("user type cols",
     "SELECT column_name FROM information_schema.columns WHERE table_name='user' AND column_name IN ('user_type','user_type_detected_at','user_type_confirmed') ORDER BY column_name"),
    ("user_action outcome cols",
     "SELECT column_name FROM information_schema.columns WHERE table_name='user_action' AND column_name IN ('outcome_data','outcome_summary','venture_state_impact') ORDER BY column_name"),
    ("founder_readiness deliverable cols",
     "SELECT column_name FROM information_schema.columns WHERE table_name='founder_readiness_profile' AND column_name IN ('deliverable_status','confidence_score') ORDER BY column_name"),
    ("business_pillars_blueprint deliverable cols",
     "SELECT column_name FROM information_schema.columns WHERE table_name='business_pillars_blueprint' AND column_name IN ('deliverable_status','confidence_score') ORDER BY column_name"),
]

with app.app_context():
    with db.engine.connect() as conn:
        all_ok = True
        for label, sql in CHECKS:
            r = conn.execute(text(sql))
            rows = [row[0] for row in r]
            status = "OK" if rows else "MISSING"
            if not rows:
                all_ok = False
            print(f"[{status}] {label}: {rows}")
        print()
        print("RESULT:", "ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED")
