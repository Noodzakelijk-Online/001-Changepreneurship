"""Owner-checked action identity in two distinct venture ID domains.

No latest-record lookup, historical backfill or transaction commit occurs here.
"""
from dataclasses import dataclass

from src.models.venture import Venture
from src.models.venture_record import VentureRecord


class ActionVentureBindingError(ValueError):
    def __init__(self):
        super().__init__('Review the venture linked to this action before continuing')


def _optional_id(value):
    if value is None:
        return None
    if type(value) is not int or not 0 < value <= (1 << 63) - 1:
        raise ActionVentureBindingError()
    return value


@dataclass(frozen=True)
class ActionVentureBinding:
    venture_id: int | None = None  # canonical VentureRecord.id
    mvp_venture_id: int | None = None  # legacy Venture.id

    def evidence(self):
        return {'version': 1, 'venture_id': self.venture_id, 'mvp_venture_id': self.mvp_venture_id}

    @classmethod
    def from_data(cls, user_id, data):
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise ActionVentureBindingError()
        if any(key in data and data[key] is None for key in ('venture_id', 'mvp_venture_id')):
            raise ActionVentureBindingError()
        canonical = _optional_id(data.get('venture_id'))
        legacy = _optional_id(data.get('mvp_venture_id'))
        if legacy is not None:
            venture = Venture.query.filter_by(id=legacy, user_id=user_id).first()
            if venture is None:
                raise ActionVentureBindingError()
            linked = venture.venture_record_id
            if 'venture_id' in data and canonical != linked:
                raise ActionVentureBindingError()
            canonical = linked
        if canonical is not None and VentureRecord.query.filter_by(
            id=canonical, user_id=user_id,
        ).first() is None:
            raise ActionVentureBindingError()
        # A known owned pre-Phase-2 Venture may not have a detailed record yet.
        return cls(canonical, legacy)

    @classmethod
    def proposal_data(cls, user_id, data):
        binding = cls.from_data(user_id, data)
        result = dict(data or {})
        if binding.venture_id is not None:
            result['venture_id'] = binding.venture_id
        return result

    @classmethod
    def for_action(cls, action, user_id, *, require_approval=False, require_legacy_evidence=False):
        if action.user_id != user_id:
            raise ActionVentureBindingError()
        # Old imported recipient payloads can be strings/lists. They carry no
        # typed venture reference and stay unscoped; new proposals remain strict.
        data = action.action_data if isinstance(action.action_data, dict) else {}
        return cls.from_data(user_id, data).check_approval(
            action, require_approval=require_approval, require_legacy_evidence=require_legacy_evidence,
        )

    def check_approval(self, action, *, require_approval=False, require_legacy_evidence=False):
        """Pure comparison, also usable by batched reports without extra queries."""
        trail = action.audit_trail if isinstance(action.audit_trail, list) else []
        approved = next((event for event in reversed(trail)
            if isinstance(event, dict) and event.get('event') == 'APPROVED'), None)
        audit_data = approved.get('data') if approved else None
        if isinstance(audit_data, dict) and 'venture_binding' in audit_data:
            evidence = audit_data['venture_binding']
            if (not isinstance(evidence, dict) or type(evidence.get('version')) is not int
                or evidence['version'] != 1
                or set(evidence) != {'version', 'venture_id', 'mvp_venture_id'}):
                raise ActionVentureBindingError()
            recorded = ActionVentureBinding(_optional_id(evidence['venture_id']), _optional_id(evidence['mvp_venture_id']))
            if recorded != self:
                raise ActionVentureBindingError()
        elif require_approval and (self.venture_id is not None or self.mvp_venture_id is not None):
            # Do not silently manufacture approval-time identity for old bound
            # work. New proposals/reviews append evidence without rewriting it.
            raise ActionVentureBindingError()
        elif (require_legacy_evidence and self.mvp_venture_id is not None
            and 'venture_id' not in (action.action_data or {})):
            # Current mutable linkage is not evidence of the target of old
            # completed work. Keep it for human reconciliation, not retargeting.
            raise ActionVentureBindingError()
        return self
