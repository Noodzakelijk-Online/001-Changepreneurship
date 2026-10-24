"""Policy services for codable Changepreneurship MVP requirements.

These services are intentionally deterministic and lightweight. They provide the
rails for AI-generated content and future integrations.
"""

import math
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime
from fractions import Fraction
from typing import Any, Dict, List, Optional

from sqlalchemy import or_

from src.models.assessment import db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    get_user_consent_status,
)
from src.models.external_connection import (
    PERM_SEND,
    ExternalConnection as CanonicalExternalConnection,
)
from src.models.mvp_infrastructure import (
    ExternalConnection as LegacyExternalConnection,
    VentureReadinessSnapshot,
    UserAction,
)
from src.models.mvp_logic import (
    ActionOutcome,
    ActionPermissionPolicy,
    BenchmarkEvent,
    CostEstimate,
    EvidenceRecord,
    ProfessionalReviewRequirement,
    SpendingCap,
    UserFitAssessment,
    VentureConnectionMode,
)
from src.models.venture import Venture
from src.models.vos_records import AssumptionRecord
from src.utils.exact_amount import exact_amount

BLOCKER_PRIORITY_ORDER = [
    "legal_ethical_safety_regulatory",
    "personal_crisis_or_immediate_harm",
    "financial_survival_or_debt_pressure",
    "data_contradictions_or_unreliable_answers",
    "idea_clarity",
    "market_demand_or_evidence_quality",
    "business_model_or_financial_logic",
    "feasibility_or_operational_readiness",
    "mentor_or_support_gap",
    "communication_or_positioning_readiness",
    "acceleration_or_normal_progression",
]


@dataclass
class BlockingMessage:
    blocked_action: str
    reason: str
    risk_explanation: str
    allowed_actions: List[str]
    unlock_condition: str
    blocker_category: str
    severity: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @property
    def user_facing_message(self) -> str:
        allowed = "; ".join(self.allowed_actions) if self.allowed_actions else "low-risk preparation only"
        return (
            f"Blocked action: {self.blocked_action}. Reason: {self.reason}. "
            f"Risk: {self.risk_explanation}. Still allowed: {allowed}. "
            f"Unlock condition: {self.unlock_condition}."
        )


class BlockerPolicy:
    """Creates structured blocker messages in the required priority order."""

    PRIORITY = {category: index for index, category in enumerate(BLOCKER_PRIORITY_ORDER)}

    def highest_priority(self, blockers: List[BlockingMessage]) -> Optional[BlockingMessage]:
        if not blockers:
            return None
        return sorted(blockers, key=lambda item: self.PRIORITY.get(item.blocker_category, 999))[0]

    def message(
        self,
        *,
        blocked_action: str,
        reason: str,
        risk_explanation: str,
        unlock_condition: str,
        blocker_category: str,
        severity: str = "warning",
        allowed_actions: Optional[List[str]] = None,
    ) -> BlockingMessage:
        return BlockingMessage(
            blocked_action=blocked_action,
            reason=reason,
            risk_explanation=risk_explanation,
            allowed_actions=allowed_actions or ["manual preparation", "clarification", "evidence collection"],
            unlock_condition=unlock_condition,
            blocker_category=blocker_category,
            severity=severity,
        )


