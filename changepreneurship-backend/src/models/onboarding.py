"""
OnboardingSnapshot model — S3 Canonical Onboarding
====================================================
Persists the initial venture orientation snapshot created during onboarding.

CEO doc Section 3.1: "The first user experience must create real clarity and
one concrete next action."

Rules:
  - One canonical record per user (upserted on re-onboarding).
  - localStorage may cache UX state only; this record is the truth.
  - VentureState recomputes after onboarding is completed.
  - A user with no onboarding snapshot is treated as pre-onboarding.
"""
from datetime import datetime

from src.models.assessment import db


class OnboardingSnapshot(db.Model):
    """
    Canonical first-session orientation snapshot.
    Stores founder context, venture stage, problem, target user,
    constraints, biggest risk, recommended starting phase, and first action.
    """
    __tablename__ = 'onboarding_snapshot'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        unique=True,  # one canonical record per user
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey('venture_record.id', ondelete='SET NULL'),
        nullable=True,
    )

    # Founder-provided starting context
    starting_point = db.Column(db.String(50), nullable=True)    # vague_idea | clear_idea | side_hustle | ...
    problem_statement = db.Column(db.Text, nullable=True)
    target_user = db.Column(db.Text, nullable=True)
    existing_evidence = db.Column(db.Text, nullable=True)
    runway_months = db.Column(db.Text, nullable=True)           # raw text answer
    time_per_week = db.Column(db.Text, nullable=True)           # raw text answer

    # Computed at intake time
    venture_stage = db.Column(db.String(50), nullable=True)     # Rough Idea Stage | Concept Validation Stage | ...
    biggest_risk = db.Column(db.Text, nullable=True)
    recommended_starting_phase = db.Column(db.Integer, nullable=True)  # 1-7
    first_next_action = db.Column(db.Text, nullable=True)
    do_not_do_yet = db.Column(db.JSON, nullable=False, default=list)    # list[str]
    all_risks = db.Column(db.JSON, nullable=False, default=list)        # list[str]

    # Full raw intake payload (for audit + re-computation)
    raw_intake = db.Column(db.JSON, nullable=False, default=dict)

    # Status
    completed = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'starting_point': self.starting_point,
            'problem_statement': self.problem_statement,
            'target_user': self.target_user,
            'existing_evidence': self.existing_evidence,
            'runway_months': self.runway_months,
            'time_per_week': self.time_per_week,
            'venture_stage': self.venture_stage,
            'biggest_risk': self.biggest_risk,
            'recommended_starting_phase': self.recommended_starting_phase,
            'first_next_action': self.first_next_action,
            'do_not_do_yet': self.do_not_do_yet or [],
            'all_risks': self.all_risks or [],
            'completed': self.completed,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<OnboardingSnapshot user={self.user_id} stage={self.venture_stage} completed={self.completed}>'
