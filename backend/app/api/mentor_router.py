"""Socratic AI Interview Mentor chat, history, presets, and connectivity probe endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.onboarding_router import fetch_or_create_primary_profile
from app.core.configuration import SelfHostedModelPreset
from app.core.database import get_database_session
from app.core.runtime_settings import shared_runtime_settings
from app.models.persistence_models import MentorConversationMessageRecord
from app.schemas.api_schemas import (
    MentorChatMessage,
    MentorChatRequest,
    MentorChatResponse,
    MentorProbeRequest,
    MentorProbeResponse,
)
from app.services.ai_mentor import generate_mentor_reply, probe_mentor_endpoint

mentor_router = APIRouter(prefix="/api/v1/mentor", tags=["AI Interview Mentor"])


@mentor_router.get("/presets", response_model=list[SelfHostedModelPreset])
async def list_self_hosted_model_presets() -> list[SelfHostedModelPreset]:
    """Return configured OpenAI-compatible self-hosted model presets with pros/cons metadata."""

    return [
        SelfHostedModelPreset.model_validate(entry)
        for entry in shared_runtime_settings.current.self_hosted_presets
    ]


@mentor_router.post("/probe", response_model=MentorProbeResponse)
async def probe_llm_endpoint(
    request: MentorProbeRequest,
) -> MentorProbeResponse:
    """Test reachability and discover available models on a self-hosted or cloud LLM server."""

    return await probe_mentor_endpoint(request, shared_runtime_settings.current)


@mentor_router.get("/history/{problem_identifier:path}", response_model=list[MentorChatMessage])
async def get_mentor_conversation_history(
    problem_identifier: str,
    database_session: AsyncSession = Depends(get_database_session),
) -> list[MentorChatMessage]:
    """Load persisted Socratic mentoring messages for a specific problem."""

    try:
        profile = await fetch_or_create_primary_profile(database_session)
        statement = (
            select(MentorConversationMessageRecord)
            .where(
                MentorConversationMessageRecord.profile_id == profile.profile_id,
                MentorConversationMessageRecord.problem_identifier == problem_identifier,
            )
            .order_by(asc(MentorConversationMessageRecord.created_at))
            .limit(50)
        )
        records = (await database_session.execute(statement)).scalars().all()
        return [
            MentorChatMessage(
                message_id=str(record.message_id),
                sender_role="user" if record.sender_role == "user" else "assistant",
                hint_stage=record.hint_stage,
                provider_used=record.provider_used,
                model_used=record.model_used,
                message_content=record.message_content,
                created_at=record.created_at,
            )
            for record in records
        ]
    except Exception:
        return []


@mentor_router.post("/chat", response_model=MentorChatResponse)
async def send_mentor_chat_turn(
    request: MentorChatRequest,
    database_session: AsyncSession = Depends(get_database_session),
) -> MentorChatResponse:
    """Send a turn to the Socratic AI Interview Mentor and persist history in PostgreSQL."""

    response = await generate_mentor_reply(request, shared_runtime_settings.current)

    try:
        profile = await fetch_or_create_primary_profile(database_session)
        database_session.add(
            MentorConversationMessageRecord(
                profile_id=profile.profile_id,
                problem_identifier=request.problem_identifier,
                sender_role="user",
                hint_stage=request.requested_hint_stage,
                provider_used=response.message.provider_used,
                model_used=response.message.model_used,
                message_content=request.user_message,
            )
        )
        assistant_record = MentorConversationMessageRecord(
            profile_id=profile.profile_id,
            problem_identifier=request.problem_identifier,
            sender_role="assistant",
            hint_stage=response.active_hint_stage,
            provider_used=response.message.provider_used,
            model_used=response.message.model_used,
            message_content=response.message.message_content,
        )
        database_session.add(assistant_record)
        await database_session.commit()
        response.message.message_id = str(assistant_record.message_id)
    except Exception:
        await database_session.rollback()

    return response
