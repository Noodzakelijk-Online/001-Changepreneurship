from src.services.phase2_idea_service import Phase2IdeaService


def test_cvc_keeps_target_user_separate_from_observation_sentence():
    service = Phase2IdeaService()
    responses = {
        'idea_description': 'Independent shops lose time reconciling stock.',
        'target_user_description': 'Independent health clinics with one to five locations',
        'problem_description': 'Independent shops lose time reconciling stock across disconnected tools.',
        'value_prop': 'Reduce stock reconciliation time with a focused weekly workflow.',
        'first_use_case': 'Shop owners repeatedly discover stock problems after sales are missed.',
    }

    result = service.evaluate_idea_clarity(responses)
    assert result.can_generate_cvc

    service.generate_cvc_from_responses(responses, result)

    assert result.target_user_hypothesis == responses['target_user_description']
    assert result.problem_statement == responses['problem_description']
