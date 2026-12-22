"""SM-2 spaced-repetition scheduler and all-purpose study-track curriculum weighting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.schemas.api_schemas import ALL_DSA_TOPICS, OnboardingPreset, RoleTrackId

STUDY_TRACK_TOPIC_WEIGHTS: dict[RoleTrackId, dict[str, float]] = {
    "core_algorithms": {
        "Graphs": 1.5,
        "Dynamic Programming": 1.5,
        "Trees": 1.45,
        "Backtracking": 1.35,
        "Binary Search": 1.3,
        "Heap / Priority Queue": 1.3,
        "Sliding Window": 1.25,
        "Arrays & Hashing": 1.25,
        "Two Pointers": 1.2,
        "Stack": 1.2,
        "Linked Lists": 1.15,
        "Tries": 1.15,
        "Greedy": 1.15,
    },
    "design_patterns": {
        "Arrays & Hashing": 1.6,
        "Tries": 1.5,
        "Linked Lists": 1.45,
        "Heap / Priority Queue": 1.4,
        "Stack": 1.35,
        "Sliding Window": 1.3,
        "Trees": 1.3,
        "Graphs": 1.25,
        "Binary Search": 1.2,
        "Two Pointers": 1.1,
        "Greedy": 1.05,
        "Dynamic Programming": 1.0,
        "Backtracking": 0.95,
    },
    "optimization_dp": {
        "Dynamic Programming": 1.65,
        "Graphs": 1.6,
        "Backtracking": 1.45,
        "Heap / Priority Queue": 1.4,
        "Greedy": 1.35,
        "Binary Search": 1.3,
        "Trees": 1.25,
        "Sliding Window": 1.2,
        "Tries": 1.15,
        "Two Pointers": 1.1,
        "Arrays & Hashing": 1.1,
        "Stack": 1.05,
        "Linked Lists": 0.95,
    },
    "foundations": {
        "Arrays & Hashing": 1.65,
        "Two Pointers": 1.5,
        "Sliding Window": 1.45,
        "Stack": 1.35,
        "Binary Search": 1.35,
        "Linked Lists": 1.25,
        "Trees": 1.25,
        "Greedy": 1.2,
        "Heap / Priority Queue": 1.1,
        "Tries": 1.0,
        "Graphs": 1.0,
        "Backtracking": 0.9,
        "Dynamic Programming": 0.85,
    },
    "default_balanced": {topic_name: 1.25 for topic_name in ALL_DSA_TOPICS},
}

STUDY_TRACK_SYSTEM_DESIGN_TIE_INS: dict[RoleTrackId, str] = {
    "core_algorithms": (
        "Engineering tie-in: Explain how your complexity scales to large inputs and where "
        "memory locality or early-exit invariants matter."
    ),
    "design_patterns": (
        "Design tie-in: Discuss invariant encapsulation, O(1) lookup/eviction bounds, "
        "and how this structure maps to caches, indexes, or schedulers."
    ),
    "optimization_dp": (
        "Optimization tie-in: Contrast top-down memoization vs bottom-up tabulation, "
        "state compression opportunities, and pruning conditions."
    ),
    "foundations": (
        "Problem-solving tie-in: Trace your edge cases on empty, single-element, "
        "duplicate, and boundary inputs before optimizing."
    ),
    "default_balanced": (
        "System tie-in: Articulate the trade-off between pre-processing time, auxiliary "
        "memory, and worst-case latency spikes."
    ),
}

DEFAULT_ONBOARDING_PRESETS: tuple[OnboardingPreset, ...] = (
    OnboardingPreset(
        preset_id="preset-core-algorithms",
        title="Core Algorithms & Data Structures",
        description="All-purpose readiness across Graphs, DP, Trees, and essential problem patterns.",
        skill_level="intermediate",
        target_role_track="core_algorithms",
        daily_target_problems=2,
        target_interview_weeks=8,
        topic_focus_list=list(ALL_DSA_TOPICS),
    ),
    OnboardingPreset(
        preset_id="preset-design-patterns",
        title="Design & Data Structure Patterns",
        description="Prioritizes Hash Maps, custom data structures, Tries, Heaps, and state design.",
        skill_level="intermediate",
        target_role_track="design_patterns",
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
        preset_id="preset-optimization-dp",
        title="Optimization & Dynamic Programming",
        description="Emphasizes dynamic programming, graph search, backtracking, heaps, and greedy proofs.",
        skill_level="advanced",
        target_role_track="optimization_dp",
        daily_target_problems=2,
        target_interview_weeks=8,
        topic_focus_list=[
            "Binary Search",
            "Heap / Priority Queue",
            "Backtracking",
            "Trees",
            "Graphs",
            "Dynamic Programming",
            "Greedy",
        ],
    ),
    OnboardingPreset(
        preset_id="preset-foundations",
        title="Foundations & Problem Solving",
        description="Builds fluency with arrays, hashing, pointers, sliding windows, stacks, and trees.",
        skill_level="beginner",
        target_role_track="foundations",
        daily_target_problems=2,
        target_interview_weeks=6,
        topic_focus_list=[
            "Arrays & Hashing",
            "Two Pointers",
            "Sliding Window",
            "Stack",
            "Binary Search",
            "Linked Lists",
            "Trees",
            "Greedy",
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


def normalize_study_track_id(raw_track_value: str | None) -> RoleTrackId:
    """Coerce persisted or unknown track identifiers to a valid study track ID."""

    if raw_track_value in STUDY_TRACK_TOPIC_WEIGHTS:
        return raw_track_value  # type: ignore[return-value]
    return "core_algorithms"


def get_topic_priority_weight(role_track: RoleTrackId, topic_name: str) -> float:
    """Return the priority multiplier for a topic under the selected study track."""

    track_weights = STUDY_TRACK_TOPIC_WEIGHTS.get(
        role_track, STUDY_TRACK_TOPIC_WEIGHTS["default_balanced"]
    )
    return track_weights.get(topic_name, 1.0)


def get_system_design_tie_in(role_track: RoleTrackId) -> str:
    """Return concise architectural context tailored to the selected study track."""

    return STUDY_TRACK_SYSTEM_DESIGN_TIE_INS.get(
        role_track, STUDY_TRACK_SYSTEM_DESIGN_TIE_INS["default_balanced"]
    )
