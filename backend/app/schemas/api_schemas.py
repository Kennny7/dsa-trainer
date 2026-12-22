"""Strict Pydantic v2 DTO schemas shared across API routers and frontend clients."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.configuration import (
    MentorProviderName,
    SandboxExecutionMode,
    SelfHostedModelPreset,
)

SkillLevel = Literal["beginner", "intermediate", "advanced"]
RoleTrackId = Literal[
    "core_algorithms",
    "design_patterns",
    "optimization_dp",
    "foundations",
    "default_balanced",
]
ThemePreference = Literal["dark", "light", "system"]
DifficultyLabel = Literal["Easy", "Medium", "Hard"]

ALL_DSA_TOPICS: tuple[str, ...] = (
    "Arrays & Hashing",
    "Two Pointers",
    "Sliding Window",
    "Stack",
    "Binary Search",
    "Linked Lists",
    "Trees",
    "Tries",
    "Heap / Priority Queue",
    "Backtracking",
    "Graphs",
    "Dynamic Programming",
    "Greedy",
)


class ServiceHealthItem(BaseModel):
    """Health status report for a single backend dependency."""

    service_name: str
    healthy: bool
    detail: str


class HealthSummaryResponse(BaseModel):
    """Aggregated readiness report for PostgreSQL, Redis, Sandbox, and active LLM."""

    overall_status: Literal["healthy", "degraded"]
    services: list[ServiceHealthItem]
    timestamp: datetime


class OnboardingPreset(BaseModel):
    """One-click default preset offered during first-launch onboarding."""

    preset_id: str
    title: str
    description: str
    skill_level: SkillLevel
    target_role_track: RoleTrackId
    daily_target_problems: int
    target_interview_weeks: int
    topic_focus_list: list[str]


class OnboardingRequest(BaseModel):
    """Payload submitted when completing or updating the onboarding wizard."""

    display_name: str = Field(default="Interview Candidate", min_length=1, max_length=120)
    skill_level: SkillLevel = "intermediate"
    target_role_track: RoleTrackId = "core_algorithms"
    daily_target_problems: int = Field(default=2, ge=1, le=12)
    target_interview_weeks: int = Field(default=8, ge=1, le=52)
    topic_focus_list: list[str] = Field(default_factory=lambda: list(ALL_DSA_TOPICS))
    preset_label: str = "Core Algorithms & Data Structures"
    diagnostic_notes: str = ""
    preferred_theme: ThemePreference = "dark"


class UserProfileResponse(BaseModel):
    """Current learner profile and active goal settings."""

    profile_id: str
    display_name: str
    skill_level: SkillLevel
    target_role_track: RoleTrackId
    daily_target_problems: int
    target_interview_weeks: int
    topic_focus_list: list[str]
    preset_label: str
    preferred_theme: ThemePreference
    onboarding_completed: bool
    database_connected: bool = True


class RoadmapTopicProgress(BaseModel):
    """Mastery metrics for a single DSA roadmap topic."""

    topic_name: str
    solved_count: int
    due_review_count: int
    attempted_count: int
    priority_weight: float
    mastery_percentage: int


class SpacedRepetitionItem(BaseModel):
    """Single problem scheduled in the SM-2 review queue."""

    problem_identifier: str
    problem_title: str
    topic_category: str
    difficulty_label: str
    interval_days: int
    repetition_count: int
    ease_factor: float
    next_review_at: datetime
    is_due_now: bool


class ProgressSummaryResponse(BaseModel):
    """Aggregate roadmap progress, streak stats, and due reviews."""

    total_solved: int
    total_submissions: int
    average_typing_score: int
    due_reviews_count: int
    topics: list[RoadmapTopicProgress]
    review_queue: list[SpacedRepetitionItem]


class TestCaseDefinition(BaseModel):
    """Single executable test case paired with a problem."""

    test_case_id: str
    label: str
    input_payload: dict[str, Any] = Field(default_factory=dict)
    raw_input_text: str = ""
    expected_output: Any = None
    expected_output_text: str = ""
    is_hidden: bool = False


class ProblemSummary(BaseModel):
    """Lightweight problem descriptor for explorer lists and sidebars."""

    problem_identifier: str
    provider_name: str
    external_id: str
    title: str
    difficulty_label: DifficultyLabel
    topic_category: str
    tags: list[str] = Field(default_factory=list)
    acceptance_hint: str = ""
    role_relevance_score: float = 1.0
    is_solved: bool = False
    is_bookmarked: bool = False
    due_for_review: bool = False


class ProblemExample(BaseModel):
    """Structured example rendered inside the problem statement pane."""

    example_label: str
    input_text: str
    output_text: str
    explanation: str = ""


class ProblemDetail(BaseModel):
    """Complete problem payload returned when a user opens a problem."""

    problem_identifier: str
    provider_name: str
    external_id: str
    title: str
    difficulty_label: DifficultyLabel
    topic_category: str
    tags: list[str] = Field(default_factory=list)
    statement_markdown: str
    constraints: list[str] = Field(default_factory=list)
    examples: list[ProblemExample] = Field(default_factory=list)
    starter_code: str
    entry_function_name: str = "solve"
    target_time_complexity: str = "O(n)"
    target_space_complexity: str = "O(n)"
    reference_solution: str | None = None
    source_url: str = ""
    system_design_tie_in: str = ""
    public_test_cases: list[TestCaseDefinition] = Field(default_factory=list)
    hidden_test_cases: list[TestCaseDefinition] = Field(default_factory=list)
    saved_code_snapshot: str | None = None
    is_bookmarked: bool = False
    fetched_from_cache: bool = False


class ProblemListResponse(BaseModel):
    """Paginated problem explorer payload with provider diagnostics."""

    problems: list[ProblemSummary]
    total_available: int
    active_providers: list[str]
    provider_notices: list[str] = Field(default_factory=list)
    cache_hit: bool = False


class SaveSnapshotRequest(BaseModel):
    """Saves an in-progress code draft or bookmark state."""

    provider_name: str = "huggingface"
    source_code: str
    is_bookmarked: bool | None = None


class AstDiagnosticFinding(BaseModel):
    """Actionable static analysis finding produced by the Python AST analyzer."""

    category: Literal["typing", "paradigm", "complexity", "quality"]
    severity: Literal["info", "warning", "suggestion"]
    line_number: int | None = None
    title: str
    explanation: str
    recommendation: str


class AstAnalysisReport(BaseModel):
    """Structured output of the Python AST Typing, Paradigm, and Complexity engine."""

    syntax_valid: bool
    syntax_error_message: str | None = None
    typing_style: Literal["Statically Typed", "Partially Typed", "Dynamically Typed"]
    typing_score: int = Field(ge=0, le=100)
    typed_function_count: int = 0
    total_function_count: int = 0
    typed_parameter_ratio: float = 0.0
    uses_modern_union_or_generics: bool = False
    detected_paradigm: Literal[
        "Procedural",
        "Object-Oriented",
        "Functional",
        "Hybrid (OOP + Functional)",
        "Hybrid (Procedural + Functional)",
        "Hybrid (Procedural + OOP)",
    ]
    paradigm_evidence: list[str] = Field(default_factory=list)
    oop_recommendation: str | None = None
    estimated_time_complexity: str = "O(1)"
    estimated_space_complexity: str = "O(1)"
    max_loop_nesting_depth: int = 0
    uses_recursion: bool = False
    uses_memoization: bool = False
    auxiliary_structures_detected: list[str] = Field(default_factory=list)
    single_letter_variable_warnings: list[str] = Field(default_factory=list)
    findings: list[AstDiagnosticFinding] = Field(default_factory=list)


class TestCaseExecutionResult(BaseModel):
    """Outcome of running user code against a single test case."""

    test_case_id: str
    label: str
    is_hidden: bool = False
    passed: bool
    input_preview: str = ""
    expected_preview: str = ""
    actual_preview: str = ""
    stdout_output: str = ""
    error_message: str | None = None
    elapsed_milliseconds: float = 0.0


class ExecuteCodeRequest(BaseModel):
    """Payload to run or submit Python code against a problem's test suite."""

    problem_identifier: str
    provider_name: str = "huggingface"
    problem_title: str = ""
    topic_category: str = "Arrays & Hashing"
    difficulty_label: DifficultyLabel = "Medium"
    entry_function_name: str = "solve"
    source_code: str
    is_submission: bool = False
    test_cases: list[TestCaseDefinition] = Field(default_factory=list)
    custom_input_text: str | None = None
    expected_output_text: str | None = None


