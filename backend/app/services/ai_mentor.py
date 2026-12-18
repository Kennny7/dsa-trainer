"""Pluggable Socratic AI Interview Mentor supporting self-hosted `/v1` and cloud LLM APIs."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.configuration import (
    MentorProviderName,
    build_chat_completions_url,
    build_models_listing_url,
    get_application_settings,
    normalize_openai_compatible_base_url,
)
from app.core.runtime_settings import EffectiveRuntimeConfiguration
from app.schemas.api_schemas import (
    AstAnalysisReport,
    MentorChatMessage,
    MentorChatRequest,
    MentorChatResponse,
    MentorProbeRequest,
    MentorProbeResponse,
)

HINT_STAGE_DIRECTIVES: dict[int, str] = {
    1: (
        "Stage 1 (Clarifying Questions & Edge Cases): Ask 2-3 crisp interviewer questions about "
        "constraints, duplicates, empty inputs, integer bounds, and mutability. Do NOT give the "
        "algorithm or code."
    ),
    2: (
        "Stage 2 (Brute-Force Intuition): Guide the candidate to articulate the naive baseline "
        "and its exact Big-O time/space bottleneck. Do NOT reveal the optimal data structure yet."
    ),
    3: (
        "Stage 3 (Data Structure / Invariant Hint): Drop a targeted nudge about the right data "
        "structure or invariant (without dumping code) and ask the candidate how it removes "
        "repeated work."
    ),
    4: (
        "Stage 4 (Optimal Pattern Reveal): Explain the optimal algorithmic pattern, state "
        "transitions or invariant steps, and target Big-O complexity in concise bullets. Keep "
        "implementation up to the candidate unless explicitly requested."
    ),
    5: (
        "Stage 5 (Line-by-Line Code Review): Review the candidate's submitted Python against "
        "idiomatic, Google-style type-hinted Python. Critique typing annotations, paradigm fit "
        "(OOP vs Procedural vs Functional), naming clarity, edge cases, and Big-O optimality."
    ),
}


def build_socratic_system_prompt(
    hint_stage: int,
    explicitly_reveal_solution: bool,
    ast_report: AstAnalysisReport | None,
) -> str:
    """Compose the strict Google-interviewer Socratic system instruction."""

    stage_directive = HINT_STAGE_DIRECTIVES.get(hint_stage, HINT_STAGE_DIRECTIVES[1])
    disclosure_rule = (
        "The candidate explicitly requested the full reference solution after exhausting hints. "
        "Provide a clean, fully type-hinted Python 3.12 solution with descriptive variable names "
        "and complexity proof."
        if explicitly_reveal_solution
        else "STRICT RULE: Never dump the full solution code. Keep responses focused, concise, "
        "and Socratic — end with one sharp follow-up question."
    )
    ast_context = ""
    if ast_report is not None:
        ast_context = (
            f"\nStatic AST Context: typing={ast_report.typing_style} ({ast_report.typing_score}%), "
            f"paradigm={ast_report.detected_paradigm}, "
            f"estimated_time={ast_report.estimated_time_complexity}, "
            f"estimated_space={ast_report.estimated_space_complexity}."
        )

    return (
        "You are a Principal Software Engineer conducting a top-tier Python DSA technical "
        "interview. Never use emojis. Use crisp technical prose and Google-style type-hinted "
        "Python when referencing snippets.\n"
        f"{stage_directive}\n"
        f"{disclosure_rule}{ast_context}"
    )


def build_socratic_user_prompt(request: MentorChatRequest) -> str:
    """Assemble the problem context, candidate code, and latest question."""

    code_block = request.user_code.strip() or "# Candidate has not written code yet."
    return (
        f"Problem: {request.problem_title} [{request.difficulty_label} | {request.topic_category}]\n"
        f"Summary:\n{request.problem_statement[:1800]}\n\n"
        f"Candidate Python Code:\n```python\n{code_block[:3500]}\n```\n\n"
        f"Candidate Message:\n{request.user_message}"
    )


def generate_offline_socratic_reply(request: MentorChatRequest) -> str:
    """Provide deterministic Socratic interview guidance when no LLM backend is reachable."""

    stage = request.requested_hint_stage
    ast_summary = ""
    if request.latest_ast_report is not None:
        report = request.latest_ast_report
        ast_summary = (
            f"\n\nAST Snapshot: `{report.typing_style}` ({report.typing_score}% annotated), "
            f"`{report.detected_paradigm}`, estimated `{report.estimated_time_complexity}` time / "
            f"`{report.estimated_space_complexity}` space."
        )

    if stage == 1:
        return (
            f"Before coding **{request.problem_title}**, let us lock down the contract:\n"
            "- What are the minimum and maximum input sizes, and can the input be empty?\n"
            "- Are duplicate values, negative numbers, or cycles possible?\n"
            "- Are you allowed to mutate the input structure in place, or should we preserve it?"
            f"{ast_summary}\n\n"
            "How would you answer those three constraints?"
        )
    if stage == 2:
        return (
            "Start with the simplest correct brute-force approach:\n"
            "- Which nested loop or exhaustive exploration guarantees correctness?\n"
            "- Exactly what repeated work makes that baseline slow as input size grows?"
            f"{ast_summary}\n\n"
            "State your brute-force Big-O time and space complexity before optimizing."
        )
    if stage == 3:
        return (
            f"Look closely at the core pattern for **{request.topic_category}**:\n"
            "- Could caching seen state in a hash map/set, maintaining a monotonic structure, "
            "or advancing two coordinated pointers avoid re-scanning elements?\n"
            "- What single invariant must remain true after every loop iteration?"
            f"{ast_summary}\n\n"
            "Which data structure gives you O(1) or O(log n) lookup for the missing piece?"
        )
    if stage == 4:
        return (
            f"Optimal Blueprint for **{request.problem_title}**:\n"
            "1. Define explicit Python 3.12 input/output type hints and guard empty edge cases.\n"
            "2. Choose the minimal auxiliary structure aligned with the problem invariant.\n"
            "3. Update state once per element or transition so each item is processed cleanly.\n"
            "4. Verify boundary cases (size 0, size 1, duplicates, sorted/reversed inputs)."
            f"{ast_summary}\n\n"
            "Try translating these four steps into typed Python and run the test suite."
        )
    return (
        "Offline Code Review Checklist:\n"
        "- Typing: Annotate every parameter and return value with modern Python "
        "(`list[int]`, `int | None`).\n"
        "- Paradigm: If managing stateful operations (cache, trie, iterator), encapsulate state in a class.\n"
        "- Naming: Use descriptive variable names so the invariant reads like prose.\n"
        "- Complexity: Confirm inner loops, recursion depth, and sorting calls match target bounds."
        f"{ast_summary}\n\n"
        "Connect an OpenAI-compatible server (or OpenAI/Anthropic/Gemini/Ollama) in Settings "
        "for full live line-by-line review."
    )


def _convert_history_for_openai_messages(
    system_prompt: str,
    conversation_history: list[MentorChatMessage],
    user_prompt: str,
) -> list[dict[str, str]]:
    """Format message history into OpenAI Chat Completions schema."""

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for history_message in conversation_history[-8:]:
        if history_message.sender_role in {"user", "assistant"}:
            messages.append(
                {
                    "role": history_message.sender_role,
                    "content": history_message.message_content,
                }
            )
    messages.append({"role": "user", "content": user_prompt})
    return messages


async def _call_openai_compatible_chat(
    raw_base_url: str,
    api_key: str,
    model_identifier: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
) -> tuple[str, str]:
    """Call any OpenAI-compatible `/v1/chat/completions` server (self-hosted or cloud)."""

    endpoint_url = build_chat_completions_url(raw_base_url)
    headers: dict[str, str] = {"Content-Type": "application/json"}
    cleaned_key = api_key.strip()
    if cleaned_key:
        headers["Authorization"] = f"Bearer {cleaned_key}"

    request_body: dict[str, Any] = {
        "model": model_identifier,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as http_client:
        response = await http_client.post(endpoint_url, headers=headers, json=request_body)
        response.raise_for_status()
        response_json = response.json()

    choices = response_json.get("choices") or []
    if not choices:
        raise ValueError("LLM server returned an empty choices array.")
    message_content = str(choices[0].get("message", {}).get("content", "")).strip()
    return message_content, endpoint_url


async def _call_anthropic_messages(
    base_url: str,
    api_key: str,
    model_identifier: str,
    system_prompt: str,
    conversation_history: list[MentorChatMessage],
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
) -> tuple[str, str]:
    """Call Anthropic's native `/v1/messages` API."""

    normalized_base = normalize_openai_compatible_base_url(base_url)
    endpoint_url = f"{normalized_base}/messages"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
    }
    messages: list[dict[str, str]] = [
        {"role": entry.sender_role, "content": entry.message_content}
        for entry in conversation_history[-8:]
        if entry.sender_role in {"user", "assistant"}
    ]
    messages.append({"role": "user", "content": user_prompt})
    request_body = {
        "model": model_identifier,
        "system": system_prompt,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as http_client:
        response = await http_client.post(endpoint_url, headers=headers, json=request_body)
        response.raise_for_status()
        response_json = response.json()

    content_blocks = response_json.get("content") or []
    text_parts = [
        str(block.get("text", "")) for block in content_blocks if block.get("type") == "text"
    ]
    return "\n".join(text_parts).strip(), endpoint_url


async def _call_gemini_generate_content(
    api_key: str,
    model_identifier: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
) -> tuple[str, str]:
    """Call Google Gemini REST `generateContent` API."""

    endpoint_url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_identifier}:generateContent"
    )
    request_body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as http_client:
        response = await http_client.post(
            endpoint_url,
            params={"key": api_key},
            json=request_body,
        )
        response.raise_for_status()
        response_json = response.json()

    candidates = response_json.get("candidates") or []
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    reply_text = "\n".join(str(part.get("text", "")) for part in parts).strip()
    return reply_text, endpoint_url


