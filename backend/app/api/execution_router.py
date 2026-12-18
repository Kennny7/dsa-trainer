"""Sandbox code execution, AST analysis, metrics recording, and WebSocket streaming endpoints."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.onboarding_router import fetch_or_create_primary_profile
from app.core.database import async_session_factory, get_database_session
from app.core.runtime_settings import shared_runtime_settings
from app.models.persistence_models import (
    ExecutionMetricRecord,
    SpacedRepetitionScheduleRecord,
    SubmissionRecord,
)
from app.schemas.api_schemas import (
    AstAnalysisReport,
    ExecuteCodeRequest,
    ExecuteCodeResponse,
    TestCaseDefinition,
)
from app.services.ast_analyzer import analyze_python_solution
from app.services.sandbox_runner import run_python_in_sandbox
from app.services.spaced_repetition import (
    compute_next_sm2_schedule,
    compute_quality_score,
)

execution_router = APIRouter(prefix="/api/v1/executions", tags=["Execution & AST"])


def _build_effective_test_cases(request: ExecuteCodeRequest) -> list[TestCaseDefinition]:
    """Combine problem test cases with an optional custom scratchpad input case."""

    test_cases = list(request.test_cases)
    if request.custom_input_text is not None and request.custom_input_text.strip():
        parsed_payload: dict[str, Any] = {}
        try:
            decoded = json.loads(request.custom_input_text)
            if isinstance(decoded, dict):
                parsed_payload = decoded
        except json.JSONDecodeError:
            parsed_payload = {}

        expected_value: Any = request.expected_output_text
        if request.expected_output_text is not None:
            try:
                expected_value = json.loads(request.expected_output_text)
            except json.JSONDecodeError:
                expected_value = request.expected_output_text

        test_cases = [
            TestCaseDefinition(
                test_case_id="custom-case-1",
                label="Custom Input",
                input_payload=parsed_payload,
                raw_input_text=request.custom_input_text,
                expected_output=expected_value,
                expected_output_text=request.expected_output_text or "",
                is_hidden=False,
            )
        ]
    elif not request.is_submission:
        test_cases = [case_item for case_item in test_cases if not case_item.is_hidden] or test_cases
    return test_cases


async def _execute_and_persist(
    request: ExecuteCodeRequest,
    database_session: AsyncSession,
) -> ExecuteCodeResponse:
    """Run AST static analysis, sandbox execution, and optional PostgreSQL persistence."""

    ast_report = analyze_python_solution(
        source_code=request.source_code,
        problem_title=request.problem_title,
        problem_tags=[request.topic_category],
    )
    effective_test_cases = _build_effective_test_cases(request)
    runtime_config = shared_runtime_settings.current

    sandbox_output = await run_python_in_sandbox(
        source_code=request.source_code,
        entry_function_name=request.entry_function_name,
        test_cases=effective_test_cases,
        preferred_mode=runtime_config.sandbox_mode,
        timeout_seconds=runtime_config.sandbox_timeout_seconds,
        memory_limit_mb=runtime_config.sandbox_memory_limit_mb,
    )

    execution_id = str(uuid.uuid4())
    next_review_at: datetime | None = None
    review_interval_days: int | None = None

    if request.is_submission:
        try:
            profile = await fetch_or_create_primary_profile(database_session)
            submission_record = SubmissionRecord(
                profile_id=profile.profile_id,
                problem_identifier=request.problem_identifier,
                provider_name=request.provider_name,
                problem_title=request.problem_title or request.problem_identifier,
                topic_category=request.topic_category,
                difficulty_label=request.difficulty_label,
                source_code=request.source_code,
                passed_all_tests=sandbox_output.passed_all_tests,
                passed_test_count=sandbox_output.passed_test_count,
                total_test_count=sandbox_output.total_test_count,
                detected_paradigm=ast_report.detected_paradigm,
                typing_style_score=ast_report.typing_score,
                estimated_time_complexity=ast_report.estimated_time_complexity,
                estimated_space_complexity=ast_report.estimated_space_complexity,
                ast_analysis_payload=ast_report.model_dump(mode="json"),
            )
            database_session.add(submission_record)
            await database_session.flush()
            execution_id = str(submission_record.submission_id)

            database_session.add(
                ExecutionMetricRecord(
                    submission_id=submission_record.submission_id,
                    sandbox_backend=sandbox_output.sandbox_backend,
                    elapsed_milliseconds=sandbox_output.elapsed_milliseconds,
                    peak_memory_kilobytes=sandbox_output.peak_memory_kilobytes,
                    stdout_byte_count=len(sandbox_output.stdout_output.encode("utf-8")),
                    timed_out=sandbox_output.timed_out,
                )
            )

            passed_ratio = (
                sandbox_output.passed_test_count / sandbox_output.total_test_count
                if sandbox_output.total_test_count > 0
                else (1.0 if sandbox_output.passed_all_tests else 0.0)
            )
            quality_score = compute_quality_score(
                passed_all_tests=sandbox_output.passed_all_tests,
                typing_score=ast_report.typing_score,
                passed_ratio=passed_ratio,
            )

            schedule_statement = select(SpacedRepetitionScheduleRecord).where(
                SpacedRepetitionScheduleRecord.profile_id == profile.profile_id,
                SpacedRepetitionScheduleRecord.problem_identifier == request.problem_identifier,
            )
            existing_schedule = (
                await database_session.execute(schedule_statement)
            ).scalar_one_or_none()

            if existing_schedule is None:
                sm2_update = compute_next_sm2_schedule(
                    current_repetitions=0,
                    current_interval_days=1,
                    current_ease_factor=2.5,
                    quality_score=quality_score,
                )
                existing_schedule = SpacedRepetitionScheduleRecord(
                    profile_id=profile.profile_id,
                    problem_identifier=request.problem_identifier,
                    problem_title=request.problem_title or request.problem_identifier,
                    topic_category=request.topic_category,
                    difficulty_label=request.difficulty_label,
                    repetition_count=sm2_update.repetition_count,
                    interval_days=sm2_update.interval_days,
                    ease_factor=sm2_update.ease_factor,
                    last_quality_score=sm2_update.quality_score,
                    solved_at_least_once=sandbox_output.passed_all_tests,
                    next_review_at=sm2_update.next_review_at,
                )
                database_session.add(existing_schedule)
            else:
                sm2_update = compute_next_sm2_schedule(
                    current_repetitions=existing_schedule.repetition_count,
                    current_interval_days=existing_schedule.interval_days,
                    current_ease_factor=existing_schedule.ease_factor,
                    quality_score=quality_score,
                )
                existing_schedule.repetition_count = sm2_update.repetition_count
                existing_schedule.interval_days = sm2_update.interval_days
                existing_schedule.ease_factor = sm2_update.ease_factor
                existing_schedule.last_quality_score = sm2_update.quality_score
                existing_schedule.solved_at_least_once = (
                    existing_schedule.solved_at_least_once or sandbox_output.passed_all_tests
                )
                existing_schedule.next_review_at = sm2_update.next_review_at

            next_review_at = sm2_update.next_review_at
            review_interval_days = sm2_update.interval_days
            await database_session.commit()
        except Exception:
            await database_session.rollback()

    return ExecuteCodeResponse(
        execution_id=execution_id,
        is_submission=request.is_submission,
        sandbox_backend=sandbox_output.sandbox_backend,
        passed_all_tests=sandbox_output.passed_all_tests,
        passed_test_count=sandbox_output.passed_test_count,
        total_test_count=sandbox_output.total_test_count,
        elapsed_milliseconds=sandbox_output.elapsed_milliseconds,
        peak_memory_kilobytes=sandbox_output.peak_memory_kilobytes,
        timed_out=sandbox_output.timed_out,
        stderr_output=sandbox_output.stderr_output,
        stdout_output=sandbox_output.stdout_output,
        test_results=sandbox_output.test_results,
        ast_report=ast_report,
        next_review_scheduled_at=next_review_at,
        review_interval_days=review_interval_days,
    )


@execution_router.post("/analyze-ast", response_model=AstAnalysisReport)
async def analyze_code_ast_only(payload: dict[str, Any]) -> AstAnalysisReport:
    """Run real-time Python AST typing, paradigm, and Big-O complexity analysis."""

    source_code = str(payload.get("source_code", ""))
    problem_title = str(payload.get("problem_title", ""))
    raw_tags = payload.get("problem_tags") or []
    problem_tags = [str(tag) for tag in raw_tags if isinstance(tag, str)]
    return analyze_python_solution(
        source_code=source_code,
        problem_title=problem_title,
        problem_tags=problem_tags,
    )


@execution_router.post("/run", response_model=ExecuteCodeResponse)
async def execute_code_submission(
    request: ExecuteCodeRequest,
    database_session: AsyncSession = Depends(get_database_session),
) -> ExecuteCodeResponse:
    """Execute user Python code in the sandbox and return tests, metrics, and AST feedback."""

    return await _execute_and_persist(request, database_session)


@execution_router.websocket("/ws")
async def stream_code_execution_websocket(websocket: WebSocket) -> None:
    """Stream real-time execution lifecycle events over WebSocket to the IDE console."""

    await websocket.accept()
    try:
        while True:
            raw_message = await websocket.receive_json()
            request = ExecuteCodeRequest.model_validate(raw_message)
            await websocket.send_json(
                {
                    "event": "stage",
                    "stage": "ast_analysis",
                    "message": "Inspecting Python AST typing annotations, paradigm, and loop depth...",
                }
            )
            active_sandbox_mode = shared_runtime_settings.current.sandbox_mode
            await websocket.send_json(
                {
                    "event": "stage",
                    "stage": "sandbox_execution",
                    "message": f"Running solution in '{active_sandbox_mode}' sandbox...",
                }
            )
            async with async_session_factory() as database_session:
                response = await _execute_and_persist(request, database_session)
            await websocket.send_json(
                {
                    "event": "completed",
                    "result": response.model_dump(mode="json"),
                }
            )
    except WebSocketDisconnect:
        return
    except Exception as websocket_error:
        try:
            await websocket.send_json(
                {"event": "error", "message": str(websocket_error)}
            )
        except Exception:
            return
