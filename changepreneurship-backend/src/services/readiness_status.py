"""Canonical founder-readiness status labels shared by API surfaces."""

READINESS_LEVEL_LABELS = {
    0: 'Strong',
    1: 'Adequate',
    2: 'Watch',
    3: 'Soft Block',
    4: 'Hard Block',
    5: 'Hard Stop',
}


def readiness_status_label(level):
    """Return the CEO-canonical label for a 0-5 readiness level."""
    if not isinstance(level, int) or isinstance(level, bool):
        return 'Unknown'
    return READINESS_LEVEL_LABELS.get(level, 'Unknown')
