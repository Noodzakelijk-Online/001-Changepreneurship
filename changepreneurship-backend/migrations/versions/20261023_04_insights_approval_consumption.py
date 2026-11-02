"""One-use approval identity is atomically stored with the financial reservation."""
from alembic import op
import sqlalchemy as sa

revision = 'insights_approval_consumption'
down_revision = 'owner_http_operation'
branch_labels = None
depends_on = None

GUARD = """
CREATE FUNCTION cp_credit_approval_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.approval_fingerprint IS DISTINCT FROM OLD.approval_fingerprint THEN
    RAISE EXCEPTION 'Consumed approval identity is immutable' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$
"""


def upgrade():
    with op.batch_alter_table('credit_ledger_entry') as table:
        table.add_column(sa.Column('approval_fingerprint', sa.String(64), nullable=True))
        table.create_unique_constraint('uq_credit_approval_fingerprint', ['approval_fingerprint'])
        table.create_check_constraint('ck_credit_approval_fingerprint',
            'approval_fingerprint IS NULL OR '
            "(length(approval_fingerprint) = 64 AND action_type = 'ai_insights_report')")
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text(GUARD))
        op.execute(sa.text('CREATE TRIGGER credit_approval_immutable BEFORE UPDATE '
            'ON credit_ledger_entry FOR EACH ROW EXECUTE FUNCTION cp_credit_approval_guard()'))
    elif op.get_bind().dialect.name == 'sqlite':
        op.execute(sa.text('CREATE TRIGGER credit_approval_immutable BEFORE UPDATE OF approval_fingerprint '
            'ON credit_ledger_entry WHEN NEW.approval_fingerprint IS NOT OLD.approval_fingerprint '
            "BEGIN SELECT RAISE(ABORT, 'Consumed approval identity is immutable'); END"))


def downgrade():
    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
        op.execute(sa.text('LOCK TABLE credit_ledger_entry IN ACCESS EXCLUSIVE MODE'))
    if connection.execute(sa.text('SELECT EXISTS (SELECT 1 FROM credit_ledger_entry '
            'WHERE approval_fingerprint IS NOT NULL)')).scalar_one():
        raise RuntimeError('Cannot discard consumed approval identity')
    op.execute(sa.text('DROP TRIGGER credit_approval_immutable ON credit_ledger_entry'
        if connection.dialect.name == 'postgresql' else 'DROP TRIGGER credit_approval_immutable'))
    if connection.dialect.name == 'postgresql':
        op.execute(sa.text('DROP FUNCTION cp_credit_approval_guard()'))
    with op.batch_alter_table('credit_ledger_entry') as table:
        table.drop_constraint('ck_credit_approval_fingerprint', type_='check')
        table.drop_constraint('uq_credit_approval_fingerprint', type_='unique')
        table.drop_column('approval_fingerprint')
