"""
Venture Profile API ΓÇö Sprint 14 / Sprint 16
==============================================
CEO Concept: Cross-phase synthesis ΓÇö "Who are you, what are you building, and how far have you come?"
Sprint 16 adds: Founder Operating Matrix (all 13 dims + status labels), pattern tags,
                evidence breakdown, ai_narrative, operating_recommendation, phase gate statuses.

Endpoints:
  GET /api/v1/ventures/profile  ΓÇö full cross-phase venture profile (all deliverables)
  GET /api/v1/ventures/active   ΓÇö active VentureRecord only (for dashboard)
"""
import logging

from flask import Blueprint, jsonify

from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    db,
    lock_user_rows_for_update,
)
from src.models.business_development import BusinessDevData, VentureEnvironment
from src.models.business_pillars import BusinessPillarsData, BusinessPillarsBlueprint
from src.models.concept_testing import ConceptTestData, ConceptTestResult
from src.models.founder_profile import FounderReadinessProfile
from src.models.market_research import MarketContext, MarketValidityReport
from src.models.prototype_testing import PrototypeTestData, PrototypeTestResult
from src.services.phase4_pillars_service import Phase4PillarsService, PILLAR_KEYS
from src.services.phase5_concept_service import Phase5ConceptService
from src.services.phase6_business_dev_service import Phase6BusinessDevService
from src.services.phase7_prototype_service import assess_scale_readiness, generate_report
from src.services.professional_review_service import ProfessionalReviewService
from src.services.readiness_status import readiness_status_label as _level_label
from src.services.sector_taxonomy import SECTOR_BY_ID, resolve_launch_support_tier
from src.models.venture_record import (
    VentureRecord,
    VENTURE_STATUS_ARCHIVED, VENTURE_STATUS_DRAFT,
    VENTURE_STATUS_CLARIFIED, VENTURE_STATUS_VALIDATED,
    VENTURE_STATUS_TESTING, VENTURE_STATUS_OPERATIONAL,
    VENTURE_STATUS_PAUSED,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.public_error import public_error_message

logger = logging.getLogger(__name__)

_ENABLEMENT_PULSE_ERRORS = frozenset({
    'Capability pulse payload must be a JSON object',
    'venture_capital_intensity must be LOW, MEDIUM, HIGH, HARDWARE, REGULATED, or INVENTORY',
})

venture_profile_bp = Blueprint('venture_profile', __name__)

_ph4_svc = Phase4PillarsService()
_ph5_svc = Phase5ConceptService()
_ph6_svc = Phase6BusinessDevService()

# All 13 dimension names (includes legal_employment + health_energy added in Sprint 16)
_ALL_DIMENSIONS = [
    'financial_readiness',
    'time_capacity',
    'personal_stability',
    'motivation_quality',
    'skills_experience',
    'founder_idea_fit',
    'founder_market_fit',
    'idea_clarity',
    'market_validity',
    'business_model',
    'legal_employment',
    'health_energy',
    'network_mentorship',
]

# Human-readable labels for each dimension
_DIM_LABELS = {
    'financial_readiness':  'Financial Readiness',
    'time_capacity':        'Time & Capacity',
    'personal_stability':   'Personal Stability',
    'motivation_quality':   'Motivation & Purpose',
    'skills_experience':    'Skills & Experience',
    'founder_idea_fit':     'Founder-Idea Fit',
    'founder_market_fit':   'Founder-Market Fit',
    'idea_clarity':         'Idea Clarity',
    'market_validity':      'Market Validity',
    'business_model':       'Business Model',
    'legal_employment':     'Legal & Employment',
    'health_energy':        'Health & Energy',
    'network_mentorship':   'Network & Mentorship',
}

# Map level (0-5) ΓåÆ status label (CEO doc: HealthyΓåÆStrong, OKΓåÆAdequate, Warning, SoftBlock, HardBlock, HardStop)

# Evidence strength ordering (weakest ΓåÆ strongest)
_EVIDENCE_STRENGTHS = ['BELIEF', 'OPINION', 'AI_RESEARCH', 'DESK_RESEARCH', 'INDIRECT', 'DIRECT', 'BEHAVIORAL']


def _compute_pattern_tags(frp):
    """Derive pattern tags from dimension levels + signals. CEO doc section 5.5 tag list."""
    tags = []
    if frp is None:
        return tags

    def lvl(dim):
        v = getattr(frp, f'{dim}_level', None)
        return int(v) if v is not None else None

    # Financial constraint
    if lvl('financial_readiness') is not None and lvl('financial_readiness') >= 3:
        tags.append('Financial constraint')
    elif lvl('financial_readiness') == 2:
        tags.append('Financial watch')

    # Burnout / overload
    if getattr(frp, 'burnout_signal', False):
        tags.append('Burnout watch')
    if getattr(frp, 'overload_signal', False):
        tags.append('Overload risk')

    # Time constraint
    if lvl('time_capacity') is not None and lvl('time_capacity') >= 3:
        tags.append('Low time capacity')

    # Skills gap
    if lvl('skills_experience') is not None and lvl('skills_experience') >= 3:
        tags.append('Skills gap')

    # Network / mentor gap
    if lvl('network_mentorship') is not None and lvl('network_mentorship') >= 3:
        tags.append('Mentor needed')

    # Legal flag
    if lvl('legal_employment') is not None and lvl('legal_employment') >= 3:
        tags.append('Legal employment risk')

    # Health / energy flag
    if lvl('health_energy') is not None and lvl('health_energy') >= 2:
        tags.append('Health & energy watch')

    # Founder-idea / founder-market fit
    if lvl('founder_idea_fit') is not None and lvl('founder_idea_fit') >= 3:
        tags.append('Weak founder-idea fit')
    if lvl('founder_market_fit') is not None and lvl('founder_market_fit') >= 3:
        tags.append('Market access gap')

    # Vision strength (low motivation levels = strong dimension = level 0-1)
    if lvl('motivation_quality') is not None and lvl('motivation_quality') <= 1:
        tags.append('Vision strength')

    # Evidence weakness (market_validity high level)
    if lvl('market_validity') is not None and lvl('market_validity') >= 3:
        tags.append('Evidence weakness')

    # Business model gap
    if lvl('business_model') is not None and lvl('business_model') >= 3:
        tags.append('Business model gap')

    # Route-based tags
    route = (frp.recommended_route or '').upper()
    if route == 'STOP':
        tags.append('Hard Stop active')
    elif route == 'PAUSE':
        tags.append('Pause recommended')
    elif route == 'PIVOT':
        tags.append('Pivot signal')

    # Compensation applied
    if frp.compensation_rules_applied:
        tags.append('Compensated gaps present')

    return tags


def _compute_operating_recommendation(frp):
    """Derive a short operating recommendation from route + readiness level."""
    if frp is None:
        return None
    route = (frp.recommended_route or 'CONTINUE').upper()
    level = int(frp.overall_readiness_level or 0)

    if route == 'STOP' or level == 5:
        return 'Stop current direction. Address hard stops before any further venture activity.'
    if route == 'PAUSE' or level == 4:
        return 'Pause active development. Resolve hard blockers (financial, legal, personal) before proceeding.'
    if level == 3:
        return 'Proceed cautiously. Resolve soft blockers in parallel with low-risk validation steps.'
    if route == 'PIVOT':
        return 'Explore a strategic pivot. Current direction has significant unresolved gaps.'
    if level == 2:
        return 'Continue with monitoring. Watch-level dimensions need attention alongside validation.'
    return 'Continue. Focus on evidence collection and customer validation as the next priority.'


def _phase3_profile_summary(mvr):
    """Normalize current and legacy Phase 3 report verdicts for the profile API."""
    if mvr is None:
        return None

    report_data = mvr.report_data or {}
    return {
        'validity_score': report_data.get('validity_score'),
        'verdict': report_data.get('final_recommendation') or report_data.get('verdict'),
        'market_data': report_data.get('market_data'),
        'generated_at': mvr.generated_at.isoformat() if mvr.generated_at else None,
    }


def _phase4_profile_summary(blueprint):
    """Return the owner's saved Phase 4 blueprint for the venture profile UI."""
    if blueprint is None:
        return None
    data = blueprint.blueprint_data if isinstance(blueprint.blueprint_data, dict) else {}
    return {
        'coherence_score': blueprint.coherence_score,
        'ready_for_concept_testing': blueprint.ready_for_concept_testing,
        'generated_at': blueprint.generated_at.isoformat() if blueprint.generated_at else None,
        'blueprint_data': data,
    }


def _phase2_profile_summary(venture):
    """Return the saved Phase 2 concept and its working assumptions/questions."""
    if venture is None:
        return None
    sector = getattr(venture, 'sector', None)
    sector_label = SECTOR_BY_ID.get(sector, {}).get('label')
    review_signal = ProfessionalReviewService().detect_from_venture({
        'idea_description': getattr(venture, 'idea_raw', None),
        'problem_statement': getattr(venture, 'problem_statement', None),
        # Sector family labels are broad taxonomy terms (e.g. "food" or
        # "finance") and must not independently trigger a regulated-domain
        # signal. The sector resolver supplies its baseline support tier; this
        # detector only evaluates founder-authored venture descriptions.
        'sector': None,
        'product_description': getattr(venture, 'value_proposition', None),
        'target_market': getattr(venture, 'target_user_hypothesis', None),
    })
    professional_review_required = review_signal.get('is_regulated') is True
    return {
        'problem_statement': venture.problem_statement,
        'target_user_hypothesis': venture.target_user_hypothesis,
        'value_proposition': venture.value_proposition,
        'venture_type': venture.venture_type,
        'sector': sector,
        'sector_label': sector_label,
        'sector_support_tier': resolve_launch_support_tier(
            sector,
            requires_professional_review=professional_review_required,
        ),
        'sector_support_guidance': SECTOR_BY_ID.get(sector, {}).get('support'),
        'sector_professional_review_required': professional_review_required,
        'assumptions': venture.assumptions if isinstance(venture.assumptions, list) else [],
        'open_questions': venture.open_questions if isinstance(venture.open_questions, list) else [],
        'status': venture.status,
        'updated_at': venture.updated_at.isoformat() if venture.updated_at else None,
    }


@venture_profile_bp.get('/ventures/active')
@limiter.limit('120/minute')
def get_active_venture():
    """Return the active VentureRecord for the authenticated user (dashboard use)."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    venture = VentureRecord.query.filter_by(
        user_id=user.id, is_active=True
    ).order_by(VentureRecord.id.desc()).first()

    if not venture:
        return jsonify({'venture': None})

    return jsonify({'venture': {
        'id':                        venture.id,
        'status':                    venture.status,
        'type':                      venture.venture_type,
        'idea_raw':                  venture.idea_raw,
        'idea_clarified':            venture.idea_clarified,
        'problem_statement':         venture.problem_statement,
        'target_user_hypothesis':    venture.target_user_hypothesis,
        'value_proposition':         venture.value_proposition,
        'founder_motivation_summary': venture.founder_motivation_summary,
        'updated_at':                venture.updated_at.isoformat() if venture.updated_at else None,
    }})


@venture_profile_bp.get('/ventures/profile')
@limiter.limit('60/minute')
def get_venture_profile():
    """Return a full cross-phase synthesis profile for the authenticated user."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    uid = user.id

    # ΓöÇΓöÇ Venture (Phase 2 anchor) ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    venture = VentureRecord.query.filter_by(user_id=uid, is_active=True).order_by(
        VentureRecord.id.desc()
    ).first()

    venture_data = None
    if venture:
        venture_data = {
            'id':                        venture.id,
            'status':                    venture.status,
            'type':                      venture.venture_type,
            'idea_raw':                  venture.idea_raw,
            'idea_clarified':            venture.idea_clarified,
            'problem_statement':         venture.problem_statement,
            'target_user_hypothesis':    venture.target_user_hypothesis,
            'value_proposition':         venture.value_proposition,
            'founder_motivation_summary': venture.founder_motivation_summary,
            'updated_at':                venture.updated_at.isoformat() if venture.updated_at else None,
        }

    # ΓöÇΓöÇ Phase 1 deliverable ΓÇö Founder Readiness Profile + Founder Operating Matrix ΓöÇΓöÇ
    frp = FounderReadinessProfile.query.filter_by(
        user_id=uid, is_latest=True
    ).order_by(FounderReadinessProfile.id.desc()).first()

    phase1 = None
    founder_matrix = None
    if frp:
        # All 13 dimensions with score, level, status_label, display_name
        dims = {}
        for d in _ALL_DIMENSIONS:
            score = getattr(frp, f'{d}_score', None)
            level = getattr(frp, f'{d}_level', None)
            dims[d] = {
                'score':        score,
                'level':        level,
                'status_label': _level_label(level),
                'label':        _DIM_LABELS.get(d, d),
            }

        phase1 = {
            'overall_readiness_level':  frp.overall_readiness_level,
            'overall_status_label':     _level_label(frp.overall_readiness_level),
            'founder_type':             frp.founder_type,
            'recommended_route':        frp.recommended_route,
            'dimensions':               dims,
            'active_blockers':          frp.active_blockers or [],
            'compensation_rules':       frp.compensation_rules_applied or [],
            'burnout_signal':           bool(frp.burnout_signal),
            'overload_signal':          bool(frp.overload_signal),
            'detected_scenario':        frp.detected_scenario,
            'ai_narrative':             frp.ai_narrative,
            'ai_confidence':            frp.ai_confidence,
        }

        # Do not build a separate Founder Matrix here.
        # The canonical matrix is attached below from VentureStateService.

    # ΓöÇΓöÇ Phase 3 deliverable ΓÇö Market Validity Report ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    mvr = None
    if venture:
        mvr = MarketValidityReport.query.filter_by(
            user_id=uid, venture_id=venture.id
        ).order_by(MarketValidityReport.id.desc()).first()

    mkt_ctx = MarketContext.query.filter_by(user_id=uid).first()

    # Evidence breakdown by strength — read from EvidenceLedgerEntry (authoritative)
    from src.models.ecosystem import EvidenceLedgerEntry
    evidence_items = EvidenceLedgerEntry.query.filter_by(user_id=uid).all()
    evidence_count = len(evidence_items)
    evidence_by_strength = {}
    for item in evidence_items:
        s = item.strength or 'BELIEF'
        evidence_by_strength[s] = evidence_by_strength.get(s, 0) + 1

    # Share the deterministic evidence-strength rule with the internal
    # macro-dimension assessment so the two surfaces cannot drift.
    from src.services.macro_dimension_scoring import score_evidence_quality
    evidence_quality_score = score_evidence_quality(evidence_items)

    phase3 = _phase3_profile_summary(mvr)

    market = {
        'target_segment':       mkt_ctx.target_segment if mkt_ctx else None,
        'pain_intensity':       mkt_ctx.pain_intensity if mkt_ctx else None,
        'willingness_to_pay':   mkt_ctx.willingness_to_pay if mkt_ctx else None,
        'evidence_count':       evidence_count,
        'evidence_by_strength': evidence_by_strength,
        'evidence_quality_score': evidence_quality_score,
    }

    # ── Phase 4: Business Pillars Blueprint ────────────────────────────
    bpb = BusinessPillarsBlueprint.query.filter_by(user_id=uid).order_by(
        BusinessPillarsBlueprint.id.desc()
    ).first()

    if not bpb and venture:
        pillars_record = BusinessPillarsData.query.filter_by(user_id=uid).first()
        pillars = {}
        if pillars_record and pillars_record.pillars:
            pillars = {
                k: v for k, v in pillars_record.pillars.items()
                if k in PILLAR_KEYS or k == '_section_responses'
            }
        else:
            bp_assessment = (
                Assessment.query
                .filter_by(user_id=uid, phase_id='business_pillars', is_completed=True)
                .order_by(Assessment.started_at.desc())
                .first()
            )
            if bp_assessment:
                _Q_TO_PILLAR = {
                    'value-proposition-canvas':  'value_proposition',
                    'unique-selling-proposition': 'market_positioning',
                    'target-segments':           'customer_structure',
                    'segment-priority':          'customer_structure',
                    'business-model-canvas':     'operations',
                    'revenue-model':             'revenue_model',
                    'financial-projections':     'cost_structure',
                    'funding-strategy':          'cost_structure',
                    'key-resources':             'operations',
                    'key-partnerships':          'operations',
                    'customer-acquisition':      'delivery_model',
                    'marketing-channels':        'delivery_model',
                    'launch-timeline':           'success_metrics',
                }
                for r in AssessmentResponse.query.filter_by(assessment_id=bp_assessment.id).all():
                    pkey = _Q_TO_PILLAR.get(r.question_id)
                    if pkey and pkey not in pillars:
                        val = r.get_response_value()
                        if val:
                            pillars[pkey] = str(val)
        if pillars:
            try:
                coherence = _ph4_svc.assess_coherence(pillars)
                mkt_ctx4 = MarketContext.query.filter_by(user_id=uid).first()
                mvr_r4 = MarketValidityReport.query.filter_by(user_id=uid, venture_id=venture.id).first()
                bp_data = _ph4_svc.generate_blueprint(
                    venture_record=venture,
                    pillars=pillars,
                    market_data=mkt_ctx4.to_dict() if mkt_ctx4 else None,
                    mvr=mvr_r4.report_data if mvr_r4 else None,
                )
                bpb = BusinessPillarsBlueprint(
                    user_id=uid, venture_id=venture.id,
                    blueprint_data=bp_data,
                    coherence_score=coherence['coherence_score'],
                    ready_for_concept_testing=bp_data.get('ready_for_concept_testing', False),
                )
                db.session.add(bpb)
                db.session.commit()
            except Exception as _exc:
                logger.warning(
                    '[venture_profile] Phase 4 auto-gen failed uid=%d error_type=%s',
                    uid,
                    type(_exc).__name__,
                )
                bpb = None

    phase4 = _phase4_profile_summary(bpb)

    # ── Phase 5: Concept Test Result ───────────────────────────────────
    ctr = ConceptTestResult.query.filter_by(user_id=uid).order_by(
        ConceptTestResult.id.desc()
    ).first()

    if not ctr:
        p5_data_record = ConceptTestData.query.filter_by(user_id=uid).first()
        p5_responses = {}
        if p5_data_record and p5_data_record.responses:
            p5_responses = p5_data_record.responses
        else:
            p5_assessment = (
                Assessment.query
                .filter_by(user_id=uid, phase_id='product_concept_testing', is_completed=True)
                .order_by(Assessment.started_at.desc())
                .first()
            )
            if p5_assessment:
                p5_responses = {
                    r.question_id: r.get_response_value()
                    for r in AssessmentResponse.query.filter_by(assessment_id=p5_assessment.id).all()
                    if r.get_response_value()
                }
        if p5_responses:
            try:
                result_dict = _ph5_svc.generate_result(venture, p5_responses)
                ctr = ConceptTestResult(
                    user_id=uid,
                    venture_id=venture.id if venture else None,
                    result_data=result_dict,
                    adoption_signal=result_dict['adoption_signal'],
                    decision=result_dict['decision'],
                    ready_for_business_dev=result_dict['ready_for_business_dev'],
                )
                db.session.add(ctr)
                db.session.commit()
            except Exception as _exc:
                logger.warning(
                    '[venture_profile] Phase 5 auto-gen failed uid=%d error_type=%s',
                    uid,
                    type(_exc).__name__,
                )
                ctr = None

    phase5 = None
    if ctr:
        phase5 = {
            'adoption_signal':        ctr.adoption_signal,
            'decision':               ctr.decision,
            'ready_for_business_dev': ctr.ready_for_business_dev,
            'generated_at':           ctr.generated_at.isoformat() if ctr.generated_at else None,
        }

    # ── Phase 6: Venture Environment ───────────────────────────────────
    ve = VentureEnvironment.query.filter_by(user_id=uid).order_by(
        VentureEnvironment.id.desc()
    ).first()

    if not ve:
        p6_data_record = BusinessDevData.query.filter_by(user_id=uid).first()
        p6_responses = {}
        if p6_data_record and p6_data_record.responses:
            p6_responses = p6_data_record.responses
        else:
            p6_assessment = (
                Assessment.query
                .filter_by(user_id=uid, phase_id='business_development', is_completed=True)
                .order_by(Assessment.started_at.desc())
                .first()
            )
            if p6_assessment:
                p6_responses = {
                    r.question_id: r.get_response_value()
                    for r in AssessmentResponse.query.filter_by(assessment_id=p6_assessment.id).all()
                    if r.get_response_value()
                }
        if p6_responses:
            try:
                env_dict = _ph6_svc.generate_environment(venture, p6_responses)
                ve = VentureEnvironment(
                    user_id=uid,
                    venture_id=venture.id if venture else None,
                    environment_data=env_dict,
                    readiness_score=env_dict['readiness_score'],
                    operational_ready=env_dict['operational_ready'],
                    decision=env_dict['decision'],
                )
                db.session.add(ve)
                db.session.commit()
            except Exception as _exc:
                logger.warning(
                    '[venture_profile] Phase 6 auto-gen failed uid=%d error_type=%s',
                    uid,
                    type(_exc).__name__,
                )
                ve = None

    phase6 = None
    if ve:
        phase6 = {
            'readiness_score':   ve.readiness_score,
            'operational_ready': ve.operational_ready,
            'decision':          ve.decision,
            'generated_at':      ve.generated_at.isoformat() if ve.generated_at else None,
        }

    # ── Phase 7: Prototype Test Result ─────────────────────────────────
    ptr = PrototypeTestResult.query.filter_by(user_id=uid).order_by(
        PrototypeTestResult.id.desc()
    ).first()

    if not ptr:
        p7_data_record = PrototypeTestData.query.filter_by(user_id=uid).first()
        p7_responses = {}
        if p7_data_record and p7_data_record.responses:
            p7_responses = p7_data_record.responses
        else:
            p7_assessment = (
                Assessment.query
                .filter_by(user_id=uid, phase_id='business_prototype_testing', is_completed=True)
                .order_by(Assessment.started_at.desc())
                .first()
            )
            if p7_assessment:
                p7_responses = {
                    r.question_id: r.get_response_value()
                    for r in AssessmentResponse.query.filter_by(assessment_id=p7_assessment.id).all()
                    if r.get_response_value()
                }
        if p7_responses:
            try:
                venture_dict = {'venture_name': venture.idea_raw or 'Your Venture'} if venture else {}
                report_data = generate_report(venture_dict, p7_responses)
                assessment_result = assess_scale_readiness(p7_responses)
                ptr = PrototypeTestResult(
                    user_id=uid,
                    venture_id=venture.id if venture else None,
                    result_data=report_data,
                    scale_readiness=assessment_result['signal'],
                    scale_score=assessment_result['score'],
                    decision=report_data['decision'],
                    ready_to_scale=report_data.get('ready_to_scale', False),
                )
                db.session.add(ptr)
                db.session.commit()
            except Exception as _exc:
                logger.warning(
                    '[venture_profile] Phase 7 auto-gen failed uid=%d error_type=%s',
                    uid,
                    type(_exc).__name__,
                )
                ptr = None

    phase7 = None
    if ptr:
        phase7 = {
            'scale_readiness': ptr.scale_readiness,
            'scale_score':     ptr.scale_score,
            'decision':        ptr.decision,
            'ready_to_scale':  ptr.ready_to_scale,
            'generated_at':    ptr.generated_at.isoformat() if ptr.generated_at else None,
        }


    # ΓöÇΓöÇ Deliverables count ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ
    phase2 = _phase2_profile_summary(venture)
    deliverables = {
        'phase1': phase1,
        'phase2': phase2,
        'phase3': phase3,
        'phase4': phase4,
        'phase5': phase5,
        'phase6': phase6,
        'phase7': phase7,
    }

    # T-SOT-2: Use VentureState as canonical source for completed_phases.
    # Deliverable dict above is DATA for the profile view; completed_phases
    # must count VALIDATED_COMPLETE phases only (per canonical_state_contract.md).
    try:
        from src.services.canonical_phase_status_adapter import CanonicalPhaseStatusAdapter
        _adapter = CanonicalPhaseStatusAdapter(uid)
        _phase_summary = _adapter.get_phase_summary()
        completed_count = _phase_summary.get('validated_complete_count', 0)
        draft_count = _phase_summary.get('draft_complete_count', 0)
    except Exception:
        logger.warning(
            '[venture_profile] CanonicalPhaseStatusAdapter failed uid=%d — deliverable fallback', uid
        )
        completed_count = sum(1 for v in deliverables.values() if v is not None)
        if venture_data:
            completed_count += 1
        draft_count = 0

    try:
        from src.services.venture_state_service import VentureStateService
        _venture_state = VentureStateService().get_or_compute(uid)
        founder_matrix = _venture_state.get('founder_matrix')
    except Exception:
        logger.warning(
            '[venture_profile] VentureStateService founder_matrix failed uid=%d — returning null compat field',
            uid,
        )

    if (
        isinstance(phase1, dict)
        and isinstance(phase1.get('dimensions'), dict)
        and isinstance(founder_matrix, dict)
        and isinstance(founder_matrix.get('dimensions'), dict)
    ):
        fm_dims = founder_matrix['dimensions']
        p1_dims = phase1['dimensions']
        for _sync_dim in ('financial_readiness', 'idea_clarity'):
            src_dim = fm_dims.get(_sync_dim)
            dst_dim = p1_dims.get(_sync_dim)
            if isinstance(src_dim, dict) and isinstance(dst_dim, dict):
                synced_dim = dict(dst_dim)
                for _k in ('level', 'score', 'status_label'):
                    if src_dim.get(_k) is not None:
                        synced_dim[_k] = src_dim[_k]
                p1_dims[_sync_dim] = synced_dim

    return jsonify({
        'venture':          venture_data,
        'founder_matrix':   founder_matrix,  # compat: canonical VentureState founder_matrix
        'deliverables':     deliverables,
        'market':           market,
        'completed_phases': completed_count,  # VALIDATED_COMPLETE only
        'draft_phases':     draft_count,       # DRAFT_COMPLETE — form done, not validated
        'total_phases':     7,
    })


