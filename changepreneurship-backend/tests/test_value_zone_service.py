"""
Unit tests for ValueZoneService and EvidenceAnalysisService.

Tests cover:
  - Phase 4 direct-evidence gate counts ALL DIRECT/BEHAVIORAL (not just phase=4 tagged)
  - DRAFT_COMPLETE alone does NOT produce ACTIVE_VALIDATED
  - T1: weak fit score blocks ACTIVE_VALIDATED even with direct evidence
  - T2: evidence_basis_details contains ALL evidence with can_validate flag;
        validating_evidence = DIRECT/BEHAVIORAL; informing_evidence = AI/DESK/INDIRECT
  - T3: missing level gives score 0 (not 50)
  - EvidenceAnalysisService.strength_distribution returns correct structure
"""
import pytest
from unittest.mock import MagicMock, patch, PropertyMock


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_ledger_entry(
    id=1, user_id=1, strength='DIRECT', evidence_type='customer_interview',
    phase=3, description='Test evidence', is_stale=False,
):
    e = MagicMock()
    e.id = id
    e.user_id = user_id
    e.strength = strength
    e.evidence_type = evidence_type
    e.phase = phase
    e.description = description
    e.is_stale = is_stale
    e.counts_for_direct_gate = (
        strength in {'DIRECT', 'BEHAVIORAL'} and not is_stale
    )
    e.evidence_status = (
        'STALE'
        if is_stale
        else {
            'DIRECT': 'VALIDATING',
            'BEHAVIORAL': 'VALIDATING',
            'INDIRECT': 'SUPPORTING',
            'DESK_RESEARCH': 'INFORMING',
            'AI_RESEARCH': 'INFORMING',
            'OPINION': 'WEAK',
            'BELIEF': 'WEAK',
        }.get(strength, 'WEAK')
    )
    return e


def _gate(status='VALIDATED_COMPLETE'):
    return {'status': status, 'locked': False, 'validation_missing': []}


def _make_venture(id=1, user_id=1, is_active=True, version=1,
                  idea_clarified='Test idea', target_user_hypothesis='SMB founders',
                  value_proposition='Save time', problem_statement='Problem X',
                  assumptions=None, confidence_score=70, invalidated_at=None):
    v = MagicMock()
    v.id = id
    v.user_id = user_id
    v.is_active = is_active
    v.version = version
    v.idea_clarified = idea_clarified
    v.idea_raw = idea_clarified
    v.target_user_hypothesis = target_user_hypothesis
    v.value_proposition = value_proposition
    v.problem_statement = problem_statement
    v.assumptions = assumptions or []
    v.confidence_score = confidence_score
    v.invalidated_at = invalidated_at
    return v


# ---------------------------------------------------------------------------
# EvidenceAnalysisService — strength_distribution structure
# ---------------------------------------------------------------------------

class TestStrengthDistributionStructure:
    def test_returns_nested_by_strength(self, app):
        from src.services.evidence_analysis_service import EvidenceAnalysisService

        with app.app_context():
            with patch('src.services.evidence_analysis_service.EvidenceLedgerEntry') as MockEntry:
                MockEntry.query.filter_by.return_value.all.return_value = []
                svc = EvidenceAnalysisService()
                dist = svc.strength_distribution(user_id=1)

        assert 'by_strength' in dist, "strength_distribution must have 'by_strength' key"
        assert 'direct_count' in dist, "strength_distribution must have 'direct_count' key"
        assert 'has_direct' in dist
        assert 'total' in dist
        assert isinstance(dist['by_strength'], dict)

    def test_direct_count_correct(self, app):
        from src.services.evidence_analysis_service import EvidenceAnalysisService

        entries = [
            _make_ledger_entry(id=1, strength='DIRECT', phase=3),
            _make_ledger_entry(id=2, strength='BEHAVIORAL', phase=3),
            _make_ledger_entry(id=3, strength='BELIEF', phase=3),
        ]

        with app.app_context():
            with patch('src.services.evidence_analysis_service.EvidenceLedgerEntry') as MockEntry:
                MockEntry.query.filter_by.return_value.all.return_value = entries
                svc = EvidenceAnalysisService()
                dist = svc.strength_distribution(user_id=1)

        assert dist['direct_count'] == 2
        assert dist['has_direct'] is True
        assert dist['by_strength']['DIRECT'] == 1
        assert dist['by_strength']['BEHAVIORAL'] == 1
        assert dist['by_strength']['BELIEF'] == 1

    def test_stale_direct_evidence_stays_visible_but_does_not_unlock(self, app):
        from src.services.evidence_analysis_service import EvidenceAnalysisService
        from src.services.venture_state_service import VentureStateService

        stale = _make_ledger_entry(strength='DIRECT', is_stale=True)
        stale.counts_for_direct_gate = False

        with app.app_context():
            with patch(
                'src.services.evidence_analysis_service.EvidenceLedgerEntry'
            ) as analysis_entry:
                analysis_entry.query.filter_by.return_value.all.return_value = [stale]
                dist = EvidenceAnalysisService().strength_distribution(user_id=1)
            with patch(
                'src.services.venture_state_service.EvidenceLedgerEntry'
            ) as state_entry:
                state_entry.query.filter_by.return_value.all.return_value = [stale]
                has_direct = VentureStateService()._has_direct_or_behavioral_evidence(1, 1)

        assert dist['by_strength']['DIRECT'] == 1
        assert dist['direct_count'] == 0
        assert dist['has_direct'] is False
        assert has_direct is False


