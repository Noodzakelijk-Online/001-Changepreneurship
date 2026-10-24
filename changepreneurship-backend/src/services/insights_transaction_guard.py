"""Private original-transaction identity for publication and disclosure owners."""
from psycopg.pq import TransactionStatus
from sqlalchemy import text

from src.services.ai_execution_errors import AIExecutionUncertain


class _RetainedTransaction:
    __slots__ = ('session', 'transaction', 'connection', 'root', 'driver', 'identity')
    _SQL = text('SELECT pg_backend_pid(), pg_current_xact_id()::text')

    def __init__(self, session):
        self.session = session
        self.transaction = session.get_transaction()
        if self.transaction is None or not self.transaction.is_active:
            raise AIExecutionUncertain('Original transaction is unavailable')
        self.connection = session.connection()  # capture ONCE, before external I/O
        self.root = self.connection.get_transaction()
        self.driver = self.connection.connection.driver_connection
        self.identity = tuple(self.connection.execute(self._SQL).one())
        self.require_original()

    def require_original(self):
        connection, driver = self.connection, self.driver
        if (self.session.get_transaction() is not self.transaction
                or not self.transaction.is_active
                or connection.closed or connection.invalidated
                or connection.get_transaction() is not self.root
                or self.root is None or not self.root.is_active
                or connection.connection.driver_connection is not driver
                or driver.closed or driver.broken
                or driver.info.transaction_status != TransactionStatus.INTRANS):
            raise AIExecutionUncertain('Original transaction is unconfirmed')
        # Raw DBAPI COMMIT/ROLLBACK + BEGIN preserves local objects and PID.
        # Never reconnect or replace a fence after this server identity changes.
        if tuple(connection.execute(self._SQL).one()) != self.identity:
            raise AIExecutionUncertain('Original transaction is unconfirmed')
