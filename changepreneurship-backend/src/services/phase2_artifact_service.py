"""Atomic Phase 2 venture/CVC persistence shared by every completion path."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from src.models.assessment import db
from src.models.venture_record import (
    VENTURE_STATUS_CLARIFIED,
    VENTURE_STATUS_DRAFT,
    VentureRecord,
)
from src.models.vos_records import AssumptionRecord
from src.services.assumption_tracker import (
    ASSUMPTION_TYPE_HYPOTHESIS,
    PROVENANCE_AI_PROVIDER,
    PROVENANCE_EVIDENCE,
    PROVENANCE_LEGACY_UNKNOWN,
    PROVENANCE_TEMPLATE,
    normalize_assumption_dict,
    normalize_assumption_list,
)
from src.services.phase2_idea_service import Phase2IdeaService, Phase2Result
from src.services.sector_taxonomy import SECTOR_IDS


TEMPLATE_SOURCE_VERSION = 'phase2_cvc_template_v1'


@dataclass(frozen=True)
class Phase2ArtifactResult:
    venture: VentureRecord
    phase_result: Phase2Result
    venture_created: bool
    assumptions_created: int
    assumptions_updated: int


def phase2_service_responses(responses: dict[str, Any]) -> dict[str, Any]:
    """Map canonical assessment question IDs to the Phase 2 rule contract."""
    problem_experiences = str(
        responses.get('problem-experiences')
        or responses.get('problem_experiences')
        or responses.get('problem_description')
        or responses.get('problem_defined')
        or ''
    ).strip()
    problem_observation = str(
        responses.get('problem-observation')
        or responses.get('problem_observation')
        or ''
    ).strip()
    idea_description = str(
        responses.get('idea_description')
        or responses.get('idea-description')
        or '\n\n'.join(
            part for part in (problem_experiences, problem_observation) if part
        )
    ).strip()
    target_user = str(
        responses.get('target_user_description')
        or responses.get('target_user')
        or responses.get('target-customer')
        or responses.get('target_customer')
        or ''
    ).strip()
    value_proposition = str(
        responses.get('value_prop')
        or responses.get('value_proposition')
        or responses.get('value-proposition')
        or ''
    ).strip()
    first_use_case = str(
        responses.get('first_use_case')
        or problem_observation
        or ''
    ).strip()

    normalized = dict(responses)
    normalized.update({
        'idea_description': idea_description,
        'problem_description': problem_experiences or idea_description,
        'target_user_description': target_user,
        'value_prop': value_proposition,
        'first_use_case': first_use_case,
        'current_phase': 2,
    })
    return normalized


def _merge_template_assumptions(existing, generated):
    normalized_existing = normalize_assumption_list(
        existing,
        default_provenance=PROVENANCE_LEGACY_UNKNOWN,
    )
    by_id = {
        item.get('id'): item
        for item in normalized_existing
        if item.get('id')
    }
    by_claim = {
        str(item.get('claim') or '').strip(): item
        for item in normalized_existing
        if str(item.get('claim') or '').strip()
    }
    merged = []
    consumed_existing_ids = set()
    generated_ids = set()
    for generated_item in normalize_assumption_list(
        generated,
        default_provenance=PROVENANCE_TEMPLATE,
    ):
        generated_id = generated_item.get('id')
        generated_claim = str(generated_item.get('claim') or '').strip()
        if generated_id:
            generated_ids.add(generated_id)
        previous = by_claim.get(generated_claim)
        if previous is None:
            id_match = by_id.get(generated_id)
            if (
                id_match is not None
                and str(id_match.get('claim') or '').strip() == generated_claim
            ):
                previous = id_match
        if previous:
            consumed_existing_ids.add(id(previous))
            for key in (
                'tested',
                'test_result',
                'tested_at',
                'supporting_evidence',
                'evidence_ids',
            ):
                if key in previous:
                    generated_item[key] = previous[key]
            if (
                previous.get('provenance') in {
                    PROVENANCE_EVIDENCE,
                    PROVENANCE_AI_PROVIDER,
                }
                and previous.get('evidence_ids')
            ):
                generated_item['assumption_type'] = previous['assumption_type']
                generated_item['provenance'] = previous['provenance']
        merged.append(generated_item)

    # Preserve manually-created and evidence-derived claims. Superseded template
    # rows are deliberately not carried forward because their wording may refer
    # to an earlier target user and their evidence cannot validate a new claim.
    for existing_item in normalized_existing:
        if id(existing_item) in consumed_existing_ids:
            continue
        if (
            existing_item.get('provenance') == PROVENANCE_TEMPLATE
            and existing_item.get('id') in generated_ids
        ):
            continue
        merged.append(existing_item)
    return merged


class Phase2ArtifactService:
    """Build and stage VentureRecord plus starter assumptions in one session."""

    def __init__(self, idea_service: Phase2IdeaService | None = None):
        self.idea_service = idea_service or Phase2IdeaService()

    def persist(
        self,
        *,
        user_id: int,
        responses: dict[str, Any],
        phase_result: Phase2Result | None = None,
    ) -> Phase2ArtifactResult:
        normalized_responses = phase2_service_responses(responses)
        sector = str(normalized_responses.get('sector_family') or '').strip()
        if sector not in SECTOR_IDS:
            sector = None
        result = phase_result or self.idea_service.evaluate_idea_clarity(
            normalized_responses
        )
        if result.can_generate_cvc and not result.cvc_generated:
            result = self.idea_service.generate_cvc_from_responses(
                normalized_responses,
                result,
            )

        venture, created = VentureRecord.get_or_create_active(
            user_id,
            version=1,
            idea_raw=normalized_responses.get('idea_description', ''),
            idea_clarified=(
                normalized_responses.get('idea_description', '')
                if result.cvc_generated
                else ''
            ),
            problem_statement=result.problem_statement,
            target_user_hypothesis=result.target_user_hypothesis,
            value_proposition=result.value_proposition,
            venture_type=result.venture_type_hint,
            sector=sector,
            assumptions=[],
            open_questions=result.open_questions,
            status=(
                VENTURE_STATUS_CLARIFIED
                if result.cvc_generated
                else VENTURE_STATUS_DRAFT
            ),
        )

        if normalized_responses.get('idea_description'):
            venture.idea_raw = normalized_responses['idea_description']
        if result.problem_statement:
            venture.problem_statement = result.problem_statement
        if result.target_user_hypothesis:
            venture.target_user_hypothesis = result.target_user_hypothesis
        if result.value_proposition:
            venture.value_proposition = result.value_proposition
        if result.venture_type_hint:
            venture.venture_type = result.venture_type_hint
        if sector:
            venture.sector = sector
        if result.open_questions:
            venture.open_questions = result.open_questions
        if result.cvc_generated:
            venture.idea_clarified = normalized_responses.get(
                'idea_description',
                '',
            )
            venture.assumptions = _merge_template_assumptions(
                venture.assumptions,
                result.assumptions,
            )
            venture.status = VENTURE_STATUS_CLARIFIED
        else:
            venture.assumptions = normalize_assumption_list(
                venture.assumptions,
                default_provenance=PROVENANCE_LEGACY_UNKNOWN,
            )

        venture.updated_at = datetime.utcnow()
        db.session.flush()

        created_count = 0
        updated_count = 0
        for item in result.assumptions or []:
            normalized = normalize_assumption_dict(
                item,
                default_provenance=PROVENANCE_TEMPLATE,
            )
            claim = str(normalized.get('claim') or '').strip()[:500]
            if not claim:
                continue
            source_version = (
                f"{TEMPLATE_SOURCE_VERSION}:{normalized.get('id')}"
                if normalized.get('id')
                else TEMPLATE_SOURCE_VERSION
            )
            record = AssumptionRecord.query.filter_by(
                user_id=user_id,
                venture_id=venture.id,
                phase=2,
                assumption_text=claim,
            ).first()
            if record is None:
                record = AssumptionRecord.query.filter_by(
                    user_id=user_id,
                    venture_id=venture.id,
                    phase=2,
                    source_version=source_version,
                ).first()
            if record is None:
                record = AssumptionRecord(
                    user_id=user_id,
                    venture_id=venture.id,
                    phase=2,
                    assumption_text=claim,
                    assumption_type=ASSUMPTION_TYPE_HYPOTHESIS,
                    status='UNTESTED',
                    provenance=PROVENANCE_TEMPLATE,
                    source_version=source_version,
                )
                db.session.add(record)
                created_count += 1
            elif record.provenance in {
                PROVENANCE_TEMPLATE,
                PROVENANCE_LEGACY_UNKNOWN,
            }:
                record.assumption_type = ASSUMPTION_TYPE_HYPOTHESIS
                record.provenance = PROVENANCE_TEMPLATE
                record.source_version = source_version
                record.assumption_text = claim
                if not record.evidence_ids:
                    record.status = 'UNTESTED'
                updated_count += 1

        db.session.flush()
        from src.services.idea_record_service import append_idea_snapshot
        append_idea_snapshot(venture, 'PHASE2_ASSESSMENT')
        return Phase2ArtifactResult(
            venture=venture,
            phase_result=result,
            venture_created=created,
            assumptions_created=created_count,
            assumptions_updated=updated_count,
        )