# ---------------------------------------------------------------------------
# EvidenceAnalysisService — Phase 4 gap logic
# ---------------------------------------------------------------------------

class TestPhase4DirectCountGlobal:
    def test_phase4_counts_phase3_evidence(self, app):
        """Phase 4 gate must count DIRECT evidence tagged phase=3, not just phase=4."""
        from src.services.evidence_analysis_service import EvidenceAnalysisService

        with app.app_context():
            count = EvidenceAnalysisService()._direct_count_for_phase(
                user_id=1,
                phase_num=4,
                entries=[_make_ledger_entry(strength='DIRECT', phase=3)],
            )

        # Should find the phase=3 evidence (no phase filter for phase=4)
        assert count == 1, "Phase 4 direct count should find evidence from any phase"

    def test_phase3_uses_phase_specific_count(self, app):
        """Phase 3 gate still uses phase-specific evidence count."""
        from src.services.evidence_analysis_service import EvidenceAnalysisService

        with app.app_context():
            count = EvidenceAnalysisService()._direct_count_for_phase(
                user_id=1,
                phase_num=3,
                entries=[
                    _make_ledger_entry(id=1, strength='DIRECT', phase=3),
                    _make_ledger_entry(id=2, strength='BEHAVIORAL', phase=3),
                    _make_ledger_entry(id=3, strength='DIRECT', phase=4),
                ],
            )

        assert count == 2


# ---------------------------------------------------------------------------
# ValueZoneService — status derivation
# ---------------------------------------------------------------------------

def _make_state_with_gates(p1_status='VALIDATED_COMPLETE', p2_status='VALIDATED_COMPLETE',
                            p3_status='VALIDATED_COMPLETE', has_direct=True,
                            stale_evidence=None, blockers=None):
    return {
        'phase_gates': {
            'self_discovery': _gate(p1_status),
            'idea_discovery': _gate(p2_status),
            'market_research': _gate(p3_status),
            'business_pillars': _gate('IN_PROGRESS'),
            'product_concept_testing': _gate('NOT_STARTED'),
            'business_development': _gate('NOT_STARTED'),
            'business_prototype_testing': _gate('NOT_STARTED'),
        },
        'evidence_summary': {'has_direct_evidence': has_direct},
        'stale_evidence': stale_evidence or [],
        'blockers': blockers or [],
        'venture_id': 1,
        'computed_at': '2024-01-01T00:00:00',
    }


