"""Isolated Python execution harness run inside the sandbox container or subprocess.

Reads a single JSON payload from stdin containing user source code, target function name,
test cases, and memory limit, then emits a structured JSON result line prefixed with a
sentinel marker so user stdout never corrupts the protocol response.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import time
import traceback
import tracemalloc
import typing
from typing import Any

RESULT_SENTINEL = "__DSA_TRAINER_SANDBOX_RESULT__:"
MAX_CAPTURE_CHARACTERS = 16384


def _apply_posix_memory_limit(memory_limit_megabytes: int) -> None:
    """Enforce address-space memory ceiling on Linux sandbox containers."""

    try:
        import resource

        limit_bytes = max(64, memory_limit_megabytes) * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))
    except Exception:
        return


def _resolve_callable(namespace: dict[str, Any], entry_function_name: str) -> Any | None:
    """Locate either a top-level function or a method on `Solution`."""

    direct_symbol = namespace.get(entry_function_name)
    if callable(direct_symbol):
        return direct_symbol

    solution_class = namespace.get("Solution")
    if isinstance(solution_class, type):
        solution_instance = solution_class()
        bound_method = getattr(solution_instance, entry_function_name, None)
        if callable(bound_method):
            return bound_method

    fallback_symbol = namespace.get("solve")
    if callable(fallback_symbol):
        return fallback_symbol
    return None


def _normalize_for_comparison(value: Any) -> Any:
    """Normalize tuples/lists recursively for stable JSON-oriented equality checks."""

    if isinstance(value, tuple):
        return [_normalize_for_comparison(item) for item in value]
    if isinstance(value, list):
        return [_normalize_for_comparison(item) for item in value]
    return value


def _truncate_text(raw_text: str) -> str:
    """Guard against unbounded stdout/stderr dumps."""

    if len(raw_text) <= MAX_CAPTURE_CHARACTERS:
        return raw_text
    return raw_text[:MAX_CAPTURE_CHARACTERS] + "\n...[truncated]"


def execute_payload(request_payload: dict[str, Any]) -> dict[str, Any]:
    """Compile and evaluate user code against every provided test case."""

    source_code = str(request_payload.get("source_code", ""))
    entry_function_name = str(request_payload.get("entry_function_name", "solve"))
    test_cases = list(request_payload.get("test_cases", []))
    memory_limit_mb = int(request_payload.get("memory_limit_mb", 256))

    _apply_posix_memory_limit(memory_limit_mb)
    tracemalloc.start()
    overall_start = time.perf_counter()

    execution_namespace: dict[str, Any] = {
        "__name__": "__main__",
        "Any": typing.Any,
        "Optional": typing.Optional,
        "List": typing.List,  # noqa: UP006 - legacy LeetCode starter compatibility
        "Dict": typing.Dict,  # noqa: UP006 - legacy LeetCode starter compatibility
        "Set": typing.Set,  # noqa: UP006 - legacy LeetCode starter compatibility
        "Tuple": typing.Tuple,  # noqa: UP006 - legacy LeetCode starter compatibility
    }

    compilation_stdout = io.StringIO()
    compilation_stderr = io.StringIO()
    test_results: list[dict[str, Any]] = []

    try:
        compiled_code = compile(source_code, "<candidate_solution>", "exec")
        with (
            contextlib.redirect_stdout(compilation_stdout),
            contextlib.redirect_stderr(compilation_stderr),
        ):
            exec(compiled_code, execution_namespace)
    except Exception:
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        elapsed_ms = (time.perf_counter() - overall_start) * 1000.0
        formatted_error = traceback.format_exc(limit=6)
        return {
            "passed_all_tests": False,
            "passed_test_count": 0,
            "total_test_count": len(test_cases),
            "elapsed_milliseconds": round(elapsed_ms, 3),
            "peak_memory_kilobytes": max(1, int(peak_bytes // 1024)),
            "stdout_output": _truncate_text(compilation_stdout.getvalue()),
            "stderr_output": _truncate_text(formatted_error),
            "test_results": [
                {
                    "test_case_id": str(test_case.get("test_case_id", index)),
                    "label": str(test_case.get("label", f"Test {index + 1}")),
                    "is_hidden": bool(test_case.get("is_hidden", False)),
                    "passed": False,
                    "input_preview": str(test_case.get("raw_input_text", "")),
                    "expected_preview": str(test_case.get("expected_output_text", "")),
                    "actual_preview": "",
                    "stdout_output": "",
                    "error_message": formatted_error,
                    "elapsed_milliseconds": 0.0,
                }
                for index, test_case in enumerate(test_cases)
            ],
        }

    target_callable = _resolve_callable(execution_namespace, entry_function_name)
    combined_stdout_parts: list[str] = []
    if compilation_stdout.getvalue():
        combined_stdout_parts.append(compilation_stdout.getvalue())

    if not test_cases:
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        elapsed_ms = (time.perf_counter() - overall_start) * 1000.0
        return {
            "passed_all_tests": target_callable is not None,
            "passed_test_count": 1 if target_callable is not None else 0,
            "total_test_count": 0,
            "elapsed_milliseconds": round(elapsed_ms, 3),
            "peak_memory_kilobytes": max(1, int(peak_bytes // 1024)),
            "stdout_output": _truncate_text("".join(combined_stdout_parts)),
            "stderr_output": _truncate_text(compilation_stderr.getvalue()),
            "test_results": [],
        }

    passed_count = 0
    for index, test_case in enumerate(test_cases):
        case_start = time.perf_counter()
        case_stdout = io.StringIO()
        input_payload = test_case.get("input_payload") or {}
        raw_input_text = str(test_case.get("raw_input_text", ""))
        expected_output = test_case.get("expected_output")
        expected_text = str(test_case.get("expected_output_text", ""))
        is_hidden = bool(test_case.get("is_hidden", False))

        if not expected_text and expected_output is not None:
            expected_text = json.dumps(expected_output)

        if target_callable is None and raw_input_text:
            case_stdin = io.StringIO(raw_input_text)
            previous_stdin = sys.stdin
            try:
                sys.stdin = case_stdin
                with contextlib.redirect_stdout(case_stdout):
                    exec(compile(source_code, "<candidate_solution>", "exec"), {"__name__": "__main__"})
                actual_output = case_stdout.getvalue().strip()
                passed = actual_output == expected_text.strip()
                if passed:
                    passed_count += 1
                test_results.append(
                    {
                        "test_case_id": str(test_case.get("test_case_id", index)),
                        "label": str(test_case.get("label", f"Test {index + 1}")),
                        "is_hidden": is_hidden,
                        "passed": passed,
                        "input_preview": "[hidden]" if is_hidden else raw_input_text,
                        "expected_preview": "[hidden]" if is_hidden else expected_text,
                        "actual_preview": "[hidden]" if is_hidden and not passed else actual_output,
                        "stdout_output": _truncate_text(case_stdout.getvalue()),
                        "error_message": None,
                        "elapsed_milliseconds": round((time.perf_counter() - case_start) * 1000.0, 3),
                    }
                )
            except Exception:
                test_results.append(
                    {
                        "test_case_id": str(test_case.get("test_case_id", index)),
                        "label": str(test_case.get("label", f"Test {index + 1}")),
                        "is_hidden": is_hidden,
                        "passed": False,
                        "input_preview": "[hidden]" if is_hidden else raw_input_text,
                        "expected_preview": "[hidden]" if is_hidden else expected_text,
                        "actual_preview": "",
                        "stdout_output": _truncate_text(case_stdout.getvalue()),
                        "error_message": traceback.format_exc(limit=6),
                        "elapsed_milliseconds": round((time.perf_counter() - case_start) * 1000.0, 3),
                    }
                )
            finally:
                sys.stdin = previous_stdin
            continue

        if target_callable is None:
            test_results.append(
                {
                    "test_case_id": str(test_case.get("test_case_id", index)),
                    "label": str(test_case.get("label", f"Test {index + 1}")),
                    "is_hidden": is_hidden,
                    "passed": False,
                    "input_preview": "[hidden]" if is_hidden else json.dumps(input_payload),
                    "expected_preview": "[hidden]" if is_hidden else expected_text,
                    "actual_preview": "",
                    "stdout_output": "",
                    "error_message": (
                        f"Callable '{entry_function_name}' was not found at module level "
                        "or inside class `Solution`."
                    ),
                    "elapsed_milliseconds": round((time.perf_counter() - case_start) * 1000.0, 3),
                }
            )
            continue

        try:
            with contextlib.redirect_stdout(case_stdout):
                if isinstance(input_payload, dict) and input_payload:
                    actual_value = target_callable(**input_payload)
                elif isinstance(input_payload, list):
                    actual_value = target_callable(*input_payload)
                elif raw_input_text:
                    parsed_input = json.loads(raw_input_text)
                    if isinstance(parsed_input, dict):
                        actual_value = target_callable(**parsed_input)
                    elif isinstance(parsed_input, list):
                        actual_value = target_callable(*parsed_input)
                    else:
                        actual_value = target_callable(parsed_input)
                else:
                    actual_value = target_callable()

            normalized_actual = _normalize_for_comparison(actual_value)
            normalized_expected = _normalize_for_comparison(expected_output)
            passed = normalized_actual == normalized_expected
            if passed:
                passed_count += 1
            actual_preview = json.dumps(normalized_actual)
            stdout_text = case_stdout.getvalue()
            if stdout_text:
                combined_stdout_parts.append(stdout_text)

            test_results.append(
                {
                    "test_case_id": str(test_case.get("test_case_id", index)),
                    "label": str(test_case.get("label", f"Test {index + 1}")),
                    "is_hidden": is_hidden,
                    "passed": passed,
                    "input_preview": "[hidden]" if is_hidden else (
                        raw_input_text or json.dumps(input_payload)
                    ),
                    "expected_preview": "[hidden]" if is_hidden else expected_text,
                    "actual_preview": "[hidden]" if is_hidden and not passed else actual_preview,
                    "stdout_output": "" if is_hidden else _truncate_text(stdout_text),
                    "error_message": None,
                    "elapsed_milliseconds": round((time.perf_counter() - case_start) * 1000.0, 3),
                }
            )
        except Exception:
            test_results.append(
                {
                    "test_case_id": str(test_case.get("test_case_id", index)),
                    "label": str(test_case.get("label", f"Test {index + 1}")),
                    "is_hidden": is_hidden,
                    "passed": False,
                    "input_preview": "[hidden]" if is_hidden else (
                        raw_input_text or json.dumps(input_payload)
                    ),
                    "expected_preview": "[hidden]" if is_hidden else expected_text,
                    "actual_preview": "",
                    "stdout_output": _truncate_text(case_stdout.getvalue()),
                    "error_message": traceback.format_exc(limit=6),
                    "elapsed_milliseconds": round((time.perf_counter() - case_start) * 1000.0, 3),
                }
            )

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    elapsed_ms = (time.perf_counter() - overall_start) * 1000.0
    return {
        "passed_all_tests": passed_count == len(test_cases),
        "passed_test_count": passed_count,
        "total_test_count": len(test_cases),
        "elapsed_milliseconds": round(elapsed_ms, 3),
        "peak_memory_kilobytes": max(1, int(peak_bytes // 1024)),
        "stdout_output": _truncate_text("".join(combined_stdout_parts)),
        "stderr_output": _truncate_text(compilation_stderr.getvalue()),
        "test_results": test_results,
    }


def main() -> None:
    """Entrypoint reading JSON from stdin and printing the sentinel-prefixed response."""

    raw_request = sys.stdin.read()
    request_payload = json.loads(raw_request)
    response_payload = execute_payload(request_payload)
    sys.stdout.write(f"\n{RESULT_SENTINEL}{json.dumps(response_payload)}\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
