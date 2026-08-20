"""
AI Consensus Service - Multi-LLM Analysis for Business Insights

Sprint 4 consolidation: this used to make its own raw `requests` calls with a
separate, mismatched set of env vars (GOOGLE_API_KEY instead of GEMINI_API_KEY,
a hardcoded deprecated `gemini-pro` model, a hardcoded `llama3-8b-8192` instead
of the rest of the app's LLM_MODEL, and an unused/never-configured HuggingFace
path). It now goes through the same LLMClient every other AI feature uses, so
there is exactly one HTTP/retry/audit/cache implementation and one set of env
var names in this codebase.
"""
import logging
from typing import Dict, List, Optional

from src.services.llm_client import LLMClient

logger = logging.getLogger(__name__)

# Providers LLMClient actually supports that are relevant to a "consensus of
# independent opinions" — mirrors llm_consensus.py's provider set.
_CONSENSUS_PROVIDERS = [
    ('groq', 'GROQ_API_KEY', 'Groq Llama'),
    ('gemini', 'GEMINI_API_KEY', 'Google Gemini'),
    ('mistral', 'MISTRAL_API_KEY', 'Mistral'),
]


class AIConsensusService:
    """Service for generating consensus business insights from multiple LLMs."""

    def __init__(self):
        import os
        # Only providers with a configured key are queried.
        self._available = [
            (provider, label) for provider, key_env, label in _CONSENSUS_PROVIDERS
            if os.getenv(key_env)
        ]

    def generate_consensus(self, user_responses: Dict, phase_data: Dict, user_id: int = 0) -> Dict:
        """
        Generate consensus insights from multiple LLMs.

        P5-1: Canonical venture context is injected into every LLM prompt via
        AIContextBuilder. AI output is wrapped with a governance envelope to prevent
        AI from claiming phase validation, blocker removal, or evidence creation.

        Args:
            user_responses: User's assessment responses across all phases
            phase_data:     Metadata about completed assessment phases
            user_id:        Authenticated user id (required for venture context injection)

        Returns:
            Dict with consensus insights, llm_responses, governance label
        """
        venture_context_str = ''
        governance_meta = {}
        try:
            from src.services.ai_context_builder import ai_context_builder
            venture_ctx = ai_context_builder.build_venture_context(user_id)
            venture_context_str = ai_context_builder.format_context_for_prompt(venture_ctx)
            governance_meta = {
                'label': 'AI_INTERPRETATION',
                'source_version': venture_ctx.get('source_version'),
                'evidence_count': venture_ctx.get('evidence', {}).get('total', 0),
                'blockers_remain': bool(venture_ctx.get('venture_state', {}).get('blockers')),
                'cannot_override': venture_ctx.get('governance', {}).get('cannot_override', []),
            }
        except Exception as exc:
            logger.warning(
                '[AIConsensus] venture context injection failed (error_type=%s)',
                type(exc).__name__,
            )

        business_summary = self._prepare_business_summary(user_responses, phase_data)
        if venture_context_str:
            business_summary = venture_context_str + '\n\n' + business_summary

        has_real_data = bool((business_summary or '').strip())

        llm_responses: List[Dict[str, str]] = []
        if has_real_data:
            prompt = f"Analyze this business plan and provide 3 key insights:\n\n{business_summary}"
            for provider, label in self._available:
                text = self._query(provider, prompt)
                if isinstance(text, str) and text.strip():
                    llm_responses.append({
                        'model': label,
                        'response': text.strip(),
                    })

        if llm_responses:
            consensus = self._extract_consensus(llm_responses)
        else:
            # CEO §7.2 "never fabricate facts": no data or no reachable provider
            # must produce an honest "not enough data" result, never invented
            # insights dressed up as if they came from real analysis.
            consensus = self._insufficient_data_result(has_real_data)

        governance = governance_meta if governance_meta else {}
        governance['label'] = 'AI_INTERPRETATION' if llm_responses else 'RULE_BASED'

        return {
            'success': True,
            'consensus': consensus,
            'llm_responses': llm_responses,
            'business_summary': business_summary,
            'governance': governance,
        }

    def _query(self, provider: str, prompt: str) -> Optional[str]:
        try:
            client = LLMClient(provider=provider)
            text = client.generate(prompt=prompt, system='You are a business analyst.')
            return text.strip() if isinstance(text, str) and text.strip() else None
        except Exception as exc:
            logger.warning(
                '[AIConsensus] provider %s failed (error_type=%s)',
                provider,
                type(exc).__name__,
            )
            return None

    def _prepare_business_summary(self, responses: Dict, phases: Dict) -> str:
        """Prepare structured business summary from user responses"""
        summary_parts = []
        for phase_id, phase_responses in (responses or {}).items():
            phase_name = phase_id.replace('_', ' ').title()
            summary_parts.append(f"\n## {phase_name}")
            for response in phase_responses[:5]:  # Top 5 responses per phase
                question_id = response.get('question_id', 'unknown')
                value = response.get('response_value', '')
                if value and len(str(value)) > 10:
                    summary_parts.append(f"- {question_id}: {value[:200]}")
        return "\n".join(summary_parts)

    def _extract_consensus(self, llm_responses: List[Dict]) -> Dict:
        """Extract consensus from multiple LLM responses"""
        all_insights = []
        for resp in llm_responses:
            text = resp['response']
            lines = [line.strip() for line in text.split('\n') if line.strip() and len(line.strip()) > 20]
            all_insights.extend(lines[:3])  # Top 3 from each
        return {
            'key_insights': all_insights[:5],
            'models_consulted': len(llm_responses),
            'confidence': 'high' if len(llm_responses) >= 2 else 'medium',
        }

    def _insufficient_data_result(self, has_real_data: bool) -> Dict:
        """
        Honest, non-fabricated result for when there is no assessment data yet
        or no LLM provider was reachable — never invents insights about a plan
        that wasn't actually analyzed.
        """
        if not has_real_data:
            note = 'Complete at least one assessment phase to generate AI insights.'
        else:
            note = 'Live multi-provider consensus is disabled outside the consented, metered insights-report route.'
        return {
            'key_insights': [],
            'models_consulted': 0,
            'confidence': 'insufficient_data',
            'note': note,
        }
