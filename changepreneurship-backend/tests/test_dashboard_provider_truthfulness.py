from src.services import llm_client as llm_client_module
from src.services import llm_consensus as llm_consensus_module
from src.services.dashboard_service import DashboardDataGenerator


def _generator(monkeypatch):
    generator = DashboardDataGenerator(session=object())
    monkeypatch.setattr(
        generator,
        '_get_user_assessment_data',
        lambda _user_id: {'assessments': [{}]},
    )
    monkeypatch.setattr(
        generator,
        '_calculate_overall_score',
        lambda _data: 50,
    )
    monkeypatch.setattr(
        generator,
        '_calculate_data_completeness',
        lambda _data: 0.5,
    )
    monkeypatch.setattr(
        generator,
        '_generate_sub_element_data',
        lambda element, *_args: {'title': element['title']},
    )
    monkeypatch.setattr(
        generator,
        '_generate_ai_insights',
        lambda *_args: {
            'overall_assessment': 'Rule-based assessment',
            'key_insights': [
                {'type': 'recommendation', 'title': f'Rule {index}'}
                for index in range(4)
            ],
            'next_steps': ['Rule-based next step'],
            'governance': {'label': 'RULE_BASED', 'models': []},
        },
    )
    return generator


def test_legacy_dashboard_flags_cannot_dispatch_a_provider(monkeypatch):
    class ForbiddenClient:
        def __init__(self, **_kwargs):
            raise AssertionError(
                'the deterministic dashboard must not create an LLM client'
            )

    class ForbiddenConsensus:
        def __init__(self, **_kwargs):
            raise AssertionError(
                'the deterministic dashboard must not create LLM consensus'
            )

    monkeypatch.setenv('USE_LLM', 'true')
    monkeypatch.setenv('LLM_CONSENSUS', 'true')
    monkeypatch.setattr(llm_client_module, 'LLMClient', ForbiddenClient)
    monkeypatch.setattr(
        llm_consensus_module,
        'LLMConsensus',
        ForbiddenConsensus,
    )
    generator = _generator(monkeypatch)

    result = generator.generate_executive_summary('7')

    assert [item['title'] for item in result['ai_insights']['key_insights']] == [
        'Rule 0',
        'Rule 1',
        'Rule 2',
        'Rule 3',
    ]
    assert result['ai_insights']['governance'] == {
        'label': 'RULE_BASED',
        'models': [],
    }
    assert 'narrative' not in result['ai_insights']
    assert 'consensus' not in result['ai_insights']


def test_no_data_dashboard_never_runs_provider_infrastructure_test(
    monkeypatch,
):
    class ForbiddenClient:
        def __init__(self, **_kwargs):
            raise AssertionError('no-data fallback must not create an LLM client')

    monkeypatch.setenv('USE_LLM', 'true')
    monkeypatch.setenv('LLM_CONSENSUS', 'true')
    monkeypatch.setattr(llm_client_module, 'LLMClient', ForbiddenClient)

    result = DashboardDataGenerator(session=object())._generate_fallback_data(
        '7'
    )

    assert result['ai_insights']['governance'] == {
        'label': 'RULE_BASED',
        'models': [],
    }
    assert 'consensus' not in result['ai_insights']