# ---------------------------------------------------------------------------
# POST /api/v1/ventures/new  ΓÇö Start New Venture (post-completion)
# CEO doc ¬ß2.4: "New Venture Mode ΓÇö reuse founder profile, start fresh venture"
# ---------------------------------------------------------------------------
@venture_profile_bp.post('/ventures/new')
@limiter.limit('5 per hour')
def start_new_venture():
    """
    Archive the current active venture and create a new draft.
    Founder profile (FounderReadinessProfile) is preserved and reused.

    Assessment rows are currently unique per user and phase, so a completed
    venture-scoped assessment cannot be archived without versioned assessment
    history. Fail closed before mutating the active venture rather than erase
    or overwrite a founder's prior journey.
    """
    from flask import request as _req
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    data = _req.get_json(silent=True) or {}
    initial_idea = data.get('idea_raw', '').strip()

    # Serialize venture rotation with phase authorization and every other
    # owner-scoped gate-input mutation before locking VentureRecord rows.
    lock_user_rows_for_update({user.id})

    venture_assessment = (
        Assessment.query
        .filter(
            Assessment.user_id == user.id,
            Assessment.phase_id != 'self_discovery',
        )
        .with_entities(Assessment.id)
        .first()
    )
    if venture_assessment is not None:
        return jsonify({
            'success': False,
            'code': 'assessment_history_required',
            'error': (
                'New Venture Mode cannot start safely until your existing '
                'assessment journey can be preserved as history.'
            ),
        }), 409

    # Archive current active venture
    existing = (
        VentureRecord.query
        .filter_by(user_id=user.id, is_active=True)
        .with_for_update()
        .first()
    )
    if existing:
        existing.is_active = False
        existing.status = VENTURE_STATUS_ARCHIVED

    # Create new draft venture
    new_venture, _created = VentureRecord.get_or_create_active(
        user.id,
        version=(existing.version + 1) if existing else 1,
        status=VENTURE_STATUS_DRAFT,
        idea_raw=initial_idea or None,
    )

    from src.services.idea_record_service import append_idea_snapshot
    append_idea_snapshot(new_venture, 'NEW_VENTURE')

    db.session.commit()

    logger.info('[ventures/new] user=%d archived venture=%s created venture=%d',
                user.id, existing.id if existing else None, new_venture.id)

    return jsonify({
        'success': True,
        'venture_id': new_venture.id,
        'version': new_venture.version,
        'message': 'New venture started. Your founder profile has been preserved.',
    }), 201


