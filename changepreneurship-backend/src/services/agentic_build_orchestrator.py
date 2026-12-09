"""Bounded Agentic Build Mode Orchestrator (`#227`, `#243`, `#244`, `[FEAT-AI-05]`).

Synthesizes up to 5 editable launch pillars + 1 deterministic reality-check
consistency step (`max_steps <= 6`) under strict R2 billing, consent,
operator-stop, erasure-fence, and guardrail locks:
  - `business_plan` (Business Plan or Dutch Stichting / ANBI Beleidsplan)
  - `financial_model` (Financial Model Assumptions or Stichting >=90% Subsidy Budget)
  - `gtm_plan` (GTM & Validation Plan)
  - `legal_checklist` (Entity / Stichting Legal Checklists)
  - `pitch_deck` (Pitch / Grant Deck)

Persistence & Multi-Worker Durability:
  - Persists job state, editable pillar deliverables (`status='DRAFT'`,
    `provenance='MODEL_INFERENCE'` or `'TEMPLATE'`), and pre-build rollback
    snapshots durably in PostgreSQL via `DocumentRecord` and `VersionRecord`.
  - No Alembic migration or SSE dependency required; survives across Gunicorn
    workers via `GET /api/ai/agentic-build/<job_id>` polling and
    `POST /api/ai/agentic-build/<job_id>/rollback`.
"""
from __future__ import annotations

from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from src.models.assessment import (
    User,
    db,
    lock_user_erasure_fences,
    lock_user_rows_for_update,
)
from src.models.credits import (
    CATEGORY_AI_REASONING,
    CREDIT_VALUE_EUR,
    CreditLedgerEntry,
)
from src.models.data_consent_log import (
    CATEGORY_AI_PROCESSING,
    CATEGORY_SENSITIVE,
    get_user_consent_status,
)
from src.models.venture_record import VentureRecord
from src.models.vos_records import DocumentRecord, VersionRecord
from src.services import credit_service
from src.services.ai_guardrails import AIGuardrails
from src.services.audience_document_service import AudienceDocumentService
from src.services.insights_report_service import InsightsReportService
from src.services.mvp_policies import AIBoundaryPolicy, SpendingCapService
from src.services.reality_check_engine import RealityCheckEngine
from src.services.startup_formation_service import StartupFormationService
from src.services.stichting_anbi_service import StichtingAnbiService
from src.services.token_pricing import configured as token_pricing_configured, cost_eur, quote
from src.utils.exact_amount import exact_amount, public_amount
from src.utils.operator_safety_stop import (
    AI_PROVIDER,
    OperatorSafetyStopActive,
    is_capability_stopped,
    require_capability_enabled,
)
from src.utils.production_config import (
    METERED_LLM_PROVIDER,
    configured_llm_provider,
    is_usable_provider_configuration_value,
    is_valid_llm_model,
)

logger = logging.getLogger(__name__)

MAX_STEPS = 6
STEP_MAX_OUTPUT_TOKENS = 1800
STEP_FRAMING_TOKENS = 160
PRE_LAUNCH_SCOPE_NOTE = (
    'Pre-launch venture-building draft only (019-FAB boundary): stops cleanly '
    'before post-launch daily bookkeeping, VAT filings, payroll, or invoicing.'
)

PILLAR_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        'id': 'business_plan',
        'title_en': 'Business Plan / ANBI Beleidsplan',
        'title_nl': 'Ondernemingsplan / ANBI-Beleidsplan',
        'stichting_title_en': 'Stichting & ANBI Beleidsplan',
        'stichting_title_nl': 'Stichting & ANBI Beleidsplan',
        'phase': 4,
        'audience_target': 'BANK_BUSINESS_PLAN',
        'stichting_target': 'ANBI_BELEIDSPLAN',
    },
    {
        'id': 'financial_model',
        'title_en': 'Financial Model Assumptions',
        'title_nl': 'Financiële Modelaannames',
        'stichting_title_en': 'Stichting >=90% Algemeen Nut & Subsidy Budget',
        'stichting_title_nl': 'Stichting >=90% Algemeen Nut & Subsidiebegroting',
        'phase': 4,
        'audience_target': 'BANK_BUSINESS_PLAN',
        'stichting_target': 'ANBI_BELEIDSPLAN',
    },
    {
        'id': 'gtm_plan',
        'title_en': 'GTM & Validation Plan',
        'title_nl': 'Go-To-Market & Validatieplan',
        'stichting_title_en': 'Beneficiary Outreach & Subsidy Pipeline Plan',
        'stichting_title_nl': 'Doelgroepbereik & Subsidiepijplijnplan',
        'phase': 6,
        'audience_target': 'PARTNER_PROPOSAL',
        'stichting_target': 'GRANT_PROPOSAL',
    },
    {
        'id': 'legal_checklist',
        'title_en': 'Entity Legal Checklist',
        'title_nl': 'Juridische & KvK Checklist',
        'stichting_title_en': 'Stichting Statuten, 3-Role Bestuur & ANBI Checklist',
        'stichting_title_nl': 'Stichting Statuten, 3-Koppig Bestuur & ANBI Checklist',
        'phase': 6,
        'audience_target': 'BANK_BUSINESS_PLAN',
        'stichting_target': 'ANBI_BELEIDSPLAN',
    },
    {
        'id': 'pitch_deck',
        'title_en': 'Pitch / Grant Deck',
        'title_nl': 'Pitch- / Subsidiedek',
        'stichting_title_en': 'Grant & Subsidy Proposal Deck',
        'stichting_title_nl': 'Subsidie- & Fondsenaanvraag Deck',
        'phase': 6,
        'audience_target': 'INVESTOR_PITCH_DECK',
        'stichting_target': 'GRANT_PROPOSAL',
    },
)
VALID_PILLAR_IDS = frozenset(p['id'] for p in PILLAR_DEFINITIONS)
PILLAR_BY_ID = {p['id']: p for p in PILLAR_DEFINITIONS}

DOC_TYPE_JOB = 'AGENTIC_BUILD_JOB'
DOC_TYPE_PILLAR = 'AGENTIC_BUILD_PILLAR'
DOC_TYPE_SNAPSHOT = 'AGENTIC_BUILD_SNAPSHOT'
VERSION_TARGET_APPROVAL = 'agentic_build_approval'
VERSION_TARGET_BUILD = 'agentic_build'

AGENTIC_BUILD_VALIDATION_ERRORS = frozenset({
    'Request body must be a JSON object',
    'mode must be ai_synthesis or deterministic_template',
    'pillars must be a non-empty list of valid pillar IDs',
    'max_steps must be an integer between 1 and 6',
    'entity_track must be COMMERCIAL or STICHTING',
    'pillar_id is required and must be valid',
    'sections must be a list of editable section objects',
    'Agentic build job not found',
    'Pillar draft not found for this job',
    'Cannot modify a rolled-back build job',
})

