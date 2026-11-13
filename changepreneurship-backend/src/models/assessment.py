from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json
from sqlalchemy import event, inspect as sa_inspect, select, text
import sqlalchemy as sa
from sqlalchemy.orm import Session
from src.services.owner_http_operation_policy import USER_ERASURE_ADVISORY_LOCK_NAMESPACE
from src.utils.operator_access import is_operator_user

db = SQLAlchemy()

_DELETED_ACCOUNT_PASSWORD_SENTINEL = 'DELETED'
_USER_ERASURE_ADVISORY_LOCK_NAMESPACE = USER_ERASURE_ADVISORY_LOCK_NAMESPACE
_DELETED_OWNER_CHECKOUT_UPDATE_FIELDS = frozenset({
    'provider_charge_id',
    'provider_livemode',
    'provider_payment_intent_id',
    'provider_session_id',
    'reconciliation_required',
    'reversed_amount_cents',
    'reversed_credits',
    'resolved_at',
    'status',
    'updated_at',
})


def lock_user_rows_for_update(user_ids, *, session=None):
    """Lock user rows in one stable order before locking dependent records."""
    session = db.session if session is None else session
    normalized_ids = sorted({user_id for user_id in user_ids if user_id is not None})
    if not normalized_ids:
        return []
    with session.no_autoflush:
        return session.execute(
            select(User.id, User.password_hash)
            .where(User.id.in_(normalized_ids))
            .order_by(User.id)
            .with_for_update()
        ).all()


def lock_user_erasure_fences(user_ids, *, session=None):
    """Serialize account erasure with provider contact without row-lock cycles.

    PostgreSQL transaction-level advisory locks are released automatically on
    commit or rollback. Every account-erasure path and any provider boundary
    that must finish an already-authorized disclosure acquire the same
    namespace/user key before touching owner rows.

    SQLite is an explicit test/development no-op because it has no row-level
    ``FOR UPDATE`` semantics. Other production dialects fail closed: falling
    back to an owner-row lock would recreate the loopback sender/receiver
    cycle this fence exists to avoid.
    """
    session = db.session if session is None else session
    normalized_ids = sorted({
        user_id
        for user_id in user_ids
        if isinstance(user_id, int) and not isinstance(user_id, bool)
    })
    if not normalized_ids:
        return []
    dialect_name = session.get_bind().dialect.name
    if dialect_name == 'sqlite':
        return normalized_ids
    if dialect_name != 'postgresql':
        raise RuntimeError(
            f'Account-erasure advisory fencing is unsupported on '
            f'{dialect_name}'
        )
    with session.no_autoflush:
        for user_id in normalized_ids:
            session.execute(
                text(
                    'SELECT pg_advisory_xact_lock('
                    ':namespace, :user_id)'
                ),
                {
                    'namespace': _USER_ERASURE_ADVISORY_LOCK_NAMESPACE,
                    'user_id': user_id,
                },
            )
    return normalized_ids


def _is_checkout_reconciliation_update(session, instance) -> bool:
    table = getattr(instance, '__table__', None)
    if (
        table is None
        or table.name != 'credit_checkout_intent'
        or instance in session.new
    ):
        return False
    changed_fields = {
        attribute.key
        for attribute in sa_inspect(instance).attrs
        if attribute.history.has_changes()
    }
    if instance.user_id is None:
        user_history = sa_inspect(instance).attrs.user_id.history
        is_erasure_detachment = bool(
            changed_fields == {'user_id'}
            and user_history.deleted
            and user_history.deleted[0] is not None
        )
        if not is_erasure_detachment and not changed_fields.issubset(
            _DELETED_OWNER_CHECKOUT_UPDATE_FIELDS
        ):
            raise ValueError('deleted accounts cannot receive new data')
        if is_erasure_detachment:
            return True
    return changed_fields.issubset(
        _DELETED_OWNER_CHECKOUT_UPDATE_FIELDS
    )


