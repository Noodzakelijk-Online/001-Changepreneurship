"""Live documentation/review of the user's thirteen venture foundations.

This is not a certification engine. Reports are founder-supplied observations;
their truth, legal sufficiency and launch suitability are not inferred here.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import json
import re
from src.services.foundation_evidence import FoundationEvidence


class FoundationConflictError(ValueError):
    """The editor did not review the current component facts/version."""


class VentureKernel:
    BASIS_SCHEMA = 1
    # The first component owns the report; every listed component informs review.
    CRITERIA = (
        ("boundary", "Venture boundary", "What is this venture, where does it operate, and what is outside its scope?", ("venture_identity",)),
        ("accountable_actors", "Accountable people", "Who takes responsibility for the venture, and what can each person decide?", ("governance_decisions", "founder_readiness")),
        ("purpose", "Purpose and intended outcome", "Why does this venture exist, and what outcome is it intended to create?", ("purpose_mission_vision", "goals_outcomes")),
        ("problem", "Problem, need or opportunity", "What problem, need or opportunity makes the initiative worth pursuing?", ("problem_opportunity",)),
        ("beneficiaries", "People who receive value", "Who is the customer, user, beneficiary or stakeholder, and how are their needs understood?", ("customer_system", "stakeholder_system")),
        ("value_proposition", "Promised value", "What meaningful outcome do you promise, and why would the intended people value it?", ("value_proposition",)),
        ("offering", "Offering or intervention", "What product, service or intervention will actually provide that value?", ("offering_portfolio",)),
        ("delivery", "Creating and delivering value", "How does the work create value and get it to the intended people?", ("value_streams", "operations_delivery")),
        ("resources", "Access to what is needed", "Which resources and capabilities are necessary, and how do you have access to them?", ("capabilities_assets",)),
        ("sustainability", "Funding and sustainability", "What transaction, funding or other sustainability mechanism keeps the venture viable?", ("economic_model", "business_model", "finance_capital")),
        ("governance", "Decisions and accountability", "How are decisions made, challenged, recorded and escalated?", ("governance_decisions",)),
        ("evidence_feedback", "Evidence and feedback", "What evidence supports the venture, and how does feedback change its decisions?", ("assumptions_evidence", "performance_learning")),
        ("legitimate_boundary", "Legal and ethical boundaries", "Which legal and ethical limits apply, what supports your assessment, and which duties still need qualified review?", ("legal_compliance", "ethics_impact_sustainability", "venture_identity", "industry_modules")),
    )
    CLAIM_FIELDS = {"statement", "evidence_summary", "source_reference", "observed_on", "review_on", "assessment"}
    ASSESSMENTS = {"supporting", "contradicting", "uncertain"}
    # Generated prose/actions, audit timestamps and manual confidence labels do
    # not establish facts. Excluding them also avoids circular self-invalidation.
    BASIS_FIELDS = (
        "definition", "applicability", "lifecycle_status", "current_state",
        "desired_state", "accountable_owner", "contributors", "boundaries",
        "inputs", "evidence", "stakeholders", "capabilities_resources",
        "processes", "activities", "resources", "policies", "business_rules",
        "data_systems", "financial_effects", "metrics", "metric_thresholds",
        "risks_controls", "obligations", "target_date", "review_date",
    )

    @classmethod
    def spec(cls, criterion_id):
        for spec in cls.CRITERIA:
            if spec[0] == criterion_id:
                return spec
        raise ValueError("Unknown venture foundation")

    @classmethod
    def basis(cls, spec, records):
        facts = {component_id: cls.facts(records[component_id]) for component_id in spec[3]}
        encoded = json.dumps({"schema": cls.BASIS_SCHEMA, "criterion": spec[0], "facts": facts},
                             sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    @classmethod
    def facts(cls, record):
        # Do not materialize outputs/history for each fact: history contains
        # snapshots and grows independently of the facts being assessed here.
        result = {}
        for key in cls.BASIS_FIELDS:
            value = record.get_section(key, None) if hasattr(record, f"{key}_json") else getattr(record, key)
            result[key] = value.isoformat() if isinstance(value, (date, datetime)) else value
        return result

    @classmethod
    def validate_claim(cls, claim, today=None, allow_due=False):
        today = today or datetime.now(timezone.utc).date()
        if (not isinstance(claim, dict) or not cls.CLAIM_FIELDS.issubset(claim)
                or set(claim) - cls.CLAIM_FIELDS - {'evidence_links'}):
            raise ValueError("Provide exactly the six foundation report fields")
        cleaned = {}
        for field, limit in (("statement", 4000), ("evidence_summary", 4000), ("source_reference", 2000)):
            value = claim[field]
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise ValueError(f"{field} must be nonblank text up to {limit} characters")
            cleaned[field] = value.strip()
        if not isinstance(claim["assessment"], str) or claim["assessment"] not in cls.ASSESSMENTS:
            raise ValueError("Choose supporting, contradicting or uncertain evidence")
        cleaned["assessment"] = claim["assessment"]
        dates = {}
        for field in ("observed_on", "review_on"):
            value = claim[field]
            if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError(f"{field} must be a calendar date (YYYY-MM-DD)")
            try:
                dates[field] = date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError(f"{field} must be a valid calendar date") from exc
            cleaned[field] = value
        if dates["observed_on"] > today:
            raise ValueError("The observation date cannot be in the future")
        if dates["review_on"] <= dates["observed_on"]:
            raise ValueError("The review date must follow the observation date")
        if not allow_due and dates["review_on"] <= today:
            raise ValueError("Choose a future review date")
        if 'evidence_links' in claim:
            cleaned['evidence_links'] = FoundationEvidence.validate_links(claim['evidence_links'])
        return cleaned

    @classmethod
    def evaluate(cls, records, today=None, evidence_by_id=None):
        today = today or datetime.now(timezone.utc).date()
        by_id = {record.component_id: record for record in records}
        criteria = []
        for spec in cls.CRITERIA:
            criterion_id, title, question, component_ids = spec
            owner = by_id[component_ids[0]]
            outputs = owner.get_section("outputs", {})
            reports = outputs.get("kernel_claims", {})
            report = reports.get(criterion_id) if isinstance(reports, dict) else None
            basis = cls.basis(spec, by_id)
            reasons = []
            if report is None:
                status = "missing"
                reasons.append("no_report")
            else:
                if not isinstance(report, dict):
                    reasons.append("invalid_report")
                    report = None
                else:
                    # Validate stored data as well as incoming data. Passing a
                    # past review date separately lets the UI explain expiry.
                    try:
                        cls.validate_claim({key: report.get(key) for key in cls.CLAIM_FIELDS}, today, allow_due=True)
                        recorded_at = datetime.fromisoformat(report.get("recorded_at", ""))
                        if recorded_at.tzinfo is None or recorded_at.date() > today or report.get("recorded_by") != owner.user_id:
                            raise ValueError("Invalid report provenance")
                    except (ValueError, TypeError, OverflowError):
                        reasons.append("invalid_report")
                    if report.get("assessment") in ("contradicting", "uncertain"):
                        reasons.append(report["assessment"])
                    if report.get("basis_schema") != cls.BASIS_SCHEMA or report.get("basis") != basis:
                        reasons.append("facts_changed")
                    try:
                        if date.fromisoformat(report.get("review_on", "")) <= today:
                            reasons.append("review_due")
                        if date.fromisoformat(report.get("observed_on", "")) > today:
                            reasons.append("invalid_report")
                    except (TypeError, ValueError):
                        if "invalid_report" not in reasons:
                            reasons.append("invalid_report")
                status = "needs_review" if reasons else "documented"
            evidence_review = FoundationEvidence.review(report, evidence_by_id or {})
            if report is not None and evidence_review['evidence_status'] not in {'current', 'unlinked'}:
                status = 'needs_review'
                reasons.append('evidence_' + evidence_review['evidence_status'])
            criteria.append({
                "id": criterion_id, "title": title, "question": question,
                "component_ids": list(component_ids), "base_version": owner.version,
                "basis": basis, "claim": report, "status": status, "reasons": reasons,
                **evidence_review,
                "component_facts": [{"id": component_id, "title": by_id[component_id].component_name,
                                     "facts": cls.facts(by_id[component_id])}
                                    for component_id in component_ids],
            })
        documented = sum(item["status"] == "documented" for item in criteria)
        linked = sum(item['status'] == 'documented' and item['evidence_status'] == 'current' for item in criteria)
        # Review contradictory/changed/expired facts before collecting more prose.
        focus = next((item for item in criteria if item["status"] == "needs_review"), None)
        focus = focus or next((item for item in criteria if item['claim'] and item['evidence_status'] != 'current'), None)
        focus = focus or next((item for item in criteria if item["status"] == "missing"), None)
        return {
            "criteria": criteria, "documented_count": documented, "total": len(criteria),
            "evidence_linked_count": linked,
            "status": "ready_for_review" if linked == len(criteria) else "incomplete",
            "launch_authorized": False,
            "next_action": {"criterion_id": focus["id"], "title": f"Review {focus['title'].lower()}"} if focus else
                           {"criterion_id": None, "title": "Review the complete venture foundations with the accountable people"},
            "disclaimer": "Documented means a current founder-reported assessment, not independent validation. Current linked sources are unchanged, dated records beyond belief or opinion; their relevance, strength and sufficiency still require human review. These records do not certify legal compliance, venture completeness or permission to launch.",
        }
