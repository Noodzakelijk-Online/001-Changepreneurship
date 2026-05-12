"""Diagnostic script — checks S1-3 evidence counting mismatch."""
from src.main import app

with app.app_context():
    from src.models.assessment import db
    from src.models.ecosystem import EvidenceLedgerEntry
    from src.models.venture_record import VentureRecord

    # Find users who have evidence
    rows = db.session.execute(
        db.text('SELECT user_id, count(*) cnt FROM evidence_ledger_entry GROUP BY user_id')
    ).fetchall()
    print('Evidence by user:', [(r[0], r[1]) for r in rows])

    if not rows:
        print('No evidence found in DB')
    else:
        uid = max(rows, key=lambda r: r[1])[0]
        print('Checking user_id:', uid)

        entries = EvidenceLedgerEntry.query.filter_by(user_id=uid).all()
        direct = [e for e in entries if e.strength in ('DIRECT', 'BEHAVIORAL')]
        print('Total evidence:', len(entries))
        print('DIRECT/BEHAVIORAL count:', len(direct))
        print('venture_ids on direct evidence:', set(e.venture_id for e in direct))

        v = VentureRecord.query.filter_by(
            user_id=uid, is_active=True
        ).order_by(VentureRecord.version.desc()).first()
        print('Active VentureRecord ID:', v.id if v else None)

        # Now simulate what _get_evidence_summary does with venture_id filtering
        venture_id = v.id if v else None
        q = EvidenceLedgerEntry.query.filter_by(user_id=uid)
        if venture_id:
            q_filtered = q.filter_by(venture_id=venture_id)
        else:
            q_filtered = q

        filtered_items = q_filtered.all()
        print('Items after venture_id filter:', len(filtered_items))
        direct_filtered = [e for e in filtered_items if e.strength in ('DIRECT', 'BEHAVIORAL')]
        print('DIRECT/BEHAVIORAL after filter:', len(direct_filtered))
        print()
        print('CONCLUSION:')
        print('Evidence route shows all', len(entries), 'entries (user_id filter only)')
        print('VentureState shows', len(filtered_items), 'entries (user_id + venture_id filter)')
        if len(filtered_items) != len(entries):
            print('MISMATCH: venture_id filter is causing the count difference!')
            print('Evidence entries have venture_ids:', set(e.venture_id for e in entries))
            print('Active venture_id used in filter:', venture_id)
