"""
AssessmentToCanonicalArtifactSyncService
=========================================
Syncs assessment responses to canonical artifacts for all 7 phases.

IMPORTANT import rules (guard 81):
  - NEVER import from src.extensions -- use: from src.models.assessment import db
  - AssessmentResponse is in src.models.assessment, NOT src.models.assessment_response
  - Assessment responses use get_response_value(), NOT .answer
"""
from __future__ import annotations

import logging
from typing import Any, Dict

from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    db,
    lock_user_rows_for_update,
)
from src.services.assessment_response_contract import (
    completion_contract_gaps,
    completion_response_map,
)

logger = logging.getLogger(__name__)

def _rollback_failed_sync() -> None:
    """Release owner fences and restore the scoped session after sync failure."""
    try:
        db.session.rollback()
    except Exception as exc:
        logger.error(
            '[ArtifactSync] rollback failed error_type=%s',
            type(exc).__name__,
        )


def _coerce_str(value: Any) -> str:
    """Normalize a response value (list, dict, int, None, str) to a plain string."""
    if value is None:
        return ''
    if isinstance(value, list):
        parts = [str(v).strip() for v in value if v is not None and str(v).strip()]
        return ', '.join(parts)
    if isinstance(value, dict):
        return str(value.get('text') or value.get('value') or '').strip()
    return str(value).strip()


def _build_raw_resp_map(assessment_id: int) -> Dict[str, Any]:
    responses = AssessmentResponse.query.filter_by(
        assessment_id=assessment_id
    ).all()
    return {
        response.question_id: response.get_response_value()
        for response in responses
    }


def _current_completed_response_map(user_id: int, phase_id: str):
    assessment = Assessment.query.filter_by(
        user_id=user_id,
        phase_id=phase_id,
        is_completed=True,
    ).filter(Assessment.progress_percentage >= 100).first()
    if assessment is None:
        return None, None
    raw_map = _build_raw_resp_map(assessment.id)
    missing, invalid = completion_contract_gaps(phase_id, raw_map)
    if missing or invalid:
        return assessment, None
    return assessment, completion_response_map(phase_id, raw_map)


class AssessmentToCanonicalArtifactSyncService:
    """Syncs assessment responses into canonical artifacts for all phases."""

    def sync_all(self, user_id: int) -> Dict[str, Any]:
        from src.models.founder_profile import FounderReadinessProfile

        profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id,
            is_latest=True,
        ).first()
        phase1_result = {
            'synced': False,
            'reason': (
                'canonical_phase1_profile_present'
                if profile is not None
                else 'canonical_phase1_submit_required'
            ),
        }
        if profile is not None:
            phase1_result['profile_id'] = profile.id

        results = {'self_discovery': phase1_result}
        results['idea_discovery'] = self.sync_phase2_venture_record(user_id)
        results['market_research'] = self.sync_phase3_market_context(user_id)
        for phase_id in (
            'business_pillars',
            'product_concept_testing',
            'business_development',
            'business_prototype_testing',
        ):
            results[phase_id] = {
                'synced': False,
                'reason': 'ai_generated_artifact_no_direct_sync',
            }
        return results

    def sync_phase2_venture_record(self, user_id: int) -> Dict[str, Any]:
        """Sync a completed assessment through the canonical Phase 2 service."""
        try:
            lock_user_rows_for_update({user_id})
            assessment, raw_map = _current_completed_response_map(
                user_id,
                'idea_discovery',
            )
            if not assessment:
                return {'synced': False, 'reason': 'assessment_not_complete'}

            if raw_map is None:
                return {
                    'synced': False,
                    'reason': 'current_questionnaire_contract_required',
                }
            resp_map = {
                question_id: _coerce_str(value)
                for question_id, value in raw_map.items()
            }
            from src.services.phase2_artifact_service import (
                Phase2ArtifactService,
                phase2_service_responses,
            )

            normalized = phase2_service_responses(resp_map)
            if not (
                normalized.get('idea_description')
                or normalized.get('problem_description')
            ):
                return {
                    'synced': False,
                    'reason': 'insufficient_data_from_assessment',
                }

            artifact = Phase2ArtifactService().persist(
                user_id=user_id,
                responses=resp_map,
            )
            db.session.commit()
            logger.info(
                '[ArtifactSync] Persisted Phase 2 artifacts venture_id=%s '
                'user_id=%d venture_created=%s assumptions_created=%s',
                artifact.venture.id,
                user_id,
                artifact.venture_created,
                artifact.assumptions_created,
            )
            return {
                'synced': True,
                'created': artifact.venture_created,
                'upserted': not artifact.venture_created,
                'venture_id': artifact.venture.id,
                'cvc_generated': artifact.phase_result.cvc_generated,
                'assumptions_created': artifact.assumptions_created,
                'assumptions_updated': artifact.assumptions_updated,
            }

        except Exception as exc:
            _rollback_failed_sync()
            logger.error(
                '[ArtifactSync] Phase 2 sync failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {'synced': False, 'error': 'exception'}

    def sync_phase3_market_context(self, user_id: int) -> Dict[str, Any]:
        try:
            lock_user_rows_for_update({user_id})
            assessment, raw_map = _current_completed_response_map(
                user_id,
                'market_research',
            )
            if not assessment:
                return {'synced': False, 'reason': 'assessment_not_complete'}

            if raw_map is None:
                return {
                    'synced': False,
                    'reason': 'current_questionnaire_contract_required',
                }
            segment = _coerce_str(raw_map.get('primary-persona')).strip()

            if not segment:
                return {'synced': False, 'reason': 'no_segment_in_assessment_responses'}

            try:
                from src.models.market_research import MarketContext
            except ImportError:
                return {'synced': False, 'reason': 'MarketContext_model_not_available'}

            ctx = MarketContext.query.filter_by(user_id=user_id).first()
            if ctx and (ctx.target_segment or '').strip():
                return {'synced': False, 'reason': 'market_context_segment_already_set'}

            if not ctx:
                ctx = MarketContext(user_id=user_id, target_segment=segment)
                db.session.add(ctx)
            else:
                ctx.target_segment = segment
            db.session.commit()
            return {'synced': True, 'segment': segment}

        except Exception as exc:
            _rollback_failed_sync()
            logger.error(
                '[ArtifactSync] Phase 3 sync failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {'synced': False, 'error': 'exception'}
