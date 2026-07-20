"""Private MBA knowledge index used by the Venture Architecture brain.

This is deliberately an implementation detail: founders work with a venture
decision, its evidence and its next action.  The catalogue gives the backend a
structured way to select the relevant analytical lenses without exposing a
course catalogue or framework vocabulary in the product UI.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List


# Each entry follows the master-index contract: concept, discipline,
# definition, formula, diagnostic question, venture phase, example,
# prerequisites and related concepts.  ``components`` is the bridge from
# private knowledge to the persistent venture architecture.
MBA_KNOWLEDGE_INDEX: tuple[Dict[str, Any], ...] = (
    {"id": "general_management", "concept": "General management and business fundamentals", "discipline": "General management", "definition": "The venture's purpose, goals, governance, resources and operating model considered as one system.", "formula": None, "diagnostic_question": "What must be true for this venture to create, deliver and sustain value responsibly?", "venture_phase": "foundation", "example": "Connect a mission to named objectives, owners, controls and delivery capabilities.", "prerequisites": (), "related_concepts": ("purpose", "mission", "vision", "operating model", "KPI", "governance"), "components": ("venture_identity", "purpose_mission_vision", "goals_outcomes", "governance_decisions")},
    {"id": "business_models", "concept": "Business and revenue models", "discipline": "Business models", "definition": "The logic through which a venture creates, delivers and captures value across customers, partners, resources and money flows.", "formula": "profit = revenue - total_cost", "diagnostic_question": "Which value exchange is repeatable, understandable and economically sustainable?", "venture_phase": "value", "example": "Test whether a service, marketplace or licensing model fits the customer and cost structure.", "prerequisites": ("customer_system", "value_proposition"), "related_concepts": ("business model canvas", "revenue model", "cost model", "subscription", "pay-per-use", "marketplace"), "components": ("business_model", "economic_model", "offering_portfolio", "channels_distribution")},
    {"id": "microeconomics", "concept": "Managerial microeconomics", "discipline": "Economics", "definition": "How individual customers, competitors and suppliers respond to incentives, prices, constraints and alternatives.", "formula": "contribution_margin = price - variable_cost", "diagnostic_question": "What changes in demand, willingness to pay or cost would alter this decision?", "venture_phase": "market", "example": "Use willingness to pay and price elasticity to choose a pricing experiment.", "prerequisites": ("market_demand",), "related_concepts": ("supply", "demand", "elasticity", "switching costs", "network effects", "make-or-buy"), "components": ("market_demand", "competition_ecosystem", "economic_model", "strategic_choices")},
    {"id": "behavioural_economics", "concept": "Game theory and behavioural economics", "discipline": "Decision science", "definition": "How strategic interaction, incentives and cognitive biases affect market and stakeholder decisions.", "formula": None, "diagnostic_question": "Which incentives, information gaps or predictable biases can change stakeholder behaviour?", "venture_phase": "strategy", "example": "Test whether a default, social proof or incentive improves adoption without creating a dark pattern.", "prerequisites": ("stakeholder_system",), "related_concepts": ("nash equilibrium", "anchoring", "loss aversion", "social proof", "nudge", "principal-agent"), "components": ("stakeholder_system", "competition_ecosystem", "brand_narrative", "sales_operations", "ethics_impact_sustainability")},
    {"id": "macroeconomics", "concept": "Macroeconomics and the global economy", "discipline": "Economics", "definition": "External economic conditions that affect demand, cost, finance, labour and expansion choices.", "formula": None, "diagnostic_question": "Which external economic indicators could materially change demand, funding or operating costs?", "venture_phase": "market", "example": "Model a downside case for inflation, interest rates or currency exposure.", "prerequisites": ("external_environment",), "related_concepts": ("inflation", "interest rate", "exchange rate", "recession", "country risk", "trade balance"), "components": ("external_environment", "market_demand", "finance_capital", "scaling_lifecycle")},
    {"id": "financial_accounting", "concept": "Financial accounting and reporting", "discipline": "Accounting", "definition": "Reliable records of assets, liabilities, revenue, expenses, profit and cash flows.", "formula": "assets = liabilities + equity", "diagnostic_question": "Can this financial claim be traced to a consistent, auditable record?", "venture_phase": "viability", "example": "Reconcile invoicing, receivables, costs and cash flow before using a profit claim.", "prerequisites": ("economic_model",), "related_concepts": ("balance sheet", "income statement", "cash flow", "working capital", "IFRS", "audit"), "components": ("finance_capital", "economic_model", "legal_compliance", "risk_control_audit")},
    {"id": "managerial_accounting", "concept": "Managerial accounting and management control", "discipline": "Accounting", "definition": "Decision-useful cost, budget, variance and responsibility information for running the venture.", "formula": "break_even_units = fixed_cost / contribution_margin", "diagnostic_question": "Which cost, volume or price assumption is most likely to invalidate the operating plan?", "venture_phase": "viability", "example": "Compare actual and planned contribution margin by offering or channel.", "prerequisites": ("economic_model",), "related_concepts": ("cost driver", "budget", "variance", "break-even", "activity-based costing", "responsibility centre"), "components": ("economic_model", "finance_capital", "performance_learning", "operations_delivery")},
    {"id": "corporate_finance", "concept": "Corporate finance", "discipline": "Finance", "definition": "Capital allocation, cash resilience, funding, investment and risk-return decisions.", "formula": "NPV = sum(cash_flow_t / (1 + discount_rate)^t)", "diagnostic_question": "Does this use of capital still create value under a credible downside case?", "venture_phase": "viability", "example": "Compare a build investment with a partner option using cash flows and risk.", "prerequisites": ("finance_capital",), "related_concepts": ("NPV", "IRR", "WACC", "runway", "capital structure", "sensitivity analysis"), "components": ("finance_capital", "economic_model", "strategic_choices", "scaling_lifecycle")},
    {"id": "investments", "concept": "Investments and capital markets", "discipline": "Finance", "definition": "Risk-return, diversification and capital-market concepts relevant to investing or raising capital.", "formula": "sharpe_ratio = (return - risk_free_rate) / volatility", "diagnostic_question": "What return is expected for the risk assumed, and what is the downside exposure?", "venture_phase": "viability", "example": "Assess whether an investor, treasury or impact-investment choice matches the risk policy.", "prerequisites": ("finance_capital",), "related_concepts": ("portfolio", "beta", "liquidity", "credit risk", "impact investing", "valuation"), "components": ("finance_capital", "ownership_rights", "risk_control_audit", "scaling_lifecycle")},
    {"id": "valuation_corporate_development", "concept": "Valuation and corporate development", "discipline": "Finance", "definition": "Methods for valuing a venture, investment, merger, partnership or exit decision.", "formula": "enterprise_value = discounted_cash_flows + terminal_value", "diagnostic_question": "What value driver, diligence finding or integration risk would change this transaction decision?", "venture_phase": "evolution", "example": "Separate standalone value from unproven acquisition synergies.", "prerequisites": ("finance_capital", "strategic_choices"), "related_concepts": ("DCF", "multiples", "due diligence", "synergy", "M&A", "exit"), "components": ("finance_capital", "ownership_rights", "external_relationships", "scaling_lifecycle")},
    {"id": "strategy", "concept": "Strategy", "discipline": "Strategy", "definition": "A coherent set of choices about where to play, how to win and what to decline.", "formula": None, "diagnostic_question": "What trade-off makes this position coherent rather than a list of aspirations?", "venture_phase": "strategy", "example": "Choose one beachhead, a differentiator and a clear no-go boundary.", "prerequisites": ("market_demand", "assumptions_evidence"), "related_concepts": ("five forces", "PESTEL", "SWOT", "VRIO", "scenario planning", "Ansoff"), "components": ("strategic_choices", "competitive_advantage", "external_environment", "competition_ecosystem")},
    {"id": "marketing", "concept": "Marketing", "discipline": "Marketing", "definition": "Research, segmentation, positioning, demand creation and measurement of market access.", "formula": "ROAS = attributable_revenue / advertising_spend", "diagnostic_question": "Which priority segment has a validated need and a credible route to attention and conversion?", "venture_phase": "access", "example": "Run a focused message-and-channel test for one ideal customer profile.", "prerequisites": ("customer_system", "value_proposition"), "related_concepts": ("STP", "TAM", "positioning", "customer journey", "brand equity", "attribution"), "components": ("customer_system", "market_demand", "value_proposition", "brand_narrative", "marketing_demand")},
    {"id": "sales_revops", "concept": "Sales, revenue operations and customer success", "discipline": "Commercial operations", "definition": "The repeatable system from lead qualification through contracting, adoption, retention and expansion.", "formula": "sales_velocity = opportunities * win_rate * deal_value / sales_cycle_days", "diagnostic_question": "Where does qualified demand lose momentum or value before renewal?", "venture_phase": "access", "example": "Instrument lead-to-activation hand-offs and assign accountable commercial owners.", "prerequisites": ("marketing_demand", "channels_distribution"), "related_concepts": ("pipeline", "conversion", "CAC", "LTV", "retention", "NPS"), "components": ("sales_operations", "customer_success", "marketing_demand", "performance_learning")},
    {"id": "operations_quality", "concept": "Operations management and quality", "discipline": "Operations", "definition": "Design, capacity, flow, quality control and continuous improvement of value delivery.", "formula": "little_law = work_in_progress / throughput", "diagnostic_question": "What is the constraint or quality failure that most limits reliable customer value?", "venture_phase": "operations", "example": "Map a value stream, expose the bottleneck and define a control metric.", "prerequisites": ("value_streams",), "related_concepts": ("SIPOC", "theory of constraints", "lean", "six sigma", "DMAIC", "quality assurance"), "components": ("value_streams", "operations_delivery", "quality_management", "performance_learning")},
    {"id": "supply_chain", "concept": "Supply chain, logistics and procurement", "discipline": "Operations", "definition": "Sourcing, supplier relationships, inventory, logistics and resilience of external delivery dependencies.", "formula": "inventory_turnover = cost_of_goods_sold / average_inventory", "diagnostic_question": "Which supplier, inventory or delivery dependency creates the highest service or resilience risk?", "venture_phase": "operations", "example": "Set supplier criteria, an alternate source and on-time-in-full measure.", "prerequisites": ("operations_delivery",), "related_concepts": ("procurement", "supplier risk", "inventory", "logistics", "make-or-buy", "resilience"), "components": ("supply_chain", "operations_delivery", "risk_control_audit", "external_relationships")},
    {"id": "organisation_design", "concept": "Organisational behaviour and design", "discipline": "Organisation", "definition": "How roles, structure, culture, authority and coordination enable the venture to work.", "formula": None, "diagnostic_question": "Does the organisation make accountable decisions and collaboration easy at the current stage?", "venture_phase": "enablers", "example": "Clarify ownership, span of control and escalation before adding a new team.", "prerequisites": ("governance_decisions",), "related_concepts": ("culture", "structure", "delegation", "psychological safety", "coordination", "social capital"), "components": ("organisation_people", "governance_decisions", "capabilities_assets", "planning_projects_change")},
    {"id": "leadership_change", "concept": "Leadership and change management", "discipline": "Leadership", "definition": "Leading people through decisions, adoption, capability building and change.", "formula": None, "diagnostic_question": "Who must change behaviour, what prevents adoption and how will reinforcement work?", "venture_phase": "evolution", "example": "Pair a change owner, stakeholder plan and adoption measure with a new operating process.", "prerequisites": ("stakeholder_system",), "related_concepts": ("ADKAR", "Kotter", "7S", "coaching", "trust", "change readiness"), "components": ("organisation_people", "planning_projects_change", "stakeholder_system", "governance_decisions")},
    {"id": "people_analytics", "concept": "Human-resource management and people analytics", "discipline": "People", "definition": "Workforce strategy, hiring, development, performance, reward and people evidence.", "formula": "revenue_per_employee = revenue / average_headcount", "diagnostic_question": "Which capability, capacity or employment risk must be addressed before the next stage?", "venture_phase": "enablers", "example": "Set a workforce plan with a named capability gap and hiring gate.", "prerequisites": ("organisation_people",), "related_concepts": ("workforce planning", "competency", "compensation", "retention", "succession", "people analytics"), "components": ("organisation_people", "capabilities_assets", "finance_capital", "risk_control_audit")},
    {"id": "entrepreneurship", "concept": "Entrepreneurship and venture building", "discipline": "Venture building", "definition": "Discovery, validation, experimentation, funding and staged scaling under uncertainty.", "formula": None, "diagnostic_question": "What is the riskiest assumption, and what smallest ethical test can materially reduce it?", "venture_phase": "foundation", "example": "Run a time-boxed test that can cause a pivot, not merely confirm optimism.", "prerequisites": ("venture_identity",), "related_concepts": ("lean startup", "MVP", "pivot", "product-market fit", "runway", "term sheet"), "components": ("founder_readiness", "problem_opportunity", "assumptions_evidence", "offering_portfolio", "scaling_lifecycle")},
    {"id": "innovation_product", "concept": "Innovation, design and product management", "discipline": "Product", "definition": "User-centred discovery, portfolio choice, delivery, adoption and responsible product evolution.", "formula": "RICE = reach * impact * confidence / effort", "diagnostic_question": "Which user outcome justifies the next smallest product or service investment?", "venture_phase": "value", "example": "Prioritise a validated job-to-be-done over an untested feature request.", "prerequisites": ("problem_opportunity", "customer_system"), "related_concepts": ("design thinking", "JTBD", "roadmap", "RICE", "Kano", "A/B testing"), "components": ("offering_portfolio", "value_proposition", "ip_innovation", "customer_success")},
    {"id": "analytics_decision_science", "concept": "Statistics, analytics and decision science", "discipline": "Analytics", "definition": "Evidence collection, uncertainty analysis, experimentation and decision support.", "formula": "confidence_interval = estimate ± critical_value * standard_error", "diagnostic_question": "What evidence would distinguish a real signal from noise, bias or correlation?", "venture_phase": "market", "example": "Predefine a hypothesis, sample and threshold before interpreting a test.", "prerequisites": ("assumptions_evidence",), "related_concepts": ("hypothesis test", "bias", "regression", "forecasting", "Monte Carlo", "decision tree"), "components": ("assumptions_evidence", "performance_learning", "market_demand", "risk_control_audit")},
    {"id": "digital_ai", "concept": "Information systems, digital business and AI", "discipline": "Technology", "definition": "Systems, data, automation and AI capabilities governed for utility, security and accountability.", "formula": None, "diagnostic_question": "Is the system reliable, governed and proportionate to the decision or customer value it enables?", "venture_phase": "enablers", "example": "Define data ownership, access control and human review before automating a material decision.", "prerequisites": ("technology_architecture",), "related_concepts": ("data governance", "API", "cloud", "AI governance", "model risk", "cybersecurity"), "components": ("technology_architecture", "data_knowledge", "security_privacy_resilience", "ip_innovation")},
    {"id": "governance_law_tax", "concept": "Governance, business law, compliance and taxation", "discipline": "Governance", "definition": "The legal, contractual, tax and accountability boundary that makes the venture legitimate.", "formula": None, "diagnostic_question": "Which obligation, decision right or contract condition could make this action invalid or unsafe?", "venture_phase": "assurance", "example": "Attach an owner and review date to a contract, registration or compliance obligation.", "prerequisites": ("venture_identity",), "related_concepts": ("corporate governance", "contract", "privacy", "tax", "AML", "competition law"), "components": ("ownership_rights", "governance_decisions", "legal_compliance", "risk_control_audit")},
    {"id": "ethics_sustainability", "concept": "Ethics, corporate responsibility and sustainability", "discipline": "Impact", "definition": "The venture's human, social and environmental consequences, safeguards and accountable impact claims.", "formula": "impact = outcomes - deadweight - displacement", "diagnostic_question": "Who could be harmed or excluded, and what evidence supports the impact claim?", "venture_phase": "assurance", "example": "Set a safeguard, complaint path and measurable impact outcome before marketing a benefit claim.", "prerequisites": ("stakeholder_system",), "related_concepts": ("ESG", "theory of change", "double materiality", "responsible AI", "human rights", "greenwashing"), "components": ("ethics_impact_sustainability", "stakeholder_system", "legal_compliance", "performance_learning")},
    {"id": "international_business", "concept": "International business and cross-cultural management", "discipline": "International strategy", "definition": "Market entry, localisation, country risk and cross-cultural operating choices.", "formula": None, "diagnostic_question": "What local demand, regulatory, cultural or currency condition must hold before expansion?", "venture_phase": "evolution", "example": "Test local demand and CAGE distance before committing to an entry mode.", "prerequisites": ("market_demand", "external_environment"), "related_concepts": ("CAGE", "localisation", "FDI", "country risk", "export controls", "global value chain"), "components": ("external_environment", "market_demand", "legal_compliance", "scaling_lifecycle")},
    {"id": "negotiation_communication", "concept": "Negotiation, influence and communication", "discipline": "Relationships", "definition": "Structured preparation and communication for agreements, stakeholder alignment and conflict resolution.", "formula": None, "diagnostic_question": "What interests, alternatives and authority limits shape a fair and durable agreement?", "venture_phase": "governance", "example": "Prepare a BATNA, decision mandate and shared success criteria before a partner negotiation.", "prerequisites": ("stakeholder_system",), "related_concepts": ("BATNA", "ZOPA", "stakeholder mapping", "storytelling", "board paper", "mediation"), "components": ("stakeholder_system", "external_relationships", "sales_operations", "governance_decisions")},
    {"id": "projects_process", "concept": "Project, programme and process management", "discipline": "Execution", "definition": "Planning, dependencies, delivery controls and benefits realisation for change work.", "formula": "schedule_variance = earned_value - planned_value", "diagnostic_question": "What dependency, decision, resource or risk currently determines delivery confidence?", "venture_phase": "evolution", "example": "Use a small portfolio with named owners, milestones, risks and benefit measures.", "prerequisites": ("strategic_choices",), "related_concepts": ("roadmap", "RACI", "critical path", "RAID", "agile", "benefits realisation"), "components": ("planning_projects_change", "value_streams", "performance_learning", "governance_decisions")},
    {"id": "risk_resilience", "concept": "Risk, crisis and resilience management", "discipline": "Risk", "definition": "Identification, treatment, controls, response and recovery for material uncertainty.", "formula": "risk_exposure = likelihood * impact", "diagnostic_question": "What failure mode exceeds the venture's appetite, and which control or contingency reduces it?", "venture_phase": "assurance", "example": "Assign a risk owner, early warning indicator, preventive control and recovery action.", "prerequisites": ("assumptions_evidence",), "related_concepts": ("risk register", "ERM", "business continuity", "stress test", "incident response", "RTO"), "components": ("risk_control_audit", "security_privacy_resilience", "finance_capital", "supply_chain")},
    {"id": "structured_problem_solving", "concept": "Consulting and structured problem-solving", "discipline": "Decision making", "definition": "Hypothesis-led framing, analysis, option comparison and implementation synthesis.", "formula": None, "diagnostic_question": "What is the smallest decision-relevant problem statement and what evidence would change the recommendation?", "venture_phase": "strategy", "example": "Use an issue tree and weighted criteria to choose between credible options.", "prerequisites": ("assumptions_evidence",), "related_concepts": ("MECE", "issue tree", "root cause", "cost-benefit", "scenario", "pyramid principle"), "components": ("problem_opportunity", "strategic_choices", "assumptions_evidence", "planning_projects_change")},
    {"id": "specialist_electives", "concept": "Specialist and industry modules", "discipline": "Industry practice", "definition": "Sector-specific concepts, duties, economics and safety requirements that supplement the common venture core.", "formula": None, "diagnostic_question": "Which sector module is required before this venture can safely or legally operate?", "venture_phase": "assurance", "example": "Add a regulated payments, healthcare or charity module with its own obligations and controls.", "prerequisites": ("venture_identity", "legal_compliance"), "related_concepts": ("healthcare", "financial services", "education", "construction", "energy", "AI"), "components": ("industry_modules", "legal_compliance", "risk_control_audit", "physical_footprint")},
)


# The supplied master index is packaged in full (2,454 deduplicated concepts).
# The compact entries above add decision-grade definitions and routing; this
# complete index makes the underlying knowledge base exhaustive without
# overwhelming founders with a giant checklist.
MBA_MASTER_CONCEPTS: tuple[Dict[str, Any], ...] = tuple(json.loads(
    Path(__file__).with_name("mba_master_concepts.json").read_text(encoding="utf-8")
))


# The source index is organised by MBA discipline, whereas the product makes
# decisions through venture domains.  This bridge lets every indexed concept
# participate in private routing without turning the product into a curriculum.
DISCIPLINE_DOMAIN_PREFIXES: tuple[tuple[str, str], ...] = (
    ("general management", "foundation"), ("business models", "value"),
    ("managerial microeconomics", "value"), ("game theory", "strategy"),
    ("macroeconomics", "market"), ("financial accounting", "viability"),
    ("managerial accounting", "viability"), ("corporate finance", "viability"),
    ("investments", "viability"), ("valuation", "viability"),
    ("strategy", "strategy"), ("marketing", "access"),
    ("sales", "access"), ("operations", "operations"),
    ("supply chain", "operations"), ("organizational", "enablers"),
    ("leadership", "enablers"), ("human-resource", "enablers"),
    ("entrepreneurship", "foundation"), ("innovation", "value"),
    ("statistics", "evolution"), ("information systems", "enablers"),
    ("governance", "assurance"), ("ethics", "assurance"),
    ("international", "market"), ("negotiation", "governance"),
    ("project", "evolution"), ("risk", "assurance"),
    ("consulting", "strategy"), ("important specialised", "assurance"),
)


def _domain_for_discipline(discipline: str) -> str:
    normalized = discipline.lower()
    for prefix, domain in DISCIPLINE_DOMAIN_PREFIXES:
        if normalized.startswith(prefix):
            return domain
    return "foundation"


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]{3,}", value.lower())}


class VentureKnowledgeCatalog:
    """Select private, component-relevant knowledge without revealing methods."""

    @classmethod
    def coverage_count(cls) -> int:
        return len(MBA_MASTER_CONCEPTS)

    @classmethod
    def discipline_count(cls) -> int:
        return len(MBA_KNOWLEDGE_INDEX)

    @classmethod
    def context_for(cls, component_id: str, domain: str, values: Dict[str, str]) -> Dict[str, Any]:
        text = " ".join(str(value).lower() for value in values.values() if value)
        selected: List[Dict[str, Any]] = []
        for entry in MBA_KNOWLEDGE_INDEX:
            baseline_match = component_id in entry["components"]
            keyword_match = any(term.lower() in text for term in entry["related_concepts"])
            domain_match = entry["venture_phase"] == domain
            if baseline_match or keyword_match or domain_match:
                selected.append(entry)

        # Keep the private context focused and stable: direct component links
        # first, then textual/domain matches in master-index order.
        selected.sort(key=lambda entry: (component_id not in entry["components"], entry["id"]))
        selected = selected[:6]
        master = cls._master_context(component_id, domain, text)
        return {
            "knowledge_unit_ids": [entry["id"] for entry in selected],
            "diagnostic_questions": [entry["diagnostic_question"] for entry in selected],
            "concept_count": len(selected),
            "catalogue_coverage": cls.coverage_count(),
            # Full-index selections are private persisted context.  The public
            # Venture Builder response contains only decisions and next actions.
            "master_concept_ids": [entry["id"] for entry in master],
            "master_diagnostic_questions": [entry["diagnostic_question"] for entry in master],
            "master_concept_count": len(master),
            "component_id": component_id,
        }

    @classmethod
    def _master_context(cls, component_id: str, domain: str, text: str) -> List[Dict[str, Any]]:
        """Rank the exhaustive index for a component without exposing it."""
        query_tokens = _tokens(f"{component_id.replace('_', ' ')} {text}")
        ranked: List[tuple[int, Dict[str, Any]]] = []
        for entry in MBA_MASTER_CONCEPTS:
            entry_domain = _domain_for_discipline(entry["discipline"])
            concept_tokens = _tokens(entry["concept"])
            score = 4 if entry_domain == domain else 0
            overlap = query_tokens.intersection(concept_tokens)
            score += min(8, len(overlap) * 3)
            if entry["concept"].lower() in text:
                score += 8
            if score:
                ranked.append((score, entry))
        ranked.sort(key=lambda item: (-item[0], item[1]["discipline"], item[1]["concept"]))
        return [entry for _score, entry in ranked[:12]]

    @classmethod
    def component_coverage(cls, component_id: str) -> Iterable[Dict[str, Any]]:
        return (entry for entry in MBA_KNOWLEDGE_INDEX if component_id in entry["components"])
