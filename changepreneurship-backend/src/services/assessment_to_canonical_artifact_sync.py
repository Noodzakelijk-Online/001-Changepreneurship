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

from src.models.assessment import db, Assessment, AssessmentResponse

logger = logging.getLogger(__name__)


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


def _build_resp_map(assessment_id: int) -> Dict[str, str]:
    """Build {question_id: normalized_string_value} using get_response_value()."""
    responses = AssessmentResponse.query.filter_by(assessment_id=assessment_id).all()
    return {r.question_id: _coerce_str(r.get_response_value()) for r in responses}


class AssessmentToCanonicalArtifactSyncService:
    """Syncs assessment responses into canonical artifacts for all phases."""

    def sync_all(self, user_id: int) -> Dict[str, Any]:
        results = {}
        results['self_discovery'] = self.sync_phase1_founder_profile(user_id)
        results['idea_discovery']  = self.sync_phase2_venture_record(user_id)
        results['market_research'] = self.sync_phase3_market_context(user_id)
        for p in ('business_pillars', 'product_concept_testing', 'business_development', 'business_prototype_testing'):
            results[p] = {'synced': False, 'reason': 'ai_generated_artifact_no_direct_sync'}
        return results

    def sync_phase1_founder_profile(self, user_id: int) -> Dict[str, Any]:
        try:
            from src.models.founder_profile import FounderReadinessProfile
            existing = FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True).first()
            if existing:
                return {'synced': False, 'reason': 'profile_already_exists', 'profile_id': existing.id}
            assessment = Assessment.query.filter_by(
                user_id=user_id, phase_id='self_discovery'
            ).filter(Assessment.progress_percentage >= 100).first()
            if not assessment:
                return {'synced': False, 'reason': 'assessment_not_complete'}
            profile, created = FounderReadinessProfile.create_latest(
                user_id,
                replace=False,
                # Minimal but valid profile for legacy users who completed the
                # old generic SelfDiscoveryAssessment flow before /phase1/submit
                # existed. Do not pass non-model fields here; that was breaking
                # recovery and keeping Phase 1 stuck in DRAFT_COMPLETE.
                financial_readiness_score=50,
                financial_readiness_level=1,
                time_capacity_score=50,
                time_capacity_level=1,
                personal_stability_score=50,
                personal_stability_level=1,
                motivation_quality_score=50,
                motivation_quality_level=1,
                skills_experience_score=50,
                skills_experience_level=1,
                founder_idea_fit_score=50,
                founder_idea_fit_level=1,
                founder_market_fit_score=50,
                founder_market_fit_level=1,
                idea_clarity_score=50,
                idea_clarity_level=1,
                market_validity_score=50,
                market_validity_level=1,
                business_model_score=50,
                business_model_level=1,
                legal_employment_score=50,
                legal_employment_level=1,
                health_energy_score=50,
                health_energy_level=1,
                network_mentorship_score=50,
                network_mentorship_level=1,
                overall_readiness_level=1,
                recommended_route='CONTINUE',
                active_blockers=[],
                compensation_rules_applied=[],
                burnout_signal=False,
                overload_signal=False,
            )
            if not created:
                return {
                    'synced': False,
                    'reason': 'profile_already_exists',
                    'profile_id': profile.id,
                }
            db.session.commit()
            logger.info('[ArtifactSync] Created minimal FounderReadinessProfile for user_id=%d', user_id)
            return {'synced': True, 'profile_id': profile.id, 'note': 'minimal_profile_created'}
        except Exception as exc:
            logger.error(
                '[ArtifactSync] Phase 1 sync failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {'synced': False, 'error': 'exception'}

    def sync_phase2_venture_record(self, user_id: int) -> Dict[str, Any]:
        """
        Sync assessment responses into VentureRecord for Phase 2.
        Handles both new QIDs (IdeaDiscoveryAssessment.jsx) and legacy QIDs.
        Creates VentureRecord if missing; upserts any empty canonical fields.

        Current frontend QIDs (IdeaDiscoveryAssessment.jsx):
          problem-experiences  -> problem_statement (also contributes to idea_raw)
          problem-observation  -> idea_raw supplement
          value-proposition    -> value_proposition
          target-customer      -> target_user_hypothesis
          opportunity-criteria -> (scoring only, ignored)

        Legacy QIDs:
          idea-description     -> idea_raw
          problem-statement    -> problem_statement (fallback)
          venture-type         -> venture_type
          motivation           -> founder_motivation_summary
        """
        try:
            assessment = Assessment.query.filter_by(
                user_id=user_id, phase_id='idea_discovery'
            ).filter(Assessment.progress_percentage >= 100).first()
            if not assessment:
                return {'synced': False, 'reason': 'assessment_not_complete'}

            resp_map = _build_resp_map(assessment.id)

            problem_experiences = resp_map.get('problem-experiences', '')
            problem_observation = resp_map.get('problem-observation', '')
            idea_description    = resp_map.get('idea-description', '')
            problem_leg         = resp_map.get('problem-statement', '')
            target_user         = resp_map.get('target-customer', '')
            value_prop          = resp_map.get('value-proposition', '')
            venture_type        = (resp_map.get('venture-type', '') or 'FOR_PROFIT').upper()
            motivation          = resp_map.get('motivation', '')

            idea_parts = [p for p in [problem_experiences, problem_observation, idea_description] if p]
            idea_raw = '\n\n'.join(idea_parts)
            problem_statement = problem_experiences or problem_leg or idea_raw

            _VALID_TYPES = {'FOR_PROFIT', 'NON_PROFIT', 'SOCIAL_ENTERPRISE', 'COOPERATIVE', 'HYBRID'}
            if venture_type not in _VALID_TYPES:
                venture_type = 'FOR_PROFIT'

            from src.models.venture_record import VentureRecord, VENTURE_STATUS_DRAFT
            if not idea_raw and not problem_statement:
                existing = VentureRecord.query.filter_by(
                    user_id=user_id, is_active=True
                ).first()
                if not existing:
                    return {'synced': False, 'reason': 'insufficient_data_from_assessment'}
                created = False
            else:
                existing, created = VentureRecord.get_or_create_active(
                    user_id,
                    version=1,
                    status=VENTURE_STATUS_DRAFT,
                    idea_raw=idea_raw or problem_statement,
                    idea_clarified=idea_raw,
                    problem_statement=problem_statement,
                    target_user_hypothesis=target_user,
                    value_proposition=value_prop,
                    venture_type=venture_type,
                    founder_motivation_summary=motivation,
                )
                if created:
                    db.session.commit()
                    logger.info('[ArtifactSync] Created VentureRecord for user_id=%d', user_id)
                    return {'synced': True, 'created': True, 'venture_id': existing.id}

            updated_fields = []
            if not (existing.idea_raw or '').strip() and idea_raw:
                existing.idea_raw = idea_raw
                updated_fields.append('idea_raw')
            if not (existing.problem_statement or '').strip() and problem_statement:
                existing.problem_statement = problem_statement
                updated_fields.append('problem_statement')
            if not (existing.target_user_hypothesis or '').strip() and target_user:
                existing.target_user_hypothesis = target_user
                updated_fields.append('target_user_hypothesis')
            if not (existing.value_proposition or '').strip() and value_prop:
                existing.value_proposition = value_prop
                updated_fields.append('value_proposition')
            if not (existing.venture_type or '').strip() and venture_type:
                existing.venture_type = venture_type
                updated_fields.append('venture_type')

            if updated_fields:
                db.session.commit()
                logger.info('[ArtifactSync] Updated VentureRecord %s fields=%s for user_id=%d',
                            existing.id, updated_fields, user_id)
                return {'synced': True, 'upserted': True, 'venture_id': existing.id, 'updated_fields': updated_fields}

            return {'synced': False, 'reason': 'venture_record_already_complete', 'venture_id': existing.id}

        except Exception as exc:
            logger.error(
                '[ArtifactSync] Phase 2 sync failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {'synced': False, 'error': 'exception'}

    def sync_phase3_market_context(self, user_id: int) -> Dict[str, Any]:
        try:
            assessment = Assessment.query.filter_by(
                user_id=user_id, phase_id='market_research'
            ).filter(Assessment.progress_percentage >= 100).first()
            if not assessment:
                return {'synced': False, 'reason': 'assessment_not_complete'}

            resp_map = _build_resp_map(assessment.id)
            segment = (
                resp_map.get('target-segment') or resp_map.get('target_segment') or
                resp_map.get('market-segment') or resp_map.get('market_segment') or ''
            ).strip()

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
            logger.error(
                '[ArtifactSync] Phase 3 sync failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {'synced': False, 'error': 'exception'}
