"""Hugging Face Datasets Server streaming provider (zero multi-GB local downloads)."""

from __future__ import annotations

import ast
import json
import re
from typing import Any

import httpx

from app.schemas.api_schemas import (
    ProblemDetail,
    ProblemExample,
    ProblemSummary,
    TestCaseDefinition,
)
from app.services.providers.base_provider import (
    ProblemProviderPlugin,
    map_tags_to_roadmap_topic,
    normalize_difficulty_label,
)

HUGGINGFACE_DATASETS_SERVER_ROWS_URL = "https://datasets-server.huggingface.co/rows"
HUGGINGFACE_DATASETS_SERVER_SEARCH_URL = "https://datasets-server.huggingface.co/search"


def _strip_html_tags(raw_text: str) -> str:
    """Convert basic HTML problem markup into readable Markdown prose."""

    cleaned = re.sub(r"<br\s*/?>", "\n", raw_text, flags=re.IGNORECASE)
    cleaned = re.sub(r"</p\s*>", "\n\n", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<code\s*>|</code>", "`", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<strong\s*>|</strong>|<b>|</b>", "**", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    return cleaned.strip()


def _extract_examples_from_markdown(statement_markdown: str) -> list[ProblemExample]:
    """Parse standard `Example N:` sections from streamed problem statements."""

    example_matches = re.findall(
        r"Example\s*(\d+)\s*:?\s*\n+(.*?)(?=\n\s*Example\s*\d+|\n\s*Constraints|\Z)",
        statement_markdown,
        flags=re.IGNORECASE | re.DOTALL,
    )
    examples: list[ProblemExample] = []
    for example_number, block_text in example_matches[:4]:
        input_match = re.search(r"Input\s*:\s*(.+)", block_text, flags=re.IGNORECASE)
        output_match = re.search(r"Output\s*:\s*(.+)", block_text, flags=re.IGNORECASE)
        explanation_match = re.search(
            r"Explanation\s*:\s*(.+)", block_text, flags=re.IGNORECASE | re.DOTALL
        )
        if input_match or output_match:
            examples.append(
                ProblemExample(
                    example_label=f"Example {example_number}",
                    input_text=input_match.group(1).strip() if input_match else "",
                    output_text=output_match.group(1).strip() if output_match else "",
                    explanation=explanation_match.group(1).strip() if explanation_match else "",
                )
            )
    return examples


def _extract_constraints_from_markdown(statement_markdown: str) -> list[str]:
    """Extract bulleted constraints lines from a problem description."""

    constraints_section = re.search(
        r"Constraints\s*:?\s*\n+(.*?)(?=\n\n[A-Z]|\Z)",
        statement_markdown,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not constraints_section:
        return []
    extracted_lines: list[str] = []
    for raw_line in constraints_section.group(1).splitlines():
        cleaned_line = raw_line.strip().lstrip("-*").strip()
        if cleaned_line:
            extracted_lines.append(cleaned_line)
    return extracted_lines[:10]


def _extract_entry_function_name(starter_code: str, raw_entry_point: str = "") -> str:
    """Resolve the callable method or function name from starter code or dataset metadata."""

    if raw_entry_point.strip():
        candidate = raw_entry_point.strip().split(".")[-1]
        if candidate.isidentifier():
            return candidate
    function_match = re.search(r"def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", starter_code)
    if function_match:
        return function_match.group(1)
    return "solve"


def _parse_input_output_cases(raw_input_output: Any) -> list[TestCaseDefinition]:
    """Convert dataset test-case columns into normalized `TestCaseDefinition` items."""

    if raw_input_output is None:
        return []

    parsed_cases: Any = raw_input_output
    if isinstance(raw_input_output, str):
        stripped = raw_input_output.strip()
        if not stripped:
            return []
        try:
            parsed_cases = json.loads(stripped)
        except json.JSONDecodeError:
            try:
                parsed_cases = ast.literal_eval(stripped)
            except (ValueError, SyntaxError):
                return []

    normalized_cases: list[TestCaseDefinition] = []
    if isinstance(parsed_cases, list):
        for case_index, case_entry in enumerate(parsed_cases[:10]):
            if not isinstance(case_entry, dict):
                continue
            raw_input = case_entry.get("input")
            raw_output = case_entry.get("output")
            input_payload: dict[str, Any] = {}
            raw_input_text = ""

            if isinstance(raw_input, dict):
                input_payload = raw_input
                raw_input_text = json.dumps(raw_input)
            elif isinstance(raw_input, str):
                raw_input_text = raw_input
                try:
                    decoded_input = json.loads(raw_input)
                    if isinstance(decoded_input, dict):
                        input_payload = decoded_input
                except json.JSONDecodeError:
                    pass
            else:
                raw_input_text = json.dumps(raw_input)

            expected_output: Any = raw_output
            expected_text = json.dumps(raw_output) if not isinstance(raw_output, str) else raw_output
            if isinstance(raw_output, str):
                try:
                    expected_output = json.loads(raw_output)
                except json.JSONDecodeError:
                    expected_output = raw_output

            normalized_cases.append(
                TestCaseDefinition(
                    test_case_id=f"hf-case-{case_index + 1}",
                    label=f"Case {case_index + 1}",
                    input_payload=input_payload,
                    raw_input_text=raw_input_text,
                    expected_output=expected_output,
                    expected_output_text=expected_text,
                    is_hidden=case_index >= 3,
                )
            )
    return normalized_cases


def _normalize_tag_list(raw_tags: Any) -> list[str]:
    """Normalize string or list tag representations into a clean string list."""

    if isinstance(raw_tags, list):
        return [str(tag).strip() for tag in raw_tags if str(tag).strip()]
    if isinstance(raw_tags, str):
        return [tag.strip() for tag in raw_tags.split(",") if tag.strip()]
    return []


class HuggingFaceDatasetProvider(ProblemProviderPlugin):
    """Streams DSA problems on-demand from the Hugging Face Datasets Server REST API."""

    provider_name = "huggingface"

    def __init__(
        self,
        primary_dataset: str = "newfacade/LeetCodeDataset",
        fallback_dataset: str = "greengerong/leetcode",
        api_token: str = "",
        timeout_seconds: float = 15.0,
    ) -> None:
        self._primary_dataset = primary_dataset
        self._fallback_dataset = fallback_dataset
        self._api_token = api_token.strip()
        self._timeout_seconds = timeout_seconds

    def _build_headers(self) -> dict[str, str]:
        if self._api_token:
            return {"Authorization": f"Bearer {self._api_token}"}
        return {}

    def _candidate_datasets(self) -> list[str]:
        candidates = [self._primary_dataset.strip()]
        fallback = self._fallback_dataset.strip()
        if fallback and fallback not in candidates:
            candidates.append(fallback)
        return [candidate for candidate in candidates if candidate]

    async def _request_rows_page(
        self,
        dataset_name: str,
        offset: int,
        length: int,
        search_query: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        """Query the Hugging Face Datasets Server `/rows` or `/search` endpoint."""

        target_url = (
            HUGGINGFACE_DATASETS_SERVER_SEARCH_URL
            if search_query
            else HUGGINGFACE_DATASETS_SERVER_ROWS_URL
        )
        query_params: dict[str, str | int] = {
            "dataset": dataset_name,
            "config": "default",
            "split": "train",
            "offset": max(0, offset),
            "length": min(max(1, length), 100),
        }
        if search_query:
            query_params["query"] = search_query

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as http_client:
            response = await http_client.get(
                target_url, params=query_params, headers=self._build_headers()
            )
            response.raise_for_status()
            response_json = response.json()

        raw_rows = response_json.get("rows", [])
        parsed_rows = [
            entry.get("row", entry) for entry in raw_rows if isinstance(entry, dict)
        ]
        total_rows = int(response_json.get("num_rows_total", len(parsed_rows)))
        return parsed_rows, total_rows

    def _map_row_to_summary(
        self,
        row: dict[str, Any],
        dataset_name: str,
        row_index: int,
    ) -> ProblemSummary:
        raw_id = str(
            row.get("question_id")
            or row.get("task_id")
            or row.get("id")
            or row.get("slug")
            or row_index
        )
        title = str(
            row.get("title")
            or row.get("task_id", "").replace("-", " ").title()
            or f"Problem {raw_id}"
        ).strip()
        tags = _normalize_tag_list(row.get("tags") or row.get("topic_tags"))
        topic = map_tags_to_roadmap_topic(tags, title)
        difficulty = normalize_difficulty_label(row.get("difficulty"))
        encoded_external_id = f"{dataset_name}::{row_index}::{raw_id}"
        return ProblemSummary(
            problem_identifier=f"huggingface:{raw_id}",
            provider_name=self.provider_name,
            external_id=encoded_external_id,
            title=title,
            difficulty_label=difficulty,
            topic_category=topic,
            tags=tags,
            acceptance_hint=str(row.get("difficulty", "")),
        )

    def _map_row_to_detail(
        self,
        row: dict[str, Any],
        dataset_name: str,
        row_index: int,
    ) -> ProblemDetail:
        raw_id = str(
            row.get("question_id")
            or row.get("task_id")
            or row.get("id")
            or row.get("slug")
            or row_index
        )
        title = str(
            row.get("title")
            or row.get("task_id", "").replace("-", " ").title()
            or f"Problem {raw_id}"
        ).strip()
        raw_statement = str(
            row.get("problem_description")
            or row.get("content")
            or row.get("question")
            or row.get("prompt")
            or ""
        )
        statement_markdown = _strip_html_tags(raw_statement)
        default_starter = (
            "class Solution:\n"
            "    def solve(self, items: list[int]) -> int:\n"
            "        raise NotImplementedError\n"
        )
        starter_code = str(row.get("starter_code") or row.get("python") or default_starter)
        entry_point = _extract_entry_function_name(starter_code, str(row.get("entry_point", "")))
        tags = _normalize_tag_list(row.get("tags") or row.get("topic_tags"))
        topic = map_tags_to_roadmap_topic(tags, title)
        difficulty = normalize_difficulty_label(row.get("difficulty"))
        parsed_cases = _parse_input_output_cases(row.get("input_output"))
        public_cases = [case_item for case_item in parsed_cases if not case_item.is_hidden]
        hidden_cases = [case_item for case_item in parsed_cases if case_item.is_hidden]
        reference_solution = str(row.get("completion") or row.get("solution") or "").strip() or None

        return ProblemDetail(
            problem_identifier=f"huggingface:{raw_id}",
            provider_name=self.provider_name,
            external_id=f"{dataset_name}::{row_index}::{raw_id}",
            title=title,
            difficulty_label=difficulty,
            topic_category=topic,
            tags=tags,
            statement_markdown=statement_markdown,
            constraints=_extract_constraints_from_markdown(statement_markdown),
            examples=_extract_examples_from_markdown(statement_markdown),
            starter_code=starter_code,
            entry_function_name=entry_point,
            reference_solution=reference_solution,
            source_url=f"https://huggingface.co/datasets/{dataset_name}",
            public_test_cases=public_cases,
            hidden_test_cases=hidden_cases,
        )

    async def list_problems(
        self,
        topic_filter: str | None = None,
        difficulty_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[ProblemSummary], int, list[str]]:
        notices: list[str] = []
        fetch_length = min(max(limit * 2, 20), 60)

        for dataset_name in self._candidate_datasets():
            try:
                rows, total_rows = await self._request_rows_page(
                    dataset_name=dataset_name,
                    offset=offset,
                    length=fetch_length,
                    search_query=search_query,
                )
                summaries: list[ProblemSummary] = []
                for local_index, row in enumerate(rows):
                    summary = self._map_row_to_summary(row, dataset_name, offset + local_index)
                    if topic_filter and summary.topic_category.lower() != topic_filter.lower():
                        continue
                    if (
                        difficulty_filter
                        and summary.difficulty_label.lower() != difficulty_filter.lower()
                    ):
                        continue
                    summaries.append(summary)
                    if len(summaries) >= limit:
                        break
                if summaries or not topic_filter:
                    return summaries, total_rows, notices
            except Exception as dataset_error:
                notices.append(
                    f"Hugging Face dataset '{dataset_name}' unreachable: {dataset_error}"
                )
        return [], 0, notices

    async def fetch_problem_detail(self, external_id: str) -> ProblemDetail | None:
        if "::" not in external_id:
            return None
        parts = external_id.split("::")
        dataset_name = parts[0]
        try:
            row_index = int(parts[1])
        except ValueError:
            return None

        try:
            rows, _ = await self._request_rows_page(
                dataset_name=dataset_name,
                offset=row_index,
                length=1,
            )
            if not rows:
                return None
            return self._map_row_to_detail(rows[0], dataset_name, row_index)
        except Exception:
            return None
