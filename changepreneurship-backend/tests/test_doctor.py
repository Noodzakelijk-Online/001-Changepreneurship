def test_doctor_reports_database_and_test_helper_status(app):
    result = app.test_cli_runner().invoke(args=['doctor'])

    assert result.exit_code == 0
    assert 'database: ok' in result.output
    assert 'test_helpers: safe' in result.output
    assert 'status: ok' in result.output
