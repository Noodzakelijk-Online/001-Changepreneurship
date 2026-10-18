"""CEO founder profile coverage and explicit-selection safeguards."""

from src.services.founder_operating_matrix_service import (
    OVERLAY_DEFINITIONS,
    FounderOperatingMatrixService,
    _explicit_profile_overlays,
    _overlay_explanation,
)


CEO_NAMED_PROFILES = {
    'first_time_founder', 'repeat_founder', 'failed_restart_founder',
    'side_hustle_founder', 'full_time_founder', 'necessity_entrepreneur',
    'opportunity_entrepreneur', 'domain_expert_founder', 'technical_founder',
    'nontechnical_founder', 'commercial_founder', 'operations_founder',
    'creative_founder', 'impact_founder', 'academic_deep_tech_founder',
    'accidental_entrepreneur', 'solo_operator', 'team_founder',
    'corporate_transition_founder', 'low_resource_founder',
    'overachiever_founder', 'cautious_over_analytical_founder',
    'overconfident_under_validated', 'returning_founder', 'portfolio_founder',
    'nonstandard_working_style_founder', 'immigrant_cross_cultural_founder',
    'socially_isolated_founder', 'regulated_sector_founder', 'unknown_hybrid',
}

NEW_PROFILE_SELECTIONS = {
    'repeat_founder', 'full_time_founder', 'necessity_entrepreneur',
    'opportunity_entrepreneur', 'domain_expert_founder', 'technical_founder',
    'commercial_founder', 'operations_founder', 'creative_founder',
    'impact_founder', 'academic_deep_tech_founder', 'accidental_entrepreneur',
    'solo_operator', 'team_founder', 'overachiever_founder',
    'cautious_over_analytical_founder', 'portfolio_founder',
    'nonstandard_working_style_founder', 'immigrant_cross_cultural_founder',
    'socially_isolated_founder',
}


def test_catalog_covers_all_30_ceo_founder_profiles_with_explanation_contract():
    assert set(OVERLAY_DEFINITIONS) == CEO_NAMED_PROFILES
    for key, definition in OVERLAY_DEFINITIONS.items():
        explanation = _overlay_explanation(key, definition)
        assert explanation['status_label'] == ('Unclassified' if key == 'unknown_hybrid' else 'Active')
        assert all(explanation[field] for field in (
            'status_label', 'meaning', 'impact_on_route', 'recommended_action', 'evidence_basis'
        )), key


def test_each_new_profile_is_resolved_only_from_explicit_structured_selection():
    for key in NEW_PROFILE_SELECTIONS:
        assert _explicit_profile_overlays({'founder_type': key}) == [key]
        assert _explicit_profile_overlays({'founder_types': [key]}) == [key]


def test_unselected_personal_profiles_are_not_guessed_from_free_text():
    assert _explicit_profile_overlays({
        'q_problem': 'I am a technical founder and work full time',
        'q_who': 'I am an immigrant and solo operator',
    }) == []


def test_matrix_applies_explicit_profile_and_explains_its_record_basis(monkeypatch):
    service = FounderOperatingMatrixService()
    monkeypatch.setattr(service, '_get_intake', lambda _user_id: {
        'starting_point': 'clear_idea',
        'raw_intake': {'founder_types': ['technical_founder', 'team_founder']},
        'existing_evidence': '',
    })
    monkeypatch.setattr(service, '_get_user_type', lambda _user_id: None)
    monkeypatch.setattr(service, '_get_evidence_info', lambda _user_id: {'total_count': 0, 'runway_flag': False})
    monkeypatch.setattr(service, '_get_phase1_scores', lambda _user_id: {'average_score': None})
    monkeypatch.setattr(service, '_get_phase1_matrix', lambda _user_id: {'dimensions': {}})

    result = service._compute(1)

    assert result['all_overlays'][:2] == ['technical_founder', 'team_founder']
    assert 'explicit founder profile selection=technical_founder' in result['evidence_used']
    assert result['overlay_details']['technical_founder']['meaning']
    assert result['overlay_details']['team_founder']['recommended_action']


def test_missing_history_does_not_mislabel_a_founder_as_first_time(monkeypatch):
    service = FounderOperatingMatrixService()
    monkeypatch.setattr(service, '_get_intake', lambda _user_id: {
        'starting_point': 'clear_idea', 'raw_intake': {}, 'existing_evidence': '',
    })
    monkeypatch.setattr(service, '_get_user_type', lambda _user_id: None)
    monkeypatch.setattr(service, '_get_evidence_info', lambda _user_id: {'total_count': 0, 'runway_flag': False})
    monkeypatch.setattr(service, '_get_phase1_scores', lambda _user_id: {'average_score': None})
    monkeypatch.setattr(service, '_get_phase1_matrix', lambda _user_id: {'dimensions': {}})

    result = service._compute(1)

    assert result['primary_overlay'] == 'unknown_hybrid'
    assert result['all_overlays'] == ['unknown_hybrid']
    assert result['confidence'] == 'LOW'
    assert result['overlay_details']['unknown_hybrid']['status_label'] == 'Unclassified'
