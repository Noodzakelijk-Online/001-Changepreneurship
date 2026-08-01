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


def test_all_provider_failures_preserve_complete_rule_based_dashboard(
    monkeypatch,
):
    class EmptyClient:
        provider = 'configured'
        model = 'configured-model'

        def generate(self, **_kwargs):
            return ' \n '

    class EmptyConsensus:
        def __init__(self, **_kwargs):
            pass

        def run(self, **_kwargs):
            return {'majority': [], 'minority_reviews': [], 'raw': []}

    monkeypatch.setenv('USE_LLM', 'true')
    monkeypatch.setenv('LLM_CONSENSUS', 'true')
    monkeypatch.setattr(llm_client_module, 'LLMClient', EmptyClient)
    monkeypatch.setattr(llm_consensus_module, 'LLMConsensus', EmptyConsensus)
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


def test_partial_consensus_lists_only_actual_responders(monkeypatch):
    class EmptyClient:
        provider = 'configured'
        model = 'configured-model'

        def generate(self, **_kwargs):
            return ''

    class PartialConsensus:
        def __init__(self, **_kwargs):
            pass

        def run(self, **_kwargs):
            return {
                'majority': ['[STRENGTH] Actual provider finding'],
                'minority_reviews': [],
                'raw': [{
                    'provider': 'actual-provider',
                    'model': 'actual-model',
                    'text': '[STRENGTH] Actual provider finding',
                }],
            }

    monkeypatch.setenv('USE_LLM', 'true')
    monkeypatch.setenv('LLM_CONSENSUS', 'true')
    monkeypatch.setattr(llm_client_module, 'LLMClient', EmptyClient)
    monkeypatch.setattr(
        llm_consensus_module,
        'LLMConsensus',
        PartialConsensus,
    )
    generator = _generator(monkeypatch)

    result = generator.generate_executive_summary('7')

    assert result['ai_insights']['consensus']['models'] == [{
        'provider': 'actual-provider',
        'model': 'actual-model',
    }]
    assert result['ai_insights']['key_insights'][0] == {
        'type': 'strength',
        'title': 'Strength Identified',
        'description': 'Actual provider finding',
        'source': 'llm_consensus',
    }
    assert result['ai_insights']['governance']['label'] == (
        'AI_INTERPRETATION'
    )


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
