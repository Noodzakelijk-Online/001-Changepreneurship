"""Launch sector families transcribed from the Changepreneurship platform spec."""

SECTOR_FAMILIES = (
    {'id': 'local_services_trades', 'label': 'Local services and trades', 'support': 'Tier 1 — Full launch support.'},
    {'id': 'professional_services_consulting', 'label': 'Professional services and consulting', 'support': 'Tier 1 — Full launch support.'},
    {'id': 'software_saas_ai_automation', 'label': 'Software, SaaS, AI and automation', 'support': 'Tier 1 general guidance; Tier 2 or 4 for deep technical niches; Tier 3 when data, privacy, security, finance, health, or regulated claims are involved.'},
    {'id': 'ecommerce_retail_consumer_products', 'label': 'E-commerce, retail and consumer products', 'support': 'Tier 1 general support; Tier 3 for safety, food, health, children, cosmetics, medical, or regulated compliance.'},
    {'id': 'food_hospitality_catering', 'label': 'Food, hospitality and catering', 'support': 'Tier 2 with Tier 3 professional/regulatory gates.'},
    {'id': 'education_training_learning', 'label': 'Education, training and learning', 'support': 'Tier 1 general adult education; Tier 3 for children, formal credentials, regulated education, or safeguarding-sensitive contexts.'},
    {'id': 'health_wellness_care', 'label': 'Health, wellness, care and lifestyle support', 'support': 'Tier 3 — Strong professional-review and claims-control gates.'},
    {'id': 'creative_media_culture_creator', 'label': 'Creative industries, media, culture and creator economy', 'support': 'Tier 1 or 2 depending on complexity.'},
    {'id': 'social_impact_nonprofit_civic', 'label': 'Social impact, non-profit, civic and community ventures', 'support': 'Tier 1 general support; Tier 3 for vulnerable users, public funds, legal status, or regulated activities.'},
    {'id': 'climate_sustainability_energy', 'label': 'Climate, sustainability, energy and circular economy', 'support': 'Tier 2 with Tier 3 gates for regulated energy, carbon/environmental claims, or technical infrastructure.'},
    {'id': 'real_estate_housing_property', 'label': 'Real estate, housing and property services', 'support': 'Tier 2 or 3 depending on legal and capital exposure.'},
    {'id': 'logistics_mobility_transportation', 'label': 'Logistics, mobility and transportation', 'support': 'Tier 2 with Tier 3 gates for licensing, insurance, safety, or regulated transportation.'},
    {'id': 'manufacturing_hardware_products', 'label': 'Manufacturing, hardware and physical products', 'support': 'Tier 2 or 4 depending on technical/capital complexity; Tier 3 for safety-regulated products.'},
    {'id': 'deeptech_science_research_ip', 'label': 'Deep-tech, science, research commercialization and IP', 'support': 'Tier 4 — Specialist mentor/professional-review gates and directional benchmarks only at launch.'},
    {'id': 'finance_insurance_accounting_fintech', 'label': 'Finance, insurance, accounting and fintech', 'support': 'Tier 3 — Strict professional/regulatory gates.'},
    {'id': 'legal_compliance_governance', 'label': 'Legal, compliance, governance and civic/legal-tech', 'support': 'Tier 3 or 4 depending on regulation and complexity.'},
    {'id': 'hr_recruitment_work_career', 'label': 'HR, recruitment, work and career services', 'support': 'Tier 2 with Tier 3 gates for employment law, discrimination, or sensitive data.'},
    {'id': 'marketplaces_platforms_communities', 'label': 'Marketplaces, platforms and communities', 'support': 'Tier 2; Tier 1 guidance, with directional benchmarks until enough platform-specific outcomes exist.'},
    {'id': 'tourism_travel_leisure_events', 'label': 'Tourism, travel, leisure and events', 'support': 'Tier 2 with Tier 3 gates for safety, permits, travel liability, or regulated activities.'},
    {'id': 'agriculture_food_systems_animals', 'label': 'Agriculture, food systems, animals and land-based ventures', 'support': 'Tier 2 with Tier 3 gates for food safety, animal welfare, land use, or environmental regulation.'},
    {'id': 'government_public_institutional', 'label': 'Government, public sector and institutional innovation', 'support': 'Tier 3 or 4 depending on public-sector complexity.'},
    {'id': 'import_export_wholesale_distribution', 'label': 'Import/export, wholesale and distribution', 'support': 'Tier 2 with Tier 3 gates for cross-border regulation, customs, restricted products, or safety.'},
    {'id': 'cybersecurity_privacy_trust', 'label': 'Cybersecurity, privacy and trust infrastructure', 'support': 'Tier 4 with Tier 3 legal/security review gates.'},
    {'id': 'franchising_licensing_replication', 'label': 'Franchising, licensing and replication models', 'support': 'Tier 2 or 3 depending on legal complexity.'},
    {'id': 'other_hybrid_unknown', 'label': 'Other / hybrid / unknown sectors', 'support': 'General venture logic; use directional benchmarks until classified more precisely.'},
)

SECTOR_IDS = frozenset(item['id'] for item in SECTOR_FAMILIES)
SECTOR_BY_ID = {item['id']: item for item in SECTOR_FAMILIES}

# Baseline tier reflects the broad family; safety/legal/specialist overlays can
# only raise it. Tier 5 is a policy stop, never inferred from sector alone.
BASE_LAUNCH_TIERS = {
    'local_services_trades': 1,
    'professional_services_consulting': 1,
    'software_saas_ai_automation': 1,
    'ecommerce_retail_consumer_products': 1,
    'food_hospitality_catering': 2,
    'education_training_learning': 1,
    'health_wellness_care': 3,
    'creative_media_culture_creator': 1,
    'social_impact_nonprofit_civic': 1,
    'climate_sustainability_energy': 2,
    'real_estate_housing_property': 2,
    'logistics_mobility_transportation': 2,
    'manufacturing_hardware_products': 2,
    'deeptech_science_research_ip': 4,
    'finance_insurance_accounting_fintech': 3,
    'legal_compliance_governance': 3,
    'hr_recruitment_work_career': 2,
    'marketplaces_platforms_communities': 2,
    'tourism_travel_leisure_events': 2,
    'agriculture_food_systems_animals': 2,
    'government_public_institutional': 3,
    'import_export_wholesale_distribution': 2,
    'cybersecurity_privacy_trust': 4,
    'franchising_licensing_replication': 2,
    'other_hybrid_unknown': 2,
}


def resolve_launch_support_tier(
    sector_id: str,
    *,
    requires_professional_review: bool = False,
    specialist_complexity: bool = False,
    unsafe_or_disallowed: bool = False,
) -> int | None:
    """Resolve conservative support tier; never auto-classify a harmful idea.

    The caller must pass `unsafe_or_disallowed` only after an explicit policy
    review. Unknown sectors return None so the product can fall back safely.
    """
    tier = BASE_LAUNCH_TIERS.get(sector_id)
    if tier is None:
        return None
    if unsafe_or_disallowed:
        return 5
    if requires_professional_review:
        tier = max(tier, 3)
    if specialist_complexity:
        tier = max(tier, 4)
    return tier
