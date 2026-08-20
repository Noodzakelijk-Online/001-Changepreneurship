"""
Phase Summary Service
---------------------
Generates a brief, deterministic rule-based summary for one completed phase.
Called immediately after the user completes a phase to show what was discovered.
This service never invokes an external AI provider. Provider-backed analysis
lives behind the separately consented and metered insights-report endpoint.
"""


class PhaseSummaryService:
    """Generate a brief rule-based summary for a completed assessment phase."""

    def generate_summary(self, phase_id: str, phase_name: str, responses: list, user_id: int = 0) -> dict:
        """
        Generate a local phase-completion summary.

        Args:
            phase_id:    Phase identifier (e.g. 'self_discovery')
            phase_name:  Human-readable phase name  (e.g. 'Self Discovery')
            responses:   List of AssessmentResponse model objects
            user_id:     Retained for API compatibility; no provider context is built.

        Returns:
            Dict with keys: score, headline, summary, key_findings, next_focus, phase_id,
                            governance_label
        """
        result = self._rule_based_summary(phase_id, phase_name, len(responses))
        result['governance_label'] = 'RULE_BASED'
        return result

    def _rule_based_summary(
        self, phase_id: str, phase_name: str, response_count: int
    ) -> dict:
        score = min(65, 30 + response_count * 3)
        return {
            "phase_id": phase_id,
            "score": score,
            "headline": f"{phase_name} Completed",
            "summary": (
                f"You've completed the {phase_name} assessment with {response_count} responses. "
                "Your deliverable for this phase will be generated once validation requirements are met."
            ),
            "key_findings": [
                "Your responses have been saved and will inform your complete founder profile.",
                "Continue through the remaining phases to unlock deeper analysis.",
                "Add direct evidence to validate your phase and unlock the next step.",
            ],
            "next_focus": (
                "Keep building on your progress — each phase produces a concrete deliverable."
            ),
        }
