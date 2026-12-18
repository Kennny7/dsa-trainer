"""SM-2 spaced-repetition scheduler and role-track curriculum weighting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.schemas.api_schemas import ALL_DSA_TOPICS, OnboardingPreset, RoleTrackId

ROLE_TRACK_TOPIC_WEIGHTS: dict[RoleTrackId, dict[str, float]] = {
    "swe_faang": {
        "Graphs": 1.6,
        "Dynamic Programming": 1.6,
        "Trees": 1.5,
        "Backtracking": 1.4,
        "Binary Search": 1.3,
        "Heap / Priority Queue": 1.3,
        "Sliding Window": 1.25,
        "Arrays & Hashing": 1.2,
        "Two Pointers": 1.2,
        "Stack": 1.2,
        "Linked Lists": 1.15,
        "Tries": 1.15,
        "Greedy": 1.15,
    },
    "python_backend": {
        "Arrays & Hashing": 1.65,
        "Tries": 1.5,
        "Linked Lists": 1.45,
        "Heap / Priority Queue": 1.4,
        "Stack": 1.35,
        "Sliding Window": 1.35,
        "Trees": 1.3,
        "Graphs": 1.25,
        "Binary Search": 1.2,
        "Two Pointers": 1.1,
        "Greedy": 1.05,
        "Dynamic Programming": 1.0,
        "Backtracking": 0.95,
    },
    "ai_ml": {
        "Graphs": 1.6,
        "Heap / Priority Queue": 1.55,
        "Dynamic Programming": 1.45,
        "Arrays & Hashing": 1.4,
        "Sliding Window": 1.35,
        "Tries": 1.3,
        "Trees": 1.3,
        "Binary Search": 1.25,
        "Backtracking": 1.2,
        "Two Pointers": 1.15,
        "Greedy": 1.15,
        "Stack": 1.1,
        "Linked Lists": 0.95,
    },
    "data_engineer": {
        "Arrays & Hashing": 1.65,
        "Sliding Window": 1.6,
        "Heap / Priority Queue": 1.45,
        "Binary Search": 1.35,
        "Trees": 1.35,
        "Greedy": 1.3,
        "Two Pointers": 1.25,
        "Stack": 1.15,
        "Graphs": 1.1,
        "Tries": 1.1,
        "Linked Lists": 1.0,
        "Dynamic Programming": 0.95,
        "Backtracking": 0.85,
    },
    "default_balanced": {topic_name: 1.25 for topic_name in ALL_DSA_TOPICS},
}

ROLE_SYSTEM_DESIGN_TIE_INS: dict[RoleTrackId, str] = {
    "swe_faang": (
        "Interview tie-in: Explain how your complexity scales to 10^7 items and where "
        "CPU cache locality or early-exit invariants matter."
    ),
    "python_backend": (
        "Backend tie-in: Discuss thread safety, O(1) dictionary/deque memory bounds, "
        "and how this structure maps to LRU caches, rate limiters, or request routing."
    ),
    "ai_ml": (
        "AI/ML tie-in: Relate this pattern to batch tensor indexing, beam search heaps, "
        "A* pathfinding, or memory-bounded streaming tokenizers."
    ),
    "data_engineer": (
        "Data tie-in: Connect this algorithm to external merge-sort, tumbling/sliding "
        "stream windows, interval compaction, and B-Tree index scans."
    ),
    "default_balanced": (
        "System tie-in: Articulate the trade-off between pre-processing time, auxiliary "
        "memory, and worst-case latency spikes."
    ),
}

DEFAULT_ONBOARDING_PRESETS: tuple[OnboardingPreset, ...] = (
    OnboardingPreset(
        preset_id="preset-balanced-faang",
        title="Balanced FAANG SWE Core",
        description="Full-spectrum interview readiness across Graphs, DP, Trees, and core patterns.",
        skill_level="intermediate",
        target_role_track="swe_faang",
        daily_target_problems=2,
        target_interview_weeks=8,
        topic_focus_list=list(ALL_DSA_TOPICS),
    ),
    OnboardingPreset(
        preset_id="preset-python-backend",
        title="Python / Backend Architect",
        description="Prioritizes Hash Maps, OOP data structures, Tries, Heaps, and API-scale efficiency.",
        skill_level="intermediate",
        target_role_track="python_backend",
        daily_target_problems=2,
        target_interview_weeks=6,
        topic_focus_list=[
            "Arrays & Hashing",
            "Sliding Window",
            "Stack",
            "Linked Lists",
            "Tries",
            "Heap / Priority Queue",
            "Trees",
            "Graphs",
        ],
    ),
    OnboardingPreset(
        preset_id="preset-ai-ml",
        title="AI / ML Engineering Track",
        description="Focuses on matrix/grid search, priority queues, streaming windows, and optimization.",
        skill_level="intermediate",
        target_role_track="ai_ml",
        daily_target_problems=2,
        target_interview_weeks=8,
        topic_focus_list=[
            "Arrays & Hashing",
            "Binary Search",
            "Sliding Window",
            "Heap / Priority Queue",
            "Trees",
            "Tries",
            "Graphs",
            "Dynamic Programming",
        ],
    ),
    OnboardingPreset(
        preset_id="preset-data-engineer",
        title="Data Engineer Essentials",
        description="Focuses on hashing, streaming windows, interval merging, heaps, and tree indexing.",
        skill_level="beginner",
        target_role_track="data_engineer",
        daily_target_problems=2,
        target_interview_weeks=6,
        topic_focus_list=[
            "Arrays & Hashing",
            "Two Pointers",
            "Sliding Window",
            "Binary Search",
            "Heap / Priority Queue",
            "Greedy",
            "Trees",
        ],
    ),
)


@dataclass(frozen=True)
class SpacedRepetitionUpdate:
    """Computed next SM-2 scheduling state after a submission attempt."""

    repetition_count: int
    interval_days: int
    ease_factor: float
    quality_score: int
    next_review_at: datetime


def compute_quality_score(
    passed_all_tests: bool,
    typing_score: int,
    passed_ratio: float,
) -> int:
    """Translate sandbox test outcome and typing hygiene into an SM-2 quality grade (0-5)."""

    if passed_all_tests and typing_score >= 80:
        return 5
    if passed_all_tests and typing_score >= 45:
        return 4
    if passed_all_tests:
        return 3
    if passed_ratio >= 0.5:
        return 2
    return 1


def compute_next_sm2_schedule(
    current_repetitions: int,
    current_interval_days: int,
    current_ease_factor: float,
    quality_score: int,
    reference_timestamp: datetime | None = None,
) -> SpacedRepetitionUpdate:
    """Calculate the next spaced-repetition interval using the SuperMemo-2 algorithm."""

    clamped_quality = max(0, min(5, quality_score))
    now_utc = reference_timestamp or datetime.now(tz=UTC)

    updated_ease = current_ease_factor + (
        0.1 - (5 - clamped_quality) * (0.08 + (5 - clamped_quality) * 0.02)
    )
    updated_ease = max(1.3, round(updated_ease, 2))

    if clamped_quality < 3:
        next_repetitions = 0
        next_interval_days = 1
    else:
        next_repetitions = current_repetitions + 1
        if next_repetitions == 1:
            next_interval_days = 1
        elif next_repetitions == 2:
            next_interval_days = 6
        else:
            next_interval_days = max(1, round(current_interval_days * updated_ease))

    next_review_at = now_utc + timedelta(days=next_interval_days)
    return SpacedRepetitionUpdate(
        repetition_count=next_repetitions,
        interval_days=next_interval_days,
        ease_factor=updated_ease,
        quality_score=clamped_quality,
        next_review_at=next_review_at,
    )


def get_topic_priority_weight(role_track: RoleTrackId, topic_name: str) -> float:
    """Return the priority multiplier for a topic under the selected target role track."""

    track_weights = ROLE_TRACK_TOPIC_WEIGHTS.get(
        role_track, ROLE_TRACK_TOPIC_WEIGHTS["default_balanced"]
    )
    return track_weights.get(topic_name, 1.0)


def get_system_design_tie_in(role_track: RoleTrackId) -> str:
    """Return concise role-specific architectural context for a problem."""

    return ROLE_SYSTEM_DESIGN_TIE_INS.get(
        role_track, ROLE_SYSTEM_DESIGN_TIE_INS["default_balanced"]
    )
