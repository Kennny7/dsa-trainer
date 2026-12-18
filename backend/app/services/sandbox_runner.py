"""Safe Python execution orchestrator using Docker containers or restricted subprocesses."""

from __future__ import annotations

import ast
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

from app.core.configuration import SandboxExecutionMode, get_application_settings
from app.schemas.api_schemas import TestCaseDefinition, TestCaseExecutionResult

RESULT_SENTINEL = "__DSA_TRAINER_SANDBOX_RESULT__:"
SANDBOX_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "sandbox_entrypoint.py"
DISALLOWED_IMPORTS = frozenset(
    {
        "subprocess",
        "socket",
        "urllib",
        "http",
        "requests",
        "httpx",
        "ctypes",
        "multiprocessing",
        "shutil",
        "pathlib",
    }
)


class SandboxExecutionOutput(BaseModel):
    """Normalized execution output returned by any sandbox execution mode."""

    sandbox_backend: str
    passed_all_tests: bool = False
    passed_test_count: int = 0
    total_test_count: int = 0
    elapsed_milliseconds: float = 0.0
    peak_memory_kilobytes: int = 0
    timed_out: bool = False
    stdout_output: str = ""
    stderr_output: str = ""
    test_results: list[TestCaseExecutionResult] = Field(default_factory=list)


