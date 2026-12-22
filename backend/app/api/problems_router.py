"""Problem streaming explorer, detail loading, and code snapshot endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.onboarding_router import fetch_or_create_primary_profile
from app.core.database import get_database_session
from app.core.redis_cache import shared_redis_cache
from app.core.runtime_settings import shared_runtime_settings
from app.models.persistence_models import (
    CodeSnapshotRecord,
    SpacedRepetitionScheduleRecord,
)
from app.schemas.api_schemas import (
    ProblemDetail,
    ProblemListResponse,
    RoleTrackId,
    SaveSnapshotRequest,
)
from app.services.problem_service import (
    fetch_problem_detail_with_cache,
    list_problems_with_cache,
)
from app.services.spaced_repetition import normalize_study_track_id

problems_router = APIRouter(prefix="/api/v1/problems", tags=["Problems"])


@problems_router.get("", response_model=ProblemListResponse)
async def list_problems(
    provider: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    database_session: AsyncSession = Depends(get_database_session),
) -> ProblemListResponse:
    """Stream filtered problems from enabled external APIs cached in Redis."""

    role_track: RoleTrackId = "core_algorithms"
    solved_identifiers: set[str] = set()
    bookmarked_identifiers: set[str] = set()
    due_identifiers: set[str] = set()
    now_utc = datetime.now(tz=UTC)

    try:
        profile = await fetch_or_create_primary_profile(database_session)
        role_track = normalize_study_track_id(profile.target_role_track)

        snapshot_rows = (
            await database_session.execute(
                select(CodeSnapshotRecord).where(
                    CodeSnapshotRecord.profile_id == profile.profile_id,
                    CodeSnapshotRecord.is_bookmarked.is_(True),
                )
            )
        ).scalars().all()
        bookmarked_identifiers = {row.problem_identifier for row in snapshot_rows}

        sr_rows = (
            await database_session.execute(
                select(SpacedRepetitionScheduleRecord).where(
                    SpacedRepetitionScheduleRecord.profile_id == profile.profile_id
                )
            )
        ).scalars().all()
        solved_identifiers = {
            row.problem_identifier for row in sr_rows if row.solved_at_least_once
        }
        due_identifiers = {
            row.problem_identifier for row in sr_rows if row.next_review_at <= now_utc
        }
    except Exception:
        pass

    listing = await list_problems_with_cache(
        runtime_config=shared_runtime_settings.current,
        redis_cache=shared_redis_cache,
        role_track=role_track,
        provider_filter=provider or None,
        topic_filter=topic or None,
        difficulty_filter=difficulty or None,
        search_query=search or None,
        limit=limit,
        offset=offset,
    )
    for summary in listing.problems:
        summary.is_solved = summary.problem_identifier in solved_identifiers
        summary.is_bookmarked = summary.problem_identifier in bookmarked_identifiers
        summary.due_for_review = summary.problem_identifier in due_identifiers
    return listing


@problems_router.get("/detail", response_model=ProblemDetail)
async def get_problem_detail(
    provider_name: str = Query(...),
    external_id: str = Query(...),
    database_session: AsyncSession = Depends(get_database_session),
) -> ProblemDetail:
    """Fetch full statement, starter code, examples, and test suite for a problem."""

    role_track: RoleTrackId = "core_algorithms"
    saved_snapshot_code: str | None = None
    is_bookmarked = False

    try:
        profile = await fetch_or_create_primary_profile(database_session)
        role_track = normalize_study_track_id(profile.target_role_track)
    except Exception:
        profile = None

    detail = await fetch_problem_detail_with_cache(
        provider_name=provider_name,
        external_id=external_id,
        runtime_config=shared_runtime_settings.current,
        redis_cache=shared_redis_cache,
        role_track=role_track,
    )
    if detail is None:
        raise HTTPException(
            status_code=404,
            detail=f"Problem '{external_id}' could not be retrieved from provider '{provider_name}'.",
        )

    if profile is not None:
        try:
            snapshot_stmt = select(CodeSnapshotRecord).where(
                CodeSnapshotRecord.profile_id == profile.profile_id,
                CodeSnapshotRecord.problem_identifier == detail.problem_identifier,
            )
            snapshot = (await database_session.execute(snapshot_stmt)).scalar_one_or_none()
            if snapshot is not None:
                saved_snapshot_code = snapshot.source_code
                is_bookmarked = snapshot.is_bookmarked
        except Exception:
            pass

    detail.saved_code_snapshot = saved_snapshot_code
    detail.is_bookmarked = is_bookmarked
    return detail


@problems_router.put("/{problem_identifier:path}/snapshot")
async def save_code_snapshot(
    problem_identifier: str,
    request: SaveSnapshotRequest,
    database_session: AsyncSession = Depends(get_database_session),
) -> dict[str, object]:
    """Persist an editor code snapshot and optional bookmark flag in PostgreSQL."""

    try:
        profile = await fetch_or_create_primary_profile(database_session)
        statement = select(CodeSnapshotRecord).where(
            CodeSnapshotRecord.profile_id == profile.profile_id,
            CodeSnapshotRecord.problem_identifier == problem_identifier,
        )
        snapshot = (await database_session.execute(statement)).scalar_one_or_none()
        if snapshot is None:
            snapshot = CodeSnapshotRecord(
                profile_id=profile.profile_id,
                problem_identifier=problem_identifier,
                provider_name=request.provider_name,
                source_code=request.source_code,
                is_bookmarked=bool(request.is_bookmarked) if request.is_bookmarked is not None else False,
            )
            database_session.add(snapshot)
        else:
            snapshot.source_code = request.source_code
            snapshot.provider_name = request.provider_name
            if request.is_bookmarked is not None:
                snapshot.is_bookmarked = request.is_bookmarked
        await database_session.commit()
        return {
            "saved": True,
            "problem_identifier": problem_identifier,
            "is_bookmarked": snapshot.is_bookmarked,
        }
    except Exception as persistence_error:
        await database_session.rollback()
        return {
            "saved": False,
            "problem_identifier": problem_identifier,
            "detail": f"Snapshot not persisted (PostgreSQL unavailable): {persistence_error}",
        }
