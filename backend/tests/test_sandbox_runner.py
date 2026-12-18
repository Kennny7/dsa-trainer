"""Unit tests for sandboxed Python execution and import guards."""

from __future__ import annotations

import pytest

from app.schemas.api_schemas import TestCaseDefinition
from app.services.sandbox_runner import (
    run_python_in_sandbox,
    validate_restricted_imports,
)


@pytest.mark.asyncio
async def test_executes_passing_solution_and_isolates_stdout() -> None:
    source_code = """
class Solution:
    def find_pair_indices(self, numbers: list[int], target: int) -> list[int]:
        print("debug trace message")
        seen_positions: dict[int, int] = {}
        for index, current_value in enumerate(numbers):
            complement = target - current_value
            if complement in seen_positions:
                return [seen_positions[complement], index]
            seen_positions[current_value] = index
        return []
"""
    test_cases = [
        TestCaseDefinition(
            test_case_id="case-1",
            label="Public 1",
            input_payload={"numbers": [2, 7, 11, 15], "target": 9},
            expected_output=[0, 1],
            expected_output_text="[0, 1]",
            is_hidden=False,
        ),
        TestCaseDefinition(
            test_case_id="case-2",
            label="Hidden 1",
            input_payload={"numbers": [3, 2, 4], "target": 6},
            expected_output=[1, 2],
            expected_output_text="[1, 2]",
            is_hidden=True,
        ),
    ]
    result = await run_python_in_sandbox(
        source_code=source_code,
        entry_function_name="find_pair_indices",
        test_cases=test_cases,
        preferred_mode="subprocess_restricted",
        timeout_seconds=3.0,
    )
    assert result.passed_all_tests is True
    assert result.passed_test_count == 2
    assert "debug trace message" in result.stdout_output
    assert result.peak_memory_kilobytes >= 1


@pytest.mark.asyncio
async def test_blocks_restricted_imports_in_subprocess_mode() -> None:
    dangerous_source = "import subprocess\n\ndef solve() -> int:\n    return 1\n"
    warning = validate_restricted_imports(dangerous_source)
    assert warning is not None
    result = await run_python_in_sandbox(
        source_code=dangerous_source,
        entry_function_name="solve",
        test_cases=[],
        preferred_mode="subprocess_restricted",
        timeout_seconds=2.0,
    )
    assert result.passed_all_tests is False
    assert "restricted" in result.stderr_output.lower()


@pytest.mark.asyncio
async def test_enforces_execution_timeout() -> None:
    infinite_loop_source = """
def solve() -> int:
    counter = 0
    while True:
        counter += 1
    return counter
"""
    test_cases = [
        TestCaseDefinition(
            test_case_id="timeout-case",
            label="Timeout Test",
            expected_output=1,
            expected_output_text="1",
        )
    ]
    result = await run_python_in_sandbox(
        source_code=infinite_loop_source,
        entry_function_name="solve",
        test_cases=test_cases,
        preferred_mode="subprocess_restricted",
        timeout_seconds=0.8,
    )
    assert result.timed_out is True
    assert result.passed_all_tests is False
