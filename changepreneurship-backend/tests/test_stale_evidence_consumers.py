from types import SimpleNamespace
from unittest.mock import patch


def _evidence(
    *,
    evidence_id=1,
    strength='DIRECT',
    stale=False,
    description='Customer described the problem',
):
    counts_for_direct_gate = strength in {'DIRECT', 'BEHAVIORAL'} and not stale
    status_by_strength = {
        'DIRECT': 'VALIDATING',
        'BEHAVIORAL': 'VALIDATING',
        'INDIRECT': 'SUPPORTING',
        'DESK_RESEARCH': 'INFORMING',
        'AI_RESEARCH': 'INFORMING',
        'OPINION': 'WEAK',
        'BELIEF': 'WEAK',
    }
    return SimpleNamespace(
        id=evidence_id,
        user_id=1,
        venture_id=1,
        phase=3,
        strength=strength,
        evidence_type='customer_interview',
        description=description,
        is_stale=stale,
        counts_for_direct_gate=counts_for_direct_gate,
        evidence_status='STALE' if stale else status_by_strength[strength],
        source_action_id=None,
    )


def test_phase3_gate_does_not_count_stale_evidence(app):
    from src.services.phase_gate_evaluator import PhaseGateEvaluator

    stale_evidence = [
        _evidence(evidence_id=1, strength='DIRECT', stale=True),
        _evidence(evidence_id=2, strength='BEHAVIORAL', stale=True),
    ]

    with app.app_context(), \
         patch('src.models.market_research.MarketContext') as market_context, \
         patch('src.models.market_research.CompetitorEntry') as competitor_entry, \
         patch('src.models.ecosystem.EvidenceLedgerEntry') as evidence_entry:
        market_context.query.filter_by.return_value.first.return_value = SimpleNamespace(
            target_segment='Independent retailers'
        )
        competitor_entry.query.filter_by.return_value.count.return_value = 1
        evidence_entry.query.filter_by.return_value.all.return_value = stale_evidence

        verdict = PhaseGateEvaluator()._gate_phase3_market(1, 1)

    assert verdict['validated'] is False
    assert any('you have 0' in item for item in verdict['validation_missing'])
    assert any('DIRECT or BEHAVIORAL' in item for item in verdict['validation_missing'])


def test_phase3_report_excludes_stale_evidence_from_readiness_and_assumptions(app):
    from src.services.phase3_market_service import Phase3MarketService

    venture = SimpleNamespace(
        id=1,
        venture_type='FORPROFIT',
        assumptions=[{'text': 'Customers need urgent reports'}],
    )
    stale_evidence = [
        _evidence(
            evidence_id=1,
            strength='DIRECT',
            stale=True,
            description='Customers need urgent reports every week',
        ),
        _evidence(evidence_id=2, strength='BEHAVIORAL', stale=True),
    ]

    with app.app_context():
        report = Phase3MarketService().generate_market_validity_report(
            venture_record=venture,
            evidence_items=stale_evidence,
            competitors=[{'name': 'Alternative'}],
            market_data={
                'pain_intensity': 'CRITICAL',
                'willingness_to_pay': True,
                'target_segment': 'Independent retailers',
            },
        )

    assert report['evidence_score']['score'] == 0
    assert report['evidence_score']['evidence_count'] == 0
    assert report['evidence_score']['has_direct'] is False
    assert report['evidence_score']['has_behavioral'] is False
    assert report['assumption_evaluation']['results'][0]['status'] == 'UNTESTED'
    assert report['ready_for_business_pillars'] is False


def test_value_zone_market_demand_ignores_stale_evidence(app):
    from src.services.value_zone_service import ValueZoneService

    stale_evidence = [
        _evidence(evidence_id=1, strength='DIRECT', stale=True),
        _evidence(evidence_id=2, strength='BEHAVIORAL', stale=True),
    ]
    phase_gates = {
        'market_research': {
            'status': 'VALIDATED_COMPLETE',
            'validation_missing': [],
        }
    }
    market_context = SimpleNamespace(
        target_segment='Independent retailers',
        willingness_to_pay=True,
    )

    with app.app_context():
        service = ValueZoneService()
        dimension = service._dim_market_demand(
            stale_evidence,
            {},
            market_context,
            phase_gates,
        )
        enriched = service._enrich_dimensions_with_radar(
            [dimension],
            stale_evidence,
            [],
            phase_gates,
            'MAPPED_UNVALIDATED',
        )[0]

    assert dimension['status'] == 'UNVALIDATED'
    assert dimension['score'] == 15
    assert dimension['evidence_basis'] == []
    assert dimension['why'].startswith('0 fresh evidence item(s)')
    assert enriched['evidence_basis'] == []
    assert any(
        'without DIRECT or BEHAVIORAL evidence' in claim
        for claim in enriched['what_not_to_claim_yet']
    )


