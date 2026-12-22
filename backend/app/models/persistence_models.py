"""PostgreSQL 17 SQLAlchemy 2.0 ORM models for DSA Trainer."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import PersistenceBase


def current_utc_timestamp() -> datetime:
    """Return timezone-aware UTC timestamp."""

    return datetime.now(tz=UTC)


class UserProfileRecord(PersistenceBase):
    """Stores the learner's profile, preferences, and onboarding completion status."""

    __tablename__ = "user_profiles"

    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    display_name: Mapped[str] = mapped_column(String(120), default="Interview Candidate")
    skill_level: Mapped[str] = mapped_column(String(32), default="intermediate")
    target_role_track: Mapped[str] = mapped_column(String(64), default="core_algorithms")
    daily_target_problems: Mapped[int] = mapped_column(Integer, default=2)
    preferred_theme: Mapped[str] = mapped_column(String(16), default="dark")
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_utc_timestamp
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_utc_timestamp,
        onupdate=current_utc_timestamp,
    )

    onboarding_goals: Mapped[list[OnboardingGoalRecord]] = relationship(
        back_populates="user_profile", cascade="all, delete-orphan"
    )
    code_snapshots: Mapped[list[CodeSnapshotRecord]] = relationship(
        back_populates="user_profile", cascade="all, delete-orphan"
    )
    submissions: Mapped[list[SubmissionRecord]] = relationship(
        back_populates="user_profile", cascade="all, delete-orphan"
    )
    spaced_repetition_entries: Mapped[list[SpacedRepetitionScheduleRecord]] = relationship(
        back_populates="user_profile", cascade="all, delete-orphan"
    )


class OnboardingGoalRecord(PersistenceBase):
    """Persists selected topic focus areas and diagnostic targets for a user profile."""

    __tablename__ = "onboarding_goals"

    goal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.profile_id", ondelete="CASCADE")
    )
    topic_focus_list: Mapped[list[str]] = mapped_column(JSON, default=list)
    preset_label: Mapped[str] = mapped_column(
        String(120), default="Core Algorithms & Data Structures"
    )
    diagnostic_notes: Mapped[str] = mapped_column(Text, default="")
    target_interview_weeks: Mapped[int] = mapped_column(Integer, default=8)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_utc_timestamp
    )

    user_profile: Mapped[UserProfileRecord] = relationship(back_populates="onboarding_goals")


class CodeSnapshotRecord(PersistenceBase):
    """Saves working editor drafts per user and problem."""

    __tablename__ = "code_snapshots"
    __table_args__ = (
        UniqueConstraint("profile_id", "problem_identifier", name="uq_snapshot_profile_problem"),
    )

    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.profile_id", ondelete="CASCADE")
    )
    problem_identifier: Mapped[str] = mapped_column(String(200), index=True)
    provider_name: Mapped[str] = mapped_column(String(64), default="huggingface")
    source_code: Mapped[str] = mapped_column(Text, default="")
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_utc_timestamp,
        onupdate=current_utc_timestamp,
    )

    user_profile: Mapped[UserProfileRecord] = relationship(back_populates="code_snapshots")


