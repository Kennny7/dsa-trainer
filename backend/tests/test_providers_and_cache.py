"""Tests for Hugging Face / Codeforces / AtCoder parsing and Redis cache orchestration."""

from __future__ import annotations

from typing import Any

import pytest

from app.core.configuration import ApplicationSettings
from app.core.runtime_settings import EffectiveRuntimeConfiguration
from app.services.problem_service import list_problems_with_cache
from app.services.providers.huggingface_provider import HuggingFaceDatasetProvider


class InMemoryFakeRedisCache:
    """In-memory double implementing the RedisProblemCache interface for unit tests."""

    def __init__(self) -> None:
        self.storage: dict[str, Any] = {}

    async def get_json_payload(self, cache_key: str) -> Any | None:
        return self.storage.get(cache_key)

    async def set_json_payload(
        self,
        cache_key: str,
        payload: Any,
        ttl_seconds: int | None = None,
    ) -> bool:
        self.storage[cache_key] = payload
        return True


def test_huggingface_row_mapping_extracts_statement_and_tests() -> None:
    provider = HuggingFaceDatasetProvider()
    sample_row = {
        "question_id": "1",
        "title": "Two Sum",
        "difficulty": "Easy",
        "tags": ["Array", "Hash Table"],
        "problem_description": (
            "<p>Given an array of integers nums and an integer target.</p>"
            "Example 1:\nInput: nums = [2,7,11,15], target = 9\nOutput: [0,1]\n\n"
            "Constraints:\n- 2 <= nums.length <= 10^4"
        ),
        "starter_code": (
            "class Solution:\n"
            "    def twoSum(self, nums: list[int], target: int) -> list[int]:\n"
            "        pass\n"
        ),
        "input_output": [
            {"input": {"nums": [2, 7, 11, 15], "target": 9}, "output": [0, 1]},
            {"input": {"nums": [3, 2, 4], "target": 6}, "output": [1, 2]},
        ],
    }
    detail = provider._map_row_to_detail(sample_row, "newfacade/LeetCodeDataset", 0)
    assert detail.problem_identifier == "huggingface:1"
    assert detail.entry_function_name == "twoSum"
    assert detail.difficulty_label == "Easy"
    assert detail.topic_category == "Arrays & Hashing"
    assert len(detail.examples) == 1
    assert len(detail.constraints) == 1
    assert len(detail.public_test_cases) == 2


@pytest.mark.asyncio
async def test_no_enabled_providers_returns_actionable_notice() -> None:
    settings = ApplicationSettings(
        enable_huggingface_provider=False,
        enable_codeforces_provider=False,
        enable_atcoder_provider=False,
    )
    runtime_config = EffectiveRuntimeConfiguration(settings)
    fake_cache = InMemoryFakeRedisCache()
    response = await list_problems_with_cache(
        runtime_config=runtime_config,
        redis_cache=fake_cache,  # type: ignore[arg-type]
    )
    assert response.problems == []
    assert response.active_providers == []
    assert len(response.provider_notices) == 1
