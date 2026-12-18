"""Unit tests for the Python AST typing, paradigm, and complexity analyzer."""

from __future__ import annotations

from app.services.ast_analyzer import analyze_python_solution


def test_detects_statically_typed_oop_functional_hybrid() -> None:
    sample_source = """
from collections import OrderedDict

class LruCacheStore:
    def __init__(self, capacity: int) -> None:
        self._capacity: int = capacity
        self._entries: OrderedDict[int, int] = OrderedDict()

    def get_value(self, lookup_key: int) -> int | None:
        if lookup_key not in self._entries:
            return None
        self._entries.move_to_end(lookup_key)
        return self._entries[lookup_key]

    def export_keys(self) -> list[int]:
        return [entry_key for entry_key in self._entries]
"""
    report = analyze_python_solution(sample_source, problem_title="Design LRU Cache")
    assert report.syntax_valid is True
    assert report.typing_style == "Statically Typed"
    assert report.typing_score >= 90
    assert report.uses_modern_union_or_generics is True
    assert report.detected_paradigm == "Hybrid (OOP + Functional)"
    assert report.oop_recommendation is None
    assert "Ordered Hash Map (OrderedDict)" in report.auxiliary_structures_detected


def test_flags_dynamic_nested_loop_and_recommends_oop_for_trie() -> None:
    sample_source = """
def build_pairs(values, target):
    results = []
    for first_index in range(len(values)):
        for second_index in range(first_index + 1, len(values)):
            if values[first_index] + values[second_index] == target:
                results.append([first_index, second_index])
    return results
"""
    report = analyze_python_solution(
        sample_source,
        problem_title="Implement Trie Prefix Tree",
        problem_tags=["trie", "design"],
    )
    assert report.syntax_valid is True
    assert report.typing_style == "Dynamically Typed"
    assert report.max_loop_nesting_depth == 2
    assert report.estimated_time_complexity == "O(n^2)"
    assert report.oop_recommendation is not None


def test_detects_binary_search_halving_complexity() -> None:
    sample_source = """
def find_target_index(sorted_numbers: list[int], target_value: int) -> int:
    left_pointer = 0
    right_pointer = len(sorted_numbers) - 1
    while left_pointer <= right_pointer:
        middle_pointer = (left_pointer + right_pointer) // 2
        if sorted_numbers[middle_pointer] == target_value:
            return middle_pointer
        if sorted_numbers[middle_pointer] < target_value:
            left_pointer = middle_pointer + 1
        else:
            right_pointer = middle_pointer - 1
    return -1
"""
    report = analyze_python_solution(sample_source, problem_title="Binary Search")
    assert report.estimated_time_complexity == "O(log n)"
    assert report.estimated_space_complexity == "O(1)"
    assert report.typing_style == "Statically Typed"


def test_detects_unmemoized_branching_recursion_and_memoized_variant() -> None:
    exponential_source = """
def compute_fibonacci(step_number: int) -> int:
    if step_number <= 1:
        return step_number
    return compute_fibonacci(step_number - 1) + compute_fibonacci(step_number - 2)
"""
    exponential_report = analyze_python_solution(exponential_source)
    assert exponential_report.uses_recursion is True
    assert exponential_report.uses_memoization is False
    assert exponential_report.estimated_time_complexity == "O(2^n)"

    memoized_source = """
from functools import lru_cache

@lru_cache(maxsize=None)
def compute_fibonacci(step_number: int) -> int:
    if step_number <= 1:
        return step_number
    return compute_fibonacci(step_number - 1) + compute_fibonacci(step_number - 2)
"""
    memoized_report = analyze_python_solution(memoized_source)
    assert memoized_report.uses_memoization is True
    assert memoized_report.estimated_time_complexity == "O(n)"


def test_handles_syntax_errors_gracefully() -> None:
    report = analyze_python_solution("def broken_signature(value: int -> None:")
    assert report.syntax_valid is False
    assert report.syntax_error_message is not None


def test_flags_single_letter_variables_outside_matrix_coordinates() -> None:
    sample_source = """
def sum_values(nums: list[int], k: int) -> int:
    s = 0
    for value in nums:
        s += value * k
    return s
"""
    report = analyze_python_solution(sample_source)
    assert len(report.single_letter_variable_warnings) >= 2
