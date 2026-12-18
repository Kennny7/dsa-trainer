"""Async PostgreSQL 17 database engine and session lifecycle management."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.configuration import get_application_settings


class PersistenceBase(DeclarativeBase):
    """Base declarative class for all PostgreSQL ORM entities."""


def create_postgres_engine() -> AsyncEngine:
    """Construct the async SQLAlchemy engine configured for PostgreSQL 17."""

    settings = get_application_settings()
    if settings.postgres_dsn.lower().startswith("sqlite"):
        raise ValueError(
            "SQLite is disallowed in DSA Trainer. Configure POSTGRES_DSN for PostgreSQL 17."
        )
    return create_async_engine(
        settings.postgres_dsn,
        echo=False,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        connect_args={"timeout": 5},
    )


database_engine: AsyncEngine = create_postgres_engine()
async_session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=database_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def initialize_database_schema() -> bool:
    """Ensure ORM tables exist in PostgreSQL. Returns True when PostgreSQL is reachable."""

    from app.models import persistence_models  # noqa: F401

    try:
        async with database_engine.begin() as database_connection:
            await database_connection.run_sync(PersistenceBase.metadata.create_all)
        return True
    except Exception:
        return False


async def check_database_connectivity() -> tuple[bool, str]:
    """Run a lightweight connectivity probe against PostgreSQL 17."""

    try:
        async with database_engine.connect() as database_connection:
            await database_connection.execute(text("SELECT 1"))
        return True, "PostgreSQL 17 connection healthy"
    except Exception as connection_error:
        return False, f"PostgreSQL unreachable: {connection_error}"


async def get_database_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async PostgreSQL session."""

    async with async_session_factory() as database_session:
        yield database_session


async def dispose_database_engine() -> None:
    """Dispose active connection pool during application shutdown."""

    await database_engine.dispose()
