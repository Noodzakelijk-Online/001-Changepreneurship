"""
CanonicalPhaseStatusAdapter — Single Source of Truth Adapter
=============================================================
CEO doc §13.1: "The platform must know the venture state."
canonical_state_contract.md: All product surfaces must read from this adapter
instead of independently inspecting Assessment.is_completed.

Usage:
    from src.services.canonical_phase_status_adapter import CanonicalPhaseStatusAdapter
    adapter = CanonicalPhaseStatusAdapter(user_id)

    adapter.get_phase_status('market_research')   # → 'DRAFT_COMPLETE'
    adapter.is_validated_complete('self_discovery') # → True
    adapter.is_draft_complete('idea_discovery')    # → True
    adapter.is_locked('market_research')           # → False
    adapter.get_validation_missing('market_research') # → ['Add DIRECT evidence']
    adapter.get_phase_progress_display('market_research') # → {'percentage': 100, 'form_completed': True, ...}
    adapter.get_current_phase()                    # → 'market_research'
    adapter.get_next_phase()                       # → 'business_pillars'
    adapter.get_evidence_status(strength, externally_validated) # → 'VALIDATING'

Architecture:
  - ALL data comes from VentureStateService.get_or_compute(user_id)
  - NO direct Assessment.is_completed access for product gating
  - Legacy callers that need form progress may use form_completed (= Assessment.is_completed)
    but must NEVER use it for unlocking or product completion badges
"""
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Phase order for navigation
PHASE_ORDER = [
    'self_discovery',
    'idea_discovery',
    'market_research',
    'business_pillars',
    'product_concept_testing',
    'business_development',
    'business_prototype_testing',
]

# Evidence strength → canonical evidence_status
# Per canonical_state_contract.md §Evidence Status
EVIDENCE_STATUS_MAP = {
    'BEHAVIORAL': 'VALIDATING',
    'DIRECT':     'VALIDATING',
    'INDIRECT':   'SUPPORTING',
    'DESK_RESEARCH': 'INFORMING',
    'AI_RESEARCH': 'INFORMING',
    'OPINION':    'WEAK',
    'BELIEF':     'WEAK',
}

# Which evidence statuses count for phase direct-evidence gates
EVIDENCE_COUNTS_FOR_DIRECT_GATE = {'VALIDATING', 'VALIDATED'}


