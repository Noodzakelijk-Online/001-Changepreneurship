# Canonical routing concern priority precedes severity

When multiple hard blockers compete for the next action, use the canonical 11-tier venture concern priority first and use severity only to order blockers within the same concern tier. This keeps an urgent business-model score from outranking a lower-severity safety/legal blocker; phase-gate workflow ordering remains separate because routing priority does not mark a phase complete.

The `PRIORITY_BUSINESS_MODEL` tier is part of that shared ordered list and is
assigned by `PathDecisionEngine`; this is the coordinated resolution of issue
#40 within the broader priority consolidation in issue #50, not an isolated
priority-system change. `tests/test_venture_priority_order.py` verifies both
the tier mapping and its use in routing decisions.