async def _call_ollama_chat(
    base_url: str,
    model_identifier: str,
    messages: list[dict[str, str]],
    temperature: float,
    timeout_seconds: float,
) -> tuple[str, str]:
    """Call Ollama's native `/api/chat` endpoint."""

    endpoint_url = f"{base_url.rstrip('/')}/api/chat"
    request_body = {
        "model": model_identifier,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as http_client:
        response = await http_client.post(endpoint_url, json=request_body)
        response.raise_for_status()
        response_json = response.json()

    reply_text = str(response_json.get("message", {}).get("content", "")).strip()
    return reply_text, endpoint_url


async def generate_mentor_reply(
    request: MentorChatRequest,
    runtime_config: EffectiveRuntimeConfiguration,
) -> MentorChatResponse:
    """Route a Socratic mentoring turn to the configured LLM backend with safe fallback."""

    settings = get_application_settings()
    active_provider: MentorProviderName = (
        request.override_provider or runtime_config.ai_mentor_provider
    )
    timeout_seconds = settings.ai_mentor_timeout_seconds
    system_prompt = build_socratic_system_prompt(
        hint_stage=request.requested_hint_stage,
        explicitly_reveal_solution=request.explicitly_reveal_solution,
        ast_report=request.latest_ast_report,
    )
    user_prompt = build_socratic_user_prompt(request)
    openai_messages = _convert_history_for_openai_messages(
        system_prompt, request.conversation_history, user_prompt
    )

    if active_provider == "offline_socratic":
        return MentorChatResponse(
            message=MentorChatMessage(
                sender_role="assistant",
                hint_stage=request.requested_hint_stage,
                provider_used="offline_socratic",
                model_used="deterministic-socratic-engine",
                message_content=generate_offline_socratic_reply(request),
                created_at=datetime.now(tz=UTC),
            ),
            used_fallback=False,
            active_hint_stage=request.requested_hint_stage,
            normalized_endpoint_url="",
        )

    selected_model = ""
    endpoint_url = ""
    try:
        if active_provider == "openai_compatible":
            base_url = request.override_base_url or runtime_config.openai_compatible_base_url
            selected_model = request.override_model or runtime_config.openai_compatible_model
            reply_text, endpoint_url = await _call_openai_compatible_chat(
                raw_base_url=base_url,
                api_key=runtime_config.openai_compatible_api_key,
                model_identifier=selected_model,
                messages=openai_messages,
                temperature=runtime_config.ai_mentor_temperature,
                max_tokens=runtime_config.ai_mentor_max_tokens,
                timeout_seconds=timeout_seconds,
            )
        elif active_provider == "openai":
            if not runtime_config.openai_api_key.strip():
                raise ValueError("OPENAI_API_KEY is not configured.")
            base_url = request.override_base_url or runtime_config.openai_base_url
            selected_model = request.override_model or runtime_config.openai_model
            reply_text, endpoint_url = await _call_openai_compatible_chat(
                raw_base_url=base_url,
                api_key=runtime_config.openai_api_key,
                model_identifier=selected_model,
                messages=openai_messages,
                temperature=runtime_config.ai_mentor_temperature,
                max_tokens=runtime_config.ai_mentor_max_tokens,
                timeout_seconds=timeout_seconds,
            )
        elif active_provider == "anthropic":
            if not runtime_config.anthropic_api_key.strip():
                raise ValueError("ANTHROPIC_API_KEY is not configured.")
            selected_model = request.override_model or runtime_config.anthropic_model
            reply_text, endpoint_url = await _call_anthropic_messages(
                base_url=runtime_config.anthropic_base_url,
                api_key=runtime_config.anthropic_api_key,
                model_identifier=selected_model,
                system_prompt=system_prompt,
                conversation_history=request.conversation_history,
                user_prompt=user_prompt,
                temperature=runtime_config.ai_mentor_temperature,
                max_tokens=runtime_config.ai_mentor_max_tokens,
                timeout_seconds=timeout_seconds,
            )
        elif active_provider == "gemini":
            if not runtime_config.gemini_api_key.strip():
                raise ValueError("GEMINI_API_KEY is not configured.")
            selected_model = request.override_model or runtime_config.gemini_model
            reply_text, endpoint_url = await _call_gemini_generate_content(
                api_key=runtime_config.gemini_api_key,
                model_identifier=selected_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=runtime_config.ai_mentor_temperature,
                max_tokens=runtime_config.ai_mentor_max_tokens,
                timeout_seconds=timeout_seconds,
            )
        else:
            base_url = request.override_base_url or runtime_config.ollama_base_url
            selected_model = request.override_model or runtime_config.ollama_model
            reply_text, endpoint_url = await _call_ollama_chat(
                base_url=base_url,
                model_identifier=selected_model,
                messages=openai_messages,
                temperature=runtime_config.ai_mentor_temperature,
                timeout_seconds=timeout_seconds,
            )

        if not reply_text:
            raise ValueError("Configured LLM returned an empty response.")

        return MentorChatResponse(
            message=MentorChatMessage(
                sender_role="assistant",
                hint_stage=request.requested_hint_stage,
                provider_used=active_provider,
                model_used=selected_model,
                message_content=reply_text,
                created_at=datetime.now(tz=UTC),
            ),
            used_fallback=False,
            active_hint_stage=request.requested_hint_stage,
            normalized_endpoint_url=endpoint_url,
        )
    except Exception as mentor_error:
        fallback_content = generate_offline_socratic_reply(request)
        return MentorChatResponse(
            message=MentorChatMessage(
                sender_role="assistant",
                hint_stage=request.requested_hint_stage,
                provider_used="offline_socratic",
                model_used="deterministic-socratic-fallback",
                message_content=fallback_content,
                created_at=datetime.now(tz=UTC),
            ),
            used_fallback=True,
            fallback_reason=f"{active_provider} unavailable ({mentor_error})",
            active_hint_stage=request.requested_hint_stage,
            normalized_endpoint_url=endpoint_url,
        )


async def probe_mentor_endpoint(
    probe_request: MentorProbeRequest,
    runtime_config: EffectiveRuntimeConfiguration,
) -> MentorProbeResponse:
    """Verify reachability and discover available models on any configured LLM endpoint."""

    start_time = time.perf_counter()
    provider = probe_request.provider

    if provider == "offline_socratic":
        return MentorProbeResponse(
            reachable=True,
            discovered_models=["deterministic-socratic-engine"],
            latency_milliseconds=0.0,
            detail="Offline Socratic mentor engine is always available.",
        )

    try:
        async with httpx.AsyncClient(timeout=4.0) as http_client:
            if provider in {"openai_compatible", "openai"}:
                raw_url = probe_request.base_url or (
                    runtime_config.openai_compatible_base_url
                    if provider == "openai_compatible"
                    else runtime_config.openai_base_url
                )
                models_url = build_models_listing_url(raw_url)
                api_key = probe_request.api_key or (
                    runtime_config.openai_compatible_api_key
                    if provider == "openai_compatible"
                    else runtime_config.openai_api_key
                )
                headers = {"Authorization": f"Bearer {api_key}"} if api_key.strip() else {}
                response = await http_client.get(models_url, headers=headers)
                response.raise_for_status()
                response_data = response.json()
                discovered = [
                    str(model_entry.get("id", ""))
                    for model_entry in response_data.get("data", [])
                    if model_entry.get("id")
                ]
                latency = (time.perf_counter() - start_time) * 1000.0
                return MentorProbeResponse(
                    reachable=True,
                    normalized_url=normalize_openai_compatible_base_url(raw_url),
                    discovered_models=discovered,
                    latency_milliseconds=round(latency, 1),
                    detail=f"Connected successfully; discovered {len(discovered)} model(s).",
                )

            if provider == "ollama":
                raw_url = (probe_request.base_url or runtime_config.ollama_base_url).rstrip("/")
                tags_url = f"{raw_url}/api/tags"
                response = await http_client.get(tags_url)
                response.raise_for_status()
                response_data = response.json()
                discovered = [
                    str(model_entry.get("name", ""))
                    for model_entry in response_data.get("models", [])
                    if model_entry.get("name")
                ]
                latency = (time.perf_counter() - start_time) * 1000.0
                return MentorProbeResponse(
                    reachable=True,
                    normalized_url=raw_url,
                    discovered_models=discovered,
                    latency_milliseconds=round(latency, 1),
                    detail=f"Ollama reachable; {len(discovered)} local model(s) loaded.",
                )

            if provider == "anthropic":
                has_key = bool((probe_request.api_key or runtime_config.anthropic_api_key).strip())
                return MentorProbeResponse(
                    reachable=has_key,
                    normalized_url=normalize_openai_compatible_base_url(
                        probe_request.base_url or runtime_config.anthropic_base_url
                    ),
                    discovered_models=[probe_request.model_identifier or runtime_config.anthropic_model],
                    latency_milliseconds=0.0,
                    detail="Anthropic API key configured." if has_key else "Anthropic API key is missing.",
                )

            has_gemini_key = bool((probe_request.api_key or runtime_config.gemini_api_key).strip())
            return MentorProbeResponse(
                reachable=has_gemini_key,
                normalized_url="https://generativelanguage.googleapis.com/v1beta",
                discovered_models=[probe_request.model_identifier or runtime_config.gemini_model],
                latency_milliseconds=0.0,
                detail="Gemini API key configured." if has_gemini_key else "Gemini API key is missing.",
            )
    except Exception as probe_error:
        latency = (time.perf_counter() - start_time) * 1000.0
        normalized = (
            normalize_openai_compatible_base_url(probe_request.base_url)
            if provider in {"openai_compatible", "openai"} and probe_request.base_url
            else probe_request.base_url
        )
        return MentorProbeResponse(
            reachable=False,
            normalized_url=normalized,
            latency_milliseconds=round(latency, 1),
            detail=f"Endpoint unreachable: {probe_error}",
        )