class ExecuteCodeResponse(BaseModel):
    """Complete execution, benchmark, AST analysis, and spaced-repetition response."""

    execution_id: str
    is_submission: bool
    sandbox_backend: str
    passed_all_tests: bool
    passed_test_count: int
    total_test_count: int
    elapsed_milliseconds: float
    peak_memory_kilobytes: int
    timed_out: bool = False
    stderr_output: str = ""
    stdout_output: str = ""
    test_results: list[TestCaseExecutionResult]
    ast_report: AstAnalysisReport
    next_review_scheduled_at: datetime | None = None
    review_interval_days: int | None = None


class MentorChatMessage(BaseModel):
    """Single message inside the Socratic AI Interview Mentor timeline."""

    message_id: str | None = None
    sender_role: Literal["user", "assistant", "system"]
    hint_stage: int = 1
    provider_used: str = ""
    model_used: str = ""
    message_content: str
    created_at: datetime | None = None


class MentorChatRequest(BaseModel):
    """Request sent to the Socratic AI Interview Mentor."""

    problem_identifier: str
    problem_title: str
    problem_statement: str
    topic_category: str = "Arrays & Hashing"
    difficulty_label: DifficultyLabel = "Medium"
    user_code: str = ""
    user_message: str
    requested_hint_stage: int = Field(default=1, ge=1, le=5)
    explicitly_reveal_solution: bool = False
    latest_ast_report: AstAnalysisReport | None = None
    conversation_history: list[MentorChatMessage] = Field(default_factory=list)
    override_provider: MentorProviderName | None = None
    override_base_url: str | None = None
    override_model: str | None = None


