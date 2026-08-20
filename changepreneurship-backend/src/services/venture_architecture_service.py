"""Private framework orchestration for the living venture architecture."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Iterable, List

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog


class VentureNotFoundError(ValueError):
    pass


class InvalidVentureIdError(ValueError):
    pass


class VentureArchitectureService:
    """Keeps the complete venture model durable, connected and founder-friendly."""

    # Framework routing is intentionally server-only. The result is expressed as
    # an actionable component decision, never as a framework lesson.
    INTERNAL_METHODS = {
        "foundation": ("Business Motivation Model", "Theory of Change"),
        "governance": ("Corporate governance", "Stakeholder mapping"),
        "market": ("Jobs to Be Done", "PESTEL", "Five Forces"),
        "strategy": ("VRIO", "Scenario planning", "Strategic trade-offs"),
        "value": ("Value Proposition Canvas", "Business Model Canvas", "Unit economics"),
        "access": ("STP", "Customer journey", "Sales funnel"),
        "operations": ("SIPOC", "Theory of Constraints", "ISO quality"),
        "enablers": ("Business architecture", "Data governance", "Innovation portfolio"),
        "viability": ("Financial modelling", "Corporate finance", "Compliance management"),
        "assurance": ("Enterprise risk management", "NIST CSF", "ESG and impact"),
        "evolution": ("OKRs", "Balanced Scorecard", "Portfolio management"),
    }

    # id, founder-facing name, domain, concise purpose, dependencies
    SPECS = (
        ("venture_identity", "Venture identity and boundary", "foundation", "Define what this venture is, where it operates and what is inside its scope.", ()),
        ("purpose_mission_vision", "Purpose, mission, vision and values", "foundation", "Clarify why the venture exists and the future it is working toward.", ("venture_identity",)),
        ("goals_outcomes", "Goals, objectives and outcomes", "foundation", "Turn purpose into measurable outcomes, priorities and stop or pivot conditions.", ("purpose_mission_vision",)),
        ("founder_readiness", "Founder and venture readiness", "foundation", "Assess the founder capacity, capability, constraints and support needed to build responsibly.", ("venture_identity",)),
        ("ownership_rights", "Ownership and economic rights", "governance", "Record who owns, funds and benefits from the venture.", ("venture_identity",)),
        ("governance_decisions", "Governance and decision system", "governance", "Make decision rights, accountability and escalation paths explicit.", ("ownership_rights", "goals_outcomes")),
        ("stakeholder_system", "Stakeholder system", "governance", "Map the people and institutions that affect or are affected by the venture.", ("venture_identity",)),
        ("problem_opportunity", "Problem, need or opportunity", "market", "Define the condition that makes this venture necessary and the evidence behind it.", ("venture_identity",)),
        ("customer_system", "Customer, user and beneficiary system", "market", "Identify who receives value, who decides and who pays.", ("problem_opportunity", "stakeholder_system")),
        ("market_demand", "Market, category and demand", "market", "Describe the market context, demand pattern and reachable opportunity.", ("customer_system",)),
        ("competition_ecosystem", "Competition, substitutes and ecosystem", "market", "Understand alternatives, competitors, partners and structural forces.", ("market_demand",)),
        ("external_environment", "External environment", "market", "Track outside forces that can change the venture's choices.", ("market_demand",)),
        ("assumptions_evidence", "Assumptions, evidence and scenarios", "market", "Separate what is known, uncertain and still needs to be tested.", ("problem_opportunity", "customer_system")),
        ("strategic_choices", "Strategic choices", "strategy", "Choose what to do, what not to do and what would trigger a change.", ("market_demand", "assumptions_evidence", "goals_outcomes")),
        ("competitive_advantage", "Competitive advantage and defensibility", "strategy", "Identify the capabilities and assets that can make the position durable.", ("strategic_choices", "competition_ecosystem")),
        ("value_proposition", "Value proposition and positioning", "value", "Define the promised outcome and why a priority stakeholder should choose it.", ("customer_system", "problem_opportunity")),
        ("offering_portfolio", "Offering and portfolio", "value", "Specify the products, services and experiences that deliver the promise.", ("value_proposition",)),
        ("business_model", "Business model and value architecture", "value", "Connect how value is created, delivered, captured and sustained.", ("value_proposition", "offering_portfolio", "strategic_choices")),
        ("economic_model", "Economic, pricing and payment model", "value", "Make pricing, cost, payment, margin and sustainability mechanics explicit.", ("business_model",)),
        ("brand_narrative", "Brand, reputation and narrative", "access", "Build a credible story and trust signals around the venture's value.", ("value_proposition",)),
        ("marketing_demand", "Marketing and demand generation", "access", "Plan how the first priority audience discovers and responds to the offer.", ("customer_system", "brand_narrative")),
        ("channels_distribution", "Channels, distribution and access", "access", "Choose the routes through which people discover, buy, receive and support the offer.", ("marketing_demand", "business_model")),
        ("sales_operations", "Sales and commercial operations", "access", "Create a repeatable path from qualified interest to agreement and renewal.", ("channels_distribution", "economic_model")),
        ("customer_success", "Customer onboarding, service and success", "access", "Ensure customers can adopt, receive value and continue successfully.", ("offering_portfolio", "sales_operations")),
        ("value_streams", "Value streams, processes and workflows", "operations", "Map the end-to-end work that turns inputs into customer value.", ("business_model", "customer_success")),
        ("operations_delivery", "Operations and delivery system", "operations", "Set capacity, delivery controls and continuous improvement for day-to-day execution.", ("value_streams",)),
        ("supply_chain", "Supply chain, procurement and partner delivery", "operations", "Manage sourcing, partners, dependencies and delivery resilience.", ("operations_delivery",)),
        ("quality_management", "Quality management", "operations", "Define standards, checks, corrective action and continuous improvement.", ("operations_delivery", "value_streams")),
        ("organisation_people", "Organisation, people and culture", "enablers", "Design roles, teams, culture and people systems needed to deliver the venture.", ("governance_decisions", "operations_delivery")),
        ("capabilities_assets", "Capabilities, resources and assets", "enablers", "Track the capabilities, resources and assets that enable the strategy.", ("competitive_advantage", "organisation_people")),
        ("technology_architecture", "Technology, systems and architecture", "enablers", "Keep systems, integrations, reliability and technical decisions aligned with the venture.", ("capabilities_assets", "operations_delivery")),
        ("data_knowledge", "Data, information, records and knowledge", "enablers", "Protect the information, evidence and institutional memory that support decisions.", ("technology_architecture", "assumptions_evidence")),
        ("ip_innovation", "Intellectual property and innovation", "enablers", "Manage protected knowledge, innovation work and commercialisation learning.", ("capabilities_assets", "offering_portfolio")),
        ("finance_capital", "Finance, accounting and capital", "viability", "Maintain cash, controls, forecasts, capital needs and financial resilience.", ("economic_model", "goals_outcomes")),
        ("legal_compliance", "Legal entity, contracts and compliance", "viability", "Establish the legitimate operating boundary and manage material obligations.", ("venture_identity", "governance_decisions")),
        ("risk_control_audit", "Risk, control and audit", "assurance", "Identify material uncertainty, assign controls and create a reliable response path.", ("assumptions_evidence", "governance_decisions")),
        ("security_privacy_resilience", "Security, privacy, safety and resilience", "assurance", "Protect people, data and operations and prepare for disruption.", ("technology_architecture", "data_knowledge", "risk_control_audit")),
        ("ethics_impact_sustainability", "Ethics, impact and sustainability", "assurance", "Make intended impact, safeguards and sustainability commitments operational.", ("purpose_mission_vision", "stakeholder_system")),
        ("performance_learning", "Performance, measurement and learning", "evolution", "Use metrics, reviews and evidence to learn whether the venture is improving.", ("goals_outcomes", "assumptions_evidence")),
        ("planning_projects_change", "Planning, portfolio, projects and change", "evolution", "Coordinate the initiatives, dependencies and change needed to move the venture forward.", ("strategic_choices", "performance_learning")),
        ("external_relationships", "External relationships and institutional ecosystem", "evolution", "Maintain the partnerships and institutional relationships the venture depends on.", ("stakeholder_system", "strategic_choices")),
        ("scaling_lifecycle", "Scaling, lifecycle and transition", "evolution", "Prepare for scale, pivot, pause, succession or a responsible transition.", ("performance_learning", "finance_capital", "risk_control_audit")),
        ("physical_footprint", "Physical footprint and workplace", "operations", "Make an explicit decision about sites, facilities, remote work and physical continuity.", ("operations_delivery",)),
        ("industry_modules", "Industry-specific modules", "assurance", "Identify sector-specific duties that must be added to the core venture architecture.", ("legal_compliance", "risk_control_audit")),
    )

    VALID_APPLICABILITY = {"active_internally", "partner_provided", "outsourced", "automated", "planned", "experimenting", "deliberately_deferred", "not_applicable", "unknown"}
    VALID_MATURITY = {"unknown", "defined", "testing", "operating", "improving"}
    RECORD_SECTIONS = {
        "contributors": list, "boundaries": list, "assumptions": list, "evidence": list,
        "inputs": dict, "outputs": dict, "dependencies": list, "stakeholders": list,
        "capabilities_resources": list, "processes": list, "activities": list, "resources": list,
        "policies": list, "business_rules": list, "data_systems": list,
        "financial_effects": dict, "metrics": list, "metric_thresholds": list,
        "risks_controls": list, "obligations": list, "decisions": list, "actions": list,
    }
    DEFAULT_INPUTS = (
        ("current_state", "What is true about this area today?", True),
        ("desired_state", "What would good look like in the next stage?", True),
        ("accountable_owner", "Who is accountable for moving this forward?", True),
        ("key_assumption", "What must be tested or clarified before relying on this?", True),
    )

    @classmethod
    def _spec(cls, component_id: str) -> Dict[str, Any]:
        for component_id_, name, domain, definition, dependencies in cls.SPECS:
            if component_id_ == component_id:
                return {"id": component_id_, "title": name, "domain": domain, "definition": definition, "outcome": definition, "dependencies": list(dependencies), "inputs": cls.DEFAULT_INPUTS}
        raise ValueError("Unknown venture component")

    @classmethod
    def _component_public(cls, spec: Dict[str, Any], record: VentureComponentRecord | None = None) -> Dict[str, Any]:
        result = {"id": spec["id"], "title": spec["title"], "phase": spec["domain"].replace("_", " ").title(), "outcome": spec["outcome"], "inputs": [{"key": key, "label": label, "required": required} for key, label, required in spec["inputs"]]}
        if record:
            result["state"] = {"applicability": record.applicability, "maturity_level": record.maturity_level, "confidence_level": record.confidence_level, "accountable_owner": record.accountable_owner, "updated_at": record.updated_at.isoformat() if record.updated_at else None}
            # Persisted founder answers are safe to resume in the UI. The
            # internal methods that interpret them remain server-side only.
            result["draft_inputs"] = record.get_section("inputs", {})
        return result

    @classmethod
    def catalogue(cls, user_id: int, venture_id: int | None = None) -> Dict[str, Any]:
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        records = cls._ensure_records(user_id, venture_id)
        # A catalogue visit initializes the living venture architecture.  This
        # must survive the request teardown even before a founder composes the
        # first component.
        db.session.commit()
        by_id = {record.component_id: record for record in records}
        components = [cls._component_public(cls._spec(spec[0]), by_id[spec[0]]) for spec in cls.SPECS]
        active = [record for record in records if record.applicability not in {"unknown", "planned", "deliberately_deferred", "not_applicable"}]
        return {"components": components, "summary": {"total": len(components), "active": len(active), "needs_definition": len([record for record in records if record.maturity_level == "unknown"]), "next_focus": cls._next_focus(records)}, "operating_principle": "Changepreneurship connects the relevant business methods in the background, so you can focus on the venture decision, evidence and next action."}

    @classmethod
    def compose(cls, user_id: int, component_id: str, values: Dict[str, Any], venture_id: int | None = None) -> Dict[str, Any]:
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        spec = cls._spec(component_id)
        record = cls._record_for(user_id, venture_id, component_id)
        if record is None:
            cls._ensure_records(user_id, venture_id)
            record = cls._record_for(user_id, venture_id, component_id)
        cleaned = {key: str(value).strip() for key, value in (values or {}).items() if value is not None}
        missing = [label for key, label, required in spec["inputs"] if required and not cleaned.get(key)]
        status = "needs_input" if missing else "ready_for_review"
        decision = cls._decision(spec, cleaned, missing)
        action = cls._action(spec, cleaned, missing)
        brain_context = VentureKnowledgeCatalog.context_for(component_id, spec["domain"], cleaned)
        cls._save_build(record, spec, cleaned, missing, decision, action, brain_context)
        db.session.commit()
        next_focus = cls._next_focus(cls._ensure_records(user_id, venture_id))
        return {"component": cls._component_public(spec, record), "record": record.to_dict(), "status": status, "missing_inputs": missing, "decision": decision, "evidence_request": cls._evidence_request(spec, cleaned, missing), "action_card": action, "build_steps": cls._build_steps(spec, missing), "next_focus": next_focus}

    @classmethod
    def update(cls, user_id: int, component_id: str, values: Dict[str, Any], venture_id: int | None = None) -> Dict[str, Any]:
        venture_id = cls._resolve_owned_venture(user_id, venture_id)
        spec = cls._spec(component_id)
        cls._ensure_records(user_id, venture_id)
        record = cls._record_for(user_id, venture_id, component_id)
        for field in ("applicability", "lifecycle_status", "current_state", "desired_state", "maturity_level", "accountable_owner", "confidence_level"):
            if field in values:
                value = values[field]
                if field == "applicability" and value not in cls.VALID_APPLICABILITY:
                    raise ValueError("Invalid applicability")
                if field == "maturity_level" and value not in cls.VALID_MATURITY:
                    raise ValueError("Invalid maturity level")
                setattr(record, field, value)
        for section, expected_type in cls.RECORD_SECTIONS.items():
            if section in values:
                value = values[section]
                if not isinstance(value, expected_type):
                    raise ValueError(f"{section} must be a {expected_type.__name__}")
                record.set_section(section, value)
        for field in ("target_date", "review_date"):
            if field in values:
                record_value = values[field]
                if record_value in (None, ""):
                    setattr(record, field, None)
                elif isinstance(record_value, str):
                    try:
                        setattr(record, field, datetime.fromisoformat(record_value.replace("Z", "+00:00")))
                    except ValueError as exc:
                        raise ValueError(f"{field} must be an ISO-8601 date or datetime") from exc
                else:
                    raise ValueError(f"{field} must be an ISO-8601 date or datetime")
        cls._record_history(record, "component_record_updated")
        db.session.commit()
        return {"component": cls._component_public(spec, record), "record": record.to_dict()}

    @staticmethod
    def _resolve_owned_venture(
        user_id: int,
        venture_id: int | str | None,
    ) -> int | None:
        if venture_id is None:
            return None
        if type(venture_id) is int:
            normalized_id = venture_id
        elif (
            isinstance(venture_id, str)
            and venture_id.isascii()
            and venture_id.isdigit()
            and len(venture_id) <= 10
            and (venture_id == "0" or not venture_id.startswith("0"))
        ):
            normalized_id = int(venture_id)
        else:
            raise InvalidVentureIdError("Invalid venture ID")
        if not 1 <= normalized_id <= 2_147_483_647:
            raise InvalidVentureIdError("Invalid venture ID")
        if Venture.query.filter_by(id=normalized_id, user_id=user_id).first() is None:
            raise VentureNotFoundError("Venture not found")
        return normalized_id

    @classmethod
    def _ensure_records(cls, user_id: int, venture_id: int | None) -> List[VentureComponentRecord]:
        query = VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=venture_id)
        existing = {record.component_id: record for record in query.all()}
        for component_id, name, domain, definition, _dependencies in cls.SPECS:
            if component_id not in existing:
                record = VentureComponentRecord(user_id=user_id, venture_id=venture_id, component_id=component_id, component_name=name, domain=domain, definition=definition)
                existing[component_id] = record
                db.session.add(record)
            elif not existing[component_id].definition:
                existing[component_id].definition = definition
        db.session.flush()
        return [existing[component_id] for component_id, *_ in cls.SPECS]

    @staticmethod
    def _record_for(user_id: int, venture_id: int | None, component_id: str) -> VentureComponentRecord | None:
        return VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=venture_id, component_id=component_id).first()

    @classmethod
    def _save_build(cls, record: VentureComponentRecord, spec: Dict[str, Any], values: Dict[str, str], missing: List[str], decision: str, action: Dict[str, str], brain_context: Dict[str, Any]) -> None:
        record.current_state = values.get("current_state") or record.current_state
        record.desired_state = values.get("desired_state") or record.desired_state
        record.accountable_owner = values.get("accountable_owner") or record.accountable_owner
        record.applicability = "experimenting" if missing else "active_internally"
        record.maturity_level = "defined" if missing else "testing"
        record.confidence_level = "low" if missing else "medium"
        record.set_section("inputs", values)
        record.set_section("dependencies", spec["dependencies"])
        record.set_section("assumptions", [values["key_assumption"]] if values.get("key_assumption") else [])
        record.set_section("decisions", [{"summary": decision, "at": datetime.now().isoformat()}])
        record.set_section("actions", [action])
        record.set_section("outputs", {"next_action": action["title"], "decision": decision})
        record.set_section("brain_context", brain_context)
        cls._record_history(record, "component_composed")

    @staticmethod
    def _record_history(record: VentureComponentRecord, event: str) -> None:
        history = record.get_section("version_history", [])
        history.append({"version": record.version + 1, "event": event, "at": datetime.now().isoformat()})
        record.version += 1
        record.set_section("version_history", history[-30:])

    @classmethod
    def _next_focus(cls, records: Iterable[VentureComponentRecord]) -> str:
        by_id = {record.component_id: record for record in records}
        for component_id, *_ in cls.SPECS:
            record = by_id[component_id]
            if record.maturity_level == "unknown" and all(by_id[dependency].maturity_level != "unknown" for dependency in cls._spec(component_id)["dependencies"]):
                return component_id
        return "performance_learning"

    @staticmethod
    def _decision(spec: Dict[str, Any], values: Dict[str, str], missing: List[str]) -> str:
        if missing:
            return "Complete the missing inputs before treating this part of the venture as a decision. Changepreneurship keeps the uncertainty visible rather than filling gaps with assumptions."
        return f"Define {spec['title'].lower()} around the current state, desired state and accountable owner you supplied. The brain will keep its dependencies, evidence needs and next action connected to the wider venture."

    @staticmethod
    def _action(spec: Dict[str, Any], values: Dict[str, str], missing: List[str]) -> Dict[str, str]:
        if missing:
            return {"title": "Complete the decision inputs", "why_now": f"{len(missing)} essential input(s) are missing.", "status": "blocked"}
        return {"title": f"Validate the key assumption for {spec['title'].lower()}", "why_now": "This keeps the component evidence-led before it becomes a fixed operating commitment.", "status": "ready"}

    @staticmethod
    def _evidence_request(spec: Dict[str, Any], values: Dict[str, str], missing: List[str]) -> str:
        if missing:
            return "Specify the current decision inputs first; then Changepreneurship can ask for the evidence that matters."
        return f"Collect direct evidence that tests: {values.get('key_assumption') or 'the central assumption in this component'}."

    @staticmethod
    def _build_steps(spec: Dict[str, Any], missing: List[str]) -> List[str]:
        if missing:
            return ["Clarify the current state.", "Name the accountable owner.", "State the assumption that needs evidence."]
        return ["Review the component with its accountable owner.", "Collect the requested evidence.", "Reassess the connected venture decisions after the evidence changes."]
