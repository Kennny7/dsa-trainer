"""Settings, provider toggles, API key management, and Redis cache invalidation endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_database_session
from app.core.redis_cache import shared_redis_cache
from app.core.runtime_settings import shared_runtime_settings
from app.schemas.api_schemas import UpdateSettingsRequest

settings_router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])

PROVIDER_TOGGLE_FIELDS = frozenset(
    {
        "enable_huggingface_provider",
        "huggingface_primary_dataset",
        "huggingface_fallback_dataset",
        "enable_codeforces_provider",
        "codeforces_api_base_url",
        "enable_atcoder_provider",
        "atcoder_kenkoooo_base_url",
        "enable_leetcode_session_provider",
        "enable_custom_problem_api",
        "custom_problem_api_url",
    }
)


@settings_router.get("")
async def get_public_settings() -> dict[str, Any]:
    """Return runtime settings with sensitive API keys masked."""

    return shared_runtime_settings.current.to_public_view()


@settings_router.put("")
async def update_runtime_settings(
    request: UpdateSettingsRequest,
    database_session: AsyncSession = Depends(get_database_session),
) -> dict[str, Any]:
    """Persist UI settings changes, update active providers, and clear stale cache when needed."""

    partial_updates = request.model_dump(exclude_none=True)
    updated_config = await shared_runtime_settings.persist_updates(
        database_session, partial_updates
    )
    if any(field_name in PROVIDER_TOGGLE_FIELDS for field_name in partial_updates):
        await shared_redis_cache.delete_by_prefix("dsa_trainer:problems:")
    return updated_config.to_public_view()


@settings_router.post("/cache/clear")
async def clear_problem_cache() -> dict[str, object]:
    """Purge cached external problem payloads from Redis."""

    deleted_keys = await shared_redis_cache.delete_by_prefix("dsa_trainer:problems:")
    return {"cleared": True, "deleted_keys": deleted_keys}
