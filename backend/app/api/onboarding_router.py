"""Onboarding wizard, learner profile, and roadmap spaced-repetition endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_database_session
from app.models.persistence_models import (
    OnboardingGoalRecord,
    SpacedRepetitionScheduleRecord,
    SubmissionRecord,
    UserProfileRecord,
)
from app.schemas.api_schemas import (
    ALL_DSA_TOPICS,
    OnboardingPreset,
    OnboardingRequest,
    ProgressSummaryResponse,
    RoadmapTopicProgress,
    SkillLevel,
    SpacedRepetitionItem,
    ThemePreference,
    UserProfileResponse,
)
from app.services.spaced_repetition import (
    DEFAULT_ONBOARDING_PRESETS,
    get_topic_priority_weight,
    normalize_study_track_id,
)

onboarding_router = APIRouter(prefix="/api/v1", tags=["Onboarding & Progress"])


async def fetch_or_create_primary_profile(
    database_session: AsyncSession,
) -> UserProfileRecord:
    """Return the active desktop learner profile or create one on first launch."""

    statement = select(UserProfileRecord).order_by(UserProfileRecord.created_at.asc()).limit(1)
    result = await database_session.execute(statement)
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = UserProfileRecord(
            display_name="Interview Candidate",
            skill_level="intermediate",
            target_role_track="core_algorithms",
            daily_target_problems=2,
            preferred_theme="dark",
            onboarding_completed=False,
        )
        database_session.add(profile)
        await database_session.flush()
        database_session.add(
            OnboardingGoalRecord(
                profile_id=profile.profile_id,
                topic_focus_list=list(ALL_DSA_TOPICS),
                preset_label="Core Algorithms & Data Structures",
                target_interview_weeks=8,
            )
        )
        await database_session.commit()
        await database_session.refresh(profile)
    return profile


def _default_offline_profile() -> UserProfileResponse:
    """Return a clean non-persisted profile view when PostgreSQL is temporarily unavailable."""

    return UserProfileResponse(
        profile_id="00000000-0000-0000-0000-000000000000",
        display_name="Interview Candidate",
        skill_level="intermediate",
        target_role_track="core_algorithms",
        daily_target_problems=2,
        target_interview_weeks=8,
        topic_focus_list=list(ALL_DSA_TOPICS),
        preset_label="Core Algorithms & Data Structures",
        preferred_theme="dark",
        onboarding_completed=False,
        database_connected=False,
    )


@onboarding_router.get("/onboarding/presets", response_model=list[OnboardingPreset])
async def list_onboarding_presets() -> list[OnboardingPreset]:
    """Return one-click onboarding presets tailored to top engineering interview tracks."""

    return list(DEFAULT_ONBOARDING_PRESETS)


@onboarding_router.get("/profile", response_model=UserProfileResponse)
async def get_learner_profile(
    database_session: AsyncSession = Depends(get_database_session),
) -> UserProfileResponse:
    """Retrieve the current learner profile and latest onboarding goal."""

    try:
        profile = await fetch_or_create_primary_profile(database_session)
        goal_statement = (
            select(OnboardingGoalRecord)
            .where(OnboardingGoalRecord.profile_id == profile.profile_id)
            .order_by(desc(OnboardingGoalRecord.created_at))
            .limit(1)
        )
        goal_result = await database_session.execute(goal_statement)
        latest_goal = goal_result.scalar_one_or_none()
        return UserProfileResponse(
            profile_id=str(profile.profile_id),
            display_name=profile.display_name,
            skill_level=cast(SkillLevel, profile.skill_level),
            target_role_track=normalize_study_track_id(profile.target_role_track),
            daily_target_problems=profile.daily_target_problems,
            target_interview_weeks=latest_goal.target_interview_weeks if latest_goal else 8,
            topic_focus_list=latest_goal.topic_focus_list if latest_goal else list(ALL_DSA_TOPICS),
            preset_label=(
                latest_goal.preset_label
                if latest_goal
                else "Core Algorithms & Data Structures"
            ),
            preferred_theme=cast(ThemePreference, profile.preferred_theme),
            onboarding_completed=profile.onboarding_completed,
            database_connected=True,
        )
    except Exception:
        return _default_offline_profile()


@onboarding_router.post("/onboarding/complete", response_model=UserProfileResponse)
async def complete_onboarding_wizard(
    request: OnboardingRequest,
    database_session: AsyncSession = Depends(get_database_session),
) -> UserProfileResponse:
    """Persist onboarding goals, role track, skill level, and selected topics to PostgreSQL."""

    chosen_topics = request.topic_focus_list or list(ALL_DSA_TOPICS)
    try:
        profile = await fetch_or_create_primary_profile(database_session)
        profile.display_name = request.display_name
        profile.skill_level = request.skill_level
        profile.target_role_track = request.target_role_track
        profile.daily_target_problems = request.daily_target_problems
        profile.preferred_theme = request.preferred_theme
        profile.onboarding_completed = True

        database_session.add(
            OnboardingGoalRecord(
                profile_id=profile.profile_id,
                topic_focus_list=chosen_topics,
                preset_label=request.preset_label,
                diagnostic_notes=request.diagnostic_notes,
                target_interview_weeks=request.target_interview_weeks,
            )
        )
        await database_session.commit()
        return UserProfileResponse(
            profile_id=str(profile.profile_id),
            display_name=profile.display_name,
            skill_level=request.skill_level,
            target_role_track=request.target_role_track,
            daily_target_problems=request.daily_target_problems,
            target_interview_weeks=request.target_interview_weeks,
            topic_focus_list=chosen_topics,
            preset_label=request.preset_label,
            preferred_theme=request.preferred_theme,
            onboarding_completed=True,
            database_connected=True,
        )
    except Exception:
        return UserProfileResponse(
            profile_id="00000000-0000-0000-0000-000000000000",
            display_name=request.display_name,
            skill_level=request.skill_level,
            target_role_track=request.target_role_track,
            daily_target_problems=request.daily_target_problems,
            target_interview_weeks=request.target_interview_weeks,
            topic_focus_list=chosen_topics,
            preset_label=request.preset_label,
            preferred_theme=request.preferred_theme,
            onboarding_completed=True,
            database_connected=False,
        )


@onboarding_router.get("/progress", response_model=ProgressSummaryResponse)
async def get_progress_summary(
    database_session: AsyncSession = Depends(get_database_session),
) -> ProgressSummaryResponse:
    """Return topic mastery roadmap metrics and SM-2 spaced-repetition review queue."""

    now_utc = datetime.now(tz=UTC)
    try:
        profile = await fetch_or_create_primary_profile(database_session)
        role_track = normalize_study_track_id(profile.target_role_track)

        sr_statement = (
            select(SpacedRepetitionScheduleRecord)
            .where(SpacedRepetitionScheduleRecord.profile_id == profile.profile_id)
            .order_by(SpacedRepetitionScheduleRecord.next_review_at.asc())
        )
        sr_rows = list((await database_session.execute(sr_statement)).scalars().all())

        total_submissions = int(
            (
                await database_session.execute(
                    select(func.count(SubmissionRecord.submission_id)).where(
                        SubmissionRecord.profile_id == profile.profile_id
                    )
                )
            ).scalar_one()
        )
        avg_typing_raw: object = (
            await database_session.execute(
                select(func.avg(SubmissionRecord.typing_style_score)).where(
                    SubmissionRecord.profile_id == profile.profile_id
                )
            )
        ).scalar_one()
        average_typing_score = (
            round(float(avg_typing_raw))
            if isinstance(avg_typing_raw, (int, float))
            else 0
        )

        topic_solved_counts: dict[str, int] = {topic_name: 0 for topic_name in ALL_DSA_TOPICS}
        topic_attempted_counts: dict[str, int] = {topic_name: 0 for topic_name in ALL_DSA_TOPICS}
        topic_due_counts: dict[str, int] = {topic_name: 0 for topic_name in ALL_DSA_TOPICS}
        review_queue: list[SpacedRepetitionItem] = []

        for schedule in sr_rows:
            topic_key = (
                schedule.topic_category
                if schedule.topic_category in topic_attempted_counts
                else ALL_DSA_TOPICS[0]
            )
            topic_attempted_counts[topic_key] += 1
            if schedule.solved_at_least_once:
                topic_solved_counts[topic_key] += 1
            is_due = schedule.next_review_at <= now_utc
            if is_due:
                topic_due_counts[topic_key] += 1
            review_queue.append(
                SpacedRepetitionItem(
                    problem_identifier=schedule.problem_identifier,
                    problem_title=schedule.problem_title,
                    topic_category=schedule.topic_category,
                    difficulty_label=schedule.difficulty_label,
                    interval_days=schedule.interval_days,
                    repetition_count=schedule.repetition_count,
                    ease_factor=schedule.ease_factor,
                    next_review_at=schedule.next_review_at,
                    is_due_now=is_due,
                )
            )

        topic_progress_list: list[RoadmapTopicProgress] = []
        for topic_name in ALL_DSA_TOPICS:
            solved_count = topic_solved_counts[topic_name]
            attempted_count = topic_attempted_counts[topic_name]
            target_for_mastery = 5
            mastery_percentage = min(100, round((solved_count / target_for_mastery) * 100))
            topic_progress_list.append(
                RoadmapTopicProgress(
                    topic_name=topic_name,
                    solved_count=solved_count,
                    due_review_count=topic_due_counts[topic_name],
                    attempted_count=attempted_count,
                    priority_weight=get_topic_priority_weight(role_track, topic_name),
                    mastery_percentage=mastery_percentage,
                )
            )

        topic_progress_list.sort(key=lambda item: item.priority_weight, reverse=True)
        return ProgressSummaryResponse(
            total_solved=sum(topic_solved_counts.values()),
            total_submissions=total_submissions,
            average_typing_score=average_typing_score,
            due_reviews_count=sum(1 for item in review_queue if item.is_due_now),
            topics=topic_progress_list,
            review_queue=review_queue[:25],
        )
    except Exception:
        return ProgressSummaryResponse(
            total_solved=0,
            total_submissions=0,
            average_typing_score=0,
            due_reviews_count=0,
            topics=[
                RoadmapTopicProgress(
                    topic_name=topic_name,
                    solved_count=0,
                    due_review_count=0,
                    attempted_count=0,
                    priority_weight=get_topic_priority_weight("core_algorithms", topic_name),
                    mastery_percentage=0,
                )
                for topic_name in ALL_DSA_TOPICS
            ],
            review_queue=[],
        )
