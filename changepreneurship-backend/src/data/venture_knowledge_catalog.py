"""Private MBA knowledge index used by the Venture Architecture brain.

This is deliberately an implementation detail: founders work with a venture
decision, its evidence and its next action.  The catalogue gives the backend a
structured way to select the relevant analytical lenses without exposing a
course catalogue or framework vocabulary in the product UI.
"""
from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path
from src.data.financial_concept_details import enrich_master_concepts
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
    {"id": "people_analytics", "concept": "Human-resource management and people analytics", "discipline": "People", "definition": "Organisation-level workforce direction, capability planning and carefully scoped evidence.", "formula": None, "diagnostic_question": "Which organisation-level capability or capacity assumption should be reviewed before the next stage?", "venture_phase": "enablers", "example": "Review a future capability need at team level without retaining employee records or making an employment decision.", "prerequisites": ("organisation_people",), "related_concepts": ("workforce planning", "competency", "compensation", "retention", "succession", "people analytics"), "components": ("organisation_people", "capabilities_assets", "finance_capital", "risk_control_audit")},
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
    {"id": "specialist_electives", "concept": "Specialist and industry modules", "discipline": "Industry practice", "definition": "Sector, activity and geographic context that can surface questions for a qualified human specialist; this application does not supply sector rules or decide legal or safety requirements.", "formula": None, "diagnostic_question": "Which sector, geography and activity questions need review against current authoritative sources by a responsible human?", "venture_phase": "assurance", "example": "Route a scoped question to an appropriate specialist and connect any possible obligation to the legal-compliance or risk component.", "prerequisites": ("venture_identity", "legal_compliance"), "related_concepts": ("healthcare", "financial services", "education", "construction", "energy", "AI"), "components": ("industry_modules", "legal_compliance", "risk_control_audit", "physical_footprint")},
)


# The supplied master index contains 2,454 discipline rows, 2,269 exact names
# and 2,268 case-insensitive names (Product owner/Product Owner differ).
# The family summaries above are not individual concept definitions.
# Name coverage does not establish semantic completeness or implementation.
MBA_MASTER_CONCEPTS: tuple[Dict[str, Any], ...] = enrich_master_concepts(json.loads(
    Path(__file__).with_name("mba_master_concepts.json").read_text(encoding="utf-8")
))

DOCUMENTED_KNOWLEDGE = {}
for _entry in MBA_MASTER_CONCEPTS:
    if _entry['knowledge_status'] != 'source_checked':
        continue
    _unit = DOCUMENTED_KNOWLEDGE.setdefault(_entry['knowledge_id'], {
        **deepcopy(_entry), 'source_index_ids': [], 'disciplines': [],
    })
    _unit['source_index_ids'].append(_entry['id'])
    if _entry['discipline'] not in _unit['disciplines']:
        _unit['disciplines'].append(_entry['discipline'])