@event.listens_for(Session, 'before_flush')
def _reject_deleted_account_writes(session, _flush_context, _instances):
    """Keep in-flight owner writes from recreating data after account deletion."""
    candidate_ids = set()
    write_candidate_ids = set()
    for instance in (*session.new, *session.dirty, *session.deleted):
        instance_candidate_ids = set()
        if isinstance(instance, User) and instance.id is not None:
            instance_candidate_ids.add(instance.id)
        table = getattr(instance, '__table__', None)
        if table is not None:
            state = sa_inspect(instance)
            is_new = instance in session.new
            instance_candidate_ids.update(
                referenced_id
                for foreign_key in table.foreign_keys
                if foreign_key.column.table.name == 'user'
                and foreign_key.column.name == 'id'
                and (
                    is_new
                    or state.attrs[foreign_key.parent.key].history.has_changes()
                )
                for referenced_id in (getattr(instance, foreign_key.parent.key, None),)
                if referenced_id is not None
            )
        # Keep guarding legacy owner columns that may not declare an FK.
        instance_candidate_ids.update(
            referenced_id
            for referenced_id in (
                getattr(instance, 'user_id', None),
                getattr(instance, 'owner_id', None),
            )
            if referenced_id is not None
        )
        candidate_ids.update(instance_candidate_ids)

        # Deletion-only cleanup still participates in the owner fence, but it
        # cannot recreate account data and therefore remains allowed after the
        # owner has been tombstoned. A signed late payment is the only allowed
        # dirty-row exception for an already-existing minimal liability record.
        if (
            instance not in session.deleted
            and not _is_checkout_reconciliation_update(session, instance)
        ):
            write_candidate_ids.update(instance_candidate_ids)
    if not candidate_ids:
        return

    # Avoid autoflush while checking the sentinel user row.  The deletion
    # service sets this value in the same transaction that purges owner rows;
    # requests that started before the purge therefore fail before inserting
    # anything after the deletion commits.
    locked_users = lock_user_rows_for_update(candidate_ids, session=session)
    if any(
        user_id in write_candidate_ids
        and password_hash == _DELETED_ACCOUNT_PASSWORD_SENTINEL
        for user_id, password_hash in locked_users
    ):
        raise ValueError('deleted accounts cannot receive new data')

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    email_verified = db.Column(db.Boolean, nullable=False, default=True, server_default=sa.true())
    email_verified_at = db.Column(db.DateTime, nullable=True)
    terms_accepted_at = db.Column(db.DateTime, nullable=True)

    # Sprint E1: durable user type for adaptive routing (survives sessions)
    # Canonical values from UserTypeDetectionService:
    # STANDARD | SIDE_HUSTLER | CAREER_SWITCHER | IMPACT_FOUNDER |
    # FAILED_FOUNDER | LOCAL_SERVICE | DEEP_TECH
    user_type = db.Column(db.String(50), nullable=True)
    user_type_detected_at = db.Column(db.DateTime, nullable=True)
    user_type_confirmed = db.Column(db.Boolean, nullable=False, default=False)

    # Relationships
    assessments = db.relationship('Assessment', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<User {self.username}>'

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'email_verified': bool(self.email_verified),
            'is_operator': is_operator_user(self.id),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }

