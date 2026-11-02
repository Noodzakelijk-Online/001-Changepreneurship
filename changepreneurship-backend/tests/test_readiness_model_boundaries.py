"""Regression guards for the separate Phase 1 and venture-readiness records."""

from src.models.founder_profile import FounderReadinessProfile as Phase1ReadinessProfile
from src.models.mvp_infrastructure import (
    FounderReadinessProfile as LegacyMvpReadinessProfile,
    VentureReadinessSnapshot,
)


def test_readiness_models_keep_distinct_ownership_contracts_and_legacy_import():
    """A rename must not collapse user history into venture operational state."""
    assert LegacyMvpReadinessProfile is VentureReadinessSnapshot
    assert Phase1ReadinessProfile.__tablename__ == "founder_readiness_profile"
    assert VentureReadinessSnapshot.__tablename__ == "mvp_founder_readiness_profile"

    assert "venture_id" not in Phase1ReadinessProfile.__table__.columns
    assert "version" in Phase1ReadinessProfile.__table__.columns
    assert "is_latest" in Phase1ReadinessProfile.__table__.columns

    assert "venture_id" in VentureReadinessSnapshot.__table__.columns
    assert "version" not in VentureReadinessSnapshot.__table__.columns