class TestValueZoneStatusDerivation:
    """
    Tests that ValueZoneService._build() derives statuses correctly.
    Uses deep mocking to avoid DB access.
    """

    def _run_build(self, app, state, venture, founder_profile=None, market_ctx=None,
                   evidence_items=None, phase7=None):
        from src.services.value_zone_service import ValueZoneService

        with app.app_context():
            # These are locally imported inside _build(), so patch the source modules
            with patch('src.services.venture_state_service.VentureStateService') as MockVSS, \
                 patch('src.models.venture_record.VentureRecord') as MockVR, \
                 patch('src.models.ecosystem.EvidenceLedgerEntry') as MockELE, \
                 patch('src.models.market_research.MarketContext') as MockMC, \
                 patch('src.models.founder_profile.FounderReadinessProfile') as MockFRP:

                MockVSS.return_value.get_or_compute.return_value = state

                # VentureRecord chain
                mock_vr_q = MagicMock()
                mock_vr_q.filter_by.return_value.order_by.return_value.first.return_value = venture
                MockVR.query = mock_vr_q

                # FounderReadinessProfile — set all level attributes to 0 (Healthy)
                fp = founder_profile or MagicMock(
                    skills_experience_score=70,
                    motivation_quality_score=70,
                    is_latest=True,
                    skills_experience_level=0,
                    time_capacity_level=0,
                    personal_stability_level=0,
                    financial_readiness_level=0,
                    motivation_quality_level=0,
                    founder_idea_fit_level=0,
                    idea_clarity_level=0,
                    founder_market_fit_level=0,
                )
                MockFRP.query.filter_by.return_value.first.return_value = fp

                # MarketContext
                mc = market_ctx or MagicMock(
                    target_segment='SMB', willingness_to_pay=True
                )
                MockMC.query.filter_by.return_value.first.return_value = mc

                # EvidenceLedgerEntry
                items = evidence_items or []
                MockELE.query.filter_by.return_value.all.return_value = items

                svc = ValueZoneService()
                if phase7 is not None:
                    with patch.object(svc, '_get_phase7_decision', return_value=phase7):
                        result = svc._build(user_id=1)
                else:
                    with patch.object(svc, '_get_phase7_decision', return_value=None):
                        result = svc._build(user_id=1)

        return result

    def test_active_validated_requires_p3_validated_complete(self, app):
        """ACTIVE_VALIDATED must not be reachable from DRAFT_COMPLETE Phase 3."""
        venture = _make_venture()
        direct_entry = _make_ledger_entry(id=1, strength='DIRECT', phase=3)

        # P3 is only DRAFT_COMPLETE → should cap at MAPPED_UNVALIDATED
        state = _make_state_with_gates(p3_status='DRAFT_COMPLETE', has_direct=True)
        result = self._run_build(app, state, venture, evidence_items=[direct_entry])

        assert result['status'] == 'MAPPED_UNVALIDATED', (
            f"DRAFT_COMPLETE P3 must not produce ACTIVE_VALIDATED; got {result['status']}"
        )

    def test_active_validated_with_full_validation(self, app):
        """ACTIVE_VALIDATED requires P3=VALIDATED_COMPLETE + has_direct."""
        venture = _make_venture()
        direct_entry = _make_ledger_entry(id=1, strength='DIRECT', phase=3)

        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=True)
        result = self._run_build(app, state, venture, evidence_items=[direct_entry])

        assert result['status'] == 'ACTIVE_VALIDATED', (
            f"P3=VALIDATED_COMPLETE + has_direct should produce ACTIVE_VALIDATED; got {result['status']}"
        )

    def test_mapped_unvalidated_without_direct(self, app):
        """No direct evidence + P3 complete → MAPPED_UNVALIDATED."""
        venture = _make_venture()
        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=False)
        result = self._run_build(app, state, venture, evidence_items=[])

        assert result['status'] == 'MAPPED_UNVALIDATED'

    def test_evidence_basis_contains_all_with_can_validate_flags(self, app):
        """T2: evidence_basis_details must contain ALL evidence with can_validate flags."""
        venture = _make_venture()
        items = [
            _make_ledger_entry(id=1, strength='DIRECT', phase=3),
            _make_ledger_entry(id=2, strength='BEHAVIORAL', phase=3),
            _make_ledger_entry(id=3, strength='BELIEF', phase=3),
            _make_ledger_entry(id=4, strength='AI_RESEARCH', phase=3),
        ]
        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=True)
        result = self._run_build(app, state, venture, evidence_items=items)

        basis = result.get('evidence_basis_details', [])
        assert len(basis) == 4, f"evidence_basis_details should contain ALL 4 items; got {len(basis)}"
        for item in basis:
            assert 'can_validate' in item, f"item {item.get('id')} missing can_validate field"

        # Only DIRECT/BEHAVIORAL have can_validate=True
        validating = [b for b in basis if b['can_validate']]
        assert len(validating) == 2, f"Only DIRECT+BEHAVIORAL can_validate=True; got {len(validating)}"
        assert all(b['strength'] in ('DIRECT', 'BEHAVIORAL') for b in validating)

    def test_validating_evidence_only_direct_behavioral(self, app):
        """T2: validating_evidence field must contain only DIRECT/BEHAVIORAL."""
        venture = _make_venture()
        items = [
            _make_ledger_entry(id=1, strength='DIRECT', phase=3),
            _make_ledger_entry(id=2, strength='BEHAVIORAL', phase=3),
            _make_ledger_entry(id=3, strength='BELIEF', phase=3),
            _make_ledger_entry(id=4, strength='AI_RESEARCH', phase=3),
        ]
        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=True)
        result = self._run_build(app, state, venture, evidence_items=items)

        assert 'validating_evidence' in result, "response must have validating_evidence"
        ve = result['validating_evidence']
        assert len(ve) == 2, f"validating_evidence must have only DIRECT+BEHAVIORAL; got {len(ve)}"
        assert {e['strength'] for e in ve} == {'DIRECT', 'BEHAVIORAL'}

    def test_stale_direct_evidence_is_not_validating(self, app):
        venture = _make_venture()
        stale_direct = _make_ledger_entry(
            id=1,
            strength='DIRECT',
            phase=3,
            is_stale=True,
        )
        state = _make_state_with_gates(
            p3_status='VALIDATED_COMPLETE',
            has_direct=False,
            stale_evidence=[{'id': stale_direct.id}],
        )

        result = self._run_build(
            app,
            state,
            venture,
            evidence_items=[stale_direct],
        )

        assert result['evidence_basis_details'][0]['stale'] is True
        assert result['evidence_basis_details'][0]['can_validate'] is False
        assert result['validating_evidence'] == []

    def test_informing_evidence_contains_ai_research(self, app):
        """T2: informing_evidence must contain AI_RESEARCH items."""
        venture = _make_venture()
        items = [
            _make_ledger_entry(id=1, strength='DIRECT', phase=3),
            _make_ledger_entry(id=2, strength='AI_RESEARCH', phase=3),
            _make_ledger_entry(id=3, strength='DESK_RESEARCH', phase=3),
        ]
        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=True)
        result = self._run_build(app, state, venture, evidence_items=items)

        assert 'informing_evidence' in result, "response must have informing_evidence"
        ie = result['informing_evidence']
        assert len(ie) == 2, f"informing_evidence must have AI_RESEARCH + DESK_RESEARCH; got {len(ie)}"
        assert all(e['strength'] in ('AI_RESEARCH', 'DESK_RESEARCH') for e in ie)
        # AI_RESEARCH must NOT be in validating_evidence
        ve = result.get('validating_evidence', [])
        assert not any(e['strength'] == 'AI_RESEARCH' for e in ve), \
            "AI_RESEARCH must not appear in validating_evidence"

    def test_evidence_basis_details_in_response(self, app):
        """evidence_basis_details, validating_evidence, informing_evidence all present in response."""
        venture = _make_venture()
        state = _make_state_with_gates()
        result = self._run_build(app, state, venture)

        assert 'evidence_basis_details' in result
        assert isinstance(result['evidence_basis_details'], list)
        assert 'validating_evidence' in result
        assert isinstance(result['validating_evidence'], list)
        assert 'informing_evidence' in result
        assert isinstance(result['informing_evidence'], list)

    def test_conflicted_when_phase7_stop(self, app):
        """Phase 7 STOP → CONFLICTED regardless of other gates."""
        venture = _make_venture()
        direct_entry = _make_ledger_entry(id=1, strength='DIRECT', phase=3)
        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=True)
        result = self._run_build(app, state, venture, evidence_items=[direct_entry], phase7='STOP')

        assert result['status'] == 'CONFLICTED'

    def test_not_mapped_when_p1_p2_missing(self, app):
        """No P1 and no P2 → NOT_MAPPED."""
        venture = _make_venture(target_user_hypothesis=None)
        state = _make_state_with_gates(p1_status='NOT_STARTED', p2_status='NOT_STARTED',
                                       p3_status='NOT_STARTED', has_direct=False)
        result = self._run_build(app, state, venture)

        assert result['status'] == 'NOT_MAPPED'

    def test_weak_market_fit_blocks_active_validated(self, app):
        """T1: direct evidence exists but founder-market fit is weak → MAPPED_UNVALIDATED."""
        venture = _make_venture()
        direct_entry = _make_ledger_entry(id=1, strength='DIRECT', phase=3)

        # founder_market_fit_level=4 → _level_to_score(4) = max(0, 100-80) = 20 < 60
        weak_profile = MagicMock(
            skills_experience_score=70,
            motivation_quality_score=70,
            is_latest=True,
            skills_experience_level=0,
            time_capacity_level=0,
            personal_stability_level=0,
            financial_readiness_level=0,
            motivation_quality_level=0,
            founder_idea_fit_level=0,
            idea_clarity_level=0,
            founder_market_fit_level=4,  # HardBlock level → score=20
        )
        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=True)
        result = self._run_build(
            app, state, venture,
            founder_profile=weak_profile,
            evidence_items=[direct_entry],
        )

        assert result['status'] == 'MAPPED_UNVALIDATED', (
            f"Weak market fit must not produce ACTIVE_VALIDATED; got {result['status']}"
        )
        # The reason must be surfaced in fit_summary.blocks_active_validated
        blocks = result.get('fit_summary', {}).get('blocks_active_validated', [])
        assert any('market fit' in b.lower() for b in blocks), \
            f"fit_summary.blocks_active_validated must explain market fit gap; got {blocks}"

    def test_weak_idea_fit_blocks_active_validated(self, app):
        """T1: direct evidence exists but founder-idea fit is weak → MAPPED_UNVALIDATED."""
        venture = _make_venture()
        direct_entry = _make_ledger_entry(id=1, strength='DIRECT', phase=3)

        weak_profile = MagicMock(
            skills_experience_score=70,
            motivation_quality_score=70,
            is_latest=True,
            skills_experience_level=0,
            time_capacity_level=0,
            personal_stability_level=0,
            financial_readiness_level=0,
            motivation_quality_level=0,
            founder_idea_fit_level=4,   # weak → score=20
            idea_clarity_level=4,       # weak → score=20
            founder_market_fit_level=0, # strong
        )
        state = _make_state_with_gates(p3_status='VALIDATED_COMPLETE', has_direct=True)
        result = self._run_build(
            app, state, venture,
            founder_profile=weak_profile,
            evidence_items=[direct_entry],
        )

        assert result['status'] == 'MAPPED_UNVALIDATED', (
            f"Weak idea fit must not produce ACTIVE_VALIDATED; got {result['status']}"
        )

    def test_missing_level_gives_zero_not_fifty(self, app):
        """T3: _level_to_score(None) must return 0, not 50."""
        from src.services.value_zone_service import _level_to_score
        assert _level_to_score(None) == 0, "_level_to_score(None) must return 0 (T3 fix)"
        assert _level_to_score(0) == 100
        assert _level_to_score(5) == 0
        assert _level_to_score(3) == 40

    def test_stale_evidence_gives_stale_status(self, app):
        """T8: stale evidence + all other conditions met → STALE status."""
        venture = _make_venture()
        direct_entry = _make_ledger_entry(id=1, strength='DIRECT', phase=3)

        state = _make_state_with_gates(
            p3_status='VALIDATED_COMPLETE',
            has_direct=True,
            stale_evidence=[{'id': 1}],  # entry id=1 is stale
        )
        result = self._run_build(app, state, venture, evidence_items=[direct_entry])

        # STALE takes priority over fit score check
        assert result['status'] == 'STALE', (
            f"Stale evidence must produce STALE status; got {result['status']}"
        )