# ---------------------------------------------------------------------------
# POST /api/v1/ventures/checkin  ΓÇö Accountability Check-in
# CEO doc ¬ß2.4 "Accountability Mode ΓÇö periodic structured check-ins"
# ---------------------------------------------------------------------------
@venture_profile_bp.post('/ventures/checkin')
@limiter.limit('10 per hour')
def checkin():
    """
    Record a post-journey accountability check-in.
    Stores a snapshot of current status + blockers + notes.
    Updates the active VentureRecord with latest status.
    """
    from flask import request as _req
    from datetime import datetime as _dt
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    data = _req.get_json(silent=True) or {}
    venture = VentureRecord.query.filter_by(user_id=user.id, is_active=True).first()

    if not venture:
        return jsonify({'error': 'No active venture found'}), 404

    new_status = data.get('status')
    notes = data.get('notes', '').strip()
    blockers = data.get('blockers', [])

    if new_status and new_status in [
        VENTURE_STATUS_DRAFT, VENTURE_STATUS_CLARIFIED,
        VENTURE_STATUS_VALIDATED, VENTURE_STATUS_TESTING,
        VENTURE_STATUS_OPERATIONAL, VENTURE_STATUS_PAUSED,
        VENTURE_STATUS_ARCHIVED,
    ]:
        venture.status = new_status

    # Persist check-in snapshot into assumptions (reuse JSON field as event log)
    checkin_entry = {
        'type': 'CHECKIN',
        'timestamp': _dt.utcnow().isoformat(),
        'notes': notes,
        'blockers': blockers,
        'status': venture.status,
    }
    if not isinstance(venture.assumptions, list):
        venture.assumptions = []
    # Keep max 20 check-in entries
    checkins = [e for e in venture.assumptions if isinstance(e, dict) and e.get('type') == 'CHECKIN']
    other = [e for e in venture.assumptions if not (isinstance(e, dict) and e.get('type') == 'CHECKIN')]
    checkins = (checkins + [checkin_entry])[-20:]
    venture.assumptions = other + checkins

    db.session.commit()

    logger.info('[ventures/checkin] user=%d venture=%d status=%s',
                user.id, venture.id, venture.status)

    return jsonify({
        'success': True,
        'checkin_saved': True,
        'venture_status': venture.status,
        'total_checkins': len(checkins),
    })


@venture_profile_bp.get('/ventures/enablement-health')
@limiter.limit('60/minute')
def get_enablement_health():
    """Return longitudinal 8-layer human capability & sustainment health."""
    from src.services.human_enablement_service import HumanEnablementService

    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    health = HumanEnablementService().evaluate_health(user.id)
    return jsonify({'enablement_health': health}), 200


@venture_profile_bp.post('/ventures/enablement-pulse')
@limiter.limit('20/minute')
def post_enablement_pulse():
    """Record a 60-second Capability Pulse and refresh dynamic readiness/gate state."""
    from flask import request as _req
    from src.services.human_enablement_service import HumanEnablementService

    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    payload = _req.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({'error': 'Capability pulse payload must be a JSON object'}), 400

    try:
        health = HumanEnablementService().apply_pulse(user.id, payload)
    except ValueError as exc:
        return jsonify({
            'error': public_error_message(
                exc,
                _ENABLEMENT_PULSE_ERRORS,
                'Invalid capability pulse payload',
            )
        }), 400

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    return jsonify({
        'pulse_saved': True,
        'enablement_health': health,
    }), 200
