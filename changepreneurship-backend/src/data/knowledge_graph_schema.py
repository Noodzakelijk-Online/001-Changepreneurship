"""Canonical Fact Bus & Bidirectional Knowledge Graph Schema (CKPG v3.0).

Connects every Changepreneurship surface via typed Canonical Facts (`FACT_*`):
  - Onboarding (`ONB:*`) and Assessment Phases 1-7 (`P1:*`..`P7:*`)
  - 10-Step Online Launch Blueprint (`OB-01`..`OB-10`)
  - Dual-Axis Master Tree (`F1.1`..`F8.4`, `B0.1`..`B10.4`)
  - 19-Chapter Operational Encyclopedia (`CH-01`..`CH-19`)
  - Failure-Prevention Playbook Rules (`FP_*`, `FP_ONLINE_*`)
  - Executable Formula Calculators (`FX_*`)
  - Venture Builder Components (`VB:*`), Startup Tools (`TOOLS:*`), Post-Journey (`POST:*`)

Because every node declares `produces` / `consumes` against shared Canonical Facts
and stage rank strictly increases downstream, transitive X -> Y -> Z propagation
forms a deterministic acyclic DAG with zero spaghetti N^2 wiring.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple


KNOWLEDGE_GRAPH_VERSION = "3.0"


FACT_DOMAINS: Tuple[Dict[str, str], ...] = (
    {
        "id": "founder_capacity",
        "title_nl": "Ondernemer & Capaciteit",
        "title_en": "Founder & Capacity",
    },
    {
        "id": "problem_market",
        "title_nl": "Probleem & Marktonderzoek",
        "title_en": "Problem & Market Research",
    },
    {
        "id": "customer_persona",
        "title_nl": "Doelgroep & Waardebelofte",
        "title_en": "Customer & Value Proposition",
    },
    {
        "id": "offer_pricing",
        "title_nl": "Aanbod, Prijs & Businessmodel",
        "title_en": "Offer, Pricing & Business Model",
    },
    {
        "id": "channels_volume",
        "title_nl": "Kanalen, Verkeer & Groei",
        "title_en": "Channels, Traffic & Growth",
    },
    {
        "id": "financial_runway",
        "title_nl": "Runway, Kasstroom & Boekhouding",
        "title_en": "Runway, Cash Flow & Accounting",
    },
    {
        "id": "legal_tax_ip",
        "title_nl": "Rechtsvorm, Merkenrecht & Fiscaal",
        "title_en": "Legal Entity, IP & Tax Compliance",
    },
    {
        "id": "validation_risk",
        "title_nl": "Validatie, Risico's & Bewijs",
        "title_en": "Validation, Risks & Evidence",
    },
)


def _fact(
    *,
    fact_id: str,
    domain: str,
    title_nl: str,
    title_en: str,
    value_type: str,
    producers: Tuple[str, ...],
    consumers: Tuple[str, ...],
    chapters: Tuple[str, ...] = (),
    playbook_nodes: Tuple[str, ...] = (),
    failure_rules: Tuple[str, ...] = (),
    formula_ids: Tuple[str, ...] = (),
) -> Dict[str, Any]:
    return {
        "id": fact_id,
        "domain": domain,
        "title_nl": title_nl,
        "title_en": title_en,
        "value_type": value_type,
        "producers": list(producers),
        "consumers": list(consumers),
        "chapters": list(chapters),
        "playbook_nodes": list(playbook_nodes),
        "failure_rules": list(failure_rules),
        "formula_ids": list(formula_ids),
    }


CANONICAL_FACTS: Tuple[Dict[str, Any], ...] = (
    # ── 0. Step 0 · Entrepreneurial Readiness & Founder Fit ─────────────────
    _fact(
        fact_id="FACT_STEP0_FOUNDER_FIT",
        domain="founder_capacity",
        title_nl="Stap 0 · Ondernemersgeschiktheid & Draagkracht",
        title_en="Step 0 · Entrepreneurial Readiness & Founder Fit",
        value_type="object",
        producers=("STEP0:founder_fit",),
        consumers=(
            "P1:motivation_raw",
            "P1:weekly_available_hours",
            "P1:primary_fear",
            "F1.1",
            "F3.1",
            "F6.1",
            "VB:founder_readiness",
        ),
        chapters=("CH-01", "CH-02", "CH-18"),
        playbook_nodes=("F1.1", "F3.1", "F6.1"),
        failure_rules=("FP_BURNOUT_OVERLOAD_PACE", "FP_GOING_IT_ALONE"),
    ),
    # ── 1. Founder & Capacity ──────────────────────────────────────────────
    _fact(
        fact_id="FACT_WEEKLY_CAPACITY",
        domain="founder_capacity",
        title_nl="Beschikbare Uren per Week",
        title_en="Weekly Available Hours",
        value_type="number",
        producers=("ONB:q_time", "P1:weekly_available_hours"),
        consumers=(
            "P3:validation-timeline",
            "P4:launch-timeline",
            "P6:bd-s5-3",
            "P6:bd-s5-4",
            "P7:pt-s6-1",
            "OB-04",
            "OB-08",
            "F1.2",
            "B4.4",
            "TOOLS:equity_split",
        ),
        chapters=("CH-02", "CH-10", "CH-18", "CH-19"),
        playbook_nodes=("F1.2", "F7.1", "B4.4"),
        failure_rules=("FP_LIMITED_HOURS_OVERREACH", "FP_BURNOUT_OVERLOAD_PACE"),
    ),
    _fact(
        fact_id="FACT_FOUNDER_SKILLS",
        domain="founder_capacity",
        title_nl="Domeinkennis, Tech- & Partnervaardigheden",
        title_en="Domain Depth, Tech & Partner Readiness",
        value_type="object",
        producers=("P1:domain_skill_level", "P1:has_technical_cofounder", "P2:current-skills"),
        consumers=(
            "P4:key-resources",
            "P6:bd-s4-2",
            "P6:bd-s4-4",
            "P7:pt-s6-2",
            "OB-02",
            "OB-04",
            "F3.2",
            "B4.1",
            "VB:founder_readiness",
            "TOOLS:equity_split",
        ),
        chapters=("CH-01", "CH-02", "CH-03", "CH-18"),
        playbook_nodes=("F3.2", "F3.4", "B4.1", "B4.4"),
        failure_rules=("FP_GOING_IT_ALONE", "FP_COFOUNDER_GOVERNANCE_GAP"),
    ),
    _fact(
        fact_id="FACT_MOTIVATION_RISK",
        domain="founder_capacity",
        title_nl="Risicotolerantie & Motivatiekompas",
        title_en="Risk Tolerance & Motivation Fit",
        value_type="object",
        producers=("P1:risk_tolerance", "P1:motivation_type", "P2:passion-work-matrix"),
        consumers=(
            "P2:opportunity-criteria",
            "P4:funding-strategy",
            "P4:risk-register",
            "OB-01",
            "F1.3",
            "F4.1",
        ),
        chapters=("CH-01", "CH-02", "CH-19"),
        playbook_nodes=("F1.3", "F1.4", "F4.1"),
        failure_rules=("FP_HIGH_CAPEX_LOW_RUNWAY",),
    ),
    _fact(
        fact_id="FACT_PRIMARY_FEAR",
        domain="validation_risk",
        title_nl="Primaire Ondernemersvrees & Drempels",
        title_en="Primary Founder Fear & Stressors",
        value_type="text",
        producers=("ONB:q_fear", "P1:primary_fear"),
        consumers=("P4:risk-register", "P6:bd-s5-1", "P6:bd-s5-2", "F1.1", "B6.5", "VB:risk_control_audit"),
        chapters=("CH-07", "CH-11", "CH-16"),
        playbook_nodes=("F1.1", "F7.2", "B6.5"),
        failure_rules=("FP_BURNOUT_OVERLOAD_PACE",),
    ),
    _fact(
        fact_id="FACT_ENTRY_ROUTE",
        domain="founder_capacity",
        title_nl="Startroute (Nieuw / Koop / Franchise / Zij-instroom)",
        title_en="Venture Entry Route",
        value_type="enum",
        producers=("ONB:starting_point", "P1:recommended_route", "TREE:entry_route"),
        consumers=("P4:funding-strategy", "P6:bd-s4-1", "OB-01", "B0.3", "B6.3"),
        chapters=("CH-01", "CH-09", "CH-19"),
        playbook_nodes=("B0.1", "B0.3", "B6.3"),
        failure_rules=("FP_ACQUISITION_DD_REQUIRED", "FP_FRANCHISE_FDD_REQUIRED"),
    ),
    _fact(
        fact_id="FACT_BUSINESS_TYPES",
        domain="offer_pricing",
        title_nl="Actief Bedrijfstype-Profiel",
        title_en="Active Business Type Profile",
        value_type="list",
        producers=("P2:sector_family", "TREE:business_types"),
        consumers=("P3:stakeholder-ecosystem", "P4:revenue-model", "P6:bd-s4-1", "OB-02", "B5.1", "VB:industry_modules"),
        chapters=("CH-02", "CH-03", "CH-09", "CH-10"),
        playbook_nodes=("B0.3", "B5.1", "B9.3"),
        failure_rules=("FP_ONLINE_INVENTORY_CASH_ACCOUNTING", "FP_LEASE_LOCATION_TRAP"),
    ),
    # ── 2. Problem & Market ────────────────────────────────────────────────
    _fact(
        fact_id="FACT_CORE_PROBLEM",
        domain="problem_market",
        title_nl="Kernprobleem & Observatie",
        title_en="Core Customer Problem & Observation",
        value_type="text",
        producers=("ONB:q_problem", "P1:idea_description", "P2:problem-experiences", "P2:problem-observation"),
        consumers=(
            "P3:problem-type",
            "P3:problem-urgency",
            "P3:problem-frequency",
            "P4:value-proposition-canvas",
            "P5:pct-s1-1",
            "P6:bd-s1-1",
            "OB-01",
            "B1.1",
            "VB:problem_opportunity",
        ),
        chapters=("CH-01", "CH-02", "CH-06"),
        playbook_nodes=("B1.1", "B1.2"),
        failure_rules=("FP_INSUFFICIENT_PLANNING", "FP_ONLINE_NO_20SEC_CLARITY"),
    ),
    _fact(
        fact_id="FACT_PROBLEM_SEVERITY",
        domain="problem_market",
        title_nl="Probleemtype, Urgentie & Frequentie",
        title_en="Problem Classification, Urgency & Frequency",
        value_type="object",
        producers=("P3:problem-type", "P3:problem-urgency", "P3:problem-frequency"),
        consumers=("P4:segment-priority", "P4:value-proposition-canvas", "P5:pct-s1-4", "P5:pct-s2-1", "B1.3"),
        chapters=("CH-01", "CH-04", "CH-18"),
        playbook_nodes=("B1.3", "B1.4"),
        failure_rules=("FP_OVERCONFIDENCE_NO_EVIDENCE",),
    ),
    _fact(
        fact_id="FACT_SECTOR_FAMILY",
        domain="problem_market",
        title_nl="Sectorfamilie & Regelgevende Context",
        title_en="Sector Family & Regulatory Scope",
        value_type="text",
        producers=("P2:sector_family", "ONB:q_regulatory"),
        consumers=("P3:stakeholder-ecosystem", "P6:bd-s4-1", "OB-03", "B2.3", "B6.3", "VB:legal_compliance"),
        chapters=("CH-15", "CH-16", "CH-17"),
        playbook_nodes=("B2.3", "B6.3"),
        failure_rules=("FP_ONLINE_CROSS_BORDER_COMPLIANCE", "FP_ONLINE_BINDING_POLICY_OR_CONTEST_VIOLATION"),
    ),
    _fact(
        fact_id="FACT_COMPETITIVE_LANDSCAPE",
        domain="problem_market",
        title_nl="Concurrentie-analyse (3 C's / 2-Koloms Benchmark)",
        title_en="Competitive Landscape & Substitutes",
        value_type="object",
        producers=("P3:competitor-identification", "P3:competitive-advantage"),
        consumers=("P3:market-positioning", "P4:unique-selling-proposition", "P6:bd-s1-4", "OB-01", "B2.2", "VB:competition_alternatives"),
        chapters=("CH-01", "CH-04", "CH-14"),
        playbook_nodes=("B2.2", "B3.1"),
        failure_rules=("FP_INSUFFICIENT_PLANNING",),
    ),
    _fact(
        fact_id="FACT_MARKET_POSITIONING",
        domain="problem_market",
        title_nl="Marktpositionering & Uniek Onderscheid",
        title_en="Market Positioning & Differentiation",
        value_type="text",
        producers=("P3:market-positioning",),
        consumers=("P4:unique-selling-proposition", "P6:bd-s1-4", "OB-06", "OB-09", "B3.2", "VB:strategy"),
        chapters=("CH-02", "CH-06", "CH-14", "CH-15"),
        playbook_nodes=("B3.2", "B8.1"),
        failure_rules=("FP_ONLINE_NO_20SEC_CLARITY",),
    ),
    # ── 3. Customer & Value ────────────────────────────────────────────────
    _fact(
        fact_id="FACT_TARGET_BUYER",
        domain="customer_persona",
        title_nl="Primaire Doelklant & Buyer Persona",
        title_en="Target Buyer & Primary Persona",
        value_type="text",
        producers=("ONB:q_who", "P1:target_user_description", "P2:target-customer", "P3:primary-persona"),
        consumers=(
            "P3:competitor-identification",
            "P4:target-segments",
            "P4:value-proposition-canvas",
            "P4:customer-acquisition",
            "P5:pct-s1-2",
            "P6:bd-s1-3",
            "OB-01",
            "OB-06",
            "B2.1",
            "VB:customer_system",
        ),
        chapters=("CH-02", "CH-06", "CH-13"),
        playbook_nodes=("B2.1", "B3.3"),
        failure_rules=("FP_ONLINE_NO_20SEC_CLARITY",),
    ),
    _fact(
        fact_id="FACT_TARGET_SEGMENTS",
        domain="customer_persona",
        title_nl="Klantsegmenten & Doelgroepindeling",
        title_en="Customer Segments",
        value_type="list",
        producers=("P4:target-segments",),
        consumers=("P4:segment-priority", "P4:business-model-canvas", "P5:pct-s1-2", "P6:bd-s1-3", "B2.1"),
        chapters=("CH-02", "CH-13"),
        playbook_nodes=("B2.1", "B8.4"),
        failure_rules=("FP_CONCENTRATION_OR_RETENTION",),
    ),
    _fact(
        fact_id="FACT_SEGMENT_PRIORITY",
        domain="customer_persona",
        title_nl="Geprioriteerd Eerste Focussegment",
        title_en="Prioritized Beachhead Segment",
        value_type="text",
        producers=("P4:segment-priority",),
        consumers=("P4:customer-acquisition", "P5:pct-s1-2", "P6:bd-s1-3", "P6:bd-s3-1", "OB-01", "OB-08"),
        chapters=("CH-02", "CH-09", "CH-15"),
        playbook_nodes=("B2.1", "B8.2"),
        failure_rules=("FP_CONCENTRATION_OR_RETENTION",),
    ),
    _fact(
        fact_id="FACT_VALUE_PROPOSITION",
        domain="customer_persona",
        title_nl="Waardebelofte & Value Proposition Canvas",
        title_en="Value Proposition & Customer Promise",
        value_type="text",
        producers=("P1:value_proposition", "P2:value-proposition", "P4:value-proposition-canvas"),
        consumers=("P4:business-model-canvas", "P5:pct-s1-1", "P5:pct-s1-3", "P6:bd-s1-2", "OB-06", "B1.4", "VB:value_proposition"),
        chapters=("CH-01", "CH-06", "CH-18"),
        playbook_nodes=("B1.4", "B5.1"),
        failure_rules=("FP_ONLINE_NO_20SEC_CLARITY",),
    ),
    _fact(
        fact_id="FACT_USP",
        domain="customer_persona",
        title_nl="Unique Selling Proposition (USP)",
        title_en="Unique Selling Proposition (USP)",
        value_type="text",
        producers=("P4:unique-selling-proposition",),
        consumers=("P5:pct-s1-3", "P6:bd-s1-2", "P6:bd-s1-4", "OB-06", "OB-09", "B5.1"),
        chapters=("CH-06", "CH-14", "CH-18"),
        playbook_nodes=("B3.2", "B5.1"),
        failure_rules=("FP_ONLINE_NO_20SEC_CLARITY",),
    ),
    # ── 4. Offer, Pricing & Model ──────────────────────────────────────────
    _fact(
        fact_id="FACT_ONLINE_ARCHETYPE",
        domain="offer_pricing",
        title_nl="Online Business Archetype (H2 / H9 / H10 / H19)",
        title_en="Online Business Archetype (Ch. 2/9/10/19)",
        value_type="enum",
        producers=("TREE:online_archetype", "OB-02"),
        consumers=("P4:revenue-model", "P4:marketing-channels", "P6:bd-s2-1", "P6:bd-s4-1", "OB-04", "OB-07", "B5.1", "B9.3"),
        chapters=("CH-02", "CH-03", "CH-04", "CH-09", "CH-10", "CH-19"),
        playbook_nodes=("B5.1", "B9.3", "B10.4"),
        failure_rules=("FP_ONLINE_PRE_STRATEGY_HOSTING_SPEND", "FP_ONLINE_INVENTORY_CASH_ACCOUNTING"),
        formula_ids=("FX_Q4_SEASONAL_RESERVE", "FX_PRO_MERCHANT_41_UNIT_BREAKEVEN"),
    ),
    _fact(
        fact_id="FACT_SITE_GOAL_MODEL",
        domain="offer_pricing",
        title_nl="Site Doelmodel (Tabel 2-1: Verkoop / Marketing / Persoonlijk / Community)",
        title_en="Website Goal Model (Table 2-1)",
        value_type="enum",
        producers=("TREE:site_goal_model", "OB-01"),
        consumers=("OB-04", "OB-05", "OB-06", "OB-08", "B8.1", "B8.2"),
        chapters=("CH-02", "CH-05", "CH-06", "CH-13"),
        playbook_nodes=("B8.1", "B8.2"),
        failure_rules=("FP_ONLINE_NO_20SEC_CLARITY",),
    ),
    _fact(
        fact_id="FACT_REVENUE_MODEL",
        domain="offer_pricing",
        title_nl="Verdienmodel & Prijszetting",
        title_en="Revenue Model & Pricing Structure",
        value_type="object",
        producers=("P3:market-data", "P4:revenue-model", "P4:business-model-canvas"),
        consumers=("P6:bd-s2-1", "P6:bd-s2-2", "P7:pt-s4-1", "OB-02", "OB-07", "B5.2", "VB:economic_model"),
        chapters=("CH-04", "CH-09", "CH-10", "CH-12"),
        playbook_nodes=("B5.1", "B5.2"),
        failure_rules=("FP_DISCOUNT_PROFIT_TRAP", "FP_PROFIT_VS_CASHFLOW"),
        formula_ids=("FX_EFMD_PRICE_CUT_EROSION", "FX_PRO_MERCHANT_41_UNIT_BREAKEVEN"),
    ),
    _fact(
        fact_id="FACT_UNIT_ECONOMICS",
        domain="offer_pricing",
        title_nl="Unit Economics (Brutomarge, CAC, LTV)",
        title_en="Unit Economics (Gross Margin, CAC, LTV)",
        value_type="object",
        producers=("P4:revenue-model", "P4:venture-financial-model", "P6:bd-s2-2"),
        consumers=("P7:pt-s4-2", "OB-07", "OB-09", "B5.3", "TOOLS:unit_economics"),
        chapters=("CH-09", "CH-12", "CH-15"),
        playbook_nodes=("B5.3", "B5.4"),
        failure_rules=("FP_DISCOUNT_PROFIT_TRAP", "FP_OVERTRADING_GROWTH"),
        formula_ids=("FX_LTV_CAC_RATIO", "FX_EFMD_PRICE_CUT_EROSION"),
    ),
    _fact(
        fact_id="FACT_MONTHLY_ORDER_VOLUME",
        domain="channels_volume",
        title_nl="Maandelijks Order- & Verkoopvolume",
        title_en="Monthly Unit & Order Volume",
        value_type="number",
        producers=("P4:financial-projections", "P5:pct-s3-5", "P7:pt-s1-2"),
        consumers=("P6:bd-s2-1", "P7:pt-s4-1", "OB-02", "OB-04", "OB-07", "B9.3"),
        chapters=("CH-08", "CH-09", "CH-10", "CH-12"),
        playbook_nodes=("B9.1", "B9.3"),
        failure_rules=("FP_ONLINE_INVENTORY_CASH_ACCOUNTING", "FP_OVERTRADING_GROWTH"),
        formula_ids=("FX_PRO_MERCHANT_41_UNIT_BREAKEVEN", "FX_HOSTING_BANDWIDTH_TIER"),
    ),
    # ── 5. Channels, Traffic & Growth ──────────────────────────────────────
    _fact(
        fact_id="FACT_ACQUISITION_CHANNELS",
        domain="channels_volume",
        title_nl="Klantacquisitie & Marketingkanalen",
        title_en="Customer Acquisition & Marketing Channels",
        value_type="object",
        producers=("P3:stakeholder-ecosystem", "P4:customer-acquisition", "P4:marketing-channels", "P4:key-partnerships"),
        consumers=("P6:bd-s3-1", "P6:bd-s3-2", "P6:bd-s3-4", "P7:pt-s2-1", "OB-08", "OB-09", "B8.2", "VB:channels", "VB:marketing", "TOOLS:growth_strategy"),
        chapters=("CH-04", "CH-09", "CH-14", "CH-15", "CH-18", "CH-19"),
        playbook_nodes=("B8.2", "B8.3"),
        failure_rules=("FP_SOCIAL_ONLY_ILLUSION", "FP_ONLINE_SPAM_AUP_VIOLATION"),
        formula_ids=("FX_CPM_VS_CPC_BREAKEVEN", "FX_LTV_CAC_RATIO"),
    ),
    _fact(
        fact_id="FACT_SITE_TRAFFIC_PAYLOAD",
        domain="channels_volume",
        title_nl="Verkeers- & Bandbreedtevereiste / Hosting-Tier",
        title_en="Traffic, Page Payload & Hosting Tier",
        value_type="object",
        producers=("OB-04", "OB-05", "P4:marketing-channels"),
        consumers=("OB-06", "OB-10", "B9.4", "B9.2"),
        chapters=("CH-03", "CH-05", "CH-08", "CH-11"),
        playbook_nodes=("B9.4", "B9.2"),
        failure_rules=("FP_ONLINE_HOSTING_LOCKIN_OR_NO_BACKUP", "FP_ONLINE_PRE_STRATEGY_HOSTING_SPEND"),
        formula_ids=("FX_HOSTING_BANDWIDTH_TIER",),
    ),
    _fact(
        fact_id="FACT_LAUNCH_TIMELINE",
        domain="channels_volume",
        title_nl="Lancering & 30/60/90-Dagen Uitvoeringsroadmap",
        title_en="Launch & 30/60/90-Day Execution Roadmap",
        value_type="object",
        producers=("P4:launch-timeline", "P6:bd-s3-3", "P6:bd-s5-3", "P6:bd-s5-4", "P6:bd-s5-5"),
        consumers=("P7:pt-s6-1", "OB-10", "POST:roadmap", "B4.4"),
        chapters=("CH-01", "CH-08", "CH-10", "CH-18"),
        playbook_nodes=("B4.4", "B10.1"),
        failure_rules=("FP_LIMITED_HOURS_OVERREACH",),
    ),
    # ── 6. Financial & Runway ──────────────────────────────────────────────
    _fact(
        fact_id="FACT_RUNWAY_AND_CASH",
        domain="financial_runway",
        title_nl="Financiële Runway, Spaargeld & Maandlasten",
        title_en="Financial Runway, Liquid Cash & Monthly Burn",
        value_type="object",
        producers=(
            "ONB:q_runway",
            "P1:financial_runway_months",
            "P1:liquid_savings",
            "P1:monthly_essential_burn",
            "P1:monthly_outside_income",
            "P1:income_stable",
        ),
        consumers=(
            "P4:venture-financial-model",
            "P4:financial-projections",
            "P4:funding-strategy",
            "P6:bd-s2-4",
            "OB-04",
            "OB-07",
            "F2.4",
            "B7.1",
            "VB:finance_capital",
            "TOOLS:unit_economics",
        ),
        chapters=("CH-01", "CH-02", "CH-12", "CH-17"),
        playbook_nodes=("F2.4", "F2.6", "B7.1", "B7.2"),
        failure_rules=("FP_HIGH_CAPEX_LOW_RUNWAY", "FP_PROFIT_VS_CASHFLOW"),
        formula_ids=("FX_RUNWAY_NET_BURN",),
    ),
    _fact(
        fact_id="FACT_FUNDING_STRATEGY",
        domain="financial_runway",
        title_nl="Financieringsstrategie (Bootstrap vs. Extern Kapitaal)",
        title_en="Funding Strategy (Bootstrap vs. External Capital)",
        value_type="text",
        producers=("P4:funding-strategy",),
        consumers=("P6:bd-s2-4", "OB-03", "B7.3", "TOOLS:startup_formation"),
        chapters=("CH-01", "CH-16", "CH-19"),
        playbook_nodes=("B7.1", "B7.3"),
        failure_rules=("FP_HIGH_CAPEX_LOW_RUNWAY",),
    ),
    _fact(
        fact_id="FACT_FINANCIAL_PROJECTIONS",
        domain="financial_runway",
        title_nl="3-Jaars Financiële Prognose & Kasbudget",
        title_en="3-Year Financial Projections & Model",
        value_type="object",
        producers=("P4:venture-financial-model", "P4:financial-projections"),
        consumers=("P6:bd-s2-3", "P7:pt-s4-1", "P7:pt-s4-2", "OB-07", "B7.2", "B5.4", "VB:finance_capital"),
        chapters=("CH-01", "CH-03", "CH-12", "CH-17"),
        playbook_nodes=("B7.2", "B5.4"),
        failure_rules=("FP_PROFIT_VS_CASHFLOW", "FP_ONLINE_INVENTORY_CASH_ACCOUNTING"),
        formula_ids=("FX_Q4_SEASONAL_RESERVE", "FX_EFMD_PRICE_CUT_EROSION"),
    ),
    _fact(
        fact_id="FACT_HOME_OFFICE_ASSETS",
        domain="financial_runway",
        title_nl="Werkplek, Apparatuur & Fiscale Afschrijvingsbasis",
        title_en="Workstation Hardware & Home-Office Tax Allocation",
        value_type="object",
        producers=("OB-04", "OB-07", "P6:bd-s4-2"),
        consumers=("P6:bd-s4-1", "B7.2", "B6.5"),
        chapters=("CH-01", "CH-02", "CH-07", "CH-17"),
        playbook_nodes=("B7.2", "B6.5", "F5.3"),
        failure_rules=("FP_HOME_INSURANCE_EXCLUSION", "FP_ONLINE_TAX_RECORDS_OR_NEXUS_GAP"),
        formula_ids=("FX_HOME_OFFICE_AND_DEPRECIATION",),
    ),
    # ── 7. Legal, Tax & IP ─────────────────────────────────────────────────
    _fact(
        fact_id="FACT_LEGAL_REGULATORY_IP",
        domain="legal_tax_ip",
        title_nl="Juridische Beperkingen, Concurrentiebeding & Werkgever-IP",
        title_en="Legal Restrictions, Non-Compete & Employer IP",
        value_type="object",
        producers=("ONB:q_regulatory", "P1:legal_restrictions", "P3:stakeholder-ecosystem"),
        consumers=(
            "P6:bd-s4-1",
            "P6:bd-s4-4",
            "OB-03",
            "OB-05",
            "OB-06",
            "B6.1",
            "B6.3",
            "B6.4",
            "F1.1",
            "VB:legal_compliance",
            "TOOLS:startup_formation",
        ),
        chapters=("CH-08", "CH-15", "CH-16"),
        playbook_nodes=("B6.1", "B6.3", "B6.4", "F1.1"),
        failure_rules=(
            "FP_EMPLOYER_IP_BOUNDARY",
            "FP_ONLINE_TRADEMARK_COPYRIGHT_EXPOSURE",
            "FP_ONLINE_DMCA_FAIR_USE_TRAP",
        ),
    ),
    _fact(
        fact_id="FACT_ENTITY_AND_TAX",
        domain="legal_tax_ip",
        title_nl="Rechtsvorm, Contracten, Btw/Nexus & Boekhoudstructuur",
        title_en="Legal Entity, Contracts, Tax Nexus & Ledger Setup",
        value_type="object",
        producers=("P6:bd-s4-1", "OB-03", "OB-07"),
        consumers=("P7:pt-s3-1", "OB-10", "B6.1", "B6.2", "B7.2", "TOOLS:startup_formation"),
        chapters=("CH-16", "CH-17"),
        playbook_nodes=("B6.1", "B6.2", "B7.2"),
        failure_rules=(
            "FP_CONTRACTOR_MISCLASSIFICATION",
            "FP_ONLINE_WRITTEN_AGREEMENTS_MISSING",
            "FP_ONLINE_TAX_RECORDS_OR_NEXUS_GAP",
        ),
        formula_ids=("FX_HOME_OFFICE_AND_DEPRECIATION",),
    ),
    _fact(
        fact_id="FACT_PAYMENT_AND_COMPLIANCE",
        domain="legal_tax_ip",
        title_nl="Betaalrails (CNP/AVS), Privacy/AUP & Exportregels",
        title_en="Payment Rails (CNP/AVS), Policies & Cross-Border Rules",
        value_type="object",
        producers=("OB-06", "OB-07", "P6:bd-s4-2"),
        consumers=("P7:pt-s3-1", "OB-08", "OB-09", "B5.4", "B6.3", "B10.3"),
        chapters=("CH-07", "CH-12", "CH-15", "CH-16"),
        playbook_nodes=("B5.4", "B6.3", "B10.3"),
        failure_rules=(
            "FP_ONLINE_PAYMENT_FRAUD_BACKORDER",
            "FP_ONLINE_UNPATCHED_OR_SINGLE_AGGREGATOR",
            "FP_ONLINE_BINDING_POLICY_OR_CONTEST_VIOLATION",
            "FP_ONLINE_CROSS_BORDER_COMPLIANCE",
        ),
    ),
    # ── 8. Validation, Risks & Evidence ────────────────────────────────────
    _fact(
        fact_id="FACT_VALIDATION_EVIDENCE",
        domain="validation_risk",
        title_nl="Klantgesprekken, Falsificatie & Validatiebewijs",
        title_en="Buyer Interviews, Falsification & Empirical Evidence",
        value_type="object",
        producers=("ONB:q_evidence", "P1:has_spoken_to_users", "P1:falsification_criteria", "P3:customer-validation", "P3:validation-methods", "P3:success-metrics"),
        consumers=("P5:pct-s1-4", "P5:pct-s2-1", "P5:pct-s4-3", "OB-01", "B2.4", "B4.3"),
        chapters=("CH-02", "CH-04", "CH-06", "CH-18"),
        playbook_nodes=("B2.4", "B4.2", "B4.3"),
        failure_rules=("FP_OVERCONFIDENCE_NO_EVIDENCE",),
    ),
    _fact(
        fact_id="FACT_CONVERSION_FUNNEL",
        domain="validation_risk",
        title_nl="Concept- & Prototype-Conversie en Plan-vs-Realisatie",
        title_en="Concept/Prototype Conversion Funnel & Plan-vs-Actual",
        value_type="object",
        producers=("P5:pct-s2-2", "P5:pct-s3-5", "P5:pct-s4-3", "P7:pt-s1-1", "P7:pt-s2-1", "P7:pt-s2-2"),
        consumers=("P6:bd-s1-1", "P6:bd-s1-2", "P7:pt-s4-1", "P7:pt-s4-2", "OB-10", "POST:decision", "B4.3"),
        chapters=("CH-06", "CH-08", "CH-14", "CH-18"),
        playbook_nodes=("B4.3", "B10.1"),
        failure_rules=("FP_OVERCONFIDENCE_NO_EVIDENCE",),
        formula_ids=("FX_CONVERSION_AND_PLAN_VS_ACTUAL",),
    ),
    _fact(
        fact_id="FACT_RISK_REGISTER",
        domain="validation_risk",
        title_nl="Venture Risicoregister & Mitigatieplan",
        title_en="Venture Risk Register & Mitigation Plan",
        value_type="list",
        producers=("P1:primary_fear", "P4:risk-register", "P6:bd-s5-1", "P6:bd-s5-2"),
        consumers=("P7:pt-s3-1", "OB-07", "OB-10", "B6.5", "VB:risk_control_audit"),
        chapters=("CH-07", "CH-11", "CH-16", "CH-17"),
        playbook_nodes=("B6.5", "F5.4"),
        failure_rules=("FP_HOME_INSURANCE_EXCLUSION", "FP_ONLINE_HOSTING_LOCKIN_OR_NO_BACKUP"),
    ),
)


_FACTS_BY_ID: Dict[str, Dict[str, Any]] = {f["id"]: f for f in CANONICAL_FACTS}


def stage_rank(node_id: str) -> int:
    """Return canonical upstream->downstream rank so graph traversal stays acyclic."""
    upper = str(node_id or "").strip().upper()
    if upper.startswith("STEP0:") or upper.startswith("ONB:"):
        return 0
    if upper.startswith("P1:"):
        return 1
    if upper.startswith("P2:"):
        return 2
    if upper.startswith("P3:"):
        return 3
    if upper.startswith("P4:"):
        return 4
    if upper.startswith("P5:"):
        return 5
    if upper.startswith("P6:"):
        return 6
    if upper.startswith("P7:"):
        return 7
    if upper.startswith("OB-"):
        return 8
    if upper.startswith("TREE:") or upper.startswith("F") or upper.startswith("B"):
        return 9
    if upper.startswith("VB:"):
        return 10
    if upper.startswith("TOOLS:") or upper.startswith("POST:"):
        return 11
    return 12


def stage_badge(node_id: str) -> str:
    upper = str(node_id or "").strip().upper()
    if upper.startswith("STEP0:"):
        return "STEP0"
    if upper.startswith("ONB:"):
        return "ONB"
    for idx in range(1, 8):
        if upper.startswith(f"P{idx}:"):
            return f"P{idx}"
    if upper.startswith("OB-"):
        return upper
    if upper.startswith("VB:"):
        return "VB"
    if upper.startswith("TOOLS:"):
        return "TOOLS"
    if upper.startswith("POST:"):
        return "POST"
    if upper.startswith("TREE:"):
        return "TREE"
    return upper


def get_fact(fact_id: str) -> Optional[Dict[str, Any]]:
    return _FACTS_BY_ID.get(fact_id)


def get_facts_for_node(node_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """Return all canonical facts produced and consumed by `node_id`."""
    produces: List[Dict[str, Any]] = []
    consumes: List[Dict[str, Any]] = []
    for fact in CANONICAL_FACTS:
        if node_id in fact["producers"]:
            produces.append(fact)
        if node_id in fact["consumers"]:
            consumes.append(fact)
    return {"produces": produces, "consumes": consumes}


def build_node_adjacency() -> Tuple[Dict[str, List[Dict[str, str]]], Dict[str, List[Dict[str, str]]]]:
    """Build directed acyclic node->node edges via shared canonical facts.

    Returns (forward_adj, reverse_adj) where each edge carries:
      {'target'/'source': node_id, 'fact_id': fact_id, 'title_nl': ..., 'title_en': ...}
    Edges strictly flow from lower `stage_rank` (or explicit producer->consumer within
    the same phase if producer appears strictly before consumer) so cycles are impossible.
    """
    forward: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    reverse: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    seen_edges = set()

    for fact in CANONICAL_FACTS:
        for src in fact["producers"]:
            src_rank = stage_rank(src)
            for dst in fact["consumers"]:
                if src == dst:
                    continue
                dst_rank = stage_rank(dst)
                # Enforce strict DAG orientation across stages; within same stage allow explicit producer->consumer
                if dst_rank < src_rank:
                    continue
                if dst_rank == src_rank and dst in fact["producers"]:
                    # Prevent reciprocal loops between peers inside one phase
                    if fact["producers"].index(dst) <= fact["producers"].index(src):
                        continue
                key = (src, dst, fact["id"])
                if key in seen_edges:
                    continue
                seen_edges.add(key)
                forward[src].append({
                    "node_id": dst,
                    "fact_id": fact["id"],
                    "title_nl": fact["title_nl"],
                    "title_en": fact["title_en"],
                })
                reverse[dst].append({
                    "node_id": src,
                    "fact_id": fact["id"],
                    "title_nl": fact["title_nl"],
                    "title_en": fact["title_en"],
                })

    return dict(forward), dict(reverse)


def validate_knowledge_graph_integrity() -> Dict[str, Any]:
    """Validate that all linked chapters, OB steps, tree subnodes, failure rules exist and DAG has 0 cycles."""
    from src.data.online_business_chapters_kb import get_chapter_module
    from src.data.online_business_blueprint import ONLINE_LAUNCH_STEPS
    from src.data.venture_tree_schema import find_node
    from src.data.venture_playbook_kb import FAILURE_PATTERN_RULES

    valid_ob = {s["id"] for s in ONLINE_LAUNCH_STEPS}
    valid_fp = {r["id"] for r in FAILURE_PATTERN_RULES}
    domain_ids = {d["id"] for d in FACT_DOMAINS}

    for fact in CANONICAL_FACTS:
        if fact["domain"] not in domain_ids:
            raise ValueError(f"Unknown domain {fact['domain']!r} on {fact['id']}")
        for ch_id in fact["chapters"]:
            if not get_chapter_module(ch_id):
                raise ValueError(f"Missing chapter {ch_id!r} referenced by {fact['id']}")
        for nid in fact["playbook_nodes"]:
            if not find_node(nid):
                raise ValueError(f"Missing tree subnode {nid!r} referenced by {fact['id']}")
        for fid in fact["failure_rules"]:
            if fid not in valid_fp:
                raise ValueError(f"Missing failure rule {fid!r} referenced by {fact['id']}")
        for node_id in fact["producers"] + fact["consumers"]:
            if node_id.startswith("OB-") and node_id not in valid_ob:
                raise ValueError(f"Missing online step {node_id!r} referenced by {fact['id']}")

    forward, _ = build_node_adjacency()
    # DFS cycle detection across forward adjacency
    color: Dict[str, int] = {}

    def _visit(node: str) -> None:
        state = color.get(node, 0)
        if state == 1:
            raise ValueError(f"Cycle detected at node {node!r}")
        if state == 2:
            return
        color[node] = 1
        for edge in forward.get(node, []):
            _visit(edge["node_id"])
        color[node] = 2

    for node in list(forward.keys()):
        _visit(node)

    return {
        "version": KNOWLEDGE_GRAPH_VERSION,
        "facts_count": len(CANONICAL_FACTS),
        "domains_count": len(FACT_DOMAINS),
        "edges_count": sum(len(v) for v in forward.values()),
        "acyclic": True,
    }
