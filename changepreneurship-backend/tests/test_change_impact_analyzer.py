from src.services.change_impact_analyzer import (
    OUTPUT_PROBLEM_STATEMENT,
    OUTPUT_VENTURE_CONCEPT,
    ChangeImpactAnalyzer,
)


def test_target_user_change_reports_problem_statement_as_upstream_context():
    result = ChangeImpactAnalyzer().analyze(
        'target_user_description',
        'small retailers',
        'independent restaurants',
        current_outputs=[OUTPUT_PROBLEM_STATEMENT, OUTPUT_VENTURE_CONCEPT],
    )

    assert result.upstream_impact == [OUTPUT_PROBLEM_STATEMENT]
    assert OUTPUT_VENTURE_CONCEPT in result.downstream_impact


def test_unmapped_field_does_not_invent_upstream_dependencies():
    result = ChangeImpactAnalyzer().analyze(
        'idea_description', 'a small change', 'another wording',
    )

    assert result.upstream_impact == []