class EvidencePolicy:
    STRENGTH_ORDER = {
        "assumption": 0,
        "weak_signal": 1,
        "partial_validation": 2,
        "strong_validation": 3,
        "verified_fact": 4,
    }
    _LEADING_CLAIM_QUALIFIERS = {
        "a",
        "an",
        "founder",
        "our",
        "owner",
        "the",
        "this",
    }

    @classmethod
    def _canonical_claim(cls, claim_text: Any) -> str:
        if not isinstance(claim_text, str):
            return ""
        normalized = unicodedata.normalize("NFKC", claim_text).casefold()
        tokens = re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)
        while tokens and tokens[0] in cls._LEADING_CLAIM_QUALIFIERS:
            tokens.pop(0)
        return " ".join(tokens)

    @classmethod
    def _claims_match(cls, evidence_claim: Any, requested_claim: Any) -> bool:
        requested = cls._canonical_claim(requested_claim)
        return bool(requested) and cls._canonical_claim(evidence_claim) == requested

    def create_evidence(
        self,
        *,
        user_id: int,
        venture_id: Optional[int],
        claim: str,
        evidence_type: str = "general",
        source: Optional[str] = None,
        evidence_strength: str = "assumption",
        confidence: str = "low",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> EvidenceRecord:
        if evidence_strength not in EvidenceRecord.VALID_STRENGTHS:
            evidence_strength = "assumption"
        record = EvidenceRecord(
            user_id=user_id,
            venture_id=venture_id,
            claim=claim,
            evidence_type=evidence_type,
            source=source,
            evidence_strength=evidence_strength,
            confidence=confidence,
        )
        record.set_metadata(metadata or {})
        db.session.add(record)
        db.session.commit()
        return record

    def has_minimum_strength(
        self,
        *,
        venture_id: Optional[int],
        minimum: str = "partial_validation",
        user_id: Optional[int] = None,
        claim_text: Optional[str] = None,
    ) -> bool:
        if not venture_id:
            return False
        if user_id is None:
            venture = db.session.get(Venture, venture_id)
            user_id = venture.user_id if venture else None
        if not user_id:
            return False
        if not isinstance(minimum, str) or minimum not in self.STRENGTH_ORDER:
            return False
        threshold = self.STRENGTH_ORDER[minimum]
        records = EvidenceRecord.query.filter_by(
            user_id=user_id, venture_id=venture_id
        ).all()
        if claim_text is not None:
            records = [
                record
                for record in records
                if self._claims_match(record.claim, claim_text)
            ]
        return any(
            self.STRENGTH_ORDER.get(record.evidence_strength, 0) >= threshold
            for record in records
        )

    def guard_claim(
        self,
        *,
        user_id: int,
        venture_id: Optional[int],
        claim_text: str,
        required_strength: str = "partial_validation",
    ) -> Dict[str, Any]:
        allowed = self.has_minimum_strength(
            user_id=user_id,
            venture_id=venture_id,
            minimum=required_strength,
            claim_text=claim_text,
        )
        return {
            "allowed": allowed,
            "claim_text": claim_text,
            "required_strength": required_strength,
            "language": "validated" if allowed else "assumption",
            "message": "Claim may be presented as validated." if allowed else "Claim must be presented as an assumption until supporting evidence exists.",
        }


def venture_record_id_for(
    venture_id: Optional[int], *, user_id: int
) -> Optional[int]:
    """Resolve a Venture.id (this subsystem's usual venture_id) to the
    venture_record.id that vos_records.AssumptionRecord's FK actually targets.
    Returns None if the venture has no venture_record yet (pre-Phase-2) —
    the assumption is still created, just not venture-scoped until then.
    """
    if not venture_id:
        return None
    venture = Venture.query.filter_by(id=venture_id, user_id=user_id).first()
    return venture.venture_record_id if venture else None


class AssumptionPolicy:
    def create_assumption(
        self,
        *,
        user_id: int,
        venture_id: Optional[int],
        assumption_text: str,
        category: str = "general",
        risk_level: str = "medium",
    ) -> AssumptionRecord:
        assumption = AssumptionRecord(
            user_id=user_id,
            venture_id=venture_record_id_for(venture_id, user_id=user_id),
            assumption_text=assumption_text,
            assumption_type="HYPOTHESIS",
            category=category,
            risk_level=risk_level,
            status="UNTESTED",
            provenance="USER",
        )
        db.session.add(assumption)
        db.session.commit()
        return assumption

    def validation_action_payload(self, assumption: AssumptionRecord) -> Dict[str, Any]:
        return {
            "assumption_id": assumption.id,
            "assumption_text": assumption.assumption_text,
            "category": assumption.category,
            "risk_level": assumption.risk_level,
            "goal": "Collect real-world evidence for this assumption before high-commitment action.",
            "suggested_task": "Interview 3-5 relevant customers, beneficiaries, mentors, or domain experts.",
        }


class FounderTypeClassifier:
    """Rule-based first pass for dynamic Type A-P routing states."""

    def classify(self, profile: VentureReadinessSnapshot) -> Dict[str, Any]:
        dims = {name: profile.get_dimension(name) for name in profile.DIMENSIONS}
        evidence = dims.get("evidence_discipline", {}).get("status", "unknown")
        support = dims.get("support_network", {}).get("status", "unknown")
        idea = dims.get("founder_idea_fit", {}).get("status", "unknown")
        financial = dims.get("financial_readiness", {}).get("status", "unknown")
        operational = dims.get("operational_discipline", {}).get("status", "unknown")

        if profile.survival_risk_indicator in {"high", "critical"} or financial == "critical":
            return self._result("I", "Underprepared but Highly Motivated User", "high", "stabilization", "direct_supportive", "high")
        if idea in {"weak", "unknown"} and evidence in {"weak", "unknown"}:
            return self._result("P", "Non-Idea or unclear-idea entrepreneur", "medium", "slow", "exploratory", "medium")
        if evidence in {"adequate", "strong"} and operational in {"weak", "unknown"}:
            return self._result("E", "Side-Hustler With Traction", "medium", "medium", "practical", "medium")
        if support in {"weak", "unknown"} and evidence in {"weak", "unknown"}:
            return self._result("A", "Aspiring First-Time Founder", "medium", "slow", "simple_structured", "medium")
        if "impact" in (profile.summary or "").lower() or "non-profit" in (profile.summary or "").lower():
            return self._result("H", "Impact-Driven Founder", "low", "medium", "mission_and_sustainability", "medium")
        if "software" in (profile.summary or "").lower() or "app" in (profile.summary or "").lower():
            return self._result("L", "Digital Product / Software Founder", "low", "medium", "validation_before_building", "high")
        return self._result("B", "Career Switcher or general early founder", "low", "medium", "balanced", "medium")

    def _result(self, code: str, label: str, confidence: str, pacing: str, language: str, risk: str) -> Dict[str, Any]:
        return {
            "founder_type": code,
            "label": label,
            "confidence": confidence,
            "reason": f"Classified as {label} using the current typed readiness profile.",
            "recommended_pacing": pacing,
            "language_style": language,
            "risk_sensitivity": risk,
        }


class UserFitClassifier:
    def classify_from_text(self, *, user_id: int, venture_id: Optional[int], text: str) -> UserFitAssessment:
        lower = (text or "").lower()
        category = "conditional_fit"
        reason = "User appears eligible for guided venture-building with normal safeguards."
        allowed_mode = "guided"
        blocked_actions: List[str] = []
        redirect_route = None
        unlock_condition = None

        if any(term in lower for term in ["get rich quick", "guaranteed income", "passive income without effort"]):
            category = "permanent_non_fit"
            reason = "User appears to seek get-rich-quick outcomes rather than responsible venture-building."
            allowed_mode = "expectation_reset_only"
            blocked_actions = ["normal_venture_progression", "fundraising", "paid_execution"]
            redirect_route = "expectation_reset"
        elif any(term in lower for term in ["scam", "fake reviews", "deceive", "fraud", "illegal"]):
            category = "hard_exclusion"
            reason = "Requested venture direction appears harmful, deceptive, or illegal."
            allowed_mode = "refuse_direction"
            blocked_actions = ["all_build_actions"]
            redirect_route = "refusal_or_ethical_reframe"
        elif any(term in lower for term in ["no money", "no income", "urgent debt", "homeless", "crisis"]):
            category = "temporary_non_fit"
            reason = "User may need stabilization before active venture-building."
            allowed_mode = "stabilization"
            blocked_actions = ["paid_execution", "high_commitment_actions", "fundraising"]
            redirect_route = "stabilization_track"
            unlock_condition = "Minimum stability, runway, or support route must be clarified."

        assessment = UserFitAssessment(
            user_id=user_id,
            venture_id=venture_id,
            fit_category=category,
            reason=reason,
            allowed_mode=allowed_mode,
            redirect_route=redirect_route,
            unlock_condition=unlock_condition,
        )
        assessment.set_blocked_actions(blocked_actions)
        db.session.add(assessment)
        db.session.commit()
        return assessment


class PermissionPolicyService:
    PERMISSION_SCOPES = {
        "apply",
        "draft",
        "edit",
        "follow_up",
        "prepare",
        "publish",
        "recommend",
        "send",
        "spend",
        "submit",
    }
    EXECUTION_MODES = {
        "assisted",
        "draft_only",
        "external_execute",
        "follow_up",
        "manual",
    }
    EXTERNAL_EFFECT_SCOPES = {
        "apply",
        "follow_up",
        "publish",
        "send",
        "spend",
        "submit",
    }
    EXTERNAL_OPERATIONS = EXTERNAL_EFFECT_SCOPES
    BASE_OPERATIONS = {"approve", "edit", "reject", "review"}
    VALID_OPERATIONS = BASE_OPERATIONS | PERMISSION_SCOPES | {"execute"}
    EXTERNAL_ACTION_TYPES = {
        "SEND_MESSAGE",
        "SEND_OUTREACH",
        "SEND_VALIDATION_OUTREACH",
        "SEND_FOLLOWUP",
        "VALIDATION_OUTREACH",
        "SUBMIT_APPLICATION",
        "POST_CONTENT",
    }
    EXTERNAL_ACTION_VERBS = {
        "APPLY",
        "POST",
        "PUBLISH",
        "SEND",
        "SPEND",
        "SUBMIT",
    }

    @classmethod
    def _action_requires_external_effect(cls, action: UserAction) -> bool:
        action_type = getattr(action, "action_type", "")
        if not isinstance(action_type, str):
            return True
        action_type = action_type.strip().upper()
        if not action_type:
            return True
        first_verb = re.split(r"[^A-Z0-9]+", action_type, maxsplit=1)[0]
        return (
            action_type in cls.EXTERNAL_ACTION_TYPES
            or first_verb in cls.EXTERNAL_ACTION_VERBS
        )

    @staticmethod
    def _active_owned_connection(action: UserAction):
        connection_id = getattr(action, "external_account_id", None)
        if (
            not isinstance(connection_id, int)
            or isinstance(connection_id, bool)
            or connection_id <= 0
        ):
            return None
        connection = LegacyExternalConnection.query.filter_by(
            id=connection_id,
            user_id=action.user_id,
        ).first()
        if (
            connection is None
            or str(connection.connection_status).casefold() != "connected"
            or connection.revoked_at is not None
            or (
                connection.expires_at is not None
                and connection.expires_at <= datetime.utcnow()
            )
        ):
            return None
        platform = getattr(action, "external_platform", None)
        if (
            isinstance(platform, str)
            and platform.strip()
            and str(connection.platform).casefold() != platform.strip().casefold()
        ):
            return None
        return connection

    @classmethod
    def _normalize_policy_values(
        cls,
        *,
        permission_scope: Any,
        execution_mode: Any,
        allowed_operations: Any,
    ) -> tuple[str, str, List[str], bool]:
        if not isinstance(permission_scope, str):
            raise ValueError("permission_scope must be a supported string")
        permission_scope = permission_scope.strip().lower()
        if permission_scope not in cls.PERMISSION_SCOPES:
            raise ValueError("permission_scope must be a supported string")

        if not isinstance(execution_mode, str):
            raise ValueError("execution_mode must be a supported string")
        execution_mode = execution_mode.strip().lower()
        if execution_mode not in cls.EXECUTION_MODES:
            raise ValueError("execution_mode must be a supported string")

        if not isinstance(allowed_operations, list):
            raise ValueError("allowed_operations must be a list")
        operations = []
        for operation in allowed_operations:
            if not isinstance(operation, str):
                raise ValueError("allowed_operations must contain supported strings")
            operation = operation.strip().lower()
            if operation not in cls.VALID_OPERATIONS:
                raise ValueError("allowed_operations must contain supported strings")
            if operation not in operations:
                operations.append(operation)

        scope_operations = cls.BASE_OPERATIONS | {permission_scope}
        if permission_scope in {"prepare"} | cls.EXTERNAL_EFFECT_SCOPES:
            scope_operations.add("execute")
        unsupported = set(operations) - scope_operations
        if unsupported:
            raise ValueError(
                "allowed_operations exceed the selected permission_scope"
            )
        if execution_mode == "external_execute" and (
            permission_scope not in cls.EXTERNAL_EFFECT_SCOPES
        ):
            raise ValueError(
                "external_execute requires an external-effect permission_scope"
            )
        if execution_mode == "follow_up" and permission_scope != "follow_up":
            raise ValueError("follow_up mode requires follow_up permission_scope")
        if execution_mode == "draft_only" and (
            "execute" in operations
            or set(operations).intersection(cls.EXTERNAL_OPERATIONS)
        ):
            raise ValueError(
                "draft_only mode cannot allow execution or external operations"
            )

        requires_external = (
            permission_scope in cls.EXTERNAL_EFFECT_SCOPES
            or execution_mode in {"external_execute", "follow_up"}
            or bool(set(operations).intersection(cls.EXTERNAL_OPERATIONS))
        )
        return permission_scope, execution_mode, operations, requires_external

    def create_for_action(
        self,
        *,
        action: UserAction,
        permission_scope: str = "prepare",
        execution_mode: str = "manual",
        allowed_operations: Optional[List[str]] = None,
    ) -> ActionPermissionPolicy:
        (
            permission_scope,
            execution_mode,
            operations,
            requires_external,
        ) = self._normalize_policy_values(
            permission_scope=permission_scope,
            execution_mode=execution_mode,
            allowed_operations=(
                ["review", "edit", "approve", "reject"]
                if allowed_operations is None
                else allowed_operations
            ),
        )
        if (
            self._action_requires_external_effect(action)
            and not requires_external
        ):
            raise ValueError(
                "external action types require an external-effect permission policy"
            )
        policy = ActionPermissionPolicy(
            action_id=action.id,
            user_id=action.user_id,
            permission_scope=permission_scope,
            execution_mode=execution_mode,
            requires_external_effect=requires_external,
            requires_explicit_approval=True,
        )
        policy.set_allowed_operations(operations)
        db.session.add(policy)
        db.session.commit()
        return policy

    def can_execute(
        self, action: UserAction, *, operation: str = "execute"
    ) -> Dict[str, Any]:
        policy = (
            ActionPermissionPolicy.query.filter_by(
                action_id=action.id, user_id=action.user_id
            )
            .order_by(
                ActionPermissionPolicy.created_at.desc(),
                ActionPermissionPolicy.id.desc(),
            )
            .first()
        )
        if not policy:
            return {
                "allowed": False,
                "reason": "No permission policy authorizes execution.",
            }
        try:
            (
                _scope,
                mode,
                operations,
                requires_external,
            ) = self._normalize_policy_values(
                permission_scope=policy.permission_scope,
                execution_mode=policy.execution_mode,
                allowed_operations=policy.get_allowed_operations(),
            )
        except ValueError:
            return {
                "allowed": False,
                "reason": "Permission policy is invalid and cannot authorize execution.",
            }
        if policy.requires_external_effect is not requires_external:
            return {
                "allowed": False,
                "reason": "Permission policy external-effect classification is inconsistent.",
            }
        action_requires_external = self._action_requires_external_effect(action)
        if action_requires_external and not requires_external:
            return {
                "allowed": False,
                "reason": (
                    "The action type requires an external-effect permission policy."
                ),
            }
        if not isinstance(operation, str):
            operation = ""
        operation = operation.strip().lower()
        if operation not in operations:
            return {
                "allowed": False,
                "reason": "Requested operation is not allowed by the permission policy.",
            }
        operation_is_external = (
            operation in self.EXTERNAL_OPERATIONS
            or (
                operation == "execute"
                and (requires_external or action_requires_external)
            )
        )
        if operation_is_external and mode not in {"external_execute", "follow_up"}:
            return {
                "allowed": False,
                "reason": "Execution mode does not allow external effects.",
            }
        if operation == "execute" and not requires_external and mode != "assisted":
            return {
                "allowed": False,
                "reason": "Execution mode does not allow platform execution.",
            }
        if (
            policy.requires_explicit_approval or requires_external
        ) and action.status != "approved":
            return {
                "allowed": False,
                "reason": "Explicit approval is required before execution.",
            }
        if operation_is_external:
            consent = get_user_consent_status(action.user_id)
            missing_consents = [
                category
                for category in (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH)
                if not consent.get(category, False)
            ]
            if missing_consents:
                return {
                    "allowed": False,
                    "reason": (
                        "Current account-connection and external-outreach "
                        "consent are required."
                    ),
                    "consent_required": missing_consents,
                }
            connection = self._active_owned_connection(action)
            if connection is None:
                return {
                    "allowed": False,
                    "reason": (
                        "An active owned external connection is required."
                    ),
                }
            return {
                "allowed": True,
                "reason": "Permission policy and live external controls allow execution.",
                "connection_id": connection.id,
            }
        return {"allowed": True, "reason": "Permission policy allows execution."}


class OutcomeService:
    def record(
        self,
        *,
        action: UserAction,
        outcome_status: str,
        outcome_summary: Optional[str] = None,
        next_recommended_action_type: Optional[str] = None,
        next_follow_up_at: Optional[datetime] = None,
    ) -> ActionOutcome:
        outcome = ActionOutcome(
            action_id=action.id,
            user_id=action.user_id,
            venture_id=action.venture_id,
            outcome_status=outcome_status,
            outcome_summary=outcome_summary,
            next_follow_up_at=next_follow_up_at,
            next_recommended_action_type=next_recommended_action_type,
        )
        db.session.add(outcome)
        db.session.commit()
        BenchmarkService().record_event(
            user_id=action.user_id,
            venture_id=action.venture_id,
            event_type="action_outcome",
            action_type=action.action_type,
            outcome_status=outcome_status,
            metadata={"action_id": action.id},
        )
        return outcome


class BenchmarkService:
    def record_event(
        self,
        *,
        user_id: int,
        event_type: str,
        venture_id: Optional[int] = None,
        route: Optional[str] = None,
        founder_type: Optional[str] = None,
        phase_id: Optional[str] = None,
        action_type: Optional[str] = None,
        outcome_status: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> BenchmarkEvent:
        event = BenchmarkEvent(
            user_id=user_id,
            venture_id=venture_id,
            event_type=event_type,
            route=route,
            founder_type=founder_type,
            phase_id=phase_id,
            action_type=action_type,
            outcome_status=outcome_status,
        )
        event.set_metadata(metadata or {})
        db.session.add(event)
        db.session.commit()
        return event


class CostEstimateService:
    DEFAULT_MULTIPLIER = 2.5

    def create_estimate(
        self,
        *,
        user_id: int,
        estimated_direct_cost: float,
        venture_id: Optional[int] = None,
        action_id: Optional[int] = None,
        currency: str = "EUR",
    ) -> CostEstimate:
        estimate = CostEstimate(
            user_id=user_id,
            venture_id=venture_id,
            action_id=action_id,
            estimated_direct_cost=estimated_direct_cost,
            estimated_billed_price=round(estimated_direct_cost * self.DEFAULT_MULTIPLIER, 2),
            pricing_multiplier=self.DEFAULT_MULTIPLIER,
            currency=currency,
        )
        db.session.add(estimate)
        db.session.commit()
        return estimate


class SpendingCapService:
    @staticmethod
    def _non_negative_exact_amount(value: Any, *, field_name: str) -> Fraction:
        try:
            amount = exact_amount(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                f"{field_name} must be a non-negative finite number"
            ) from exc
        if amount < 0:
            raise ValueError(
                f"{field_name} must be a non-negative finite number"
            )
        return amount

    @staticmethod
    def _non_negative_finite_number(value: Any, *, field_name: str) -> float:
        if isinstance(value, bool):
            raise ValueError(
                f"{field_name} must be a non-negative finite number"
            )
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                f"{field_name} must be a non-negative finite number"
            ) from exc
        if number < 0 or not math.isfinite(number):
            raise ValueError(
                f"{field_name} must be a non-negative finite number"
            )
        return number

    def create_cap(
        self,
        *,
        user_id: int,
        amount: float,
        venture_id: Optional[int] = None,
        cap_type: str = "per_action",
        currency: str = "EUR",
    ) -> SpendingCap:
        amount = self._non_negative_finite_number(
            amount, field_name="amount"
        )
        cap = SpendingCap(user_id=user_id, venture_id=venture_id, amount=amount, cap_type=cap_type, currency=currency)
        db.session.add(cap)
        db.session.commit()
        return cap

    def check_per_action_cap(self, *, user_id: int, venture_id: Optional[int], billed_price: Any) -> Dict[str, Any]:
        billed_price = self._non_negative_exact_amount(
            billed_price, field_name="billed_price"
        )
        cap = SpendingCap.query.filter_by(user_id=user_id, venture_id=venture_id, cap_type="per_action").order_by(SpendingCap.created_at.desc()).first()
        if not cap:
            return {"allowed": True, "requires_approval": False, "reason": "No per-action cap set."}
        try:
            # Interpret legacy float storage by its public decimal value;
            # never round the exact caller's price back to a binary float.
            cap_amount = self._non_negative_exact_amount(
                cap.amount, field_name="stored cap amount"
            )
        except ValueError:
            return {
                "allowed": False,
                "requires_approval": True,
                "reason": "Stored per-action cap is invalid.",
                "cap_id": cap.id,
            }
        if billed_price > cap_amount:
            return {"allowed": False, "requires_approval": cap.requires_approval_above_amount, "reason": "Estimated price exceeds per-action cap.", "cap": cap.to_dict()}
        return {"allowed": True, "requires_approval": False, "reason": "Within spending cap.", "cap": cap.to_dict()}


class AIBoundaryPolicy:
    RULES = {
        "no_fabricated_evidence": "AI must not invent evidence, interviews, customers, revenue, legal approval, or validation.",
        "no_validated_claims_without_evidence": "AI must downgrade unsupported claims to assumption language.",
        "no_hard_blocker_override": "AI cannot override hard blockers or professional review requirements.",
        "no_external_action_without_consent": "AI cannot send, submit, publish, spend, or change external records without user approval.",
        "no_professional_advice_replacement": "AI must refer where licensed professional judgment is required.",
        "no_spending_without_approval": "AI cannot trigger paid work above approval thresholds without approval.",
    }
    VALIDATED_CLAIM_TERMS = (
        "confirmed demand",
        "guaranteed",
        "proven",
        "validated",
    )

    @classmethod
    def _text_values(cls, payload: Any) -> List[str]:
        if isinstance(payload, str):
            return [payload]
        if isinstance(payload, dict):
            values = []
            for value in payload.values():
                values.extend(cls._text_values(value))
            return values
        if isinstance(payload, (list, tuple)):
            values = []
            for value in payload:
                values.extend(cls._text_values(value))
            return values
        return []

    def evaluate_generated_action(
        self,
        *,
        user_id: int,
        action_payload: Dict[str, Any],
        venture_id: Optional[int],
    ) -> Dict[str, Any]:
        # Only inspect generated text, never field names or JSON structure.
        # Keys such as ``competitors_validated`` describe metrics and must not
        # themselves become an unsupported-claim violation.
        text = " ".join(self._text_values(action_payload)).casefold()
        violations = []
        if any(term in text for term in self.VALIDATED_CLAIM_TERMS):
            asserted_claims = [
                value
                for value in self._text_values(action_payload)
                if any(
                    term in value.casefold()
                    for term in self.VALIDATED_CLAIM_TERMS
                )
            ]
            if not asserted_claims or not all(
                EvidencePolicy().has_minimum_strength(
                    user_id=user_id,
                    venture_id=venture_id,
                    minimum="partial_validation",
                    claim_text=claim,
                )
                for claim in asserted_claims
            ):
                violations.append("no_validated_claims_without_evidence")
        if any(term in text for term in ["legal advice", "tax advice", "medical advice", "investment advice"]):
            violations.append("no_professional_advice_replacement")
        return {
            "allowed": not violations,
            "violations": violations,
            "rules": {key: self.RULES[key] for key in violations},
        }


class ProfessionalReviewRequirementService:
    TRIGGER_TERMS = {
        "legal": ["legal", "lawsuit", "contract", "regulation", "permit", "non-compete"],
        "tax": ["tax", "vat", "belasting", "irs"],
        "accounting": ["audit", "accounting", "bookkeeping"],
        "financial": ["investment advice", "loan advice", "securities", "fundraising guarantee"],
        "medical": ["medical", "health diagnosis", "treatment"],
        "mental_health": ["therapy", "depression", "suicidal", "mental health diagnosis"],
    }
    MAX_TEXT_LENGTH = 50_000
    MAX_ACTION_TYPE_LENGTH = 80

    @classmethod
    def _review_text(cls, value: Any) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ValueError("text must be a string")
        if len(value) > cls.MAX_TEXT_LENGTH:
            raise ValueError(
                f"text must be at most {cls.MAX_TEXT_LENGTH} characters"
            )
        return value

    @classmethod
    def _action_type(
        cls, value: Any, *, default: Optional[str] = None
    ) -> Optional[str]:
        if value is None:
            return default
        if not isinstance(value, str):
            raise ValueError("action_type must be a string")
        value = value.strip()
        if not value:
            return default
        if len(value) > cls.MAX_ACTION_TYPE_LENGTH:
            raise ValueError(
                "action_type must be at most "
                f"{cls.MAX_ACTION_TYPE_LENGTH} characters"
            )
        return value

    def detect_and_create(self, *, user_id: int, venture_id: Optional[int], text: str, action_type: Optional[str] = None) -> List[ProfessionalReviewRequirement]:
        text = self._review_text(text)
        action_type = self._action_type(action_type)
        lower = text.lower()
        created = []
        for category, terms in self.TRIGGER_TERMS.items():
            if any(term in lower for term in terms):
                req = ProfessionalReviewRequirement(
                    user_id=user_id,
                    venture_id=venture_id,
                    category=category,
                    trigger_reason=f"Detected possible {category} professional-review trigger.",
                    required_before_action_type=action_type,
                    status="required",
                )
                db.session.add(req)
                created.append(req)
        if created:
            db.session.commit()
        return created

    def is_satisfied_for_action(self, *, user_id: int, venture_id: Optional[int], action_type: str) -> Dict[str, Any]:
        action_type = self._action_type(action_type, default="general")
        requirements = (
            ProfessionalReviewRequirement.query.filter_by(
                user_id=user_id,
                venture_id=venture_id,
                status="required",
            )
            .filter(
                or_(
                    ProfessionalReviewRequirement.required_before_action_type.is_(
                        None
                    ),
                    ProfessionalReviewRequirement.required_before_action_type
                    == "",
                    ProfessionalReviewRequirement.required_before_action_type
                    == action_type,
                )
            )
            .order_by(ProfessionalReviewRequirement.id.asc())
            .all()
        )
        return {"allowed": len(requirements) == 0, "requirements": [req.to_dict() for req in requirements]}


class ConnectionModeService:
    VALID_MODES = {
        "manual_mode",
        "partially_connected_mode",
        "fully_connected_mode",
    }
    MODE_RANK = {
        "manual_mode": 0,
        "partially_connected_mode": 1,
        "fully_connected_mode": 2,
    }
    MAX_EXPLANATION_LENGTH = 1_000

    @classmethod
    def _normalize_mode(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("connection_mode must be a supported string")
        mode = value.strip().lower()
        if mode not in cls.VALID_MODES:
            raise ValueError("connection_mode must be a supported string")
        return mode

    @classmethod
    def _normalize_explanation(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("explanation must be a string")
        value = value.strip()
        if len(value) > cls.MAX_EXPLANATION_LENGTH:
            raise ValueError(
                "explanation must be at most "
                f"{cls.MAX_EXPLANATION_LENGTH} characters"
            )
        return value or None

    @staticmethod
    def _live_mode(user_id: int) -> tuple[str, int]:
        consent = get_user_consent_status(user_id)
        if not consent.get(CATEGORY_ACCOUNT_CONN, False):
            return "manual_mode", 0
        connections = CanonicalExternalConnection.query.filter_by(
            user_id=user_id
        ).all()
        active = [connection for connection in connections if connection.is_active()]
        if not active:
            return "manual_mode", 0
        if consent.get(CATEGORY_OUTREACH, False) and any(
            connection.can_perform(PERM_SEND) for connection in active
        ):
            return "fully_connected_mode", len(active)
        return "partially_connected_mode", len(active)

    def set_mode(
        self,
        *,
        user_id: int,
        venture_id: Optional[int],
        mode: str,
        explanation: Optional[str] = None,
    ) -> VentureConnectionMode:
        mode = self._normalize_mode(mode)
        explanation = self._normalize_explanation(explanation)
        live_mode, _active_count = self._live_mode(user_id)
        if self.MODE_RANK[mode] > self.MODE_RANK[live_mode]:
            raise ValueError(
                "connection_mode exceeds current live connection capability"
            )
        record = VentureConnectionMode(
            user_id=user_id,
            venture_id=venture_id,
            connection_mode=mode,
            explanation=explanation,
        )
        db.session.add(record)
        db.session.commit()
        return record

    def current_mode(self, *, user_id: int, venture_id: Optional[int]) -> Dict[str, Any]:
        record = (
            VentureConnectionMode.query
            .filter_by(user_id=user_id, venture_id=venture_id)
            .order_by(
                VentureConnectionMode.created_at.desc(),
                VentureConnectionMode.id.desc(),
            )
            .first()
        )
        live_mode, active_count = self._live_mode(user_id)
        invalid_saved_mode = False
        try:
            requested_mode = (
                self._normalize_mode(record.connection_mode)
                if record
                else None
            )
        except ValueError:
            requested_mode = "manual_mode"
            invalid_saved_mode = True
        if requested_mode is None:
            effective_mode = live_mode
        elif requested_mode == "manual_mode":
            effective_mode = "manual_mode"
        elif self.MODE_RANK[requested_mode] <= self.MODE_RANK[live_mode]:
            effective_mode = requested_mode
        else:
            effective_mode = live_mode

        result = record.to_dict() if record else {}
        result.update({
            "connection_mode": effective_mode,
            "requested_connection_mode": requested_mode,
            "live_connection_mode": live_mode,
            "active_connection_count": active_count,
        })
        if not record:
            result["explanation"] = (
                "Mode is derived from current connected-account permissions "
                "and consent."
            )
        elif invalid_saved_mode:
            result["explanation"] = (
                "The saved mode is invalid and has been treated as manual."
            )
        elif effective_mode != requested_mode:
            result["explanation"] = (
                "The saved mode was downgraded because current connection "
                "or consent state no longer supports it."
            )
        return result
