"""
DataConsentLog model ΓÇö Sprint 7 (S7-02)

CEO (Section 12.x, GDPR):
  "Users must be able to grant and revoke consent for each category
   of data the platform processes."

Why this is Sprint 7 (not later):
  The platform processes: financial stress, mental health signals, debt,
  employment insecurity, business risk, legal issues, personal vulnerability.
  These are GDPR special categories. Consent must be tracked from day 1.

Consent categories:
  ASSESSMENT_DATA     ΓÇö questionnaire responses (all phases)
  AI_PROCESSING       ΓÇö sending data to external AI APIs (Groq, etc.)
  BENCHMARK_SHARING   ΓÇö anonymised contribution to cohort benchmarks
  EXTERNAL_OUTREACH   ΓÇö platform sends messages on behalf of user
  ACCOUNT_CONNECTION  ΓÇö OAuth connection to external platform
  SENSITIVE_DATA      ΓÇö financial, health, mental health signals

Legal basis options (GDPR Art. 6/9):
  CONSENT             ΓÇö explicit user consent
  CONTRACT            ΓÇö necessary for platform service
  LEGITIMATE_INTEREST ΓÇö platform's legitimate interest (documented)

Design:
  - One row per (user, data_category, legal_basis) combination
  - Revocation creates new row (audit trail preserved)
  - is_active() returns True only if latest record for category is consented
  - consent_text_version links to the exact consent text shown to user
"""
from datetime import datetime

from sqlalchemy import DDL, event

from src.models.assessment import db

# ---------------------------------------------------------------------------
# Consent categories
# ---------------------------------------------------------------------------
CATEGORY_ASSESSMENT    = 'ASSESSMENT_DATA'
CATEGORY_AI_PROCESSING = 'AI_PROCESSING'
CATEGORY_BENCHMARK     = 'BENCHMARK_SHARING'
CATEGORY_OUTREACH      = 'EXTERNAL_OUTREACH'
CATEGORY_ACCOUNT_CONN  = 'ACCOUNT_CONNECTION'
CATEGORY_SENSITIVE     = 'SENSITIVE_DATA'
CATEGORY_OUTCOME_FOLLOWUP = 'LONGITUDINAL_OUTCOME_FOLLOWUP'
CATEGORY_OUTCOME_AGGREGATE = 'OUTCOME_AGGREGATE_SHARING'
CATEGORY_OUTCOME_INSOLVENCY = 'OUTCOME_INSOLVENCY_REPORTING'

ALL_CATEGORIES = {
    CATEGORY_ASSESSMENT,
    CATEGORY_AI_PROCESSING,
    CATEGORY_BENCHMARK,
    CATEGORY_OUTREACH,
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_SENSITIVE,
    CATEGORY_OUTCOME_FOLLOWUP,
    CATEGORY_OUTCOME_AGGREGATE,
    CATEGORY_OUTCOME_INSOLVENCY,
}

# Human-readable descriptions shown to user
CATEGORY_DESCRIPTIONS = {
    CATEGORY_ASSESSMENT:    'Storage and processing of your assessment responses',
    CATEGORY_AI_PROCESSING: 'Sending your data to AI services (Groq) for analysis and insights',
    CATEGORY_BENCHMARK:     'Anonymous contribution of your journey data to improve recommendations for similar founders',
    CATEGORY_OUTREACH:      'Platform sending messages on your behalf through connected accounts',
    CATEGORY_ACCOUNT_CONN:  'Connecting and using your external accounts (email, MicroMentor, etc.)',
    CATEGORY_SENSITIVE:     'Processing sensitive information: financial situation, personal stress, health signals',
    CATEGORY_OUTCOME_FOLLOWUP: 'Optional in-product follow-up about venture outcomes. No email reminders or external data connections.',
    CATEGORY_OUTCOME_AGGREGATE: 'Optional use of outcome responses in aggregate impact reporting, separately from personal follow-up.',
    CATEGORY_OUTCOME_INSOLVENCY: 'Optional self-report of a formal bankruptcy or insolvency outcome at the 10-year venture follow-up. No documents or external records are collected.',
}

