"""Unified problem orchestrator combining provider plugins, Redis caching, and role weighting."""

from __future__ import annotations

import hashlib
from typing import Any

from app.core.redis_cache import RedisProblemCache
from app.core.runtime_settings import EffectiveRuntimeConfiguration
from app.schemas.api_schemas import (
    ProblemDetail,
    ProblemListResponse,
    ProblemSummary,
    RoleTrackId,
)
from app.services.providers.provider_registry import build_active_problem_providers
from app.services.spaced_repetition import (
    get_system_design_tie_in,
    get_topic_priority_weight,
)


def build_problem_list_cache_key(
    active_provider_names: list[str],
    topic_filter: str | None,
    difficulty_filter: str | None,
    search_query: str | None,
    limit: int,
    offset: int,
) -> str:
    """Create a deterministic Redis cache key for a problem listing query."""

    fingerprint = (
        f"{','.join(sorted(active_provider_names))}|"
        f"{topic_filter or 'all'}|{difficulty_filter or 'all'}|"
        f"{search_query or ''}|{limit}|{offset}"
    )
    digest = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:16]
    return f"dsa_trainer:problems:list:{digest}"


def build_problem_detail_cache_key(provider_name: str, external_id: str) -> str:
    """Create a deterministic Redis cache key for a problem detail payload."""

    digest = hashlib.sha256(f"{provider_name}:{external_id}".encode()).hexdigest()[:20]
    return f"dsa_trainer:problems:detail:{digest}"


async def list_problems_with_cache(
    runtime_config: EffectiveRuntimeConfiguration,
    redis_cache: RedisProblemCache,
    role_track: RoleTrackId = "core_algorithms",
    provider_filter: str | None = None,
    topic_filter: str | None = None,
    difficulty_filter: str | None = None,
    search_query: str | None = None,
    limit: int = 30,
    offset: int = 0,
) -> ProblemListResponse:
    """Fetch problems from active providers with Redis caching and target-role ranking."""

    all_providers = build_active_problem_providers(runtime_config)
    if provider_filter and provider_filter in all_providers:
        selected_providers = {provider_filter: all_providers[provider_filter]}
    else:
        selected_providers = all_providers

    active_names = list(selected_providers.keys())
    if not active_names:
        return ProblemListResponse(
            problems=[],
            total_available=0,
            active_providers=[],
            provider_notices=[
                "No problem providers are enabled. Enable Hugging Face, Codeforces, or AtCoder in Settings."
            ],
            cache_hit=False,
        )

    cache_key = build_problem_list_cache_key(
        active_names, topic_filter, difficulty_filter, search_query, limit, offset
    )
    cached_payload: Any = await redis_cache.get_json_payload(cache_key)
    if isinstance(cached_payload, dict):
        cached_response = ProblemListResponse.model_validate(cached_payload)
        for problem_summary in cached_response.problems:
            problem_summary.role_relevance_score = get_topic_priority_weight(
                role_track, problem_summary.topic_category
            )
        cached_response.problems.sort(
            key=lambda summary: summary.role_relevance_score, reverse=True
        )
        cached_response.cache_hit = True
        return cached_response

    aggregated_problems: list[ProblemSummary] = []
    provider_notices: list[str] = []
    total_available = 0
    provider_count = len(selected_providers)
    remainder = 1 if limit % provider_count else 0
    per_provider_limit = max(1, limit // provider_count + remainder)

    for provider_instance in selected_providers.values():
        summaries, provider_total, notices = await provider_instance.list_problems(
            topic_filter=topic_filter,
            difficulty_filter=difficulty_filter,
            search_query=search_query,
            limit=per_provider_limit,
            offset=offset,
        )
        aggregated_problems.extend(summaries)
        total_available += provider_total
        provider_notices.extend(notices)

    for summary in aggregated_problems:
        summary.role_relevance_score = get_topic_priority_weight(
            role_track, summary.topic_category
        )
    aggregated_problems.sort(key=lambda summary: summary.role_relevance_score, reverse=True)
    bounded_problems = aggregated_problems[:limit]

    response_payload = ProblemListResponse(
        problems=bounded_problems,
        total_available=total_available,
        active_providers=active_names,
        provider_notices=provider_notices,
        cache_hit=False,
    )
    if bounded_problems:
        await redis_cache.set_json_payload(cache_key, response_payload.model_dump(mode="json"))
    return response_payload


async def fetch_problem_detail_with_cache(
    provider_name: str,
    external_id: str,
    runtime_config: EffectiveRuntimeConfiguration,
    redis_cache: RedisProblemCache,
    role_track: RoleTrackId = "core_algorithms",
) -> ProblemDetail | None:
    """Fetch full problem details from Redis cache or its owning provider plugin."""

    cache_key = build_problem_detail_cache_key(provider_name, external_id)
    cached_payload: Any = await redis_cache.get_json_payload(cache_key)
    if isinstance(cached_payload, dict):
        detail = ProblemDetail.model_validate(cached_payload)
        detail.system_design_tie_in = get_system_design_tie_in(role_track)
        detail.fetched_from_cache = True
        return detail

    all_providers = build_active_problem_providers(runtime_config)
    provider = all_providers.get(provider_name)
    if provider is None:
        return None

    fetched_detail = await provider.fetch_problem_detail(external_id)
    if fetched_detail is None:
        return None
    fetched_detail.system_design_tie_in = get_system_design_tie_in(role_track)
    fetched_detail.fetched_from_cache = False
    await redis_cache.set_json_payload(cache_key, fetched_detail.model_dump(mode="json"))
    return fetched_detail
