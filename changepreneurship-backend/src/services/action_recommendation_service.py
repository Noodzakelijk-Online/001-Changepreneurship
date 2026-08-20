"""
ActionRecommendationService — Sprint E6
========================================
Generates prioritised action recommendations from the current venture state.

Reads VentureStateSnapshot (cached) and assembles a ranked list of
concrete next steps. Each recommendation explains:
  - why_now          (the blocker or gap being addressed)
  - evidence_it_addresses (optional — which evidence gap)
  - expected_outcome  (what changes after this action)
  - estimated_effort  (LOW / MEDIUM / HIGH)
  - risk_level        (LOW / MEDIUM / HIGH)
  - requires_approval (bool)

Recommendations are ordered by priority (1 = most urgent).
Max 10 recommendations are returned.

Called by: GET /api/v1/actions/recommended
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


class ActionRecommendationService:

    MAX_RECOMMENDATIONS = 10

    def get_recommendations(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Returns a prioritised list of recommended actions for the user.
        Reads VentureStateSnapshot; falls back to a live compute if missing.
        """
        snapshot_data = self._load_snapshot(user_id)
        if not snapshot_data:
            return []

        recommendations: List[Dict[str, Any]] = []

        # ── Priority 1: Next required action from venture state ────────────────
        next_action = snapshot_data.get('next_required_action')
        if next_action and next_action.get('type') is not None:
            recommendations.append({
                'priority': 1,
                'type': 'REQUIRED_NEXT_STEP',
                'why_now': 'This is your most important next step based on your current venture state.',
                'action': next_action,
                'evidence_it_addresses': None,
                'expected_outcome': 'Advance your venture journey',
                'estimated_effort': 'MEDIUM',
                'risk_level': 'LOW',
                'requires_approval': False,
            })

        # ── Priority 2: Missing direct evidence (HARD_BLOCK) ──────────────────
        for gap in snapshot_data.get('missing_evidence', []):
            if gap.get('block_level') == 'HARD_BLOCK' and gap.get('direct_gap', 0) > 0:
                phase = gap.get('phase', '?')
                recommendations.append({
                    'priority': 2,
                    'type': 'ADD_DIRECT_EVIDENCE',
                    'why_now': (
                        f"Phase {phase} cannot be unlocked without direct customer evidence. "
                        "AI research alone does not count."
                    ),
                    'action': {
                        'type': 'ADD_DIRECT_EVIDENCE',
                        'phase': phase,
                        'message': gap.get('what_counts', 'Add a customer interview, survey, or payment signal'),
                        'url': '/evidence-ledger',
                    },
                    'evidence_it_addresses': gap.get('what_counts'),
                    'expected_outcome': f'Unlock Phase {phase + 1} gate',
                    'estimated_effort': 'HIGH',
                    'risk_level': 'MEDIUM',
                    'requires_approval': False,
                })

        # ── Priority 3: DRAFT deliverables that need approval ─────────────────
        for phase_key, deliv in snapshot_data.get('deliverables', {}).items():
            if deliv.get('exists') and deliv.get('status') == 'DRAFT':
                try:
                    phase_num = int(phase_key.split('_')[1])
                except (IndexError, ValueError):
                    continue
                recommendations.append({
                    'priority': 3,
                    'type': 'APPROVE_DELIVERABLE',
                    'why_now': (
                        f"Phase {phase_num} deliverable is in DRAFT. "
                        "Review and approve it to satisfy the next phase gate."
                    ),
                    'action': {
                        'type': 'APPROVE_DELIVERABLE',
                        'phase': phase_num,
                        'message': f'Review and approve Phase {phase_num} deliverable',
                        'url': '/venture-profile',
                    },
                    'evidence_it_addresses': None,
                    'expected_outcome': f'Phase {phase_num + 1} gate condition satisfied',
                    'estimated_effort': 'LOW',
                    'risk_level': 'LOW',
                    'requires_approval': True,
                })

        # ── Priority 4: Stale evidence that needs refreshing ──────────────────
        for stale in snapshot_data.get('stale_evidence', [])[:3]:
            recommendations.append({
                'priority': 4,
                'type': 'REFRESH_EVIDENCE',
                'why_now': f"Evidence '{stale.get('evidence_type', 'item')}' is stale. Re-validate to keep your venture state accurate.",
                'action': {
                    'type': 'REFRESH_EVIDENCE',
                    'message': f"Re-collect or re-validate: {stale.get('evidence_type', 'stale evidence')}",
                    'url': '/evidence-ledger',
                },
                'evidence_it_addresses': stale.get('evidence_type'),
                'expected_outcome': 'Fresh evidence improves confidence scores',
                'estimated_effort': 'MEDIUM',
                'risk_level': 'LOW',
                'requires_approval': False,
            })

        # ── Priority 5: Active blockers ────────────────────────────────────────
        for blocker in snapshot_data.get('blockers', [])[:2]:
            recommendations.append({
                'priority': 5,
                'type': 'RESOLVE_BLOCKER',
                'why_now': f"Active blocker: {blocker.get('dimension', 'unknown')} — {blocker.get('message', '')}",
                'action': {
                    'type': 'RESOLVE_BLOCKER',
                    'message': blocker.get('unlock_condition', 'Address this blocker to continue'),
                    'url': '/dashboard',
                },
                'evidence_it_addresses': None,
                'expected_outcome': blocker.get('unlock_condition', 'Blocker resolved'),
                'estimated_effort': 'HIGH',
                'risk_level': 'HIGH',
                'requires_approval': False,
            })

        # Sort by priority, deduplicate by type, cap at MAX
        seen_types: set = set()
        ordered = []
        for r in sorted(recommendations, key=lambda x: x['priority']):
            key = f"{r['type']}_{r['action'].get('phase', '')}"
            if key not in seen_types:
                seen_types.add(key)
                ordered.append(r)
            if len(ordered) >= self.MAX_RECOMMENDATIONS:
                break

        return ordered

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _load_snapshot(self, user_id: int) -> Dict[str, Any]:
        try:
            from src.models.ecosystem import VentureStateSnapshot
            snapshot = VentureStateSnapshot.query.filter_by(user_id=user_id).first()
            if snapshot and snapshot.snapshot_data:
                return snapshot.snapshot_data
            # No snapshot — compute fresh
            from src.services.venture_state_service import VentureStateService
            return VentureStateService().compute(user_id)
        except Exception as exc:
            logger.error(
                '[ActionRecommendation] _load_snapshot failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {}
