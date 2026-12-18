"""Tests for OpenAI-compatible `/v1` URL normalization, presets, and Socratic mentor fallback."""

from __future__ import annotations

import pytest

from app.core.configuration import (
    DEFAULT_SELF_HOSTED_MODEL_PRESETS,
    ApplicationSettings,
    build_chat_completions_url,
    build_models_listing_url,
    normalize_openai_compatible_base_url,
)
from app.core.runtime_settings import EffectiveRuntimeConfiguration
from app.schemas.api_schemas import MentorChatRequest
from app.services.ai_mentor import (
    generate_mentor_reply,
    generate_offline_socratic_reply,
)


@pytest.mark.parametrize(
    ("raw_url", "expected_base"),
    [
        ("http://10.210.8.63:8080", "http://10.210.8.63:8080/v1"),
        ("http://10.210.8.154:8080/", "http://10.210.8.154:8080/v1"),
        ("http://10.210.8.206:8080/v1", "http://10.210.8.206:8080/v1"),
        ("http://10.210.8.63:8080/v1/chat/completions", "http://10.210.8.63:8080/v1"),
        ("https://openrouter.ai/api/v1", "https://openrouter.ai/api/v1"),
        ("http://localhost:11434", "http://localhost:11434/v1"),
        ("https://api.openai.com/v1/models", "https://api.openai.com/v1"),
        ("10.210.8.63:8080", "http://10.210.8.63:8080/v1"),
    ],
)
def test_normalize_openai_compatible_base_url(raw_url: str, expected_base: str) -> None:
    assert normalize_openai_compatible_base_url(raw_url) == expected_base
    assert build_chat_completions_url(raw_url) == f"{expected_base}/chat/completions"
    assert build_models_listing_url(raw_url) == f"{expected_base}/models"


def test_default_self_hosted_presets_include_all_three_configured_models() -> None:
    preset_identifiers = {preset.model_identifier for preset in DEFAULT_SELF_HOSTED_MODEL_PRESETS}
    assert "HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive:IQ3_M" in preset_identifiers
    assert "google/gemma-4-26B-A4B-it-qat-q4_0" in preset_identifiers
    assert "HauhauCS/GPT-OSS-20B-Uncensored-HauhauCS-Aggressive:MXFP4" in preset_identifiers
    for preset in DEFAULT_SELF_HOSTED_MODEL_PRESETS:
        assert preset.normalized_base_url.endswith("/v1")
        assert preset.pros
        assert preset.cons


@pytest.mark.asyncio
async def test_offline_socratic_mode_returns_progressive_hints() -> None:
    settings = ApplicationSettings(ai_mentor_provider="offline_socratic")
    runtime_config = EffectiveRuntimeConfiguration(settings)
    for stage_number in range(1, 6):
        request = MentorChatRequest(
            problem_identifier="huggingface:1",
            problem_title="Two Sum",
            problem_statement="Find indices of two numbers adding to target.",
            topic_category="Arrays & Hashing",
            user_message="Give me a nudge.",
            requested_hint_stage=stage_number,
        )
        response = await generate_mentor_reply(request, runtime_config)
        assert response.active_hint_stage == stage_number
        assert response.message.provider_used == "offline_socratic"
        assert len(response.message.message_content) > 40
        assert generate_offline_socratic_reply(request)
