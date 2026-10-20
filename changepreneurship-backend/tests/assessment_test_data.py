"""Current assessment payload builders shared by API tests."""

from src.services.sector_taxonomy import SECTOR_IDS


def _filled_matrix(rows, columns):
    return {
        row_id: {column_id: 3 for column_id in columns}
        for row_id in rows
    }


def complete_phase_responses(phase_id, **overrides):
    if phase_id == "idea_discovery":
        responses = {
            # Phase 2 now requires one canonical sector-family selection.
            "sector_family": sorted(SECTOR_IDS)[0],
            "passion-work-matrix": _filled_matrix(
                (
                    "creative-work",
                    "analytical-work",
                    "technical-work",
                    "people-work",
                    "operational-work",
                ),
                ("passion", "skill", "potential"),
            ),
            "cause-alignment": [{
                "value": "environmental",
                "label": "Environmental Sustainability",
                "rank": 1,
            }],
            "current-skills": _filled_matrix(
                (
                    "leadership",
                    "sales-marketing",
                    "financial-management",
                    "product-development",
                    "operations",
                    "strategic-thinking",
                    "communication",
                    "problem-solving",
                ),
                ("current", "importance", "willingness"),
            ),
            "problem-experiences": "Founders lose interview decisions",
            "problem-observation": "Teams repeat validation work",
            "value-proposition": "One durable evidence workspace",
            "target-customer": "Independent founders",
            "opportunity-criteria": 8,
        }
    elif phase_id == "market_research":
        responses = {
            "competitor-identification": [{
                "title": "Focused Alternative",
                "description": "A narrow workflow tool",
            }],
            "competitive-advantage": "Durable decision provenance",
            "market-positioning": "niche",
            "primary-persona": "Independent consultants",
            "customer-journey": "Discovery, evaluation, and purchase",
            "customer-validation": "interviews",
            "stakeholder-ecosystem": {
                "customers": "Founder teams",
                "suppliers": "Cloud vendors",
                "regulators": "Data protection authorities",
                "community": "Founder communities",
                "investors": "Angel investors",
            },
            "problem-type": "adaptive",
            "problem-urgency": 8,
            "problem-frequency": "weekly",
            "validation-methods": "Interview five prospective customers",
            "success-metrics": "Three confirmed painful workflows",
            "validation-timeline": "1-month",
        }
    elif phase_id == "business_pillars":
        responses = {
            "target-segments": [{
                "title": "Independent founders",
                "description": "Small teams validating a new venture",
            }],
            "segment-priority": "Independent founders with active interviews",
            "value-proposition-canvas": "Capture evidence and decisions",
            "unique-selling-proposition": "Auditable founder workflow",
            "business-model-canvas": "Subscription software",
            "revenue-model": "subscription",
            "financial-projections": "Year one break-even target",
            "funding-strategy": "bootstrap",
            "key-resources": {
                "human-resources": "Founding team",
                "physical-resources": "Laptops",
                "intellectual-resources": "Workflow model",
                "financial-resources": "Founder savings",
            },
            "key-partnerships": "Founder communities",
            "customer-acquisition": "Founder referrals",
            "marketing-channels": "referrals",
            "launch-timeline": "3-months",
        }
    elif phase_id == "product_concept_testing":
        responses = {
            "pct-s1-1": "A guided evidence workspace",
            "pct-s1-2": "Independent founders running validation interviews",
            "pct-s2-2": "8",
            "pct-s3-2": "MODERATE",
        }
    elif phase_id == "business_development":
        responses = {
            "bd-s1-1": "An evidence workspace for independent founders",
            "bd-s1-2": "Turn interviews into traceable decisions",
            "bd-s2-1": "Monthly subscription",
            "bd-s3-1": "Direct outreach to founder communities",
            "bd-s4-1": "Single-member company; tax review is pending",
        }
    elif phase_id == "business_prototype_testing":
        responses = {
            "pt-s1-1": "active_users",
            "pt-s2-1": "12",
            "pt-s3-1": "mostly_delivered",
            "pt-s4-1": "below_plan",
            "pt-s5-1": "satisfied",
        }
    else:
        raise AssertionError(f"No completion fixture for {phase_id}")
    responses.update(overrides)
    return responses


def authoritative_phase1_payload(**overrides):
    payload = {
        "idea_description": (
            "A focused service that helps independent retailers reduce waste"
        ),
        "motivation_raw": "I want to solve a recurring problem I understand",
        "target_user_description": "Independent retail operators",
        "weekly_available_hours": 20,
        "financial_runway_months": 8,
        "income_stable": True,
        "has_spoken_to_users": "yes_multiple",
        "has_non_compete": False,
        "employer_ip_risk": False,
        "immigration_restriction": False,
        "illegal_venture": False,
        "primary_fear": "Running out of time before validating demand",
        "motivation_type": "MISSION",
        "target_user_specific": True,
        "problem_defined": True,
        "paying_customers_exist": False,
        "stress_level": 2,
        "burnout_signals": [],
        "life_chaos_signals": [],
        "energy_level": 4,
    }
    payload.update(overrides)
    return payload


def phase1_headers(token, *, operation_id=None):
    return {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": operation_id or f"phase1-{token}",
    }