def test_venture_cockpit_does_not_count_stale_direct_as_validated(app):
    from src.services.venture_cockpit_service import VentureCockpitService

    state = {
        'current_phase_id': 'market_research',
        'current_phase': 3,
        'venture_mode': 'CONTINUE',
        'phase_gates': {},
        'blockers': [],
        'deliverables': {},
        'next_required_action': {'id': 'refresh-evidence', 'title': 'Refresh evidence'},
        'venture_id': 1,
        'validated_complete_phases': [],
        'draft_complete_phases': [3],
        'not_ready_for': [],
    }
    stale_direct = _evidence(stale=True)

    with app.app_context(), \
         patch('src.services.venture_state_service.VentureStateService') as venture_state, \
         patch('src.models.ecosystem.EvidenceLedgerEntry') as evidence_entry:
        venture_state.return_value.get_or_compute.return_value = state
        evidence_entry.query.filter_by.return_value.all.return_value = [stale_direct]

        cockpit = VentureCockpitService().build(1)

    assert cockpit['evidence_quality']['total'] == 1
    assert cockpit['evidence_quality']['validated_count'] == 0
    assert cockpit['evidence_quality']['stale_count'] == 1
    assert cockpit['evidence_quality']['strength_breakdown'] == {'DIRECT': 1}


def test_venture_state_routes_back_to_earliest_phase_when_evidence_gate_regresses():
    """A regressed upstream core gate becomes current; later phases stay locked."""
    from src.services.venture_state_service import PHASE_IDS, VentureStateService

    statuses = [
        'VALIDATED_COMPLETE',
        'VALIDATED_COMPLETE',
        'DRAFT_COMPLETE',  # Phase 3 lost required fresh/direct evidence.
        'BLOCKED',
        'BLOCKED',
        'BLOCKED',
        'BLOCKED',
    ]
    gates = {
        phase_id: {'order': order, 'status': status}
        for order, (phase_id, status) in enumerate(zip(PHASE_IDS, statuses), start=1)
    }

    current_phase, current_phase_id = VentureStateService()._determine_current_phase(gates)

    assert current_phase == 3
    assert current_phase_id == 'market_research'
    assert len(PHASE_IDS) == 7  # Post-journey operations are not a core phase.


def test_mind_map_stale_direct_evidence_emits_no_validation_claims(app):
    from src.services.mind_map_service import MindMapService

    stale_direct = _evidence(stale=True)
    venture = SimpleNamespace(
        id=1,
        user_id=1,
        idea_clarified='Inventory assistant',
        idea_raw='Inventory assistant',
        problem_statement='Manual stock checks waste time',
        target_user_hypothesis='Independent retailers',
        value_proposition='Faster stock decisions',
        confidence_score=70,
        assumptions=[],
        invalidated_at=None,
    )
    state = {
        'phase_gates': {
            'self_discovery': {'status': 'VALIDATED_COMPLETE'},
            'idea_discovery': {'status': 'VALIDATED_COMPLETE'},
            'market_research': {
                'status': 'DRAFT_COMPLETE',
                'validation_missing': ['Refresh direct evidence'],
            },
            'business_pillars': {
                'status': 'BLOCKED',
                'locked': True,
                'validation_missing': [],
            },
        },
        'blockers': [],
        'evidence_summary': {'has_direct_evidence': False},
        'venture_id': 1,
        'computed_at': '2026-08-01T00:00:00',
        'next_required_action': {},
    }

    with app.app_context(), \
         patch('src.services.venture_state_service.VentureStateService') as venture_state, \
         patch('src.models.venture_record.VentureRecord') as venture_record, \
         patch('src.models.ecosystem.EvidenceLedgerEntry') as evidence_entry, \
         patch('src.models.ecosystem.PhaseInvalidationLog') as invalidation_log, \
         patch('src.models.market_research.MarketContext') as market_context, \
         patch('src.models.market_research.CompetitorEntry') as competitor_entry, \
         patch('src.models.market_research.MarketValidityReport') as market_report, \
         patch('src.models.founder_profile.FounderReadinessProfile') as founder_profile, \
         patch('src.models.business_pillars.BusinessPillarsBlueprint') as blueprint, \
         patch('src.models.user_action.UserAction') as user_action:
        venture_state.return_value.get_or_compute.return_value = state
        venture_record.query.filter_by.return_value.order_by.return_value.first.return_value = venture
        founder_profile.query.filter_by.return_value.first.return_value = None
        market_context.query.filter_by.return_value.first.return_value = SimpleNamespace(
            target_segment='Independent retailers'
        )

        evidence_query = evidence_entry.query.filter_by.return_value
        evidence_query.count.return_value = 1
        evidence_query.order_by.return_value.limit.return_value.all.return_value = [stale_direct]

        competitor_query = competitor_entry.query.filter_by.return_value
        competitor_query.count.return_value = 0
        competitor_query.limit.return_value.all.return_value = []
        blueprint.query.filter_by.return_value.order_by.return_value.first.return_value = None
        market_report.query.filter_by.return_value.first.return_value = None
        invalidation_log.query.filter_by.return_value.order_by.return_value.limit.return_value.all.return_value = []
        user_action.query.filter_by.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
        user_action.query.filter_by.return_value.limit.return_value.all.return_value = []

        graph = MindMapService()._build(1)

    nodes = {node['id']: node for node in graph['nodes']}
    assert nodes['target_customer']['status'] == 'ASSUMED'
    assert nodes['target_customer']['evidence_ids'] == []
    assert nodes['evidence_1']['status'] == 'STALE'
    assert nodes['evidence_1']['stale'] is True

    stale_claim_edges = [
        edge for edge in graph['edges']
        if edge['type'] in {'VALIDATED_BY', 'SUPPORTS', 'REFRESHES'}
        and ('evidence_1' in edge['from'] or 'evidence_1' in edge['to'])
    ]
    assert stale_claim_edges == []
    assert any(
        edge['type'] == 'STALES' and edge['from'] == 'evidence_1'
        for edge in graph['edges']
    )