# These bindings describe only the code paths actually implemented. Related
# documented methods must not be reported as executed merely because selected.
APPLICATION_SCOPES = {
    'ethics_impact_sustainability': {
        'responsible_business_conduct': 'Connects activities, products and relationships to possible effects on people, the environment and society for accountable human review.',
        'business_human_rights': 'Keeps potentially affected groups and their lived experience visible for human review.',
        'sustainable_supply_chain_due_diligence': 'Connects sourcing relationships to possible adverse effects and evidence limits.',
        'impact_measurement_review': 'Separates declared actions and outputs from observed outcomes and evidence limits.',
        'meaningful_stakeholder_engagement': 'Surfaces affected groups, input methods and missing perspectives without inferring consent or representation.',
        'responsible_sourcing': 'Connects sourcing concerns to dated evidence and accountable follow-up.',
    },
    'capabilities_assets': {
        'venture_capability': 'Connects a declared venture outcome to capability needs and reviewable assumptions; does not assess a person or certify readiness.',
        'venture_resource': 'Connects needed resources to access, constraints, dependencies and evidence; planned access is not treated as secured.',
        'resource_based_view': 'Prompts qualitative review of how resources relate to a declared outcome; does not establish ownership, legality, rarity, value or durable advantage.',
        'distinctive_capability': 'Records a comparative capability claim for human review; does not rank or establish superiority.',
        'dynamic_capability': 'Connects reported change and learning needs to review; does not forecast adaptability or calculate a score.',
    },
    'technology_architecture': {
        'venture_systems_integration': 'Connects declared system boundaries and information dependencies to separately scoped reports; does not confirm an integration is operational or authorized.',
        'venture_it_governance': 'Connects technology scope, decision ownership and dated review conditions; does not approve an architecture or certify compliance.',
        'venture_technical_debt': 'Makes declared design compromises and reconsideration triggers visible; does not estimate a debt score or prioritize an investment.',
    },
    'data_knowledge': {
        'venture_data_architecture': 'Connects a declared information need to its meaning, source and boundary; does not generate or certify an enterprise data architecture.',
        'venture_data_governance': 'Surfaces accountable roles and decision practices; does not certify governance or determine legal responsibility.',
        'venture_master_data': 'Prompts review of shared definitions whose inconsistency could affect a decision; does not inspect or reconcile records.',
        'venture_data_metadata': 'Prompts the owner to capture context and limitations needed for interpretation; does not create or validate a data catalogue.',
        'venture_data_quality': 'Connects stated use, quality needs, known limitations and scoped reports; does not inspect data or calculate quality scores.',
        'venture_data_lineage': 'Surfaces source and transformation questions; does not verify end-to-end lineage.',
        'venture_data_ownership': 'Records an accountable venture role for review; does not determine legal ownership or grant authority.',
        'venture_data_stewardship': 'Makes the role maintaining definitions and issue follow-up visible; does not alter, transfer or delete records.',
    },
    'ip_innovation': {
        'venture_ip_strategy': 'Connects intangible-asset questions to stated venture aims; does not identify registrable subject matter or determine rights. The source checklist is non-exhaustive and not legal advice.',
        'venture_innovation_strategy': 'Connects the intended beneficiary and innovation choices to reviewable evidence; does not score novelty or predict commercial success.',
        'venture_ip_patent_context': 'Surfaces a question for qualified legal review; does not assess patentability, search prior art or advise filing.',
        'venture_ip_trade_secret_context': 'Surfaces high-level confidentiality and disclosure-control questions; does not store secret content or determine legal status.',
        'venture_ip_licensing_context': 'Connects a stated licensing intention to authorised specialist review; does not interpret, approve or execute an agreement.',
    },
    'planning_projects_change': {
        'behavioral_economics_bounded_rationality': 'Checks whether the founder-stated initiative priority is accompanied by its rationale and capacity assumptions; does not diagnose a decision-maker, rank initiatives or allocate resources.',
        'venture_initiative': 'Connects a bounded change effort to intended venture outcomes and an accountable role; does not assign work or claim completion.',
        'venture_project_charter': 'Keeps intended scope, outputs, exclusions and hand-off questions visible; does not certify a complete plan.',
        'milestone': 'Treats planned dates as human-review prompts; does not infer progress or completion.',
        'venture_project_portfolio': 'Surfaces priority, dependency and capacity assumptions; does not rank initiatives or allocate resources.',
        'venture_project_governance': 'Records decision-right and review questions; does not grant authority or approval.',
        'venture_benefits_realization': 'Connects expected benefit to ownership, measures and later observation; does not infer or independently verify benefit.',
        'venture_change_management': 'Surfaces affected groups, behavior change and adoption support without assessing individuals.',
        'venture_change_readiness': 'Captures declared readiness signals for human review; does not calculate a readiness score.',
        'venture_stakeholder_adoption': 'Separates planned support from dated adoption observations; launch is not treated as adoption.',
        'goal': 'Relates expected benefit to a stated goal while keeping intent separate from an observed result.',
    },
    'stakeholder_system': {
        'responsible_business_conduct': 'Surfaces who may be affected by venture activity and which reported effects need accountable review; it does not determine legal duties or positive impact.',
        'business_human_rights': 'Keeps potentially affected groups and their lived experience visible for human review; it does not identify every rights-holder or make a legal finding.',
        'meaningful_stakeholder_engagement': 'Connects group-level reported input to its method, limitations and follow-up; a plan or single record does not establish consent, representation or support.',
    },
    'industry_modules': {
        'business_human_rights': 'Routes an explicitly described human-rights question to responsible human review; does not assess whether a rights impact occurred or determine applicable law.',
    },
    'external_relationships': {
        'venture_relational_view': 'Surfaces reported contributions, complementary capabilities, relationship-specific dependencies, information sharing and governance for human review; it does not score trust, performance or advantage, or prove the relationship is mutually beneficial.',
        'responsible_business_conduct': 'Connects a declared external relationship to possible impacts and reviewable responsibility questions; it does not decide legal responsibility or certify due diligence.',
        'negotiation_batna': 'Connects an explicitly founder-described alternative if no agreement is reached to the relationship review; does not establish its feasibility, rank options or recommend a deal outcome.',
    },
    'governance_decisions': {
        'venture_governance_design': 'Connects the venture purpose and scope to declared roles, oversight practices, decision records and review questions; it does not prescribe a board or legal structure, grant authority, or assess compliance.',
        'venture_decision_rights': 'Keeps reported decision roles, rationale, implementation observations and follow-up distinct; it does not establish that a person had legal authority or that a decision was valid or executed.',
        'venture_startup_governance': 'Helps a venture describe proportionate governance practices as it develops; it does not prescribe a universal startup structure, verify effectiveness, or provide legal advice.',
    },
    'capabilities_assets': {
        'venture_capability': 'Connects a declared venture outcome to capability needs and reviewable assumptions; does not assess a person or certify readiness.',
        'venture_resource': 'Connects needed resources to access, constraints, dependencies and evidence; planned access is not treated as secured.',
        'resource_based_view': 'Prompts qualitative review of how resources relate to a declared outcome; does not establish ownership, legality, rarity, value or durable advantage.',
        'distinctive_capability': 'Records a comparative capability claim for human review; does not rank or establish superiority.',
        'dynamic_capability': 'Connects reported change and learning needs to review; does not forecast adaptability or calculate a score.',
    },
    'organisation_people': {
        'organisation_structure': 'Connects role, responsibility and coordination plans to the venture stage; does not prescribe a universal structure or assess employees.',
        'employee_engagement': 'Connects organization-level plans and anonymous aggregated observations; does not assess individual sentiment, health or performance.',
        'psychological_safety': 'Uses a team-level discussion lens; does not assess individuals, diagnose, certify safety or claim causation.',
        'strategic_workforce_planning': 'Connects venture direction to qualitative team capacity, role and capability plans; does not forecast headcount or execute hiring.',
        'people_analytics': 'Accepts only a qualitative review of anonymous aggregated context; calculates no workforce metric, predicts no individual outcome and prescribes no employment decision.',
        'workforce_analytics': 'Accepts only a qualitative review of anonymous aggregated context; calculates no workforce metric, predicts no individual outcome and prescribes no employment decision.',
    },
    'quality_management': {
        'quality_assurance': 'Checks declared planned process activities, owner, report and source; does not certify a quality system or claim requirements are fulfilled.',
        'quality_control': 'Checks declared requirements, methods and separately sourced output observations; does not invent test results, defect rates or acceptance.',
    },
    'supply_chain': {
        'procurement': 'Checks declared acquisition scope, responsibilities, terms and hand-offs; does not place orders, certify agreements, change inventory or make payments.',
        'supplier_selection': 'Checks declared criteria, alternatives, selection reasons and separately sourced selection observations; does not verify identity or suitability, rank suppliers or approve a purchase.',
        'outsourcing': 'Checks the declared external work boundary, retained responsibility and dependency context; does not transfer accountability, calculate savings or grant access.',
        'supply_chain_resilience': 'Checks dependency and fallback context, independently sourced disruption and recovery reports, and chronology; does not infer resilience from a plan, assign a score or activate a fallback.',
    },
    'competitive_advantage': {
        'resource_based_view': 'Checks reported resources versus organisational ability; does not verify ownership, lawful access or durable advantage.',
        'vrio_framework': 'Checks benefit/comparison, rival availability, replication and organisational context, plus substitution; does not score, certify rarity or establish defensibility.',
        'distinctive_capability': 'Checks declared capability, beneficiary/comparison and reported observations; does not prove superiority or turn planned strengthening into an observed outcome.',
    },
    'strategic_choices': {
        'strategic_choice': 'Checks the declared decision, owner, alternatives, selection reason and reviewed context; does not choose or execute a strategy.',
        'strategic_trade_offs': 'Checks explicit exclusions and reported sacrifices; does not prove coherence, completeness or superiority.',
        'opportunity_cost': 'Checks qualitative alternatives and scarce-resource trade-offs; does not identify the best forgone option or calculate its value.',
        'make_or_buy_decision': 'Checks declared internal/external delivery choices, resources, dependencies and risks; does not calculate differential costs or create agreements.',
    },
    'external_environment': {
        'pestel_analysis': 'Checks declared external context, geography, time and observation gaps; does not complete a scan, verify law or establish causation.',
        'scenario_planning': 'Checks declared drivers, possible consequences and context; does not generate scenarios, probabilities or forecasts.',
        'key_risk_indicator': 'Checks declared watch plans and separately sourced observations; does not validate predictive power, monitor events or execute responses.',
    },
    'competition_ecosystem': {
        'competitor': 'Checks alternative types, declared scope and comparison completeness; does not discover competitors, verify claims or rank superiority.',
        'threat_of_substitutes': 'Checks alternative solutions and stakeholder context; does not establish equivalence, attractiveness or measured competitive pressure.',
        'porters_five_forces': 'Checks declared structural conditions and context; does not execute a full industry analysis, score forces or calculate profitability.',
        'switching_costs': 'Checks stakeholder and comparison scope for reported switching conditions; does not measure costs or infer retention.',
    },
    'market_demand': {
        'total_addressable_market': 'Checks declared overall scope and optional common-context estimates; does not verify size or infer demand.',
        'serviceable_available_market': 'Checks declared reachable scope and access conditions, plus optional subset arithmetic; does not verify reach or delivery capability.',
        'serviceable_obtainable_market': 'Checks declared obtainable scope and optional subset arithmetic; does not forecast uptake or certify sales.',
        'market_segmentation': 'Checks segment descriptions and reviewed customer dependencies; does not execute statistical segmentation.',
        'market_potential': 'Checks opportunity and observed-demand context and limits; does not establish realised demand or validate forecasts.',
    },
    'business_model': {
        'value_creation': 'Checks stated creation logic, activities and resources; does not verify delivered benefits.',
        'value_delivery': 'Checks stated channels, relationships, delivery responsibility and declared exchange details; does not execute delivery or risk transfer.',
        'value_capture': 'Checks declared capture logic, costs and funding context; does not establish financial sustainability.',
        'business_model_canvas': 'Checks distinct model inputs and reviewed offering dependencies; does not reproduce the canvas or prove semantic coherence.',
        'revenue_model': 'Checks declared funding type, streams and conditions; does not calculate revenue, book money or approve financing.',
        'multi_sided_platform': 'Checks supplied sides, interaction mechanics and incentives; does not infer sufficient participation or require a platform model.',
        'network_effects': 'Checks participant and interaction context for declared effects; does not measure their direction, strength or profitability.',
    },
    'offering_portfolio': {
        'product_line': 'Checks declared variants, packages and bundles for delivery and acceptance detail; does not validate SKU uniqueness or optimize the range.',
        'product_portfolio': 'Separates offering descriptions and deliverables and checks reviewed value links; does not rank investment, profitability or market attractiveness.',
        'product_lifecycle': 'Checks reported operational state, version, support and transition conditions; does not infer market lifecycle stages or execute retirement.',
        'product_roadmap': 'Checks planned development context separately from reported release and acceptance details; does not deliver features or promise dates.',
    },
    'value_proposition': {
        'value_proposition': 'Checks declared stakeholder, outcome and promise inputs and declared finding direction; does not establish delivered value or demand.',
        'value_proposition_canvas': 'Keeps promised benefits, pain relief and gain creation distinct and rechecks reviewed customer context; does not infer semantic fit.',
        'positioning': 'Checks stated positioning and comparison context; does not infer actual audience perception.',
        'points_of_parity': 'Checks whether declared comparison expectations have a reference context; does not verify performance equivalence.',
        'points_of_difference': 'Checks whether reported distinctions have comparison and support details; does not establish uniqueness or durable advantage.',
        'assumption_testing': 'Checks declared test stage, hypothesis, method, measurement, decision rule and observations with dated source condition; does not run experiments or certify results.',
    },
    'problem_opportunity': {
        'problem_statement': 'Separates a stated problem or opportunity, affected population and consequences; completeness is not external validation.',
        'root_cause_analysis': 'Checks whether both candidate causes and symptoms are recorded; does not determine that their meanings differ or establish causation from text.',
        'problem_validation': 'Uses declared finding direction and linked evidence condition, retaining contradictory or mixed findings before requesting a next check.',
    },
    'customer_system': {
        'customer_discovery': 'Checks declared customer findings and evidence plus the linked problem context; source existence is not representative market validation.',
        'buying_centre': 'Keeps users, buyers, decision makers, budget holders, payers and beneficiaries distinct; missing declared roles or funding logic require clarification.',
        'jobs_to_be_done': 'Checks whether the intended customer accomplishment is specified separately from the offering; does not infer customer intent.',
        'customer_pain_point': 'Checks declared customer friction against missing discovery inputs; does not calculate pain intensity or a demand score.',
        'customer_gain': 'Checks the stated desired improvement as a hypothesis rather than a delivered or independently verified benefit.',
    },
    'goals_outcomes': {
        'goal': 'Records intended outcomes, categories, horizons and competing-priority rules.',
        'objective': 'Connects a reported result to accountable ownership and stated success/failure criteria.',
        'target': 'Uses a declared value, comparison direction, scope and date; does not choose an optimal target.',
        'key_performance_indicator': 'Requires a declared unit and measurement scope; does not independently verify collection quality.',
        'baseline': 'Preserves a declared starting measurement; does not infer a trend from one later observation.',
        'variance_analysis': 'Actual minus target in the indicator unit; no inferred favorable sign or relative percentage.',
        'milestone': 'Checks dated reported completion and source condition; does not certify acceptance.',
        'management_control': 'Rechecks review dates, source changes and prerequisites; reported conditions request but never execute decisions.',
    },
    'performance_learning': {
        'key_performance_indicator': 'Connects an indicator to its declared decision, definition, population and period; does not validate targets, compare unrelated scopes or create a success score.',
        'measurement': 'Checks that the declared question, measure, method, source and limitations are present; does not inspect data, establish validity or certify collection quality.',
        'management_control_system': 'Connects a stated owner and review cadence to a human follow-up; does not confirm that a review or action occurred.',
        'impact_measurement_review': 'Keeps a reported outcome and its population/context visible alongside attribution limits; does not infer causality, additionality or positive net impact.',
    },
    'risk_control_audit': {
        'risk_register': 'Connects a founder-described uncertainty to its scope, possible consequences, existing responses, an accountable role and review; it does not rank risks, score likelihood or verify controls.',
        'risk_assessment': 'Prompts context, possible consequences and remaining uncertainty to be made explicit; it does not calculate probability, severity or aggregate exposure.',
        'risk_appetite': 'Records a venture-specific boundary for responsible human review; it is not a universal threshold, delegated authority or automated accept/reject rule.',
        'risk_treatment': 'Connects a proposed response to an identified uncertainty and human review; it does not choose, approve, implement or verify the response.',
    },
    'security_privacy_resilience': {
        'cybersecurity': 'Connects a declared service or information scope, accountable role, safeguards and review questions; it does not prescribe or verify technical controls or certify security.',
        'privacy': 'Prompts a scoped description of information handling and human review; it does not determine legal basis, consent sufficiency or compliance.',
        'incident_response': 'Separates a dated report from a planned response and retains source and interpretation limits; it does not receive alerts, contact people or perform containment.',
        'business_continuity': 'Connects a priority service to proposed recovery and separately reported exercises; it does not activate fallback, calculate recovery objectives or prove recoverability.',
    },
    'ownership_rights': {
        'venture_ownership_arrangement': 'Keeps reported ownership arrangements, roles, contributions and unresolved terms visible for human review; it does not determine title, calculate a cap table or establish an executed agreement.',
        'venture_shareholder_rights_context': 'Surfaces economic, information, decision and transfer questions when corporate shareholding is relevant; it does not determine entitlement, legal effect or compliance in any jurisdiction.',
    },
    'physical_footprint': {
        'venture_physical_scope_and_place': 'Connects a founder-described site or work pattern to its operating boundary and review needs; it does not select an optimal location, verify a lease or certify a facility.',
        'venture_facility_layout_context': 'Connects workspace activities and access questions to human review; it does not assess floor plans, occupancy, building safety or accessibility.',
        'venture_physical_resource_and_emissions_scope': 'Prompts a declared scope for resource and greenhouse-gas topics; it does not calculate emissions, produce an inventory or determine environmental compliance.',
        'venture_scope_1_boundary_context': 'Surfaces possible direct-emissions boundary questions for specialist review; it does not inventory sources, calculate emissions or determine materiality.',
        'venture_scope_2_boundary_context': 'Surfaces possible purchased-energy boundary questions for specialist review; it does not calculate market- or location-based emissions or make a compliance determination.',
        'venture_scope_3_boundary_context': 'Surfaces possible value-chain boundary questions for specialist review; it does not assess completeness, calculate emissions or make product comparisons.',
    },
    'scaling_lifecycle': {
        'venture_growth_path_choice': 'Connects a founder-chosen kind of growth to its intended beneficiaries, horizon and assumptions; it does not set a growth target or forecast performance.',
        'venture_scalability_constraints': 'Surfaces operating constraints that may change with activity; it does not certify scalability or calculate an efficiency ratio.',
        'venture_growth_strategy_choice': 'Keeps a chosen growth direction and its decision conditions reviewable; it does not rank or approve a strategy.',
        'venture_exit_option': 'Makes transfer, handover or closure questions visible for human review; it does not value, authorize or execute an exit.',
        'venture_industry_lifecycle_context': 'Separates external industry changes from the venture’s own operating phase; it does not classify maturity or predict market timing.',
        'venture_organizational_lifecycle_context': 'Uses organization-design models as questions about changing coordination needs, not a universal stage sequence or maturity score.',
        'venture_succession_planning_context': 'Connects critical venture responsibilities to role-based continuity; it does not assess or select an individual.',
        'venture_pivot_choice': 'Keeps a founder-owned change of assumptions connected to learning and affected outcomes; it does not recommend or trigger a pivot.',
        'venture_operational_scalability_context': 'Connects intended activity changes to operating capability and constraints; it does not verify delivery capacity or supplier readiness.',
        'venture_founder_succession_context': 'Makes founder-dependent duties and possible continuity paths visible; it does not select a successor or transfer authority.',
    },
    'legal_compliance': {
        'venture_regulatory_context': 'Connects a founder-declared obligation question to its jurisdiction, official source, responsible role and review date; it does not determine applicability or compliance.',
        'venture_legal_source_review_context': 'Makes missing authoritative information or qualified review visible before a material decision; it does not interpret law or clear legal risk.',
        'venture_governance_obligation_context': 'Connects an obligation review to a responsible role and escalation path; it does not determine authority or legal form.',
    },
    'ethics_impact_sustainability': {
        'responsible_business_conduct': 'Connects venture activities and relationships to possible effects on people, the environment and society for accountable human review; it does not determine legal duties or certify positive impact.',
        'business_human_rights': 'Keeps potentially affected groups and their lived experience visible for human review; it does not identify every rights-holder or make a legal finding.',
        'sustainable_supply_chain_due_diligence': 'Connects sourcing relationships to possible adverse effects and evidence limits; it does not certify suppliers or establish full supply-chain visibility.',
        'impact_measurement_review': 'Separates declared actions and outputs from observed outcomes and evidence limits; it does not establish attribution or net impact.',
        'meaningful_stakeholder_engagement': 'Surfaces affected groups, input methods and missing perspectives; it does not establish consent, representation or support.',
        'responsible_sourcing': 'Connects sourcing concerns to dated evidence and follow-up; it does not certify a supplier or establish harm-free sourcing.',
    },
    'assumptions_evidence': {
        'sample': 'Describes desired outcomes among the declared observations only.',
        'sampling_bias': 'Withholds population interval when the founder declares exploratory or uncertain sampling; does not detect bias from raw data.',
        'confidence_interval': 'Two-sided approximate 95% Wilson interval for a declared fixed independent random binary sample; compares unrounded bounds to the minimum target.',
    },
    'economic_model': {
        'usage_based_pricing': 'Checks declared usage and charge units, metering, conversion and aggregation for usage-based or mixed arrangements; does not meter usage or execute billing.',
        'cost_plus_pricing': 'Checks declared cost base and markup interpretation for cost-plus or mixed arrangements; does not calculate a new tariff or impose the platform multiplier.',
        'fixed_cost': 'Uses the founder-entered single-month fixed-cost amount in the bounded scenario; does not verify cost classification or completeness.',
        'variable_cost': 'Uses the founder-entered per-unit variable-cost amount in the bounded scenario; does not verify classification or actual incurred cost.',
        'revenue': 'Calculates scenario revenue as entered price per unit times entered monthly units, excluding collected sales tax; does not recognize revenue or establish cash received.',
        'contribution_margin': 'Unit price minus variable cost; no claim of gross margin or cash generation.',
        'break_even_point': 'Minimum whole units covering fixed costs with positive contribution; explicit zero/nonpositive branches.',
        'cost_volume_profit_analysis': 'Single-offering monthly operating result with constant price and cost assumptions.',
    },
    'operations_delivery': {
        'capacity': 'Checks declared output unit, resources, period and capacity basis; does not verify availability or reserve resources.',
        'capacity_planning': 'Original comparison of planned demand and capacity within a declared shared scope; nonnegative shortfall and load percentage only with positive capacity. Not actual utilization or guaranteed delivery.',
        'demand_planning': 'Checks demand basis, horizon and planning assumptions; does not forecast demand, infer orders or import benchmark targets.',
        'productivity': 'Checks reported output and work-hour context; calculates only scoped output per positive work hour when its own dated source, method and limits are present. Not quality, causal improvement or worker certification.',
    },
    'value_streams': {
        'process_mapping': 'Checks stated process boundaries, activities, directional hand-offs and decision context; does not invent a sequence, execute rules, mine events or prove effectiveness.',
        'sipoc': 'Checks stated supplier/input/output/recipient and requirement context using only the cited public abstract; does not reproduce a full method, verify requirements or certify a complete model.',
        'process_owner': 'Checks accountable party, declared roles, process boundaries, version and applicability; does not verify authority, confer permissions or approve execution. Document review checks are separate component logic.',
    },
    'customer_success': {
        'customer_onboarding': 'Checks declared onboarding scope, responsibilities and reported progress; does not accept a customer, configure accounts, prove adoption or change platform onboarding.',
        'customer_success': 'Checks scoped customer outcomes, relationship observations and assessment limits; does not calculate health scores, verify success, renew agreements or authorize contact or publication.',
        'customer_support': 'Checks service issue reports, response ownership, observations and limits; does not create tickets, send messages, issue refunds, export data or delete accounts.',
    },
    'sales_operations': {
        'sales_process': 'Checks process versus opportunity, commercial scope and declared progress conditions; does not impose a universal sequence or execute sales, contact, contracting or onboarding.',
        'lead_qualification': 'Checks declared criteria and record-specific dated observations; does not score people or infer identity, buying authority, demand or contact permission.',
        'forecasting': 'Checks commercial forecast scope, method and assumptions; does not calculate weighted pipeline, assign probabilities, recognize revenue or infer cash receipts.',
    },
    'channels_distribution': {
        'distribution_channel': 'Checks declared route, audience, offer and responsibilities; does not verify availability, execute transfers or establish access rights.',
        'direct_channel': 'Checks declared direct-route control and handoffs, including incompatible intermediary descriptions; does not automatically reclassify or verify ownership.',
        'indirect_channel': 'Checks intermediary counterparties, operators, handoffs and access context; does not create agreements, approve permissions or connect providers.',
        'channel_conflict': 'Checks reported disagreement, dated observation, limits and accountable proposed response; does not resolve disputes, create graph relations or suspend channels.',
    },
    'marketing_demand': {
        'targeting': 'Checks declared audience, activity objective and offering/message context; does not identify people, establish demand or authorize contact.',
        'marketing_attribution': 'Checks the declared event, reporting period, credit rule and measurement limits; does not apply an attribution algorithm, establish causality or calculate return.',
    },
    'brand_narrative': {
        'brand_identity': 'Checks declared audience and intended perception separately from observed image; does not turn an intention into an observed reputation or establish rights.',
        'brand_image': 'Checks reported audience perception against record-specific sources, observation method and limits; does not infer sentiment scores or publication permission.',
    },
    'finance_capital': {
        'cash_budget': 'Constant monthly receipts and payments plus one initial payment; checks month zero and every month-end.',
        'burn_rate': 'Net monthly cash change is receipts minus payments, the negative of net burn under these flows.',
        'runway': 'Reports horizon-capped whole months at or above the chosen reserve, not the generic cash-to-zero ratio.',
    },
}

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

    @staticmethod
    def evaluate(component_id: str, values: Dict[str, str]) -> Dict[str, Any]:
        if component_id == "economic_model":
            from src.services.venture_economics import evaluate_economics
            result = evaluate_economics(values)
        elif component_id == "finance_capital":
            from src.services.venture_cash import evaluate_cash
            result = evaluate_cash(values)
        elif component_id == "assumptions_evidence":
            from src.services.venture_experiments import evaluate_experiment
            result = evaluate_experiment(values)
            if not result:
                return {}
        else:
            return {}
        return VentureKnowledgeCatalog.bind_evaluation(component_id, result)

    @staticmethod
    def bind_evaluation(component_id, result):
        """Record only the source-backed concepts actually used by an evaluator."""
        applied = []
        for identity in result['applied_concepts']:
            entry = DOCUMENTED_KNOWLEDGE.get(identity)
            scope = APPLICATION_SCOPES.get(component_id, {}).get(identity)
            if not entry or not scope or component_id not in entry['components']:
                raise RuntimeError('Analysis has no documented knowledge binding')
            applied.append({**deepcopy(entry), 'analysis_id': component_id,
                            'analysis_version': 1, 'application_scope': scope})
        result['applied_knowledge'] = applied
        return result

    @classmethod
    def documented_coverage(cls) -> Dict[str, int]:
        documented = [entry for entry in MBA_MASTER_CONCEPTS if entry['knowledge_status'] == 'source_checked']
        return {'index_rows': len(MBA_MASTER_CONCEPTS),
                'unique_names_case_sensitive': len({entry['concept'] for entry in MBA_MASTER_CONCEPTS}),
                'unique_names_case_insensitive': len({entry['concept'].casefold() for entry in MBA_MASTER_CONCEPTS}),
                'documented_rows': len(documented),
                'documented_unique_concepts': len({entry['concept'] for entry in documented})}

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
            "documented_concepts": [deepcopy(entry) for entry in DOCUMENTED_KNOWLEDGE.values()
                                    if component_id in entry['components']],
            "documented_coverage": cls.documented_coverage(),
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