class MentorChatResponse(BaseModel):
    """Response generated by the configured AI Mentor backend or offline fallback."""

    message: MentorChatMessage
    used_fallback: bool = False
    fallback_reason: str | None = None
    active_hint_stage: int
    normalized_endpoint_url: str = ""


class MentorProbeRequest(BaseModel):
    """Request to verify reachability and available models on any LLM endpoint."""

    provider: MentorProviderName
    base_url: str = ""
    model_identifier: str = ""
    api_key: str = ""


class MentorProbeResponse(BaseModel):
    """Result of probing an LLM endpoint."""

    reachable: bool
    normalized_url: str = ""
    discovered_models: list[str] = Field(default_factory=list)
    latency_milliseconds: float = 0.0
    detail: str


class UpdateSettingsRequest(BaseModel):
    """Partial update payload from the Settings & API Keys modal."""

    enable_huggingface_provider: bool | None = None
    huggingface_api_token: str | None = None
    huggingface_primary_dataset: str | None = None
    huggingface_fallback_dataset: str | None = None

    enable_codeforces_provider: bool | None = None
    codeforces_api_base_url: str | None = None

    enable_atcoder_provider: bool | None = None
    atcoder_kenkoooo_base_url: str | None = None

    enable_leetcode_session_provider: bool | None = None
    leetcode_session_key: str | None = None
    leetcode_csrf_token: str | None = None

    enable_custom_problem_api: bool | None = None
    custom_problem_api_url: str | None = None
    custom_problem_api_key: str | None = None

    sandbox_mode: SandboxExecutionMode | None = None
    sandbox_timeout_seconds: float | None = Field(default=None, ge=0.5, le=30.0)
    sandbox_memory_limit_mb: int | None = Field(default=None, ge=64, le=2048)

    ai_mentor_provider: MentorProviderName | None = None
    ai_mentor_temperature: float | None = Field(default=None, ge=0.0, le=1.5)
    ai_mentor_max_tokens: int | None = Field(default=None, ge=128, le=8192)

    openai_compatible_base_url: str | None = None
    openai_compatible_model: str | None = None
    openai_compatible_api_key: str | None = None
    self_hosted_presets: list[SelfHostedModelPreset] | None = None

    openai_api_key: str | None = None
    openai_model: str | None = None
    openai_base_url: str | None = None

    anthropic_api_key: str | None = None
    anthropic_model: str | None = None
    anthropic_base_url: str | None = None

    gemini_api_key: str | None = None
    gemini_model: str | None = None

    ollama_base_url: str | None = None
    ollama_model: str | None = None
