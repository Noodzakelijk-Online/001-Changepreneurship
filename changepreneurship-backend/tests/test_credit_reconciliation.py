from src.models.assessment import User, db
from src.models.credits import CreditLedgerEntry
from src.services import credit_service


def test_credit_reconciliation_reports_then_repairs_a_denormalized_balance(app):
    with app.app_context():
        user = User(username='reconcile-owner', email='reconcile@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.commit()
        user_id = user.id
        account = credit_service.get_or_create_account(user_id)
        account.balance = 1
        account.monthly_spend = 1
        db.session.commit()

    runner = app.test_cli_runner()
    report = runner.invoke(args=['reconcile-credits'])

    assert report.exit_code != 0
    assert 'credit_accounts: 1' in report.output
    assert 'credit_balance_mismatches: 1' in report.output
    assert 'reconcile-owner' not in report.output

    repair = runner.invoke(args=['reconcile-credits', '--apply', '--confirm', 'RECONCILE_CREDITS'])

    assert repair.exit_code == 0
    assert 'credit_balance_repaired: 1' in repair.output
    with app.app_context():
        account = credit_service.get_or_create_account(user_id)
        assert account.balance == 50
        assert account.monthly_spend == 0


def test_credit_reconciliation_refuses_unconfirmed_repairs(app):
    result = app.test_cli_runner().invoke(args=['reconcile-credits', '--apply'])

    assert result.exit_code != 0
    assert '--apply requires --confirm RECONCILE_CREDITS' in result.output


def test_credit_reconciliation_adds_paid_credit_grants(app):
    with app.app_context():
        user = User(username='reconcile-grant-owner', email='reconcile-grant@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.commit()
        user_id = user.id
        credit_service.grant_paid_credits(
            user_id,
            credits=100,
            amount_eur=10.0,
            provider='stripe',
            provider_reference='reconcile-grant-reference',
        )
        account = credit_service.get_or_create_account(user_id)
        account.balance = 0
        db.session.commit()

        entry = CreditLedgerEntry.query.filter_by(provider_reference='reconcile-grant-reference').one()
        assert entry.billed_credits == -100

    repair = app.test_cli_runner().invoke(
        args=['reconcile-credits', '--apply', '--confirm', 'RECONCILE_CREDITS']
    )

    assert repair.exit_code == 0
    with app.app_context():
        account = credit_service.get_or_create_account(user_id)
        assert account.balance == 150


def test_credit_reconciliation_restores_only_net_unreversed_purchase_credits(app):
    with app.app_context():
        user = User(
            username='reconcile-reversal-owner',
            email='reconcile-reversal@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.commit()
        user_id = user.id
        credit_service.grant_paid_credits(
            user_id,
            credits=100,
            amount_eur=10.0,
            provider='stripe',
            provider_reference='reconcile-reversed-reference',
        )
        entry = CreditLedgerEntry.query.filter_by(
            provider_reference='reconcile-reversed-reference'
        ).one()
        entry.reversed_credits = 40
        entry.reversed_amount_cents = 400
        account = credit_service.get_or_create_account(user_id)
        account.balance = 0
        db.session.commit()

    repair = app.test_cli_runner().invoke(
        args=['reconcile-credits', '--apply', '--confirm', 'RECONCILE_CREDITS']
    )

    assert repair.exit_code == 0
    with app.app_context():
        assert credit_service.get_or_create_account(user_id).balance == 110