# Legal basis options
LEGAL_BASIS_CONSENT            = 'CONSENT'
LEGAL_BASIS_CONTRACT           = 'CONTRACT'
LEGAL_BASIS_LEGITIMATE_INTEREST = 'LEGITIMATE_INTEREST'

# Which categories REQUIRE explicit consent (cannot be CONTRACT or LI alone)
REQUIRES_EXPLICIT_CONSENT = {
    CATEGORY_SENSITIVE,
    CATEGORY_OUTREACH,
    CATEGORY_AI_PROCESSING,
    CATEGORY_BENCHMARK,
    CATEGORY_OUTCOME_FOLLOWUP,
    CATEGORY_OUTCOME_AGGREGATE,
    CATEGORY_OUTCOME_INSOLVENCY,
}

# Minimum required for platform to function (auto-consented on registration)
REQUIRED_FOR_SERVICE = {
    CATEGORY_ASSESSMENT,  # platform cannot function without storing responses
}


class DataConsentLog(db.Model):
    """
    Immutable consent audit trail.
    Each consent grant or revocation is a new row.
    Never update existing rows ΓÇö append only.
    """
    __tablename__ = 'data_consent_log'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    data_category = db.Column(db.String(40), nullable=False)
    consent_given = db.Column(db.Boolean, nullable=False)  # True=granted, False=revoked

    # The exact text/version of consent form shown to user
    consent_text_version = db.Column(db.String(20), nullable=False, default='v1.0')

    legal_basis = db.Column(db.String(30), nullable=False, default=LEGAL_BASIS_CONSENT)

    # Additional context (why, from where, IP at time of consent)
    context = db.Column(db.JSON, nullable=True)

    consented_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # For revocations ΓÇö links back to the original consent record
    revokes_record_id = db.Column(db.Integer, nullable=True)

    def to_dict(self) -> dict:
        return {
            'id':                   self.id,
            'data_category':        self.data_category,
            'consent_given':        self.consent_given,
            'consent_text_version': self.consent_text_version,
            'legal_basis':          self.legal_basis,
            'consented_at':         self.consented_at.isoformat() if self.consented_at else None,
        }


# PostgreSQL migrations install the same trigger for upgraded databases.
# ``create_all`` is also a supported bootstrap path, so fresh schemas must
# receive the database-level invariant before they are stamped at the head.
_POSTGRES_APPEND_ONLY_DDL = DDL(
    """
    CREATE OR REPLACE FUNCTION enforce_data_consent_log_append_only()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION
                'data_consent_log is append-only; truncation is forbidden'
                USING ERRCODE = '55000';
        END IF;

        IF TG_OP = 'UPDATE' THEN
            RAISE EXCEPTION
                'data_consent_log is append-only; updates are forbidden'
                USING ERRCODE = '55000';
        END IF;

        IF current_setting(
            'app.data_consent_erasure_user_id',
            true
        ) IS DISTINCT FROM OLD.user_id::text THEN
            RAISE EXCEPTION
                'data_consent_log deletion requires matching account erasure context'
                USING ERRCODE = '55000';
        END IF;

        RETURN OLD;
    END;
    $$;

    DROP TRIGGER IF EXISTS data_consent_log_append_only_guard
        ON data_consent_log;
    CREATE TRIGGER data_consent_log_append_only_guard
        BEFORE UPDATE OR DELETE ON data_consent_log
        FOR EACH ROW
        EXECUTE FUNCTION enforce_data_consent_log_append_only();

    DROP TRIGGER IF EXISTS data_consent_log_truncate_guard
        ON data_consent_log;
    CREATE TRIGGER data_consent_log_truncate_guard
        BEFORE TRUNCATE ON data_consent_log
        FOR EACH STATEMENT
        EXECUTE FUNCTION enforce_data_consent_log_append_only();
    """
).execute_if(dialect='postgresql')

