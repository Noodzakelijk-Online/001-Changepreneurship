"""
Ecosystem models — Sprint E1
============================
Three new tables required by the living venture state ecosystem.

VentureStateSnapshot   — cached computed venture state, one row per user, upserted on recompute
PhaseInvalidationLog   — immutable audit trail for all cross-phase invalidations (never updated)
EvidenceLedgerEntry    — richer evidence tracking (external validation, decision impact, freshness)
"""
from datetime import datetime

from src.models.assessment import db


class VentureStateSnapshot(db.Model):
    """
    Cached output of VentureStateService.compute(user_id).
    One row per user. Upserted every time the state engine runs.

    Do not query this for authoritative data — it is a read-optimised cache.
    For authoritative state, call VentureStateService.compute() directly.
    """
    __tablename__ = 'venture_state_snapshot'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False, unique=True,
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey('venture_record.id', ondelete='SET NULL'),
        nullable=True,
    )

    # Full serialised state (everything VentureStateService returns)
    snapshot_data = db.Column(db.JSON, nullable=False, default=dict)

    # Structured sub-fields duplicated here for fast querying without JSON parsing
    blockers = db.Column(db.JSON, nullable=False, default=list)
    stale_items = db.Column(db.JSON, nullable=False, default=list)
    invalidated_items = db.Column(db.JSON, nullable=False, default=list)
    next_action = db.Column(db.JSON, nullable=True)

    computed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'snapshot_data': self.snapshot_data or {},
            'blockers': self.blockers or [],
            'stale_items': self.stale_items or [],
            'invalidated_items': self.invalidated_items or [],
            'next_action': self.next_action,
            'computed_at': self.computed_at.isoformat() if self.computed_at else None,
        }

    def __repr__(self):
        return f'<VentureStateSnapshot user={self.user_id} computed={self.computed_at}>'


class PhaseInvalidationLog(db.Model):
    """
    Immutable audit trail for cross-phase invalidations.
    Written whenever a downstream deliverable is invalidated by an upstream change.
    Never updated — resolved_at is intentionally absent (use venture state for current status).
    """
    __tablename__ = 'phase_invalidation_log'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey('venture_record.id', ondelete='SET NULL'),
        nullable=True,
    )

    # Which upstream change (source_phase) invalidated which downstream output (target_phase)
    source_phase = db.Column(db.Integer, nullable=False)
    target_phase = db.Column(db.Integer, nullable=False)
    target_table = db.Column(db.String(80), nullable=True)  # e.g. 'business_pillars_blueprint'
    reason = db.Column(db.Text, nullable=False)
    invalidated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'source_phase': self.source_phase,
            'target_phase': self.target_phase,
            'target_table': self.target_table,
            'reason': self.reason,
            'invalidated_at': self.invalidated_at.isoformat() if self.invalidated_at else None,
        }

    def __repr__(self):
        return (
            f'<PhaseInvalidationLog user={self.user_id} '
            f'phase{self.source_phase}→phase{self.target_phase}>'
        )


