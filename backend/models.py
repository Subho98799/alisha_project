"""SQLAlchemy ORM models aligned with PRD Section 10 Data Model."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """Platform user: Student or Teacher (extends Student entity in PRD Section 10)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="student")  # 'student' | 'teacher'
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    assessments: Mapped[list["Assessment"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    progress_records: Mapped[list["Progress"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    resource_completions: Mapped[list["ResourceCompletion"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class Subject(Base):
    """Academic subject (MVP targets Mathematics - Foundational Algebra)."""

    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    topics: Mapped[list["Topic"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan", order_by="Topic.sequence_order"
    )


class Topic(Base):
    """Ordered topic within a subject."""

    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_foundational: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subject: Mapped["Subject"] = relationship(back_populates="topics")
    outcomes: Mapped[list["LearningOutcome"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan", order_by="LearningOutcome.sequence_order"
    )


class LearningOutcome(Base):
    """Concept-level learning outcome mapped to questions, resources, and student progress."""

    __tablename__ = "learning_outcomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    prerequisite_outcome_id: Mapped[int | None] = mapped_column(
        ForeignKey("learning_outcomes.id", ondelete="SET NULL"), nullable=True
    )
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    topic: Mapped["Topic"] = relationship(back_populates="outcomes")
    questions: Mapped[list["Question"]] = relationship(back_populates="outcome", cascade="all, delete-orphan")
    resources: Mapped[list["Resource"]] = relationship(back_populates="outcome", cascade="all, delete-orphan")


class Question(Base):
    """Diagnostic or follow-up question mapped to a specific learning outcome (FR-02)."""

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    outcome_id: Mapped[int] = mapped_column(
        ForeignKey("learning_outcomes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[str] = mapped_column(Text, nullable=False)  # JSON list of option strings
    correct_option: Mapped[str] = mapped_column(String(255), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False, default="foundational")
    is_follow_up: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    outcome: Mapped["LearningOutcome"] = relationship(back_populates="questions")
    reviews: Mapped[list["MappingReview"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="MappingReview.created_at.desc()"
    )


class Assessment(Base):
    """Assessment attempt by a student (diagnostic or follow-up)."""

    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id", ondelete="SET NULL"), nullable=True)
    assessment_type: Mapped[str] = mapped_column(String(32), nullable=False, default="diagnostic")
    score_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    student: Mapped["User"] = relationship(back_populates="assessments")
    responses: Mapped[list["StudentResponse"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class StudentResponse(Base):
    """Individual question response within an assessment."""

    __tablename__ = "student_responses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    selected_option: Mapped[str] = mapped_column(String(255), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    assessment: Mapped["Assessment"] = relationship(back_populates="responses")
    question: Mapped["Question"] = relationship()


class Resource(Base):
    """Learning resource linked to a learning outcome with teacher review status."""

    __tablename__ = "resources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    outcome_id: Mapped[int] = mapped_column(
        ForeignKey("learning_outcomes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)  # video | article | tutorial | notes
    resource_link: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    difficulty_level: Mapped[str] = mapped_column(String(32), nullable=False, default="Beginner")
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )  # approved | pending | rejected
    teacher_feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")

    outcome: Mapped["LearningOutcome"] = relationship(back_populates="resources")


class ResourceCompletion(Base):
    """Tracks which resources a student has completed (PRD 5.4 / 5.5)."""

    __tablename__ = "resource_completions"
    __table_args__ = (UniqueConstraint("student_id", "resource_id", name="uq_student_resource_completion"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("resources.id", ondelete="CASCADE"), nullable=False, index=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    student: Mapped["User"] = relationship(back_populates="resource_completions")
    resource: Mapped["Resource"] = relationship()


class Progress(Base):
    """Student mastery progress per learning outcome (PRD Section 10)."""

    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("student_id", "outcome_id", name="uq_student_outcome_progress"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    outcome_id: Mapped[int] = mapped_column(
        ForeignKey("learning_outcomes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mastery_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_understood"
    )  # strong | needs_improvement | not_understood
    accuracy_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    attempts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    student: Mapped["User"] = relationship(back_populates="progress_records")
    outcome: Mapped["LearningOutcome"] = relationship()


class MappingReview(Base):
    """Teacher review feedback on question-to-outcome mappings (PRD 5.6 / FR-08)."""

    __tablename__ = "mapping_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="approved")  # approved | flagged
    feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_outcome_id: Mapped[int | None] = mapped_column(
        ForeignKey("learning_outcomes.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    question: Mapped["Question"] = relationship(back_populates="reviews")
    teacher: Mapped["User"] = relationship()
