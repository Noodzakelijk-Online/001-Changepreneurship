from src.services import llm_consensus as consensus_module
from src.services.llm_consensus import LLMConsensus


def _install_clients(monkeypatch, responses, peer_responses=None):
    peer_responses = peer_responses or {}

    class FakeClient:
        def __init__(self, provider, model):
            self.provider = provider
            self.model = model

        def generate(self, *, prompt, system):
            outcome = (
                peer_responses.get(self.provider)
                if prompt.startswith('Minority claim detected:')
                else responses.get(self.provider)
            )
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

    monkeypatch.setattr(consensus_module, 'LLMClient', FakeClient)


def _configs():
    return [
        {'provider': 'first', 'model': 'model-a'},
        {'provider': 'second', 'model': 'model-b'},
    ]


def test_consensus_records_only_the_provider_that_returned_content(monkeypatch):
    _install_clients(
        monkeypatch,
        {
            'first': RuntimeError('provider unavailable'),
            'second': '- Actual provider insight with useful detail',
        },
    )

    result = LLMConsensus(_configs()).run('prompt')

    assert result['raw'] == [{
        'provider': 'second',
        'model': 'model-b',
        'text': '- Actual provider insight with useful detail',
    }]


def test_empty_whitespace_and_non_string_provider_results_are_omitted(
    monkeypatch,
):
    for invalid in ('', ' \n ', {'not': 'text'}):
        _install_clients(
            monkeypatch,
            {'first': invalid, 'second': None},
        )

        result = LLMConsensus(_configs()).run('prompt')

        assert result == {
            'majority': [],
            'minority_reviews': [],
            'raw': [],
        }


def test_empty_peer_reviews_do_not_promote_unverified_claim(monkeypatch):
    _install_clients(
        monkeypatch,
        {
            'first': '- First unique claim with enough detail',
            'second': '- Second unique claim with enough detail',
        },
        peer_responses={'first': '  ', 'second': ''},
    )

    result = LLMConsensus(_configs()).run('prompt')

    assert len(result['minority_reviews']) == 2
    assert all(
        review['label'] == 'hallucination'
        and review['confirmations'] == 0
        and review['rejections'] == 0
        and review['details'] == []
        for review in result['minority_reviews']
    )


def test_single_response_never_becomes_zero_zero_niche_insight(monkeypatch):
    _install_clients(
        monkeypatch,
        {
            'first': '- A lone claim with no independent confirmation',
            'second': RuntimeError('provider unavailable'),
        },
    )

    result = LLMConsensus(_configs()).run('prompt')

    assert result['minority_reviews'][0]['label'] == 'hallucination'
    assert result['minority_reviews'][0]['confirmations'] == 0
    assert result['minority_reviews'][0]['rejections'] == 0
