"""Unit tests for the SM-2 spaced-repetition scheduler and role weights."""

from __future__ import annotations

from datetime import UTC, datetime

from app.services.spaced_repetition import (
    compute_next_sm2_schedule,
    compute_quality_score,
    get_topic_priority_weight,
)


def test_sm2_progression_and_reset_on_failure() -> None:
    baseline_time = datetime(2026, 1, 1, tzinfo=UTC)
    first_pass = compute_next_sm2_schedule(
        current_repetitions=0,
        current_interval_days=1,
        current_ease_factor=2.5,
        quality_score=5,
        reference_timestamp=baseline_time,
    )
    assert first_pass.repetition_count == 1
    assert first_pass.interval_days == 1

    second_pass = compute_next_sm2_schedule(
        current_repetitions=first_pass.repetition_count,
        current_interval_days=first_pass.interval_days,
        current_ease_factor=first_pass.ease_factor,
        quality_score=5,
        reference_timestamp=baseline_time,
    )
    assert second_pass.repetition_count == 2
    assert second_pass.interval_days == 6

    third_pass = compute_next_sm2_schedule(
        current_repetitions=second_pass.repetition_count,
        current_interval_days=second_pass.interval_days,
        current_ease_factor=second_pass.ease_factor,
        quality_score=4,
        reference_timestamp=baseline_time,
    )
    assert third_pass.repetition_count == 3
    assert third_pass.interval_days >= 12

    failed_attempt = compute_next_sm2_schedule(
        current_repetitions=third_pass.repetition_count,
        current_interval_days=third_pass.interval_days,
        current_ease_factor=1.35,
        quality_score=1,
        reference_timestamp=baseline_time,
    )
    assert failed_attempt.repetition_count == 0
    assert failed_attempt.interval_days == 1
    assert failed_attempt.ease_factor >= 1.3


def test_quality_score_and_role_weights() -> None:
    assert compute_quality_score(True, 95, 1.0) == 5
    assert compute_quality_score(True, 60, 1.0) == 4
    assert compute_quality_score(True, 10, 1.0) == 3
    assert compute_quality_score(False, 90, 0.6) == 2
    assert compute_quality_score(False, 90, 0.2) == 1

    assert get_topic_priority_weight("optimization_dp", "Dynamic Programming") > (
        get_topic_priority_weight("foundations", "Dynamic Programming")
    )
    assert get_topic_priority_weight("foundations", "Arrays & Hashing") > (
        get_topic_priority_weight("optimization_dp", "Arrays & Hashing")
    )