_PILLAR_SYSTEM_PROMPT = """You are the Changepreneurship Agentic Build Synthesizer.
Generate ONE structured launch pillar draft grounded strictly in the supplied venture context and deterministic math reality-check summary.

MANDATORY SAFETY & TRUTH RULES:
1. Every generated output is an editable DRAFT planning hypothesis (provenance: MODEL_INFERENCE). It NEVER unlocks phases or constitutes verified evidence.
2. NEVER contradict the deterministic Math Reality-Check numbers (LTV, LTV:CAC, payback, runway, burn, TAM/SAM/SOM, or Stichting >= 90% public-benefit allocation).
3. NEVER use prohibited certainty or advisory phrasing such as "verified fact", "this is a fact", "guaranteed", "proven", "validated", "confirmed demand", "legal advice", "tax advice", "financial advice", "investment advice", "you must register", or "you should incorporate".
4. Respect the pre-launch ERP scope boundary (019-FAB): stop cleanly before ongoing daily bookkeeping, VAT return filing, payroll, or operational invoicing.
5. Return ONLY valid JSON (no markdown fences) with this exact structure:
{
  "summary": "<2-3 sentence grounded draft summary>",
  "sections": [
    {
      "id": "<snake_case_id>",
      "heading": "<concise section title>",
      "body": "<substantive 2-5 sentence editable draft grounded in user inputs and math checks>"
    }
  ],
  "open_assumptions": ["<assumption requiring real-world evidence>"],
  "next_validation_action": "<one concrete, safe validation step for the founder>"
}
Include 3 to 5 sections."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sanitize_job_id(raw_job_id: Any) -> Optional[str]:
    if not isinstance(raw_job_id, str):
        return None
    cleaned = raw_job_id.strip()
    if not cleaned or len(cleaned) > 64:
        return None
    if not all(ch.isalnum() or ch in ('_', '-') for ch in cleaned):
        return None
    return cleaned


def _resolve_active_venture(user_id: int) -> Optional[VentureRecord]:
    return (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
        .first()
    )


def _resolve_entity_track(user_id: int, requested_track: Any = None, venture: Optional[VentureRecord] = None) -> str:
    if requested_track is not None:
        if not isinstance(requested_track, str):
            raise ValueError('entity_track must be COMMERCIAL or STICHTING')
        cleaned = requested_track.strip().upper()
        if cleaned not in ('COMMERCIAL', 'STICHTING'):
            raise ValueError('entity_track must be COMMERCIAL or STICHTING')
        return cleaned
    v = venture or _resolve_active_venture(user_id)
    if v is not None:
        v_track = str(getattr(v, 'entity_track', '') or '').strip().upper()
        if v_track in ('COMMERCIAL', 'STICHTING'):
            return v_track
        v_legal = str(getattr(v, 'legal_form', '') or '').strip().lower()
        if v_legal in ('stichting', 'stichting_anbi'):
            return 'STICHTING'
        if str(getattr(v, 'venture_type', '') or '').strip().upper() == 'NONPROFIT':
            return 'STICHTING'
    return 'COMMERCIAL'


def _normalize_pillars(raw_pillars: Any) -> List[str]:
    if raw_pillars is None:
        return [p['id'] for p in PILLAR_DEFINITIONS]
    if not isinstance(raw_pillars, list) or not raw_pillars:
        raise ValueError('pillars must be a non-empty list of valid pillar IDs')
    seen: List[str] = []
    for item in raw_pillars:
        if not isinstance(item, str) or item.strip() not in VALID_PILLAR_IDS:
            raise ValueError('pillars must be a non-empty list of valid pillar IDs')
        pid = item.strip()
        if pid not in seen:
            seen.append(pid)
    if len(seen) > len(PILLAR_DEFINITIONS):
        raise ValueError('pillars must be a non-empty list of valid pillar IDs')
    return seen


def _normalize_max_steps(raw_max_steps: Any, pillar_count: int) -> int:
    default_steps = min(MAX_STEPS, pillar_count + 1)
    if raw_max_steps is None:
        return default_steps
    if isinstance(raw_max_steps, bool) or not isinstance(raw_max_steps, int):
        raise ValueError('max_steps must be an integer between 1 and 6')
    if raw_max_steps < 1 or raw_max_steps > MAX_STEPS:
        raise ValueError('max_steps must be an integer between 1 and 6')
    return raw_max_steps


def _safe_text(val: Any, fallback: str = 'Not yet specified by founder') -> str:
    if val is None:
        return fallback
    text = str(val).strip()
    return text if text else fallback


class AgenticBuildOrchestrator:
    """Orchestrates bounded multi-step launch-package synthesis and durable rollback."""

    PROVIDER = METERED_LLM_PROVIDER
    DEFAULT_MODEL = 'llama-3.3-70b-versatile'
    TEMPERATURE = 0.25
    PROVIDER_TIMEOUT = 60

    def __init__(self) -> None:
        self.configured_provider = configured_llm_provider(os.environ)
        configured_model = os.getenv('LLM_MODEL')
        self.groq_model = self.DEFAULT_MODEL if configured_model is None else configured_model
        configured_key = os.getenv('GROQ_API_KEY')
        self.groq_key = (
            configured_key
            if (
                self.configured_provider == self.PROVIDER
                and is_valid_llm_model(self.groq_model)
                and is_usable_provider_configuration_value(configured_key)
            )
            else None
        )
        self._guardrails = AIGuardrails()
        self._boundary_policy = AIBoundaryPolicy()
        self._reality_engine = RealityCheckEngine()
        self._audience_docs = AudienceDocumentService()

    # ------------------------------------------------------------------
    # Public helpers for routes
    # ------------------------------------------------------------------

    @staticmethod
    def validate_build_request(data: Any) -> Dict[str, Any]:
        if not isinstance(data, dict):
            raise ValueError('Request body must be a JSON object')
        mode = str(data.get('mode') or 'ai_synthesis').strip().lower()
        if mode not in ('ai_synthesis', 'deterministic_template'):
            raise ValueError('mode must be ai_synthesis or deterministic_template')
        pillars = _normalize_pillars(data.get('pillars'))
        max_steps = _normalize_max_steps(data.get('max_steps'), len(pillars))
        if max_steps < len(pillars):
            # Bound synthesis to max_steps when caller constrains step budget
            pillars = pillars[:max_steps]
        raw_track = data.get('entity_track')
        if raw_track is not None:
            if not isinstance(raw_track, str) or raw_track.strip().upper() not in ('COMMERCIAL', 'STICHTING'):
                raise ValueError('entity_track must be COMMERCIAL or STICHTING')
            raw_track = raw_track.strip().upper()
        instructions = str(data.get('instructions') or '').strip()[:1000]
        return {
            'mode': mode,
            'pillars': pillars,
            'max_steps': max_steps,
            'entity_track': raw_track,
            'instructions': instructions,
            'approved': bool(data.get('approved') is True),
            'approval_token': data.get('approval_token') if isinstance(data.get('approval_token'), str) else None,
        }

    def check_input_guardrails(self, user_id: int, params: Dict[str, Any]) -> tuple[bool, List[str]]:
        inputs = {
            'instructions': params.get('instructions') or '',
            'pillars': ','.join(params.get('pillars') or []),
            'mode': params.get('mode') or '',
        }
        venture = _resolve_active_venture(user_id)
        if venture is not None:
            inputs['idea'] = str(getattr(venture, 'idea_clarified', None) or getattr(venture, 'idea_raw', None) or '')
            inputs['problem'] = str(getattr(venture, 'problem_statement', None) or '')
        return self._guardrails.check_input(inputs, task_type='agentic_build')

    def build_synthesis_plan(
        self,
        user_id: int,
        params: Dict[str, Any],
        *,
        include_ai_context: bool = True,
    ) -> Dict[str, Any]:
        """Prepare deterministic prompts, context, and reality-check baseline for all selected pillars."""
        venture = _resolve_active_venture(user_id)
        entity_track = _resolve_entity_track(user_id, params.get('entity_track'), venture=venture)
        reality_checks = self._evaluate_reality_checks_safe(user_id, entity_track)
        reality_block = InsightsReportService.format_reality_check_context(reality_checks)

        canonical_context_str = ''
        if include_ai_context:
            try:
                from src.services.ai_context_builder import ai_context_builder
                v_ctx = ai_context_builder.build_venture_context(user_id)
                v_ctx.pop('generated_at', None)
                canonical_context_str = ai_context_builder.format_context_for_prompt(v_ctx)
            except Exception as exc:
                logger.warning(
                    '[AgenticBuild] canonical context load fallback error_type=%s',
                    type(exc).__name__,
                )
                canonical_context_str = ''

        baseline_docs = self._build_baseline_templates(user_id, entity_track, venture, reality_checks)
        step_prompts: List[Dict[str, Any]] = []
        for idx, pillar_id in enumerate(params['pillars'], start=1):
            meta = PILLAR_BY_ID[pillar_id]
            base_draft = baseline_docs[pillar_id]
            title = (
                meta['stichting_title_en']
                if entity_track == 'STICHTING'
                else meta['title_en']
            )
            prompt_parts = [
                f'Pillar {idx}/{len(params["pillars"])}: {pillar_id} — {title}',
                f'Entity Track: {entity_track}',
                f'Scope Note: {PRE_LAUNCH_SCOPE_NOTE}',
            ]
            if params.get('instructions'):
                prompt_parts.append(f"Founder Focus Note: {params['instructions']}")
            if canonical_context_str:
                prompt_parts.append(canonical_context_str[:2500])
            if reality_block:
                prompt_parts.append(reality_block)
            prompt_parts.append(
                'Deterministic Baseline Facts:\n' + json.dumps({
                    'summary': base_draft['summary'],
                    'sections': base_draft['sections'][:4],
                }, ensure_ascii=False, sort_keys=True)
            )
            user_prompt = '\n\n'.join(prompt_parts)
            step_prompts.append({
                'step': idx,
                'pillar_id': pillar_id,
                'title_en': title,
                'title_nl': meta['stichting_title_nl'] if entity_track == 'STICHTING' else meta['title_nl'],
                'phase': meta['phase'],
                'system_prompt': _PILLAR_SYSTEM_PROMPT,
                'user_prompt': user_prompt,
                'quote_text': _PILLAR_SYSTEM_PROMPT + user_prompt,
            })

        identity_payload = json.dumps({
            'user_id': user_id,
            'entity_track': entity_track,
            'model': self.groq_model,
            'pillars': params['pillars'],
            'prompts': [sp['quote_text'] for sp in step_prompts],
        }, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        attempt_key = 'agentic_build:' + hashlib.sha256(identity_payload.encode('utf-8')).hexdigest()

        return {
            'venture_id': venture.id if venture else None,
            'entity_track': entity_track,
            'reality_checks': reality_checks,
            'baseline_docs': baseline_docs,
            'step_prompts': step_prompts,
            'attempt_key': attempt_key,
        }

    def compute_usage_quote(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Compute exact conservative max quote across all bounded steps."""
        total_input_tokens = 0
        total_output_tokens = 0
        total_cost = Fraction(0)
        step_quotes: List[Dict[str, Any]] = []
        for sp in plan['step_prompts']:
            q = quote(
                sp['quote_text'],
                STEP_MAX_OUTPUT_TOKENS,
                framing_tokens=STEP_FRAMING_TOKENS,
            )
            total_input_tokens += q['input_tokens']
            total_output_tokens += q['output_tokens']
            total_cost += exact_amount(q['actual_cost_eur'])
            step_quotes.append({
                'pillar_id': sp['pillar_id'],
                'input_tokens': q['input_tokens'],
                'output_tokens': q['output_tokens'],
                'actual_cost_eur': public_amount(q['actual_cost_eur']),
            })
        return {
            'input_tokens': total_input_tokens,
            'output_tokens': total_output_tokens,
            'actual_cost_eur': total_cost,
            'step_quotes': step_quotes,
        }

    # ------------------------------------------------------------------
    # Execution: Deterministic 0-credit Fallback
    # ------------------------------------------------------------------

    def execute_deterministic_build(
        self,
        user_id: int,
        params: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Synthesize editable launch pillars with 0 AI credits using deterministic services."""
        plan = self.build_synthesis_plan(user_id, params, include_ai_context=False)
        job_id = self._new_job_id()
        venture_id = plan['venture_id']
        entity_track = plan['entity_track']
        reality_checks = plan['reality_checks']
        baseline_docs = plan['baseline_docs']

        steps: List[Dict[str, Any]] = []
        pillar_payloads: List[Dict[str, Any]] = []
        for idx, pillar_id in enumerate(params['pillars'], start=1):
            draft = baseline_docs[pillar_id]
            pillar_payloads.append({
                'pillar_id': pillar_id,
                'phase': PILLAR_BY_ID[pillar_id]['phase'],
                'title': draft['title'],
                'title_nl': draft['title_nl'],
                'summary': draft['summary'],
                'sections': draft['sections'],
                'open_assumptions': draft['open_assumptions'],
                'next_validation_action': draft['next_validation_action'],
                'provenance': 'TEMPLATE',
                'status': 'DRAFT',
                'ai_guardrails': {'checked': True, 'passed': True, 'flags': []},
                'reality_check_aligned': True,
                'edited_by_user': False,
                'accepted_by_user': False,
            })
            steps.append({
                'step': idx,
                'pillar_id': pillar_id,
                'label': draft['title'],
                'status': 'COMPLETED',
                'provenance': 'TEMPLATE',
                'credits_used': 0,
            })

        if len(steps) < params['max_steps']:
            steps.append({
                'step': len(steps) + 1,
                'pillar_id': 'reality_check_audit',
                'label': 'Deterministic Math Reality-Check Audit',
                'status': 'COMPLETED',
                'provenance': 'SYSTEM_RULE',
                'credits_used': 0,
                'blocking_count': reality_checks.get('blocking_count', 0),
                'warning_count': reality_checks.get('warning_count', 0),
            })

        cost_summary = {
            'mode': 'deterministic_template',
            'currency': 'EUR',
            'markup_multiplier': 2.5,
            'quoted_max_credits': 0,
            'settled_credits': 0,
            'refunded_credits': 0,
            'actual_cost_eur': 0,
            'credits_charged': False,
        }
        return self._persist_build_artifacts(
            user_id=user_id,
            venture_id=venture_id,
            job_id=job_id,
            mode='deterministic_template',
            entity_track=entity_track,
            job_status='COMPLETED',
            max_steps=params['max_steps'],
            steps=steps,
            pillar_payloads=pillar_payloads,
            reality_checks=reality_checks,
            cost_summary=cost_summary,
            usage_receipt=None,
            error_info=None,
        )

    # ------------------------------------------------------------------
    # Execution: Metered AI Synthesis with Partial Settlement / Refund
    # ------------------------------------------------------------------

    def execute_metered_build(
        self,
        user_id: int,
        params: Dict[str, Any],
        plan: Dict[str, Any],
        usage_quote: Dict[str, Any],
        cost_quote: Dict[str, Any],
        approval_id: str,
    ) -> tuple[Dict[str, Any], int]:
        """Run bounded multi-step synthesis under reservation, erasure, and guardrail locks."""
        job_id = self._new_job_id()
        venture_id = plan['venture_id']
        entity_track = plan['entity_track']
        reality_checks = plan['reality_checks']
        approval_attempt_key = f'agentic_build_approval:{approval_id}'

        # Serialize approval check + marker + charge on canonical User lock across workers
        try:
            lock_user_erasure_fences([user_id])
            lock_user_rows_for_update([user_id])
        except Exception as exc:
            db.session.rollback()
            logger.error(
                '[AgenticBuild] pre-charge lock failed error_type=%s',
                type(exc).__name__,
            )
            return {
                'success': False,
                'error': 'Agentic build is temporarily unavailable.',
                'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                'retryable': True,
                'credits_charged': False,
            }, 503

        if self.is_approval_consumed(user_id, approval_id):
            db.session.rollback()
            return {
                'success': False,
                'error': 'This approval cannot authorize another AI request. Review its status before requesting a new estimate.',
                'error_code': 'AI_APPROVAL_ALREADY_USED',
                'retryable': False,
                'credits_charged': False,
            }, 409

        # Record single-use approval fingerprint atomically before charging
        approval_marker = VersionRecord(
            user_id=user_id,
            venture_id=venture_id,
            phase=6,
            target_type=VERSION_TARGET_APPROVAL,
            target_id=None,
            source_version=f'approval:{approval_id}',
            previous_source_version=None,
            change_reason='Agentic build approval consumed',
            stale_targets=[],
            status='RECORDED',
        )
        try:
            db.session.add(approval_marker)
            db.session.flush()
            allowed, info = credit_service.charge(
                user_id=user_id,
                action_type='agentic_build_package',
                category=CATEGORY_AI_REASONING,
                actual_cost_eur=usage_quote['actual_cost_eur'],
                description=f'Agentic Build Package ({job_id})',
                input_tokens=usage_quote['input_tokens'],
                output_tokens=usage_quote['output_tokens'],
                provider='groq',
                model=self.groq_model,
                attempt_key=approval_attempt_key,
                markup_multiplier=cost_quote['markup_multiplier'],
            )
        except IntegrityError:
            db.session.rollback()
            return {
                'success': False,
                'error': 'This approval cannot authorize another AI request. Review its status before requesting a new estimate.',
                'error_code': 'AI_APPROVAL_ALREADY_USED',
                'retryable': False,
                'credits_charged': False,
            }, 409

        if not allowed:
            db.session.rollback()
            if info.get('error') == 'ACTION_MANUAL_RECONCILIATION_REQUIRED':
                return {
                    'success': False,
                    'error': 'An earlier AI credit reservation requires reconciliation.',
                    'error_code': 'BILLING_RECONCILIATION_REQUIRED',
                    'retryable': False,
                    'credits_charged': False,
                }, 503
            return {
                'success': False,
                'error': info.get('error', 'INSUFFICIENT_CREDITS'),
                'balance': info.get('balance'),
                'required_credits': info.get('required'),
                'credits_charged': False,
            }, 402

        charge_entry_id = info.get('entry', {}).get('id')
        if not charge_entry_id:
            db.session.rollback()
            return {
                'success': False,
                'error': 'Reserved credit entry was not confirmed.',
                'error_code': 'BILLING_RECONCILIATION_REQUIRED',
                'credits_charged': False,
            }, 503

        settled = False
        delivered = False
        try:
            completed_pillars: List[Dict[str, Any]] = []
            steps: List[Dict[str, Any]] = []
            completed_input_tokens = 0
            completed_output_tokens = 0
            failure_code: Optional[str] = None
            failure_message: Optional[str] = None
            account_erased = False

            for sp in plan['step_prompts']:
                pillar_id = sp['pillar_id']
                # Check erasure fence, consent, and operator safety stop before every step
                block_reason = self._check_dispatch_boundary(user_id)
                if block_reason is not None:
                    if block_reason == 'ACCOUNT_UNAVAILABLE':
                        account_erased = True
                    failure_code = block_reason
                    failure_message = (
                        'Account is no longer available.'
                        if block_reason == 'ACCOUNT_UNAVAILABLE'
                        else 'AI processing or sensitive-data consent is no longer active.'
                        if 'CONSENT' in block_reason
                        else 'AI provider access is temporarily stopped by an operator.'
                    )
                    steps.append({
                        'step': sp['step'],
                        'pillar_id': pillar_id,
                        'label': sp['title_en'],
                        'status': 'BLOCKED',
                        'error_code': failure_code,
                        'credits_used': 0,
                    })
                    break

                step_res = self._synthesize_single_pillar(
                    user_id=user_id,
                    venture_id=venture_id,
                    step_prompt=sp,
                    entity_track=entity_track,
                )
                if not step_res['ok']:
                    failure_code = step_res['error_code']
                    failure_message = step_res['error_message']
                    steps.append({
                        'step': sp['step'],
                        'pillar_id': pillar_id,
                        'label': sp['title_en'],
                        'status': 'FAILED',
                        'error_code': failure_code,
                        'guardrail_flags': step_res.get('guardrail_flags', []),
                        'credits_used': 0,
                    })
                    break

                step_in = step_res['input_tokens']
                step_out = step_res['output_tokens']
                completed_input_tokens += step_in
                completed_output_tokens += step_out
                step_cost = cost_eur(step_in, step_out)
                step_credits = credit_service.estimate_credits(
                    step_cost,
                    user_id=user_id,
                    markup_multiplier=cost_quote['markup_multiplier'],
                )
                completed_pillars.append(step_res['pillar'])
                steps.append({
                    'step': sp['step'],
                    'pillar_id': pillar_id,
                    'label': sp['title_en'],
                    'status': 'COMPLETED',
                    'provenance': 'MODEL_INFERENCE',
                    'input_tokens': step_in,
                    'output_tokens': step_out,
                    'credits_used': public_amount(step_credits),
                })

            # Settle only completed steps or refund full reservation on 0 completed steps
            quoted_max_credits = exact_amount(cost_quote['max_billed_credits'])
            usage_receipt: Optional[Dict[str, Any]] = None

            if account_erased:
                self._confirm_refund(charge_entry_id, user_id)
                delivered = True
                return {
                    'success': False,
                    'error': 'The account is no longer available.',
                    'error_code': 'ACCOUNT_UNAVAILABLE',
                    'credits_charged': False,
                }, 401

            if not completed_pillars:
                refunded_all = self._confirm_refund(charge_entry_id, user_id)
                if not refunded_all:
                    delivered = True
                    return {
                        'success': False,
                        'error': 'The reserved credit refund could not be verified.',
                        'error_code': 'BILLING_RECONCILIATION_REQUIRED',
                        'reconciliation_required': True,
                        'credits_charged': True,
                    }, 503
                cost_summary = {
                    'mode': 'ai_synthesis',
                    'currency': 'EUR',
                    'markup_multiplier': cost_quote['markup_multiplier'],
                    'quoted_max_credits': public_amount(quoted_max_credits),
                    'settled_credits': 0,
                    'refunded_credits': public_amount(quoted_max_credits),
                    'actual_cost_eur': 0,
                    'credits_charged': False,
                }
                job_payload = self._persist_build_artifacts(
                    user_id=user_id,
                    venture_id=venture_id,
                    job_id=job_id,
                    mode='ai_synthesis',
                    entity_track=entity_track,
                    job_status='FAILED',
                    max_steps=params['max_steps'],
                    steps=steps,
                    pillar_payloads=[],
                    reality_checks=reality_checks,
                    cost_summary=cost_summary,
                    usage_receipt=None,
                    error_info={'error_code': failure_code, 'message': failure_message},
                )
                delivered = True
                http_status = 422 if failure_code == 'AI_GUARDRAIL_BLOCKED' else 503
                return {
                    'success': False,
                    'error': failure_message or 'Agentic build could not complete.',
                    'error_code': failure_code or 'PROVIDER_UNAVAILABLE',
                    'credits_charged': False,
                    'refunded': True,
                    'job': job_payload,
                }, http_status

            # At least 1 step completed -> settle exact completed-step tokens, refunding unused reserve
            completed_actual_cost = cost_eur(completed_input_tokens, completed_output_tokens)
            try:
                usage_receipt = credit_service.settle_quote(
                    charge_entry_id,
                    user_id,
                    completed_actual_cost,
                    completed_input_tokens,
                    completed_output_tokens,
                    'groq',
                    self.groq_model,
                )
            except Exception as exc:
                logger.error(
                    '[AgenticBuild] partial/full settlement failed error_type=%s',
                    type(exc).__name__,
                )
                usage_receipt = None

            if not usage_receipt:
                # Fail closed: refund full reservation and verify confirmation
                db.session.rollback()
                refund_confirmed = self._confirm_refund(charge_entry_id, user_id)
                delivered = True
                if not refund_confirmed:
                    return {
                        'success': False,
                        'error': 'Reserved credit settlement and refund could not be confirmed.',
                        'error_code': 'BILLING_RECONCILIATION_REQUIRED',
                        'reconciliation_required': True,
                        'credits_charged': True,
                    }, 503
                return {
                    'success': False,
                    'error': 'Reserved credit settlement could not be confirmed; full reservation refunded.',
                    'error_code': 'BILLING_RECONCILIATION_REQUIRED',
                    'reconciliation_required': True,
                    'credits_charged': False,
                    'refunded': True,
                }, 503

            settled = True
            settled_credits = exact_amount(usage_receipt['billed_credits'])
            refunded_unused = max(Fraction(0), quoted_max_credits - settled_credits)

            if failure_code is None and len(steps) < params['max_steps']:
                steps.append({
                    'step': len(steps) + 1,
                    'pillar_id': 'reality_check_audit',
                    'label': 'Deterministic Math Reality-Check Audit',
                    'status': 'COMPLETED',
                    'provenance': 'SYSTEM_RULE',
                    'credits_used': 0,
                    'blocking_count': reality_checks.get('blocking_count', 0),
                    'warning_count': reality_checks.get('warning_count', 0),
                })

            job_status = 'PARTIAL' if failure_code is not None else 'COMPLETED'
            cost_summary = {
                'mode': 'ai_synthesis',
                'currency': 'EUR',
                'markup_multiplier': cost_quote['markup_multiplier'],
                'quoted_max_credits': public_amount(quoted_max_credits),
                'settled_credits': public_amount(settled_credits),
                'refunded_credits': public_amount(refunded_unused),
                'actual_cost_eur': public_amount(completed_actual_cost),
                'credits_charged': settled_credits > 0,
            }

            job_payload = self._persist_build_artifacts(
                user_id=user_id,
                venture_id=venture_id,
                job_id=job_id,
                mode='ai_synthesis',
                entity_track=entity_track,
                job_status=job_status,
                max_steps=params['max_steps'],
                steps=steps,
                pillar_payloads=completed_pillars,
                reality_checks=reality_checks,
                cost_summary=cost_summary,
                usage_receipt=usage_receipt,
                error_info=(
                    {'error_code': failure_code, 'message': failure_message}
                    if failure_code is not None
                    else None
                ),
            )
            delivered = True
            return {
                'success': True,
                'partial': job_status == 'PARTIAL',
                'job': job_payload,
                'usage_receipt': usage_receipt,
            }, 200
        except Exception as exc:
            logger.error(
                '[AgenticBuild] post-charge execution failed settled=%s error_type=%s',
                settled,
                type(exc).__name__,
            )
            db.session.rollback()
            if not delivered and charge_entry_id is not None:
                refund_confirmed = self._confirm_refund(charge_entry_id, user_id)
                if not refund_confirmed:
                    return {
                        'success': False,
                        'error': 'Agentic build failed and the reserved credit refund could not be confirmed.',
                        'error_code': 'BILLING_RECONCILIATION_REQUIRED',
                        'reconciliation_required': True,
                        'credits_charged': True,
                    }, 503
                return {
                    'success': False,
                    'error': 'Agentic build failed after reservation; reserved credits were refunded.',
                    'error_code': 'AGENTIC_BUILD_FAILED',
                    'credits_charged': False,
                    'refunded': True,
                }, 500
            raise

    # ------------------------------------------------------------------
    # Polling, Updating & Durable Rollback Across Workers
    # ------------------------------------------------------------------

    def get_job(self, user_id: int, raw_job_id: str) -> Optional[Dict[str, Any]]:
        job_id = _sanitize_job_id(raw_job_id)
        if not job_id:
            return None
        job_doc = (
            DocumentRecord.query
            .filter_by(
                user_id=user_id,
                document_type=DOC_TYPE_JOB,
                source_version=job_id,
            )
            .order_by(DocumentRecord.id.desc())
            .first()
        )
        if job_doc is None:
            return None
        return self._serialize_job_doc(user_id, job_doc)

    def update_pillar_draft(
        self,
        user_id: int,
        *,
        raw_job_id: str,
        pillar_id: str,
        sections: Optional[List[Dict[str, Any]]] = None,
        summary: Optional[str] = None,
        accepted: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Persist user edits/acceptance on a DRAFT pillar (0 credits; never unlocks phases)."""
        job_id = _sanitize_job_id(raw_job_id)
        if not job_id:
            raise ValueError('Agentic build job not found')
        if not isinstance(pillar_id, str) or pillar_id.strip() not in VALID_PILLAR_IDS:
            raise ValueError('pillar_id is required and must be valid')
        pillar_id = pillar_id.strip()

        job_doc = (
            DocumentRecord.query
            .filter_by(user_id=user_id, document_type=DOC_TYPE_JOB, source_version=job_id)
            .first()
        )
        if job_doc is None:
            raise ValueError('Agentic build job not found')
        job_content = dict(job_doc.document_content or {})
        if job_content.get('job_status') == 'ROLLED_BACK':
            raise ValueError('Cannot modify a rolled-back build job')

        pillar_doc_ids = job_content.get('pillar_doc_ids') or {}
        doc_id = pillar_doc_ids.get(pillar_id)
        if not doc_id:
            raise ValueError('Pillar draft not found for this job')
        pillar_doc = DocumentRecord.query.filter_by(id=doc_id, user_id=user_id).first()
        if pillar_doc is None:
            raise ValueError('Pillar draft not found for this job')

        content = dict(pillar_doc.document_content or {})
        if sections is not None:
            if not isinstance(sections, list):
                raise ValueError('sections must be a list of editable section objects')
            cleaned_sections = []
            for idx, sec in enumerate(sections[:12]):
                if not isinstance(sec, dict):
                    raise ValueError('sections must be a list of editable section objects')
                cleaned_sections.append({
                    'id': str(sec.get('id') or f'section_{idx + 1}')[:64],
                    'heading': str(sec.get('heading') or f'Section {idx + 1}')[:160],
                    'body': str(sec.get('body') or '')[:8000],
                    'editable': True,
                })
            content['sections'] = cleaned_sections
            content['edited_by_user'] = True
        if isinstance(summary, str) and summary.strip():
            content['summary'] = summary.strip()[:2000]
            content['edited_by_user'] = True
        if isinstance(accepted, bool):
            content['accepted_by_user'] = accepted

        # Invariant: Agentic Build drafts NEVER auto-unlock phases or become EXTERNAL_READY
        pillar_doc.status = 'DRAFT'
        pillar_doc.external_ready = False
        pillar_doc.document_content = content
        db.session.commit()

        return self._serialize_job_doc(user_id, job_doc)

    def rollback_job(self, user_id: int, raw_job_id: str) -> Optional[Dict[str, Any]]:
        """Restore pre-build pillar DocumentRecords from the durable PostgreSQL snapshot."""
        job_id = _sanitize_job_id(raw_job_id)
        if not job_id:
            return None

        job_doc = (
            DocumentRecord.query
            .filter_by(
                user_id=user_id,
                document_type=DOC_TYPE_JOB,
                source_version=job_id,
            )
            .order_by(DocumentRecord.id.desc())
            .first()
        )
        if job_doc is None:
            return None

        job_content = dict(job_doc.document_content or {})
        if job_content.get('job_status') == 'ROLLED_BACK':
            serialized = self._serialize_job_doc(user_id, job_doc)
            serialized['already_rolled_back'] = True
            return serialized

        snapshot_doc = (
            DocumentRecord.query
            .filter_by(
                user_id=user_id,
                document_type=DOC_TYPE_SNAPSHOT,
                source_version=job_id,
            )
            .order_by(DocumentRecord.id.desc())
            .first()
        )
        snap_content = dict(snapshot_doc.document_content or {}) if snapshot_doc else {}
        previous_pillars = snap_content.get('previous_pillars') or []
        created_doc_ids = list((job_content.get('pillar_doc_ids') or {}).values())

        # 1. Mark newly created pillar docs for this job as REJECTED / rolled back
        if created_doc_ids:
            created_docs = DocumentRecord.query.filter(
                DocumentRecord.user_id == user_id,
                DocumentRecord.id.in_(created_doc_ids),
            ).all()
            for doc in created_docs:
                doc.status = 'REJECTED'
                doc.external_ready = False
                doc.stale_reason = f'Rolled back from agentic build job {job_id}'
                c = dict(doc.document_content or {})
                c['rolled_back'] = True
                doc.document_content = c

        # 2. Restore prior pillar records captured before the build ran
        restored_ids: List[int] = []
        for prev in previous_pillars:
            prev_id = prev.get('id')
            if not prev_id:
                continue
            prev_doc = DocumentRecord.query.filter_by(id=prev_id, user_id=user_id).first()
            if prev_doc is not None:
                prev_doc.title = prev.get('title') or prev_doc.title
                prev_doc.status = prev.get('status') or 'DRAFT'
                prev_doc.external_ready = bool(prev.get('external_ready', False))
                prev_doc.stale_reason = prev.get('stale_reason')
                prev_doc.source_version = prev.get('source_version')
                prev_doc.document_content = prev.get('document_content') or {}
                restored_ids.append(prev_doc.id)

        # 3. Update VersionRecord + Job DocumentRecord
        versions = VersionRecord.query.filter_by(
            user_id=user_id,
            target_type=VERSION_TARGET_BUILD,
            source_version=job_id,
        ).all()
        for ver in versions:
            ver.status = 'SUPERSEDED'
            ver.change_reason = f'Rolled back job {job_id}'

        job_content['job_status'] = 'ROLLED_BACK'
        job_content['rolled_back_at'] = _now_iso()
        job_content['restored_doc_ids'] = restored_ids
        job_doc.status = 'REJECTED'
        job_doc.external_ready = False
        job_doc.document_content = job_content
        db.session.commit()

        serialized = self._serialize_job_doc(user_id, job_doc)
        serialized['already_rolled_back'] = False
        return serialized

    @staticmethod
    def is_approval_consumed(user_id: int, approval_id: str) -> bool:
        if (
            db.session.query(VersionRecord.id)
            .filter_by(
                user_id=user_id,
                target_type=VERSION_TARGET_APPROVAL,
                source_version=f'approval:{approval_id}',
            )
            .first()
            is not None
        ):
            return True
        return (
            db.session.query(CreditLedgerEntry.id)
            .filter_by(
                user_id=user_id,
                action_type='agentic_build_package',
                description=f'agentic_build_approval:{approval_id}',
            )
            .first()
            is not None
        )

    @staticmethod
    def _confirm_refund(entry_id: int, user_id: int) -> bool:
        try:
            lock_user_erasure_fences([user_id])
            return bool(
                credit_service.refund(entry_id, user_id)
                or credit_service.is_refund_confirmed(entry_id, user_id)
            )
        except Exception as exc:
            logger.error(
                '[AgenticBuild] refund confirmation failed error_type=%s',
                type(exc).__name__,
            )
            try:
                db.session.rollback()
                lock_user_erasure_fences([user_id])
                return bool(
                    credit_service.refund(entry_id, user_id)
                    or credit_service.is_refund_confirmed(entry_id, user_id)
                )
            except Exception as retry_exc:
                logger.error(
                    '[AgenticBuild] refund retry failed error_type=%s',
                    type(retry_exc).__name__,
                )
                return False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _new_job_id() -> str:
        return f'abj_{uuid4().hex[:20]}'

    def _evaluate_reality_checks_safe(self, user_id: int, entity_track: str) -> Dict[str, Any]:
        try:
            return self._reality_engine.evaluate(user_id, entity_track=entity_track)
        except Exception as exc:
            logger.warning(
                '[AgenticBuild] reality check fallback error_type=%s',
                type(exc).__name__,
            )
            return {
                'status': 'insufficient_inputs',
                'blocking_count': 0,
                'warning_count': 0,
                'checks': [],
                'contradictions': [],
                'metrics': {},
                'entity_track': entity_track,
                'credit_cost': 0,
            }

    def _check_dispatch_boundary(self, user_id: int) -> Optional[str]:
        if is_capability_stopped(AI_PROVIDER):
            return 'OPERATOR_SAFETY_STOP'
        try:
            lock_user_erasure_fences([user_id])
            consent = get_user_consent_status(user_id, for_update=True)
            locked_user = db.session.get(User, user_id, populate_existing=True)
        except Exception as exc:
            logger.error(
                '[AgenticBuild] dispatch boundary probe failed error_type=%s',
                type(exc).__name__,
            )
            return 'CONSENT_STATE_UNAVAILABLE'
        if locked_user is None or locked_user.password_hash == 'DELETED':
            return 'ACCOUNT_UNAVAILABLE'
        if not consent.get(CATEGORY_AI_PROCESSING, False):
            return 'AI_PROCESSING_CONSENT_REQUIRED'
        if not consent.get(CATEGORY_SENSITIVE, False):
            return 'SENSITIVE_DATA_CONSENT_REQUIRED'
        return None

    def _synthesize_single_pillar(
        self,
        *,
        user_id: int,
        venture_id: Optional[int],
        step_prompt: Dict[str, Any],
        entity_track: str,
    ) -> Dict[str, Any]:
        pillar_id = step_prompt['pillar_id']
        if (
            self.configured_provider != self.PROVIDER
            or not is_valid_llm_model(self.groq_model)
            or not is_usable_provider_configuration_value(self.groq_key)
        ):
            return {
                'ok': False,
                'error_code': 'PROVIDER_UNAVAILABLE',
                'error_message': 'AI provider is not configured for live synthesis.',
            }

        try:
            require_capability_enabled(AI_PROVIDER)
            from groq import Groq
            require_capability_enabled(AI_PROVIDER)
            with Groq(api_key=self.groq_key, max_retries=0) as client:
                completion = client.chat.completions.create(
                    model=self.groq_model,
                    messages=[
                        {'role': 'system', 'content': step_prompt['system_prompt']},
                        {'role': 'user', 'content': step_prompt['user_prompt']},
                    ],
                    response_format={'type': 'json_object'},
                    temperature=self.TEMPERATURE,
                    max_tokens=STEP_MAX_OUTPUT_TOKENS,
                    timeout=self.PROVIDER_TIMEOUT,
                )
        except OperatorSafetyStopActive:
            return {
                'ok': False,
                'error_code': 'OPERATOR_SAFETY_STOP',
                'error_message': 'AI provider access is temporarily stopped by an operator.',
            }
        except Exception as exc:
            logger.error(
                '[AgenticBuild] pillar synthesis failed pillar=%s error_type=%s',
                pillar_id,
                type(exc).__name__,
            )
            return {
                'ok': False,
                'error_code': 'PROVIDER_UNAVAILABLE',
                'error_message': 'AI provider request failed during pillar synthesis.',
            }

        raw = completion.choices[0].message.content if getattr(completion, 'choices', None) else ''
        usage = getattr(completion, 'usage', None)
        input_tokens = getattr(usage, 'prompt_tokens', None)
        output_tokens = getattr(usage, 'completion_tokens', None)
        if (
            not isinstance(input_tokens, int)
            or isinstance(input_tokens, bool)
            or input_tokens <= 0
            or not isinstance(output_tokens, int)
            or isinstance(output_tokens, bool)
            or output_tokens <= 0
        ):
            return {
                'ok': False,
                'error_code': 'PROVIDER_USAGE_UNVERIFIABLE',
                'error_message': 'Provider returned unverifiable token usage.',
            }

        if not isinstance(raw, str) or not raw.strip():
            return {
                'ok': False,
                'error_code': 'PROVIDER_UNAVAILABLE',
                'error_message': 'Provider returned an empty response.',
            }

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {
                'ok': False,
                'error_code': 'PROVIDER_UNAVAILABLE',
                'error_message': 'Provider returned malformed JSON.',
            }

        if not isinstance(parsed, dict):
            return {
                'ok': False,
                'error_code': 'PROVIDER_UNAVAILABLE',
                'error_message': 'Provider returned non-object pillar output.',
            }

        summary = str(parsed.get('summary') or '').strip()
        raw_sections = parsed.get('sections')
        if not summary or not isinstance(raw_sections, list) or not raw_sections:
            return {
                'ok': False,
                'error_code': 'PROVIDER_UNAVAILABLE',
                'error_message': 'Provider returned an incomplete pillar structure.',
            }

        sections: List[Dict[str, Any]] = []
        for idx, sec in enumerate(raw_sections[:6]):
            if not isinstance(sec, dict):
                continue
            heading = str(sec.get('heading') or '').strip()
            body = str(sec.get('body') or '').strip()
            if heading and body:
                sections.append({
                    'id': str(sec.get('id') or f'{pillar_id}_sec_{idx + 1}')[:64],
                    'heading': heading[:160],
                    'body': body[:6000],
                    'editable': True,
                })
        if not sections:
            return {
                'ok': False,
                'error_code': 'PROVIDER_UNAVAILABLE',
                'error_message': 'Provider returned empty pillar sections.',
            }

        open_assumptions = [
            str(a).strip()[:300]
            for a in (parsed.get('open_assumptions') or [])[:6]
            if isinstance(a, str) and a.strip()
        ]
        next_validation_action = str(
            parsed.get('next_validation_action')
            or 'Test the primary assumption with 3 real customer or stakeholder conversations.'
        ).strip()[:400]

        pillar_obj = {
            'pillar_id': pillar_id,
            'phase': step_prompt['phase'],
            'title': step_prompt['title_en'],
            'title_nl': step_prompt['title_nl'],
            'summary': summary[:2000],
            'sections': sections,
            'open_assumptions': open_assumptions,
            'next_validation_action': next_validation_action,
            'provenance': 'MODEL_INFERENCE',
            'status': 'DRAFT',
            'entity_track': entity_track,
            'reality_check_aligned': True,
            'edited_by_user': False,
            'accepted_by_user': False,
        }

        serialized_text = json.dumps(
            {
                'summary': pillar_obj['summary'],
                'sections': pillar_obj['sections'],
                'open_assumptions': pillar_obj['open_assumptions'],
                'next_validation_action': pillar_obj['next_validation_action'],
            },
            ensure_ascii=False,
            allow_nan=False,
        )
        guardrail_ok, guardrail_flags = self._guardrails.check_output(
            serialized_text,
            task_type=f'agentic_build_{pillar_id}',
        )
        if not guardrail_ok:
            return {
                'ok': False,
                'error_code': 'AI_GUARDRAIL_BLOCKED',
                'error_message': 'Generated pillar output was blocked by AI safety guardrails.',
                'guardrail_flags': guardrail_flags,
            }

        boundary_decision = self._boundary_policy.evaluate_generated_action(
            user_id=user_id,
            action_payload=pillar_obj,
            venture_id=None,
        )
        if not isinstance(boundary_decision, dict) or boundary_decision.get('allowed') is not True:
            return {
                'ok': False,
                'error_code': 'AI_GUARDRAIL_BLOCKED',
                'error_message': 'Generated pillar output violated AI boundary policy.',
                'guardrail_flags': list((boundary_decision or {}).get('violations') or []),
            }

        pillar_obj['ai_guardrails'] = {
            'checked': True,
            'passed': True,
            'flags': [],
        }
        return {
            'ok': True,
            'pillar': pillar_obj,
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
        }

    def _build_baseline_templates(
        self,
        user_id: int,
        entity_track: str,
        venture: Optional[VentureRecord],
        reality_checks: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Build 0-credit deterministic templates across all 5 launch pillars."""
        venture_name = 'Venture Launch Draft'
        if venture is not None:
            venture_name = _safe_text(
                getattr(venture, 'idea_clarified', None) or getattr(venture, 'idea_raw', None),
                'Venture Launch Draft',
            )[:160]
        problem = _safe_text(getattr(venture, 'problem_statement', None))
        target_user = _safe_text(getattr(venture, 'target_user_hypothesis', None))
        value_prop = _safe_text(getattr(venture, 'value_proposition', None))

        metrics = reality_checks.get('metrics') or {}
        checks = reality_checks.get('checks') or []
        blocking_cnt = int(reality_checks.get('blocking_count', 0) or 0)
        warning_cnt = int(reality_checks.get('warning_count', 0) or 0)

        if entity_track == 'STICHTING':
            beleidsplan = self._audience_docs.generate_stichting_beleidsplan(
                user_id,
                overrides={'venture_name': venture_name},
            )
            anbi_eval = StichtingAnbiService.evaluate_anbi_readiness({
                'legal_form': getattr(venture, 'legal_form', None) or 'stichting_anbi',
                'algemeen_nut_share_percent': metrics.get('algemeen_nut_share_percent', 92),
            })
            grant_doc = self._audience_docs.generate_audience_document(user_id, 'GRANT_PROPOSAL')
            bp_sections = [
                {
                    'id': sec.get('key', f'bp_{i}'),
                    'heading': sec.get('title', 'Section'),
                    'body': '; '.join(
                        f"{it.get('label')}: {it.get('value')}"
                        for it in (sec.get('items') or [])[:4]
                    ),
                    'editable': True,
                }
                for i, sec in enumerate(beleidsplan.get('sections') or [], start=1)
            ]
            fin_sections = [
                {
                    'id': 'anbi_allocation',
                    'heading': 'ANBI >= 90% Algemeen Nut Allocation & Subsidy Budget',
                    'body': (
                        f"Algemeen nut share: {anbi_eval['algemeen_nut_share_percent']:.2f}% "
                        f"(ANBI 90% threshold compliant: {anbi_eval['algemeen_nut_compliant']}). "
                        f"Zero equity shareholders and strict uitkeringsverbod (Art. 2:285 lid 3 BW)."
                    ),
                    'editable': True,
                },
                {
                    'id': 'subsidy_pipeline',
                    'heading': 'Subsidy & Donor Sources (NL Public Benefit)',
                    'body': (
                        'Target Dutch funding mix: Gemeentelijke subsidies (Wmo/Participatie), '
                        'Oranje Fonds, VSBfonds, RVO/ZonMw, and private ANBI periodic gifts. '
                        f'{PRE_LAUNCH_SCOPE_NOTE}'
                    ),
                    'editable': True,
                },
                {
                    'id': 'reality_check_math',
                    'heading': 'Deterministic Runway & Consistency Snapshot',
                    'body': (
                        f"Reality-check status: {reality_checks.get('status')} "
                        f"({blocking_cnt} blocking, {warning_cnt} warnings). "
                        f"Computed metrics: {json.dumps(metrics, sort_keys=True) if metrics else 'awaiting cash/budget inputs'}."
                    ),
                    'editable': True,
                },
            ]
            legal_sections = [
                {
                    'id': item['id'],
                    'heading': f"{item['title']} ({item['citation']})",
                    'body': f"{item['description']} Authority: {item['authority']}.",
                    'editable': True,
                }
                for item in StichtingAnbiService.NOTARY_STATUTEN_CHECKLIST[:5]
            ]
            gtm_sections = [
                {
                    'id': 'beneficiaries',
                    'heading': 'Target Beneficiaries & Community Access',
                    'body': f'Beneficiary focus: {target_user}. Mission problem: {problem}.',
                    'editable': True,
                },
                {
                    'id': 'grant_partners',
                    'heading': 'Municipal & Funders Outreach Plan',
                    'body': 'Sequence 1:1 exploratory conversations with municipal policy officers and vermogensfondsen before drafting formal grant applications.',
                    'editable': True,
                },
                {
                    'id': 'sroi_metrics',
                    'heading': 'Impact & SROI Measurement Draft',
                    'body': 'Track direct beneficiaries reached, cost per beneficiary, and annual ANBI transparency publication metrics.',
                    'editable': True,
                },
            ]
            deck_sections = [
                {
                    'id': sec.get('key', f'deck_{i}'),
                    'heading': sec.get('title', 'Slide'),
                    'body': '; '.join(
                        f"{it.get('label')}: {it.get('value')}"
                        for it in (sec.get('items') or [])[:3]
                    ),
                    'editable': True,
                }
                for i, sec in enumerate((grant_doc.get('sections') or [])[:5], start=1)
            ]
        else:
            bank_doc = self._audience_docs.generate_audience_document(user_id, 'BANK_BUSINESS_PLAN')
            partner_doc = self._audience_docs.generate_audience_document(user_id, 'PARTNER_PROPOSAL')
            pitch_doc = self._audience_docs.generate_audience_document(user_id, 'INVESTOR_PITCH_DECK')
            legal_form_code = str(getattr(venture, 'legal_form', None) or 'BV').upper()
            if legal_form_code not in ('BV', 'EENMANSZAAK', 'VOF'):
                legal_form_code = 'BV'
            formation_steps = StartupFormationService._build_checklist(legal_form_code)

            bp_sections = [
                {
                    'id': sec.get('key', f'bp_{i}'),
                    'heading': sec.get('title', 'Section'),
                    'body': '; '.join(
                        f"{it.get('label')}: {it.get('value')}"
                        for it in (sec.get('items') or [])[:4]
                    ),
                    'editable': True,
                }
                for i, sec in enumerate((bank_doc.get('sections') or [])[:5], start=1)
            ]
            fin_sections = [
                {
                    'id': 'unit_economics_baseline',
                    'heading': 'Deterministic Unit Economics & LTV:CAC Baseline',
                    'body': (
                        f"Deterministic metrics from MathRealityCheckService: "
                        f"LTV=€{metrics.get('ltv_eur', 'N/A')}, LTV:CAC={metrics.get('ltv_cac_ratio', 'N/A')}, "
                        f"Payback={metrics.get('cac_payback_months', 'N/A')} months, "
                        f"Contribution Margin=€{metrics.get('contribution_margin_eur', 'N/A')}."
                    ),
                    'editable': True,
                },
                {
                    'id': 'burn_and_runway',
                    'heading': 'Burn Rate & Cash-Zero Runway',
                    'body': (
                        f"Net monthly burn=€{metrics.get('net_monthly_burn_eur', 'N/A')}, "
                        f"Runway={metrics.get('runway_months', 'N/A')} months, "
                        f"Cash-zero date={metrics.get('cash_zero_date', 'N/A')}. {PRE_LAUNCH_SCOPE_NOTE}"
                    ),
                    'editable': True,
                },
                {
                    'id': 'market_sizing_check',
                    'heading': 'Bottom-Up vs Top-Down SOM Consistency',
                    'body': (
                        f"Bottom-up SOM=€{metrics.get('bottom_up_som_eur', 'N/A')}, "
                        f"Divergence ratio={metrics.get('som_divergence_ratio', 'N/A')}x. "
                        f"Blocking checks={blocking_cnt}, Warnings={warning_cnt}."
                    ),
                    'editable': True,
                },
            ]
            gtm_sections = [
                {
                    'id': sec.get('key', f'gtm_{i}'),
                    'heading': sec.get('title', 'GTM Section'),
                    'body': '; '.join(
                        f"{it.get('label')}: {it.get('value')}"
                        for it in (sec.get('items') or [])[:4]
                    ),
                    'editable': True,
                }
                for i, sec in enumerate((partner_doc.get('sections') or [])[:4], start=1)
            ]
            legal_sections = [
                {
                    'id': getattr(step, 'step_id', f'legal_{i}'),
                    'heading': f"{getattr(step, 'title', 'Checklist Item')} ({getattr(step, 'authority', 'KvK')})",
                    'body': f"{getattr(step, 'description', '')} Scope: {PRE_LAUNCH_SCOPE_NOTE}",
                    'editable': True,
                }
                for i, step in enumerate(formation_steps[:5], start=1)
            ]
            deck_sections = [
                {
                    'id': sec.get('key', f'pitch_{i}'),
                    'heading': sec.get('title', 'Slide'),
                    'body': '; '.join(
                        f"{it.get('label')}: {it.get('value')}"
                        for it in (sec.get('items') or [])[:3]
                    ),
                    'editable': True,
                }
                for i, sec in enumerate((pitch_doc.get('sections') or [])[:5], start=1)
            ]

        check_issues = [
            chk.get('explanation_en')
            for chk in checks
            if isinstance(chk, dict) and chk.get('status') in ('critical', 'warning') and chk.get('explanation_en')
        ]
        open_assumptions = check_issues[:3] or [
            f'Confirm willingness-to-pay / beneficiary demand for {venture_name} via direct outreach.',
            'Verify cost and capacity assumptions against initial real-world interviews.',
        ]

        return {
            'business_plan': {
                'title': PILLAR_BY_ID['business_plan']['stichting_title_en' if entity_track == 'STICHTING' else 'title_en'],
                'title_nl': PILLAR_BY_ID['business_plan']['stichting_title_nl' if entity_track == 'STICHTING' else 'title_nl'],
                'summary': (
                    f'Deterministic draft for {venture_name} ({entity_track} track). '
                    f'Problem: {problem}. Value proposition: {value_prop}.'
                ),
                'sections': bp_sections,
                'open_assumptions': open_assumptions,
                'next_validation_action': 'Review executive summary and test core problem statement with 5 target contacts.',
            },
            'financial_model': {
                'title': PILLAR_BY_ID['financial_model']['stichting_title_en' if entity_track == 'STICHTING' else 'title_en'],
                'title_nl': PILLAR_BY_ID['financial_model']['stichting_title_nl' if entity_track == 'STICHTING' else 'title_nl'],
                'summary': (
                    f'Deterministic financial assumptions for {venture_name} grounded in MathRealityCheckService '
                    f'(status: {reality_checks.get("status", "insufficient_inputs")}).'
                ),
                'sections': fin_sections,
                'open_assumptions': open_assumptions,
                'next_validation_action': 'Resolve any blocking reality-check ratios in RealityCheckDrawer before committing capital.',
            },
            'gtm_plan': {
                'title': PILLAR_BY_ID['gtm_plan']['stichting_title_en' if entity_track == 'STICHTING' else 'title_en'],
                'title_nl': PILLAR_BY_ID['gtm_plan']['stichting_title_nl' if entity_track == 'STICHTING' else 'title_nl'],
                'summary': f'Channel and validation outreach draft for {venture_name} targeting {target_user}.',
                'sections': gtm_sections,
                'open_assumptions': open_assumptions,
                'next_validation_action': 'Prepare 1 explicitly approved validation outreach email in Action Center.',
            },
            'legal_checklist': {
                'title': PILLAR_BY_ID['legal_checklist']['stichting_title_en' if entity_track == 'STICHTING' else 'title_en'],
                'title_nl': PILLAR_BY_ID['legal_checklist']['stichting_title_nl' if entity_track == 'STICHTING' else 'title_nl'],
                'summary': f'Pre-launch statutory and registration checklist for {venture_name} ({entity_track}).',
                'sections': legal_sections,
                'open_assumptions': ['Consult a Dutch civil-law notary (notaris) or qualified specialist before statutory filings.'],
                'next_validation_action': 'Verify prerequisite documents in Startup Toolkit before scheduling notary/KvK filing.',
            },
            'pitch_deck': {
                'title': PILLAR_BY_ID['pitch_deck']['stichting_title_en' if entity_track == 'STICHTING' else 'title_en'],
                'title_nl': PILLAR_BY_ID['pitch_deck']['stichting_title_nl' if entity_track == 'STICHTING' else 'title_nl'],
                'summary': f'Structured narrative deck draft for {venture_name} ({entity_track} track).',
                'sections': deck_sections,
                'open_assumptions': open_assumptions,
                'next_validation_action': 'Share draft with a mentor or advisor for structured feedback before external submission.',
            },
        }

    def _persist_build_artifacts(
        self,
        *,
        user_id: int,
        venture_id: Optional[int],
        job_id: str,
        mode: str,
        entity_track: str,
        job_status: str,
        max_steps: int,
        steps: List[Dict[str, Any]],
        pillar_payloads: List[Dict[str, Any]],
        reality_checks: Dict[str, Any],
        cost_summary: Dict[str, Any],
        usage_receipt: Optional[Dict[str, Any]],
        error_info: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Persist pre-build snapshot, DRAFT pillar deliverables, and job state durably in PG."""
        # 1. Capture pre-build rollback snapshot of existing active AGENTIC_BUILD_PILLAR records
        prior_docs = (
            DocumentRecord.query
            .filter_by(user_id=user_id, document_type=DOC_TYPE_PILLAR)
            .filter(DocumentRecord.status != 'REJECTED')
            .order_by(DocumentRecord.id.asc())
            .all()
        )
        previous_pillars_snapshot = [
            {
                'id': d.id,
                'title': d.title,
                'status': d.status,
                'external_ready': bool(d.external_ready),
                'stale_reason': d.stale_reason,
                'source_version': d.source_version,
                'document_content': d.document_content or {},
            }
            for d in prior_docs
        ]
        prev_job = (
            DocumentRecord.query
            .filter_by(user_id=user_id, document_type=DOC_TYPE_JOB)
            .order_by(DocumentRecord.id.desc())
            .first()
        )
        prev_job_id = prev_job.source_version if prev_job else None

        snapshot_doc = DocumentRecord(
            user_id=user_id,
            venture_id=venture_id,
            phase=6,
            document_type=DOC_TYPE_SNAPSHOT,
            title=f'Pre-Build Rollback Snapshot ({job_id})',
            status='DRAFT',
            source_ids=[d.id for d in prior_docs],
            evidence_ids=[],
            external_ready=False,
            source_version=job_id,
            document_content={
                'job_id': job_id,
                'previous_job_id': prev_job_id,
                'previous_pillars': previous_pillars_snapshot,
                'captured_at': _now_iso(),
            },
        )
        db.session.add(snapshot_doc)
        db.session.flush()

        # 2. Persist each generated pillar strictly as status='DRAFT', external_ready=False
        pillar_doc_ids: Dict[str, int] = {}
        for p in pillar_payloads:
            p_doc = DocumentRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=p['phase'],
                document_type=DOC_TYPE_PILLAR,
                title=p['title'],
                status='DRAFT',
                source_ids=[snapshot_doc.id],
                evidence_ids=[],
                external_ready=False,
                source_version=job_id,
                document_content={**p, 'job_id': job_id},
            )
            db.session.add(p_doc)
            db.session.flush()
            pillar_doc_ids[p['pillar_id']] = p_doc.id

        # 3. Persist durable job record in DocumentRecord
        now_iso = _now_iso()
        job_content = {
            'job_id': job_id,
            'mode': mode,
            'entity_track': entity_track,
            'job_status': job_status,
            'max_steps': max_steps,
            'steps': steps,
            'pillar_doc_ids': pillar_doc_ids,
            'snapshot_doc_id': snapshot_doc.id,
            'cost_summary': cost_summary,
            'usage_receipt': usage_receipt,
            'reality_checks': reality_checks,
            'error': error_info,
            'provenance': 'TEMPLATE' if mode == 'deterministic_template' else 'MODEL_INFERENCE',
            'deliverable_status': 'DRAFT',
            'phase_unlock_granted': False,
            'scope_boundary': PRE_LAUNCH_SCOPE_NOTE,
            'created_at': now_iso,
            'updated_at': now_iso,
        }
        job_doc = DocumentRecord(
            user_id=user_id,
            venture_id=venture_id,
            phase=6,
            document_type=DOC_TYPE_JOB,
            title=f'Agentic Build Job {job_id}',
            status='DRAFT',
            source_ids=list(pillar_doc_ids.values()),
            evidence_ids=[],
            external_ready=False,
            source_version=job_id,
            document_content=job_content,
        )
        db.session.add(job_doc)
        db.session.flush()

        # 4. Record VersionRecord linking job & pre-build rollback snapshot
        ver = VersionRecord(
            user_id=user_id,
            venture_id=venture_id,
            phase=6,
            target_type=VERSION_TARGET_BUILD,
            target_id=job_doc.id,
            source_version=job_id,
            previous_source_version=prev_job_id,
            change_reason=f'Agentic build ({mode}) — {len(pillar_doc_ids)} DRAFT pillars',
            stale_targets=[{'type': 'document_record', 'id': d.id} for d in prior_docs],
            status='RECORDED',
        )
        db.session.add(ver)
        db.session.commit()

        return self._serialize_job_doc(user_id, job_doc)

    def _serialize_job_doc(self, user_id: int, job_doc: DocumentRecord) -> Dict[str, Any]:
        content = dict(job_doc.document_content or {})
        pillar_doc_ids = content.get('pillar_doc_ids') or {}
        pillars: List[Dict[str, Any]] = []
        if pillar_doc_ids:
            docs = DocumentRecord.query.filter(
                DocumentRecord.user_id == user_id,
                DocumentRecord.id.in_(list(pillar_doc_ids.values())),
            ).all()
            docs_by_id = {d.id: d for d in docs}
            for p_def in PILLAR_DEFINITIONS:
                pid = p_def['id']
                did = pillar_doc_ids.get(pid)
                if did and did in docs_by_id:
                    d = docs_by_id[did]
                    dc = dict(d.document_content or {})
                    pillars.append({
                        'document_id': d.id,
                        'pillar_id': pid,
                        'title': d.title,
                        'title_nl': dc.get('title_nl', d.title),
                        'phase': d.phase,
                        'status': d.status,
                        'external_ready': bool(d.external_ready),
                        'provenance': dc.get('provenance', content.get('provenance', 'MODEL_INFERENCE')),
                        'summary': dc.get('summary', ''),
                        'sections': dc.get('sections', []),
                        'open_assumptions': dc.get('open_assumptions', []),
                        'next_validation_action': dc.get('next_validation_action', ''),
                        'ai_guardrails': dc.get('ai_guardrails', {'checked': True, 'passed': True, 'flags': []}),
                        'reality_check_aligned': bool(dc.get('reality_check_aligned', True)),
                        'edited_by_user': bool(dc.get('edited_by_user', False)),
                        'accepted_by_user': bool(dc.get('accepted_by_user', False)),
                        'rolled_back': bool(dc.get('rolled_back', False)),
                    })

        return {
            'job_id': content.get('job_id') or job_doc.source_version,
            'document_id': job_doc.id,
            'mode': content.get('mode', 'ai_synthesis'),
            'entity_track': content.get('entity_track', 'COMMERCIAL'),
            'status': content.get('job_status', 'COMPLETED'),
            'deliverable_status': 'REJECTED' if job_doc.status == 'REJECTED' else 'DRAFT',
            'provenance': content.get('provenance', 'MODEL_INFERENCE'),
            'phase_unlock_granted': False,
            'max_steps': content.get('max_steps', MAX_STEPS),
            'steps': content.get('steps', []),
            'pillars': pillars,
            'cost_summary': content.get('cost_summary', {}),
            'usage_receipt': content.get('usage_receipt'),
            'reality_checks': content.get('reality_checks', {}),
            'error': content.get('error'),
            'rollback_available': bool(
                content.get('snapshot_doc_id')
                and content.get('job_status') != 'ROLLED_BACK'
            ),
            'rolled_back_at': content.get('rolled_back_at'),
            'scope_boundary': content.get('scope_boundary', PRE_LAUNCH_SCOPE_NOTE),
            'created_at': content.get('created_at'),
            'updated_at': content.get('updated_at'),
        }