class Assessment(db.Model):
    __table_args__ = (
        db.UniqueConstraint(
            'user_id',
            'phase_id',
            name='uq_assessment_user_phase',
        ),
        db.Index('ix_assessment_user_id_id', 'user_id', 'id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    phase_id = db.Column(db.String(50), nullable=False)  # e.g., 'self_discovery', 'idea_discovery'
    phase_name = db.Column(db.String(100), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    is_completed = db.Column(db.Boolean, default=False)
    progress_percentage = db.Column(db.Float, default=0.0)
    
    # Store assessment data as JSON
    assessment_data = db.Column(db.Text)  # JSON string
    
    # Relationships
    responses = db.relationship('AssessmentResponse', backref='assessment', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Assessment {self.phase_name} for User {self.user_id}>'
    
    def get_assessment_data(self):
        if self.assessment_data:
            return json.loads(self.assessment_data)
        return {}
    
    def set_assessment_data(self, data):
        self.assessment_data = json.dumps(data)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'phase_id': self.phase_id,
            'phase_name': self.phase_name,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'is_completed': self.is_completed,
            'progress_percentage': self.progress_percentage,
            'assessment_data': self.get_assessment_data()
        }

class AssessmentResponse(db.Model):
    __table_args__ = (
        db.UniqueConstraint(
            'assessment_id',
            'question_id',
            name='uq_assessment_response_question',
        ),
        db.Index(
            'ix_assessment_response_assessment_updated_id',
            'assessment_id',
            'updated_at',
            'id',
        ),
        db.Index(
            'ix_assessment_response_assessment_created_id',
            'assessment_id',
            'created_at',
            'id',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey('assessment.id', ondelete='CASCADE'),
        nullable=False,
    )
    section_id = db.Column(db.String(100), nullable=False)  # e.g., 'core_motivation', 'life_impact'
    question_id = db.Column(db.String(100), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    response_type = db.Column(db.String(50), nullable=False)  # 'multiple_choice', 'text', 'scale', 'matrix'
    response_value = db.Column(db.Text)  # JSON string for complex responses
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Response {self.question_id} for Assessment {self.assessment_id}>'
    
    def get_response_value(self):
        if self.response_value:
            try:
                # Always attempt to parse as JSON for consistency
                return json.loads(self.response_value)
            except (json.JSONDecodeError, TypeError):
                # If it fails, return the raw string value
                return self.response_value
        return None
    
    def set_response_value(self, value):
        if value is None:
            self.response_value = None
        elif isinstance(value, (dict, list)):
            self.response_value = json.dumps(value)
        else:
            self.response_value = str(value)
    
    def to_dict(self):
        return {
            'id': self.id,
            'assessment_id': self.assessment_id,
            'section_id': self.section_id,
            'question_id': self.question_id,
            'question_text': self.question_text,
            'response_type': self.response_type,
            'response_value': self.get_response_value(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class EntrepreneurProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    
    # Self-Discovery Results
    entrepreneur_archetype = db.Column(db.String(100))
    core_motivation = db.Column(db.String(200))
    risk_tolerance = db.Column(db.Float)
    confidence_level = db.Column(db.Float)
    
    # Idea Discovery Results
    primary_opportunity = db.Column(db.Text)  # JSON
    opportunity_score = db.Column(db.Float)
    skills_assessment = db.Column(db.Text)  # JSON
    
    # Market Research Results
    market_analysis = db.Column(db.Text)  # JSON
    competitive_analysis = db.Column(db.Text)  # JSON
    target_customers = db.Column(db.Text)  # JSON
    
    # Business Planning Results
    business_model = db.Column(db.Text)  # JSON
    financial_projections = db.Column(db.Text)  # JSON
    go_to_market_strategy = db.Column(db.Text)  # JSON
    
    # Implementation & Testing Results
    product_concept_results = db.Column(db.Text)  # JSON
    business_development_plan = db.Column(db.Text)  # JSON
    prototype_testing_results = db.Column(db.Text)  # JSON
    
    # AI Analysis Results
    success_probability = db.Column(db.Float)
    ai_recommendations = db.Column(db.Text)  # JSON

    # Optional resume enrichment
    resume_data = db.Column(db.Text)  # JSON
    resume_analysis = db.Column(db.Text)  # JSON
    resume_uploaded_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('profile', uselist=False))

    @classmethod
    def get_or_create_for_user(cls, user_id):
        """Serialize the first profile insert on the user's stable parent row."""
        if not lock_user_rows_for_update({user_id}):
            raise ValueError('User not found')
        profile = cls.query.filter_by(user_id=user_id).first()
        if profile is None:
            profile = cls(user_id=user_id)
            db.session.add(profile)
        return profile
    
    def __repr__(self):
        return f'<EntrepreneurProfile for User {self.user_id}>'
    
    def get_json_field(self, field_name):
        field_value = getattr(self, field_name)
        if field_value:
            try:
                return json.loads(field_value)
            except json.JSONDecodeError:
                return {}
        return {}
    
    def set_json_field(self, field_name, value):
        if isinstance(value, (dict, list)):
            setattr(self, field_name, json.dumps(value))
        else:
            setattr(self, field_name, json.dumps({}))
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'entrepreneur_archetype': self.entrepreneur_archetype,
            'core_motivation': self.core_motivation,
            'risk_tolerance': self.risk_tolerance,
            'confidence_level': self.confidence_level,
            'primary_opportunity': self.get_json_field('primary_opportunity'),
            'opportunity_score': self.opportunity_score,
            'skills_assessment': self.get_json_field('skills_assessment'),
            'market_analysis': self.get_json_field('market_analysis'),
            'competitive_analysis': self.get_json_field('competitive_analysis'),
            'target_customers': self.get_json_field('target_customers'),
            'business_model': self.get_json_field('business_model'),
            'financial_projections': self.get_json_field('financial_projections'),
            'go_to_market_strategy': self.get_json_field('go_to_market_strategy'),
            'product_concept_results': self.get_json_field('product_concept_results'),
            'business_development_plan': self.get_json_field('business_development_plan'),
            'prototype_testing_results': self.get_json_field('prototype_testing_results'),
            'success_probability': self.success_probability,
            'ai_recommendations': self.get_json_field('ai_recommendations'),
            'resume_data': self.get_json_field('resume_data'),
            'resume_analysis': self.get_json_field('resume_analysis'),
            'resume_uploaded_at': self.resume_uploaded_at.isoformat() if self.resume_uploaded_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class UserSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    session_token = db.Column(db.String(255), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationship
    user = db.relationship('User', backref='sessions')
    
    def __repr__(self):
        return f'<UserSession {self.session_token} for User {self.user_id}>'
    
    def is_expired(self):
        return datetime.utcnow() > self.expires_at
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'session_token': self.session_token,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'is_active': self.is_active,
            'is_expired': self.is_expired()
        }