class CanonicalPhaseStatusAdapter:
    """
    Provides canonical phase status queries backed by VentureStateService.
    Instantiate once per request; venture state is loaded lazily and cached.
    """

    def __init__(self, user_id: int):
        self._user_id = user_id
        self._state: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------------
    # Internal state loading
    # ------------------------------------------------------------------

    def _load(self) -> Dict[str, Any]:
        if self._state is None:
            try:
                from src.services.venture_state_service import VentureStateService
                self._state = VentureStateService().get_or_compute(self._user_id)
            except Exception as exc:
                logger.error(
                    '[CanonicalPhaseStatusAdapter] Failed to load VentureState '
                    'user_id=%d error_type=%s',
                    self._user_id,
                    type(exc).__name__,
                )
                self._state = {}
        return self._state

    def _gates(self) -> Dict[str, Any]:
        return self._load().get('phase_gates', {})

    def _gate(self, phase_id: str) -> Dict[str, Any]:
        return self._gates().get(phase_id, {})

    # ------------------------------------------------------------------
    # Phase status queries
    # ------------------------------------------------------------------

    def get_phase_status(self, phase_id: str) -> str:
        """
        Return canonical phase status from VentureState.
        One of: NOT_STARTED | IN_PROGRESS | DRAFT_COMPLETE | VALIDATED_COMPLETE | BLOCKED
        """
        return self._gate(phase_id).get('status', 'NOT_STARTED')

    def is_validated_complete(self, phase_id: str) -> bool:
        """True only if phase is VALIDATED_COMPLETE (real product completion)."""
        return self.get_phase_status(phase_id) == 'VALIDATED_COMPLETE'

    def is_draft_complete(self, phase_id: str) -> bool:
        """True if form is 100% but validation criteria are missing (DRAFT_COMPLETE)."""
        return self.get_phase_status(phase_id) == 'DRAFT_COMPLETE'

    def is_locked(self, phase_id: str) -> bool:
        """True if the phase is locked (prerequisite not VALIDATED_COMPLETE)."""
        return bool(self._gate(phase_id).get('locked', False))

    def is_form_completed(self, phase_id: str) -> bool:
        """
        True if the assessment form for this phase has 100% responses.
        This is NOT product completion — it is form progress only.
        Use for form UI display; never for unlocking.
        """
        gate = self._gate(phase_id)
        status = gate.get('status', 'NOT_STARTED')
        return status in ('DRAFT_COMPLETE', 'VALIDATED_COMPLETE')

    def get_validation_missing(self, phase_id: str) -> List[str]:
        """
        Returns the list of missing validation items that prevent VALIDATED_COMPLETE.
        Empty list means phase is fully validated (or not form-complete yet).
        """
        return self._gate(phase_id).get('validation_missing', [])

    def get_phase_progress_display(self, phase_id: str) -> Dict[str, Any]:
        """
        Returns a display-safe dict with both canonical and form-level progress.
        Frontend must never use form_completed for product gating.
        """
        gate = self._gate(phase_id)
        status = gate.get('status', 'NOT_STARTED')
        form_completed = status in ('DRAFT_COMPLETE', 'VALIDATED_COMPLETE')
        return {
            'canonical_status':     status,
            'validated_complete':   status == 'VALIDATED_COMPLETE',
            'draft_complete':       status == 'DRAFT_COMPLETE',
            'locked':               bool(gate.get('locked', False)),
            'progress_percentage':  gate.get('progress_percentage', 0),
            # form-level fields — for form UI only, not product gating
            'form_completed':       form_completed,
            'form_progress_pct':    gate.get('progress_percentage', 0),
            'validation_missing':   gate.get('validation_missing', []),
        }

    # ------------------------------------------------------------------
    # Navigation helpers
    # ------------------------------------------------------------------

    def get_current_phase(self) -> Optional[str]:
        """Current active phase id from VentureState."""
        return self._load().get('current_phase_id')

    def get_next_phase(self) -> Optional[str]:
        """
        The next phase to work on: the first phase that is not VALIDATED_COMPLETE.
        Returns None if all phases are validated.
        """
        gates = self._gates()
        for phase_id in PHASE_ORDER:
            gate_status = gates.get(phase_id, {}).get('status', 'NOT_STARTED')
            if gate_status != 'VALIDATED_COMPLETE':
                return phase_id
        return None

    def get_all_phase_statuses(self) -> List[Dict[str, Any]]:
        """
        Returns a list of all 7 phases with their canonical status display data.
        Ordered by phase order.
        """
        return [
            {'phase_id': phase_id, **self.get_phase_progress_display(phase_id)}
            for phase_id in PHASE_ORDER
        ]

    def get_phase_summary(self) -> Dict[str, Any]:
        """Returns phase_summary from VentureState (pre-computed counts)."""
        return self._load().get('phase_summary', {})

    # ------------------------------------------------------------------
    # Evidence status mapping
    # ------------------------------------------------------------------

    @staticmethod
    def get_evidence_status(strength: str, externally_validated: bool = False) -> str:
        """
        Map evidence strength → canonical evidence_status.
        Per canonical_state_contract.md §Evidence Status.

        externally_validated=True always returns 'VALIDATED' regardless of strength.
        """
        if externally_validated:
            return 'VALIDATED'
        return EVIDENCE_STATUS_MAP.get(strength or 'BELIEF', 'WEAK')

    @staticmethod
    def evidence_counts_for_direct_gate(strength: str, externally_validated: bool = False) -> bool:
        """
        True if this evidence item counts toward the DIRECT evidence gate.
        Only DIRECT + BEHAVIORAL (or externally_validated) count.
        """
        status = CanonicalPhaseStatusAdapter.get_evidence_status(strength, externally_validated)
        return status in EVIDENCE_COUNTS_FOR_DIRECT_GATE

    # ------------------------------------------------------------------
    # Full state access (for advanced use)
    # ------------------------------------------------------------------

    def get_raw_state(self) -> Dict[str, Any]:
        """Return the full VentureState dict. Use sparingly — prefer specific getters."""
        return self._load()
