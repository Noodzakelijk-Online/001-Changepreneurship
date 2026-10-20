from src.services.sector_taxonomy import (
    BASE_LAUNCH_TIERS,
    SECTOR_BY_ID,
    SECTOR_FAMILIES,
    SECTOR_IDS,
    resolve_launch_support_tier,
)


def test_launch_sector_taxonomy_has_25_unique_families_with_support_guidance():
    assert len(SECTOR_FAMILIES) == 25
    assert len(SECTOR_IDS) == 25
    assert len(BASE_LAUNCH_TIERS) == 25
    assert all(item['label'] and item['support'] for item in SECTOR_FAMILIES)
    assert SECTOR_BY_ID['other_hybrid_unknown']['label'] == 'Other / hybrid / unknown sectors'


def test_sector_taxonomy_keeps_regulated_and_specialist_gates_explicit():
    assert 'Tier 3' in SECTOR_BY_ID['health_wellness_care']['support']
    assert 'Tier 4' in SECTOR_BY_ID['deeptech_science_research_ip']['support']


def test_launch_tier_overlays_escalate_without_classifying_sector_as_unsafe():
    assert resolve_launch_support_tier('local_services_trades') == 1
    assert resolve_launch_support_tier(
        'local_services_trades', requires_professional_review=True,
    ) == 3
    assert resolve_launch_support_tier(
        'local_services_trades', specialist_complexity=True,
    ) == 4
    assert resolve_launch_support_tier(
        'local_services_trades', unsafe_or_disallowed=True,
    ) == 5
    assert resolve_launch_support_tier('not-a-sector') is None
