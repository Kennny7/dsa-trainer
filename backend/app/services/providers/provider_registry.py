"""Provider plugin registry driven by runtime settings and environment flags."""

from __future__ import annotations

from app.core.configuration import get_application_settings
from app.core.runtime_settings import EffectiveRuntimeConfiguration
from app.services.providers.atcoder_provider import AtCoderKenkooooProvider
from app.services.providers.base_provider import ProblemProviderPlugin
from app.services.providers.codeforces_provider import CodeforcesPublicProvider
from app.services.providers.external_adapters import (
    CustomProblemApiAdapter,
    LeetCodeSessionAdapter,
)
from app.services.providers.huggingface_provider import HuggingFaceDatasetProvider


def build_active_problem_providers(
    runtime_config: EffectiveRuntimeConfiguration,
) -> dict[str, ProblemProviderPlugin]:
    """Instantiate all currently enabled external problem provider plugins."""

    settings = get_application_settings()
    providers: dict[str, ProblemProviderPlugin] = {}

    if runtime_config.enable_huggingface_provider:
        providers["huggingface"] = HuggingFaceDatasetProvider(
            primary_dataset=runtime_config.huggingface_primary_dataset,
            fallback_dataset=runtime_config.huggingface_fallback_dataset,
            api_token=runtime_config.huggingface_api_token,
            timeout_seconds=settings.huggingface_timeout_seconds,
        )

    if runtime_config.enable_codeforces_provider:
        providers["codeforces"] = CodeforcesPublicProvider(
            base_url=runtime_config.codeforces_api_base_url,
        )

    if runtime_config.enable_atcoder_provider:
        providers["atcoder"] = AtCoderKenkooooProvider(
            base_url=runtime_config.atcoder_kenkoooo_base_url,
        )

    if runtime_config.enable_leetcode_session_provider and runtime_config.leetcode_session_key:
        providers["leetcode_session"] = LeetCodeSessionAdapter(
            session_key=runtime_config.leetcode_session_key,
            csrf_token=runtime_config.leetcode_csrf_token,
        )

    if runtime_config.enable_custom_problem_api and runtime_config.custom_problem_api_url:
        providers["custom_api"] = CustomProblemApiAdapter(
            api_base_url=runtime_config.custom_problem_api_url,
            api_key=runtime_config.custom_problem_api_key,
        )

    return providers