class EvidenceLedgerEntry(db.Model):
    """
    Structured evidence ledger — richer than EvidenceItem.

    EvidenceItem (in venture_record.py) is a lightweight note attached to a VentureRecord.
    EvidenceLedgerEntry is the authoritative record for Sprint E3 Evidence Ledger:
    - tracks external validation (who, when)
    - tracks decision impact (does this change the recommendation?)
    - tracks freshness (stale_at computed from collected_at + type-specific expiry)
    - associates with a specific phase
    - stores source URL for reproducibility

    Strength hierarchy (same as EvidenceItem):
        BELIEF < OPINION < DESK_RESEARCH < AI_RESEARCH < INDIRECT < DIRECT < BEHAVIORAL
    """
    __tablename__ = 'evidence_ledger_entry'
    __table_args__ = (
        db.Index('ix_evidence_ledger_entry_user_created_at', 'user_id', 'created_at'),
        db.Index(
            'ix_evidence_ledger_entry_user_venture_created_id',
            'user_id',
            'venture_id',
            'created_at',
            'id',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey('venture_record.id', ondelete='SET NULL'),
        nullable=True,
    )

    phase = db.Column(db.Integer, nullable=True)  # 1–7, NULL = general
    evidence_type = db.Column(db.String(50), nullable=False)
    # strength: BELIEF | OPINION | DESK_RESEARCH | AI_RESEARCH | INDIRECT | DIRECT | BEHAVIORAL
    strength = db.Column(db.String(20), nullable=False, default='BELIEF')
    description = db.Column(db.Text, nullable=False)
    source_url = db.Column(db.Text, nullable=True)
    collected_at = db.Column(db.Date, nullable=True)

    # External validation
    externally_validated = db.Column(db.Boolean, nullable=False, default=False)
    validated_by = db.Column(db.String(200), nullable=True)  # e.g. "Mentor: John Doe"

    # Decision impact
    changes_decision = db.Column(db.Boolean, nullable=True)   # NULL = not yet evaluated
    decision_impact_note = db.Column(db.Text, nullable=True)

    # Freshness (set by EvidenceFreshnessService)
    stale_at = db.Column(db.DateTime, nullable=True)
    stale_reason = db.Column(db.String(200), nullable=True)

    # S2-4: Traceability — link back to the UserAction that created this evidence.
    # CEO doc: "Evidence created from action must link back to action id."
    source_action_id = db.Column(
        db.Integer,
        db.ForeignKey('user_action.id', ondelete='SET NULL'),
        nullable=True,
    )

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # --- strength weight property (same logic as EvidenceItem) ---
    _STRENGTH_ORDER = [
        'BELIEF', 'OPINION', 'DESK_RESEARCH', 'AI_RESEARCH',
        'INDIRECT', 'DIRECT', 'BEHAVIORAL',
    ]

    @property
    def strength_weight(self):
        try:
            return self._STRENGTH_ORDER.index(self.strength)
        except ValueError:
            return 0

    @property
    def is_stale(self):
        if self.stale_at is None:
            return False
        return datetime.utcnow() >= self.stale_at

    # T-SOT-8: Canonical evidence status mapping (per canonical_state_contract.md)
    _EVIDENCE_STATUS_MAP = {
        'BEHAVIORAL':    'VALIDATING',
        'DIRECT':        'VALIDATING',
        'INDIRECT':      'SUPPORTING',
        'DESK_RESEARCH': 'INFORMING',
        'AI_RESEARCH':   'INFORMING',
        'OPINION':       'WEAK',
        'BELIEF':        'WEAK',
    }

    @property
    def evidence_status(self) -> str:
        """
        Canonical evidence status per canonical_state_contract.md §Evidence Status.
        VALIDATED   — externally_validated=True (regardless of strength)
        VALIDATING  — DIRECT or BEHAVIORAL (counts for direct evidence gate)
        SUPPORTING  — INDIRECT
        INFORMING   — DESK_RESEARCH or AI_RESEARCH
        WEAK        — BELIEF or OPINION
        STALE       — any, when is_stale=True (overrides all others)
        """
        if self.is_stale:
            return 'STALE'
        if self.externally_validated:
            return 'VALIDATED'
        return self._EVIDENCE_STATUS_MAP.get(self.strength or 'BELIEF', 'WEAK')

    @property
    def counts_for_direct_gate(self) -> bool:
        """True if this evidence counts toward the DIRECT evidence gate."""
        return self.evidence_status in ('VALIDATING', 'VALIDATED')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'evidence_type': self.evidence_type,
            'strength': self.strength,
            'strength_weight': self.strength_weight,
            # T-SOT-8: canonical evidence status — use this for display/gating, not raw strength
            'evidence_status': self.evidence_status,
            'counts_for_direct_gate': self.counts_for_direct_gate,
            'description': self.description,
            'source_url': self.source_url,
            'collected_at': self.collected_at.isoformat() if self.collected_at else None,
            'externally_validated': self.externally_validated,
            'validated_by': self.validated_by,
            'changes_decision': self.changes_decision,
            'decision_impact_note': self.decision_impact_note,
            'stale_at': self.stale_at.isoformat() if self.stale_at else None,
            'stale_reason': self.stale_reason,
            'is_stale': self.is_stale,
            # S2-4: traceability — which action created this evidence
            'source_action_id': self.source_action_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return (
            f'<EvidenceLedgerEntry user={self.user_id} '
            f'phase={self.phase} type={self.evidence_type} strength={self.strength}>'
        )