class SubmissionRecord(PersistenceBase):
    """Stores every submitted Python solution along with AST analysis and verdict."""

    __tablename__ = "submissions"

    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.profile_id", ondelete="CASCADE")
    )
    problem_identifier: Mapped[str] = mapped_column(String(200), index=True)
    provider_name: Mapped[str] = mapped_column(String(64), default="huggingface")
    problem_title: Mapped[str] = mapped_column(String(256), default="")
    topic_category: Mapped[str] = mapped_column(String(120), default="Arrays & Hashing")
    difficulty_label: Mapped[str] = mapped_column(String(32), default="Medium")
    source_code: Mapped[str] = mapped_column(Text)
    passed_all_tests: Mapped[bool] = mapped_column(Boolean, default=False)
    passed_test_count: Mapped[int] = mapped_column(Integer, default=0)
    total_test_count: Mapped[int] = mapped_column(Integer, default=0)
    detected_paradigm: Mapped[str] = mapped_column(String(64), default="Procedural")
    typing_style_score: Mapped[int] = mapped_column(Integer, default=0)
    estimated_time_complexity: Mapped[str] = mapped_column(String(64), default="O(n)")
    estimated_space_complexity: Mapped[str] = mapped_column(String(64), default="O(1)")
    ast_analysis_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_utc_timestamp
    )

    user_profile: Mapped[UserProfileRecord] = relationship(back_populates="submissions")
    execution_metric: Mapped[ExecutionMetricRecord | None] = relationship(
        back_populates="submission", uselist=False, cascade="all, delete-orphan"
    )


class ExecutionMetricRecord(PersistenceBase):
    """Stores empirical runtime and memory metrics captured by the sandbox runner."""

    __tablename__ = "execution_metrics"

    metric_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("submissions.submission_id", ondelete="CASCADE"),
        unique=True,
    )
    sandbox_backend: Mapped[str] = mapped_column(String(64), default="docker_exec")
    elapsed_milliseconds: Mapped[float] = mapped_column(Float, default=0.0)
    peak_memory_kilobytes: Mapped[int] = mapped_column(Integer, default=0)
    stdout_byte_count: Mapped[int] = mapped_column(Integer, default=0)
    timed_out: Mapped[bool] = mapped_column(Boolean, default=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_utc_timestamp
    )

    submission: Mapped[SubmissionRecord] = relationship(back_populates="execution_metric")


class SpacedRepetitionScheduleRecord(PersistenceBase):
    """SM-2 spaced-repetition review state per user and problem."""

    __tablename__ = "spaced_repetition_schedules"
    __table_args__ = (
        UniqueConstraint("profile_id", "problem_identifier", name="uq_sr_profile_problem"),
    )

    schedule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.profile_id", ondelete="CASCADE")
    )
    problem_identifier: Mapped[str] = mapped_column(String(200), index=True)
    problem_title: Mapped[str] = mapped_column(String(256), default="")
    topic_category: Mapped[str] = mapped_column(String(120), default="Arrays & Hashing")
    difficulty_label: Mapped[str] = mapped_column(String(32), default="Medium")
    repetition_count: Mapped[int] = mapped_column(Integer, default=0)
    interval_days: Mapped[int] = mapped_column(Integer, default=1)
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5)
    last_quality_score: Mapped[int] = mapped_column(Integer, default=0)
    solved_at_least_once: Mapped[bool] = mapped_column(Boolean, default=False)
    next_review_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_utc_timestamp
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_utc_timestamp,
        onupdate=current_utc_timestamp,
    )

    user_profile: Mapped[UserProfileRecord] = relationship(
        back_populates="spaced_repetition_entries"
    )


class MentorConversationMessageRecord(PersistenceBase):
    """Persists Socratic AI Interview Mentor turns per problem."""

    __tablename__ = "mentor_conversation_messages"

    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.profile_id", ondelete="CASCADE")
    )
    problem_identifier: Mapped[str] = mapped_column(String(200), index=True)
    sender_role: Mapped[str] = mapped_column(String(24))
    hint_stage: Mapped[int] = mapped_column(Integer, default=1)
    provider_used: Mapped[str] = mapped_column(String(64), default="openai_compatible")
    model_used: Mapped[str] = mapped_column(String(200), default="")
    message_content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=current_utc_timestamp
    )


class AppSettingRecord(PersistenceBase):
    """Stores UI-managed provider toggles, non-secret preferences, and model endpoint settings."""

    __tablename__ = "app_settings"

    setting_key: Mapped[str] = mapped_column(String(120), primary_key=True)
    setting_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=current_utc_timestamp,
        onupdate=current_utc_timestamp,
    )