event.listen(
    DataConsentLog.__table__,
    'after_create',
    _POSTGRES_APPEND_ONLY_DDL,
)


@event.listens_for(DataConsentLog, 'before_update')
def _reject_consent_record_update(_mapper, _connection, _target):
    raise RuntimeError('data_consent_log is append-only; updates are forbidden')


@event.listens_for(DataConsentLog, 'before_delete')
def _reject_consent_record_delete(_mapper, _connection, _target):
    # Account erasure deliberately uses a bulk delete. PostgreSQL separately
    # requires its transaction-local, owner-scoped erasure marker.
    raise RuntimeError(
        'data_consent_log is append-only; deletion requires account erasure'
    )


# ---------------------------------------------------------------------------
# Helper: query current consent state for a user
# ---------------------------------------------------------------------------

def lock_user_consent_state(user_id: int):
    """Lock the stable user row used to serialize consent changes and use."""
    from src.models.assessment import User

    return (
        User.query
        .filter_by(id=user_id)
        .with_for_update()
        .first()
    )


def get_user_consent_status(user_id: int, *, for_update: bool = False) -> dict:
    """
    Returns current consent state for all categories.
    Latest record per category wins.

    ``for_update`` locks the user's stable parent row. Consent rows are
    append-only, so locking only the latest row would not serialize a
    concurrent revocation insert.
    """
    from sqlalchemy import func

    result = {cat: False for cat in ALL_CATEGORIES}
    if for_update and lock_user_consent_state(user_id) is None:
        return result

    # Get the latest record per category
    subq = (
        db.session.query(
            DataConsentLog.data_category,
            func.max(DataConsentLog.id).label('latest_id'),
        )
        .filter_by(user_id=user_id)
        .group_by(DataConsentLog.data_category)
        .subquery()
    )

    rows = (
        db.session.query(DataConsentLog.data_category, DataConsentLog.consent_given)
        .join(subq, DataConsentLog.id == subq.c.latest_id)
        .all()
    )

    for row in rows:
        result[row.data_category] = row.consent_given

    return result


def has_consent(user_id: int, category: str) -> bool:
    """Quick check: does user have active consent for this category?"""
    latest = (
        DataConsentLog.query
        .filter_by(user_id=user_id, data_category=category)
        .order_by(DataConsentLog.id.desc())
        .first()
    )
    return bool(latest and latest.consent_given)


def record_consent(
    user_id: int,
    category: str,
    given: bool,
    legal_basis: str = LEGAL_BASIS_CONSENT,
    text_version: str = 'v1.0',
    context: dict = None,
) -> DataConsentLog:
    """
    Append a new consent record (grant or revoke).
    Raises ValueError for unknown categories.
    """
    if category not in ALL_CATEGORIES:
        raise ValueError(f'Unknown consent category: {category}')

    # Serialize appends with send boundaries that consume consent. Locking a
    # consent row is insufficient because revocation creates a new row.
    if lock_user_consent_state(user_id) is None:
        raise ValueError(f'Unknown user: {user_id}')

    record = DataConsentLog(
        user_id=user_id,
        data_category=category,
        consent_given=given,
        consent_text_version=text_version,
        legal_basis=legal_basis,
        context=context,
        consented_at=datetime.utcnow(),
    )
    db.session.add(record)
    if not given and category in (CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE):
        from src.services.ai_execution_service import request_stop_for_locked_owner

        # The User row is already locked. Append stop intent atomically with
        # revocation, without acquiring advisory locks in the reverse order.
        request_stop_for_locked_owner(user_id)
        from src.services.owner_http_operation_service import request_outer_stop_for_locked_owner
        request_outer_stop_for_locked_owner(user_id)
    return record
