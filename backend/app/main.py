"""FastAPI application factory and lifecycle management for DSA Trainer backend."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.execution_router import execution_router
from app.api.health_router import health_router
from app.api.mentor_router import mentor_router
from app.api.onboarding_router import onboarding_router
from app.api.problems_router import problems_router
from app.api.settings_router import settings_router
from app.core.configuration import get_application_settings
from app.core.database import (
    async_session_factory,
    dispose_database_engine,
    initialize_database_schema,
)
from app.core.redis_cache import shared_redis_cache
from app.core.runtime_settings import shared_runtime_settings


@asynccontextmanager
async def application_lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize PostgreSQL tables, hydrate runtime overrides, and clean up on shutdown."""

    database_ready = await initialize_database_schema()
    if database_ready:
        async with async_session_factory() as database_session:
            await shared_runtime_settings.hydrate_from_database(database_session)
    yield
    await shared_redis_cache.close()
    await dispose_database_engine()


def create_fastapi_application() -> FastAPI:
    """Create and configure the DSA Trainer FastAPI instance."""

    settings = get_application_settings()
    application = FastAPI(
        title="DSA Trainer Engine",
        description=(
            "FastAPI backend providing pluggable problem streaming, Redis caching, "
            "PostgreSQL 17 persistence, AST paradigm/typing/Big-O analysis, isolated "
            "Python execution, and a Socratic AI Interview Mentor."
        ),
        version="1.0.0",
        lifespan=application_lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.parse_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(onboarding_router)
    application.include_router(problems_router)
    application.include_router(execution_router)
    application.include_router(mentor_router)
    application.include_router(settings_router)
    return application


app = create_fastapi_application()
