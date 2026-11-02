"""Owned ledger references for foundation reports, never independent validation."""
from datetime import datetime, timezone
import hashlib
import json
import re

from src.models.ecosystem import EvidenceLedgerEntry
from src.models.venture import Venture
from src.models.venture_record import VentureRecord


class EvidenceLinkConflict(ValueError):
    """The source changed after the founder selected it."""


class FoundationEvidence:
    PAGE_SIZE = 50
    MAX_LINKS = 20
    FIELDS = ('id', 'user_id', 'venture_id', 'evidence_type', 'strength',
              'description', 'source_url', 'collected_at', 'stale_at',
              'source_action_id', 'created_at', 'externally_validated', 'validated_by')

    @staticmethod
    def query(user_id, venture_id):
        query = EvidenceLedgerEntry.query.filter_by(user_id=user_id)
        if venture_id is None:
            record = VentureRecord.query.filter_by(user_id=user_id, is_active=True).first()
            record_id = record.id if record else None
        else:
            venture = Venture.query.filter_by(user_id=user_id, id=venture_id).first()
            if venture is None:
                return query.filter(EvidenceLedgerEntry.id == -1)
            record_id = venture.venture_record_id
            # An explicit venture with no mapped record must not borrow the
            # user's unassigned or currently active venture's evidence.
            if record_id is None or VentureRecord.query.filter_by(id=record_id, user_id=user_id).first() is None:
                return query.filter(EvidenceLedgerEntry.id == -1)
        return query.filter_by(venture_id=record_id)

    @classmethod
    def validate_links(cls, links):
        if not isinstance(links, list) or len(links) > cls.MAX_LINKS:
            raise ValueError('Select at most twenty evidence records')
        result, seen = [], set()
        for link in links:
            if not isinstance(link, dict) or set(link) != {'id', 'basis'}:
                raise ValueError('Invalid evidence reference')
            identifier, basis = link['id'], link['basis']
            if (type(identifier) is not int or not 1 <= identifier <= 2_147_483_647
                    or identifier in seen or not isinstance(basis, str)
                    or not re.fullmatch('[0-9a-f]{64}', basis)):
                raise ValueError('Invalid evidence reference')
            seen.add(identifier)
            result.append({'id': identifier, 'basis': basis})
        return result

    @classmethod
    def basis(cls, entry):
        values = {key: getattr(entry, key) for key in cls.FIELDS}
        for key, value in values.items():
            if hasattr(value, 'isoformat'):
                values[key] = value.isoformat()
        return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(',', ':'),
                                         ensure_ascii=False).encode('utf-8')).hexdigest()

    @staticmethod
    def condition(entry):
        now = datetime.now(timezone.utc)
        if entry.collected_at is None or entry.collected_at > now.date() or entry.stale_at is None:
            return 'undated'
        expiry = entry.stale_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= now:
            return 'stale'
        if entry.strength not in {'DESK_RESEARCH', 'AI_RESEARCH', 'INDIRECT', 'DIRECT', 'BEHAVIORAL'}:
            return 'weak'
        return 'current'

    @classmethod
    def public(cls, entry):
        return {'id': entry.id, 'basis': cls.basis(entry), 'description': entry.description,
                'strength': entry.strength, 'condition': cls.condition(entry),
                'collected_at': entry.collected_at.isoformat() if entry.collected_at else None,
                'stale_at': entry.stale_at.isoformat() if entry.stale_at else None}

    @classmethod
    def choices(cls, user_id, venture_id, after=None):
        query = cls.query(user_id, venture_id)
        if after is not None:
            if (not isinstance(after, str) or not re.fullmatch('[1-9][0-9]{0,9}', after)
                    or int(after) > 2_147_483_647):
                raise ValueError('Invalid evidence cursor')
            query = query.filter(EvidenceLedgerEntry.id < int(after))
        rows = query.order_by(EvidenceLedgerEntry.id.desc()).limit(cls.PAGE_SIZE + 1).all()
        page = rows[:cls.PAGE_SIZE]
        return {'evidence_options': [cls.public(entry) for entry in page],
                'next_evidence_cursor': page[-1].id if len(rows) > cls.PAGE_SIZE else None}

    @classmethod
    def load(cls, user_id, venture_id, identifiers):
        if not identifiers:
            return {}
        return {row.id: row for row in cls.query(user_id, venture_id).filter(
            EvidenceLedgerEntry.id.in_(identifiers)).all()}

    @classmethod
    def check_submission(cls, user_id, venture_id, links):
        # Fetch each source once, but check every reviewed occurrence below:
        # nested accounts may reference the same ID with different saved bases.
        rows = cls.load(user_id, venture_id, sorted({link['id'] for link in links}))
        for link in links:
            row = rows.get(link['id'])
            if row is None:
                raise ValueError('Evidence reference unavailable')
            if cls.basis(row) != link['basis']:
                raise EvidenceLinkConflict('Selected evidence changed; reload and review its current contents')

    @classmethod
    def review(cls, report, rows):
        try:
            links = cls.validate_links(report.get('evidence_links', []) if report else [])
        except ValueError:
            return {'evidence_status': 'unavailable', 'linked_evidence': []}
        if not links:
            return {'evidence_status': 'unlinked', 'linked_evidence': []}
        statuses, visible = [], []
        for link in links:
            row = rows.get(link['id'])
            if row is None:
                statuses.append('unavailable')
                continue
            visible.append(cls.public(row))
            condition = cls.condition(row)
            statuses.append(condition if condition != 'current' else
                            'current' if cls.basis(row) == link['basis'] else 'changed')
        priority = ('unavailable', 'stale', 'undated', 'weak', 'changed', 'current')
        return {'evidence_status': next(status for status in priority if status in statuses),
                'linked_evidence': visible}
