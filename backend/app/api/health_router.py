"""Health and dependency readiness endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter

from app.core.database import check_database_connectivity
from app.core.redis_cache import shared_redis_cache
from app.core.runtime_settings import shared_runtime_settings
from app.schemas.api_schemas import (
    HealthSummaryResponse,
    MentorProbeRequest,
    ServiceHealthItem,
)
from app.services.ai_mentor import probe_mentor_endpoint
from app.services.sandbox_runner import check_sandbox_availability

health_router = APIRouter(prefix="/api/v1/health", tags=["Health"])


@health_router.get("/live")
async def check_liveness() -> dict[str, str]:
    """Lightweight liveness endpoint used by Docker and Tauri startup checks."""

    return {"status": "alive"}


@health_router.get("", response_model=HealthSummaryResponse)
async def check_system_health() -> HealthSummaryResponse:
    """Aggregate health across PostgreSQL 17, Redis, Python Sandbox, and active LLM."""

    postgres_ok, postgres_detail = await check_database_connectivity()
    redis_ok, redis_detail = await shared_redis_cache.check_connectivity()
    sandbox_ok, sandbox_detail = await check_sandbox_availability(
        shared_runtime_settings.current.sandbox_mode
    )
    active_provider = shared_runtime_settings.current.ai_mentor_provider
    mentor_probe = await probe_mentor_endpoint(
        MentorProbeRequest(provider=active_provider),
        shared_runtime_settings.current,
    )

    services = [
        ServiceHealthItem(
            service_name="postgresql",
            healthy=postgres_ok,
            detail=postgres_detail,
        ),
        ServiceHealthItem(
            service_name="redis",
            healthy=redis_ok,
            detail=redis_detail,
        ),
        ServiceHealthItem(
            service_name="sandbox",
            healthy=sandbox_ok,
            detail=sandbox_detail,
        ),
        ServiceHealthItem(
            service_name="ai_mentor",
            healthy=mentor_probe.reachable,
            detail=mentor_probe.detail,
        ),
    ]
    overall_status: Literal["healthy", "degraded"] = (
        "healthy" if all(item.healthy for item in services[:3]) else "degraded"
    )
    return HealthSummaryResponse(
        overall_status=overall_status,
        services=services,
        timestamp=datetime.now(tz=UTC),
    )
