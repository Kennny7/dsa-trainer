"""Application configuration, environment parsing, and LLM endpoint normalization."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse, urlunparse

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SandboxExecutionMode = Literal["docker_exec", "docker_ephemeral", "subprocess_restricted"]
MentorProviderName = Literal[
    "openai_compatible",
    "openai",
    "anthropic",
    "gemini",
    "ollama",
    "offline_socratic",
]

VERSIONED_PATH_PATTERN = re.compile(r"/v\d+(?:alpha|beta)?$", re.IGNORECASE)


def normalize_openai_compatible_base_url(raw_base_url: str) -> str:
    """Normalize any OpenAI-compatible server root URL so requests target its `/v1` base.

    Examples:
        - `http://10.210.8.63:8080` -> `http://10.210.8.63:8080/v1`
        - `http://10.210.8.63:8080/` -> `http://10.210.8.63:8080/v1`
        - `http://10.210.8.63:8080/v1` -> `http://10.210.8.63:8080/v1`
        - `http://10.210.8.63:8080/v1/chat/completions` -> `http://10.210.8.63:8080/v1`
        - `https://openrouter.ai/api/v1` -> `https://openrouter.ai/api/v1`
    """

    cleaned_url = raw_base_url.strip()
    if not cleaned_url:
        return ""

    if "://" not in cleaned_url:
        cleaned_url = f"http://{cleaned_url}"

    parsed_url = urlparse(cleaned_url)
    normalized_path = parsed_url.path.rstrip("/")

    for endpoint_suffix in ("/chat/completions", "/models", "/completions"):
        if normalized_path.lower().endswith(endpoint_suffix):
            normalized_path = normalized_path[: -len(endpoint_suffix)].rstrip("/")

    if not VERSIONED_PATH_PATTERN.search(normalized_path):
        normalized_path = f"{normalized_path}/v1" if normalized_path else "/v1"

    return urlunparse(
        (
            parsed_url.scheme,
            parsed_url.netloc,
            normalized_path,
            "",
            "",
            "",
        )
    )


def build_chat_completions_url(raw_base_url: str) -> str:
    """Return the full `/chat/completions` endpoint URL for an OpenAI-compatible server."""

    normalized_base = normalize_openai_compatible_base_url(raw_base_url)
    return f"{normalized_base}/chat/completions" if normalized_base else ""


def build_models_listing_url(raw_base_url: str) -> str:
    """Return the full `/models` endpoint URL for probing an OpenAI-compatible server."""

    normalized_base = normalize_openai_compatible_base_url(raw_base_url)
    return f"{normalized_base}/models" if normalized_base else ""


class SelfHostedModelPreset(BaseModel):
    """Metadata describing a selectable OpenAI-compatible model endpoint."""

    preset_id: str
    display_name: str
    provider: MentorProviderName = "openai_compatible"
    base_url: str
    normalized_base_url: str = ""
    model_identifier: str
    pros: list[str] = Field(default_factory=list)
    cons: list[str] = Field(default_factory=list)
    requires_api_key: bool = False
    recommended_for: str = ""

    def model_post_init(self, __context: object) -> None:
        if not self.normalized_base_url:
            self.normalized_base_url = normalize_openai_compatible_base_url(self.base_url)


DEFAULT_SELF_HOSTED_MODEL_PRESETS: tuple[SelfHostedModelPreset, ...] = (
    SelfHostedModelPreset(
        preset_id="lan-qwen36-35b-moe",
        display_name="Qwen 3.6 35B-A3B MoE (IQ3_M)",
        provider="openai_compatible",
        base_url="http://10.210.8.63:8080",
        model_identifier="HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive:IQ3_M",
        pros=[
            "Fast Mixture-of-Experts throughput",
            "Strong reasoning and coding intuition",
            "Good creative explanations with fewer refusals",
        ],
        cons=[
            "IQ3 quantization can slightly reduce numeric accuracy",
            "Occasional hallucinations on subtle edge cases",
        ],
        requires_api_key=False,
        recommended_for="Rapid interactive Socratic interview turns",
    ),
    SelfHostedModelPreset(
        preset_id="lan-gemma4-26b-qat",
        display_name="Gemma 4 26B-A4B IT QAT (Q4_0)",
        provider="openai_compatible",
        base_url="http://10.210.8.154:8080",
        model_identifier="google/gemma-4-26B-A4B-it-qat-q4_0",
        pros=[
            "Strong reasoning, coding, and instruction following",
            "Long context window for full code reviews",
            "Supports multimodal image understanding when needed",
        ],
        cons=[
            "Higher resource footprint and latency",
            "More restrictive response style",
            "Occasional hallucinations on obscure APIs",
        ],
        requires_api_key=False,
        recommended_for="Deep line-by-line Python code reviews and Big-O audits",
    ),
    SelfHostedModelPreset(
        preset_id="lan-gpt-oss-20b-mxfp4",
        display_name="GPT-OSS 20B (MXFP4)",
        provider="openai_compatible",
        base_url="http://10.210.8.206:8080",
        model_identifier="HauhauCS/GPT-OSS-20B-Uncensored-HauhauCS-Aggressive:MXFP4",
        pros=[
            "Lightweight and responsive",
            "Good baseline reasoning, coding, and tool calling",
            "Fewer refusals during exploratory questioning",
        ],
        cons=[
            "Weaker on complex multi-step DP or graph proofs",
            "Occasional hallucinations and overly blunt phrasing",
        ],
        requires_api_key=False,
        recommended_for="Quick clarifying questions and lightweight hints",
    ),
)


class ApplicationSettings(BaseSettings):
    """Strongly typed application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_environment: str = "development"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_allowed_origins: str = (
        "http://localhost:4200,"
        "http://127.0.0.1:4200,"
        "http://tauri.localhost,"
        "https://tauri.localhost,"
        "tauri://localhost"
    )

    postgres_dsn: str = (
        "postgresql+asyncpg://dsa_trainer_user:dsa_trainer_dev_password@127.0.0.1:5432/dsa_trainer"
    )
    redis_url: str = "redis://127.0.0.1:6379/0"
    redis_cache_ttl_seconds: int = 3600

    sandbox_mode: SandboxExecutionMode = "docker_exec"
    sandbox_container_name: str = "dsa-trainer-sandbox"
    sandbox_image_name: str = "dsa-trainer-sandbox:latest"
    sandbox_timeout_seconds: float = 5.0
    sandbox_memory_limit_mb: int = 256

    enable_huggingface_provider: bool = True
    huggingface_api_token: str = ""
    huggingface_primary_dataset: str = "newfacade/LeetCodeDataset"
    huggingface_fallback_dataset: str = "greengerong/leetcode"
    huggingface_timeout_seconds: float = 15.0

    enable_codeforces_provider: bool = False
    codeforces_api_base_url: str = "https://codeforces.com/api"

    enable_atcoder_provider: bool = False
    atcoder_kenkoooo_base_url: str = "https://kenkoooo.com/atcoder/resources"

    enable_leetcode_session_provider: bool = False
    leetcode_session_key: str = ""
    leetcode_csrf_token: str = ""

    enable_custom_problem_api: bool = False
    custom_problem_api_url: str = ""
    custom_problem_api_key: str = ""

    ai_mentor_provider: MentorProviderName = "openai_compatible"
    ai_mentor_timeout_seconds: float = 45.0
    ai_mentor_temperature: float = 0.35
    ai_mentor_max_tokens: int = 1024

    openai_compatible_base_url: str = "http://10.210.8.63:8080"
    openai_compatible_model: str = (
        "HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive:IQ3_M"
    )
    openai_compatible_api_key: str = "not-needed"
    custom_llm_presets_json: str = ""

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-7-sonnet-latest"
    anthropic_base_url: str = "https://api.anthropic.com"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5-coder:14b"

    def parse_cors_origins(self) -> list[str]:
        """Split comma-delimited CORS origins into a clean list."""

        return [
            origin.strip()
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        ]

    def resolve_self_hosted_presets(self) -> list[SelfHostedModelPreset]:
        """Return configured self-hosted LLM presets from JSON override or built-in defaults."""

        raw_presets_json = self.custom_llm_presets_json.strip()
        if raw_presets_json:
            try:
                parsed_entries = json.loads(raw_presets_json)
                if isinstance(parsed_entries, list):
                    return [SelfHostedModelPreset.model_validate(entry) for entry in parsed_entries]
            except (json.JSONDecodeError, ValueError):
                pass
        return [preset.model_copy(deep=True) for preset in DEFAULT_SELF_HOSTED_MODEL_PRESETS]


@lru_cache(maxsize=1)
def get_application_settings() -> ApplicationSettings:
    """Return cached singleton application settings."""

    return ApplicationSettings()
