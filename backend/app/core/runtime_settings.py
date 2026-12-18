"""Runtime-adjustable settings backed by environment defaults and PostgreSQL persistence."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.configuration import (
    ApplicationSettings,
    MentorProviderName,
    SandboxExecutionMode,
    SelfHostedModelPreset,
    get_application_settings,
    normalize_openai_compatible_base_url,
)
from app.models.persistence_models import AppSettingRecord

RUNTIME_SETTINGS_RECORD_KEY = "dsa_trainer_runtime_settings"


class EffectiveRuntimeConfiguration:
    """Mutable runtime settings snapshot combining `.env` defaults with UI overrides."""

    def __init__(self, base_settings: ApplicationSettings) -> None:
        self.enable_huggingface_provider: bool = base_settings.enable_huggingface_provider
        self.huggingface_api_token: str = base_settings.huggingface_api_token
        self.huggingface_primary_dataset: str = base_settings.huggingface_primary_dataset
        self.huggingface_fallback_dataset: str = base_settings.huggingface_fallback_dataset

        self.enable_codeforces_provider: bool = base_settings.enable_codeforces_provider
        self.codeforces_api_base_url: str = base_settings.codeforces_api_base_url

        self.enable_atcoder_provider: bool = base_settings.enable_atcoder_provider
        self.atcoder_kenkoooo_base_url: str = base_settings.atcoder_kenkoooo_base_url

        self.enable_leetcode_session_provider: bool = (
            base_settings.enable_leetcode_session_provider
        )
        self.leetcode_session_key: str = base_settings.leetcode_session_key
        self.leetcode_csrf_token: str = base_settings.leetcode_csrf_token

        self.enable_custom_problem_api: bool = base_settings.enable_custom_problem_api
        self.custom_problem_api_url: str = base_settings.custom_problem_api_url
        self.custom_problem_api_key: str = base_settings.custom_problem_api_key

        self.sandbox_mode: SandboxExecutionMode = base_settings.sandbox_mode
        self.sandbox_timeout_seconds: float = base_settings.sandbox_timeout_seconds
        self.sandbox_memory_limit_mb: int = base_settings.sandbox_memory_limit_mb

        self.ai_mentor_provider: MentorProviderName = base_settings.ai_mentor_provider
        self.ai_mentor_temperature: float = base_settings.ai_mentor_temperature
        self.ai_mentor_max_tokens: int = base_settings.ai_mentor_max_tokens

        self.openai_compatible_base_url: str = base_settings.openai_compatible_base_url
        self.openai_compatible_model: str = base_settings.openai_compatible_model
        self.openai_compatible_api_key: str = base_settings.openai_compatible_api_key
        self.self_hosted_presets: list[dict[str, Any]] = [
            preset.model_dump() for preset in base_settings.resolve_self_hosted_presets()
        ]

        self.openai_api_key: str = base_settings.openai_api_key
        self.openai_model: str = base_settings.openai_model
        self.openai_base_url: str = base_settings.openai_base_url

        self.anthropic_api_key: str = base_settings.anthropic_api_key
        self.anthropic_model: str = base_settings.anthropic_model
        self.anthropic_base_url: str = base_settings.anthropic_base_url

        self.gemini_api_key: str = base_settings.gemini_api_key
        self.gemini_model: str = base_settings.gemini_model

        self.ollama_base_url: str = base_settings.ollama_base_url
        self.ollama_model: str = base_settings.ollama_model

    def apply_overrides(self, overrides: dict[str, Any]) -> None:
        """Apply non-empty UI override entries onto this configuration snapshot."""

        for field_name, field_value in overrides.items():
            if field_value is None:
                continue
            if field_name == "self_hosted_presets" and isinstance(field_value, list):
                validated_presets = [
                    SelfHostedModelPreset.model_validate(entry).model_dump()
                    for entry in field_value
                ]
                self.self_hosted_presets = validated_presets
                continue
            if hasattr(self, field_name):
                setattr(self, field_name, field_value)

    def to_persistable_dict(self) -> dict[str, Any]:
        """Serialize settings dictionary for storage in PostgreSQL."""

        return copy.deepcopy(self.__dict__)

    def to_public_view(self) -> dict[str, Any]:
        """Return settings safe for UI display with secret keys masked."""

        def mask_secret(secret_value: str) -> str:
            trimmed = secret_value.strip()
            if not trimmed or trimmed == "not-needed":
                return ""
            if len(trimmed) <= 8:
                return "****"
            return f"{trimmed[:4]}...{trimmed[-4:]}"

        return {
            "enable_huggingface_provider": self.enable_huggingface_provider,
            "huggingface_api_token_configured": bool(self.huggingface_api_token.strip()),
            "huggingface_api_token_preview": mask_secret(self.huggingface_api_token),
            "huggingface_primary_dataset": self.huggingface_primary_dataset,
            "huggingface_fallback_dataset": self.huggingface_fallback_dataset,
            "enable_codeforces_provider": self.enable_codeforces_provider,
            "codeforces_api_base_url": self.codeforces_api_base_url,
            "enable_atcoder_provider": self.enable_atcoder_provider,
            "atcoder_kenkoooo_base_url": self.atcoder_kenkoooo_base_url,
            "enable_leetcode_session_provider": self.enable_leetcode_session_provider,
            "leetcode_session_key_configured": bool(self.leetcode_session_key.strip()),
            "leetcode_csrf_token_configured": bool(self.leetcode_csrf_token.strip()),
            "enable_custom_problem_api": self.enable_custom_problem_api,
            "custom_problem_api_url": self.custom_problem_api_url,
            "custom_problem_api_key_configured": bool(self.custom_problem_api_key.strip()),
            "sandbox_mode": self.sandbox_mode,
            "sandbox_timeout_seconds": self.sandbox_timeout_seconds,
            "sandbox_memory_limit_mb": self.sandbox_memory_limit_mb,
            "ai_mentor_provider": self.ai_mentor_provider,
            "ai_mentor_temperature": self.ai_mentor_temperature,
            "ai_mentor_max_tokens": self.ai_mentor_max_tokens,
            "openai_compatible_base_url": self.openai_compatible_base_url,
            "openai_compatible_normalized_base_url": normalize_openai_compatible_base_url(
                self.openai_compatible_base_url
            ),
            "openai_compatible_model": self.openai_compatible_model,
            "openai_compatible_api_key_configured": bool(
                self.openai_compatible_api_key.strip()
                and self.openai_compatible_api_key.strip() != "not-needed"
            ),
            "self_hosted_presets": [
                SelfHostedModelPreset.model_validate(entry).model_dump()
                for entry in self.self_hosted_presets
            ],
            "openai_api_key_configured": bool(self.openai_api_key.strip()),
            "openai_model": self.openai_model,
            "openai_base_url": self.openai_base_url,
            "anthropic_api_key_configured": bool(self.anthropic_api_key.strip()),
            "anthropic_model": self.anthropic_model,
            "anthropic_base_url": self.anthropic_base_url,
            "gemini_api_key_configured": bool(self.gemini_api_key.strip()),
            "gemini_model": self.gemini_model,
            "ollama_base_url": self.ollama_base_url,
            "ollama_model": self.ollama_model,
        }


class RuntimeSettingsManager:
    """Coordinates live settings updates and PostgreSQL persistence."""

    def __init__(self) -> None:
        self._effective_config = EffectiveRuntimeConfiguration(get_application_settings())

    @property
    def current(self) -> EffectiveRuntimeConfiguration:
        """Return the active runtime configuration object."""

        return self._effective_config

    async def hydrate_from_database(self, database_session: AsyncSession) -> None:
        """Load persisted UI settings from PostgreSQL when available."""

        try:
            statement = select(AppSettingRecord).where(
                AppSettingRecord.setting_key == RUNTIME_SETTINGS_RECORD_KEY
            )
            result = await database_session.execute(statement)
            record = result.scalar_one_or_none()
            if record is not None and isinstance(record.setting_payload, dict):
                self._effective_config.apply_overrides(record.setting_payload)
        except Exception:
            return

    async def persist_updates(
        self,
        database_session: AsyncSession,
        partial_updates: dict[str, Any],
    ) -> EffectiveRuntimeConfiguration:
        """Apply partial updates in memory and persist them to PostgreSQL."""

        self._effective_config.apply_overrides(partial_updates)
        try:
            statement = select(AppSettingRecord).where(
                AppSettingRecord.setting_key == RUNTIME_SETTINGS_RECORD_KEY
            )
            result = await database_session.execute(statement)
            existing_record = result.scalar_one_or_none()
            payload = self._effective_config.to_persistable_dict()
            if existing_record is None:
                database_session.add(
                    AppSettingRecord(
                        setting_key=RUNTIME_SETTINGS_RECORD_KEY,
                        setting_payload=payload,
                    )
                )
            else:
                existing_record.setting_payload = payload
            await database_session.commit()
        except Exception:
            await database_session.rollback()
        return self._effective_config


shared_runtime_settings = RuntimeSettingsManager()