# ---------------------------------------------------------------------------
# MindMapService — recent_changes
# ---------------------------------------------------------------------------

class TestMindMapRecentChanges:
    def test_stale_evidence_produces_warning(self, app):
        from src.services.mind_map_service import MindMapService

        stale_entry = _make_ledger_entry(id=99, strength='DIRECT', phase=3)
        svc = MindMapService()
        changes = svc._build_recent_changes(
            evidence_items=[stale_entry],
            stale_ids={99},
            blueprint=None,
            venture=None,
        )

        assert len(changes) == 1
        assert changes[0]['type'] == 'STALE_EVIDENCE'
        assert changes[0]['severity'] == 'WARNING'
        assert changes[0]['affected_node'] == 'market_verdict'

    def test_no_changes_when_clean(self, app):
        from src.services.mind_map_service import MindMapService

        entries = [_make_ledger_entry(id=1, strength='DIRECT', phase=3)]
        svc = MindMapService()
        changes = svc._build_recent_changes(
            evidence_items=entries,
            stale_ids=set(),
            blueprint=None,
            venture=None,
        )

        assert changes == []

    def test_invalidated_blueprint_produces_warning(self, app):
        from src.services.mind_map_service import MindMapService

        blueprint = MagicMock()
        blueprint.invalidated_at = '2024-01-15'

        svc = MindMapService()
        changes = svc._build_recent_changes(
            evidence_items=[],
            stale_ids=set(),
            blueprint=blueprint,
            venture=None,
        )

        assert any(c['type'] == 'BLUEPRINT_INVALIDATED' for c in changes)

    def test_max_five_changes_returned(self, app):
        from src.services.mind_map_service import MindMapService

        # Create scenario that could generate all three change types
        stale_entries = [_make_ledger_entry(id=i, strength='DIRECT') for i in range(3)]
        stale_ids = {e.id for e in stale_entries}

        blueprint = MagicMock()
        blueprint.invalidated_at = '2024-01-10'

        venture = MagicMock()
        venture.invalidated_at = '2024-01-12'

        svc = MindMapService()
        changes = svc._build_recent_changes(
            evidence_items=stale_entries,
            stale_ids=stale_ids,
            blueprint=blueprint,
            venture=venture,
        )

        assert len(changes) <= 5