def validate_restricted_imports(source_code: str) -> str | None:
    """Block high-risk network/process modules when running in local subprocess fallback."""

    try:
        syntax_tree = ast.parse(source_code)
    except SyntaxError:
        return None

    for node in ast.walk(syntax_tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_module = alias.name.split(".")[0]
                if root_module in DISALLOWED_IMPORTS:
                    return (
                        f"Import '{root_module}' is restricted in the local sandbox runner. "
                        "Use standard algorithmic libraries or enable Docker isolation."
                    )
        elif isinstance(node, ast.ImportFrom) and node.module:
            root_module = node.module.split(".")[0]
            if root_module in DISALLOWED_IMPORTS:
                return (
                    f"Import from '{root_module}' is restricted in the local sandbox runner. "
                    "Use standard algorithmic libraries or enable Docker isolation."
                )
    return None


def _parse_sentinel_output(
    raw_stdout: str,
    raw_stderr: str,
    sandbox_backend: str,
    test_cases: list[TestCaseDefinition],
) -> SandboxExecutionOutput:
    """Extract the structured JSON payload emitted by `sandbox_entrypoint.py`."""

    sentinel_index = raw_stdout.rfind(RESULT_SENTINEL)
    if sentinel_index == -1:
        return SandboxExecutionOutput(
            sandbox_backend=sandbox_backend,
            passed_all_tests=False,
            passed_test_count=0,
            total_test_count=len(test_cases),
            stdout_output=raw_stdout[:8000],
            stderr_output=raw_stderr[:8000] or "Sandbox exited without returning a structured payload.",
            test_results=[
                TestCaseExecutionResult(
                    test_case_id=test_case.test_case_id,
                    label=test_case.label,
                    is_hidden=test_case.is_hidden,
                    passed=False,
                    error_message=raw_stderr[:2000] or "Sandbox execution failed.",
                )
                for test_case in test_cases
            ],
        )

    json_line = raw_stdout[sentinel_index + len(RESULT_SENTINEL) :].splitlines()[0].strip()
    parsed_payload = json.loads(json_line)
    parsed_results = [
        TestCaseExecutionResult.model_validate(entry)
        for entry in parsed_payload.get("test_results", [])
    ]
    return SandboxExecutionOutput(
        sandbox_backend=sandbox_backend,
        passed_all_tests=bool(parsed_payload.get("passed_all_tests", False)),
        passed_test_count=int(parsed_payload.get("passed_test_count", 0)),
        total_test_count=int(parsed_payload.get("total_test_count", len(test_cases))),
        elapsed_milliseconds=float(parsed_payload.get("elapsed_milliseconds", 0.0)),
        peak_memory_kilobytes=int(parsed_payload.get("peak_memory_kilobytes", 0)),
        stdout_output=str(parsed_payload.get("stdout_output", "")),
        stderr_output=str(parsed_payload.get("stderr_output", "")) or raw_stderr[:4000],
        test_results=parsed_results,
    )


def _execute_subprocess_sync(
    command_args: list[str],
    payload_bytes: bytes,
    timeout_seconds: float,
    sandbox_backend: str,
    test_cases: list[TestCaseDefinition],
    working_directory: str | None = None,
) -> SandboxExecutionOutput:
    """Run the sandbox command synchronously inside a worker thread with hard timeout."""

    minimal_environment = {
        "PYTHONUNBUFFERED": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
    }
    try:
        completed_process = subprocess.run(
            command_args,
            input=payload_bytes,
            capture_output=True,
            timeout=timeout_seconds,
            cwd=working_directory,
            env=minimal_environment if sandbox_backend == "subprocess_restricted" else None,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return SandboxExecutionOutput(
            sandbox_backend=sandbox_backend,
            passed_all_tests=False,
            passed_test_count=0,
            total_test_count=len(test_cases),
            elapsed_milliseconds=round(timeout_seconds * 1000.0, 2),
            timed_out=True,
            stderr_output=f"Time Limit Exceeded ({timeout_seconds:.1f}s limit).",
            test_results=[
                TestCaseExecutionResult(
                    test_case_id=test_case.test_case_id,
                    label=test_case.label,
                    is_hidden=test_case.is_hidden,
                    passed=False,
                    error_message=f"Time Limit Exceeded ({timeout_seconds:.1f}s limit).",
                )
                for test_case in test_cases
            ],
        )

    decoded_stdout = completed_process.stdout.decode("utf-8", errors="replace")
    decoded_stderr = completed_process.stderr.decode("utf-8", errors="replace")
    return _parse_sentinel_output(
        decoded_stdout, decoded_stderr, sandbox_backend, test_cases
    )


async def check_sandbox_availability(mode: SandboxExecutionMode | None = None) -> tuple[bool, str]:
    """Probe whether Docker sandbox container or local subprocess fallback is ready."""

    settings = get_application_settings()
    selected_mode = mode or settings.sandbox_mode
    docker_binary = shutil.which("docker")
    if selected_mode in {"docker_exec", "docker_ephemeral"} and docker_binary:
        try:
            probe_process = await asyncio.to_thread(
                subprocess.run,
                [docker_binary, "inspect", "-f", "{{.State.Running}}", settings.sandbox_container_name],
                capture_output=True,
                timeout=3.0,
                check=False,
            )
            if probe_process.returncode == 0 and b"true" in probe_process.stdout.lower():
                return True, f"Docker sandbox container '{settings.sandbox_container_name}' running"
            if selected_mode == "docker_ephemeral":
                return True, f"Docker CLI available for ephemeral image '{settings.sandbox_image_name}'"
            return (
                False,
                "Docker sandbox container is stopped; restricted subprocess fallback will be used.",
            )
        except Exception as probe_error:
            return False, f"Docker sandbox probe failed: {probe_error}"
    return True, "Restricted Python subprocess sandbox ready"


async def run_python_in_sandbox(
    source_code: str,
    entry_function_name: str,
    test_cases: list[TestCaseDefinition],
    preferred_mode: SandboxExecutionMode | None = None,
    timeout_seconds: float | None = None,
    memory_limit_mb: int | None = None,
) -> SandboxExecutionOutput:
    """Execute user Python code in the highest-isolation sandbox available."""

    settings = get_application_settings()
    effective_mode = preferred_mode or settings.sandbox_mode
    effective_timeout = timeout_seconds or settings.sandbox_timeout_seconds
    effective_memory_mb = memory_limit_mb or settings.sandbox_memory_limit_mb

    payload_dict = {
        "source_code": source_code,
        "entry_function_name": entry_function_name,
        "test_cases": [test_case.model_dump() for test_case in test_cases],
        "memory_limit_mb": effective_memory_mb,
    }
    payload_bytes = json.dumps(payload_dict).encode("utf-8")

    docker_binary = shutil.which("docker")
    if effective_mode == "docker_exec" and docker_binary:
        command_args = [
            docker_binary,
            "exec",
            "-i",
            settings.sandbox_container_name,
            "python",
            "/sandbox/sandbox_entrypoint.py",
        ]
        probe_result = await asyncio.to_thread(
            subprocess.run,
            [docker_binary, "inspect", "-f", "{{.State.Running}}", settings.sandbox_container_name],
            capture_output=True,
            timeout=2.0,
            check=False,
        )
        if probe_result.returncode == 0 and b"true" in probe_result.stdout.lower():
            return await asyncio.to_thread(
                _execute_subprocess_sync,
                command_args,
                payload_bytes,
                effective_timeout,
                "docker_exec",
                test_cases,
            )

    if effective_mode == "docker_ephemeral" and docker_binary:
        command_args = [
            docker_binary,
            "run",
            "--rm",
            "-i",
            "--network=none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--pids-limit=64",
            f"--memory={effective_memory_mb}m",
            "--cpus=1.0",
            settings.sandbox_image_name,
            "python",
            "/sandbox/sandbox_entrypoint.py",
        ]
        return await asyncio.to_thread(
            _execute_subprocess_sync,
            command_args,
            payload_bytes,
            effective_timeout + 3.0,
            "docker_ephemeral",
            test_cases,
        )

    restricted_import_error = validate_restricted_imports(source_code)
    if restricted_import_error is not None:
        return SandboxExecutionOutput(
            sandbox_backend="subprocess_restricted",
            passed_all_tests=False,
            passed_test_count=0,
            total_test_count=len(test_cases),
            stderr_output=restricted_import_error,
            test_results=[
                TestCaseExecutionResult(
                    test_case_id=test_case.test_case_id,
                    label=test_case.label,
                    is_hidden=test_case.is_hidden,
                    passed=False,
                    error_message=restricted_import_error,
                )
                for test_case in test_cases
            ],
        )

    with tempfile.TemporaryDirectory(prefix="dsa_trainer_exec_") as temporary_directory:
        command_args = [sys.executable, "-I", str(SANDBOX_SCRIPT_PATH)]
        return await asyncio.to_thread(
            _execute_subprocess_sync,
            command_args,
            payload_bytes,
            effective_timeout,
            "subprocess_restricted",
            test_cases,
            temporary_directory,
        )
