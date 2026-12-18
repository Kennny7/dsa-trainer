"""AtCoder / Kenkoooo Problems API optional provider plugin."""

from __future__ import annotations

import httpx

from app.schemas.api_schemas import ProblemDetail, ProblemSummary
from app.services.providers.base_provider import (
    ProblemProviderPlugin,
    map_tags_to_roadmap_topic,
    normalize_difficulty_label,
)


class AtCoderKenkooooProvider(ProblemProviderPlugin):
    """Fetches curated algorithmic challenges from the Kenkoooo AtCoder Problems API."""

    provider_name = "atcoder"

    def __init__(
        self,
        base_url: str = "https://kenkoooo.com/atcoder/resources",
        timeout_seconds: float = 12.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    async def list_problems(
        self,
        topic_filter: str | None = None,
        difficulty_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[ProblemSummary], int, list[str]]:
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as http_client:
                response = await http_client.get(f"{self._base_url}/problems.json")
                response.raise_for_status()
                raw_problems = response.json()

            if not isinstance(raw_problems, list):
                return [], 0, ["AtCoder Kenkoooo API returned an unexpected payload."]

            normalized_query = (search_query or "").strip().lower()
            summaries: list[ProblemSummary] = []

            for entry in raw_problems:
                problem_id = str(entry.get("id", "")).strip()
                contest_id = str(entry.get("contest_id", "")).strip()
                title = str(entry.get("title", "")).strip()
                problem_index = str(entry.get("problem_index", "")).strip()
                if not problem_id or not contest_id or not title:
                    continue
                if normalized_query and normalized_query not in title.lower():
                    continue
                difficulty = normalize_difficulty_label(problem_index)
                topic = map_tags_to_roadmap_topic([contest_id, problem_index], title)
                if topic_filter and topic.lower() != topic_filter.lower():
                    continue
                if difficulty_filter and difficulty.lower() != difficulty_filter.lower():
                    continue
                external_id = f"{contest_id}::{problem_id}"
                summaries.append(
                    ProblemSummary(
                        problem_identifier=f"atcoder:{problem_id}",
                        provider_name=self.provider_name,
                        external_id=external_id,
                        title=f"{title} ({contest_id.upper()} {problem_index})",
                        difficulty_label=difficulty,
                        topic_category=topic,
                        tags=["atcoder", contest_id],
                        acceptance_hint=f"Index {problem_index}",
                    )
                )
                if len(summaries) >= offset + limit:
                    break

            return summaries[offset : offset + limit], len(raw_problems), []
        except Exception as provider_error:
            return [], 0, [f"AtCoder Kenkoooo API unreachable: {provider_error}"]

    async def fetch_problem_detail(self, external_id: str) -> ProblemDetail | None:
        if "::" not in external_id:
            return None
        contest_id, problem_id = external_id.split("::", 1)
        source_url = f"https://atcoder.jp/contests/{contest_id}/tasks/{problem_id}"
        return ProblemDetail(
            problem_identifier=f"atcoder:{problem_id}",
            provider_name=self.provider_name,
            external_id=external_id,
            title=f"AtCoder Task {problem_id}",
            difficulty_label="Medium",
            topic_category="Arrays & Hashing",
            tags=["atcoder", contest_id],
            statement_markdown=(
                f"This challenge is sourced from the **AtCoder / Kenkoooo Public API**.\n\n"
                f"View the complete task description and sample cases at:\n{source_url}\n\n"
                "Draft and verify your type-hinted Python 3.12 solution in the editor."
            ),
            constraints=["Confirm AtCoder execution limits (usually 2s, 1024 MB)."],
            starter_code=(
                "import sys\n\n\n"
                "def solve_atcoder_input(raw_input: str) -> str:\n"
                "    lines = raw_input.strip().splitlines()\n"
                "    if not lines:\n"
                "        return ''\n"
                "    raise NotImplementedError('Implement solution logic here')\n\n\n"
                "if __name__ == '__main__':\n"
                "    print(solve_atcoder_input(sys.stdin.read()))\n"
            ),
            entry_function_name="solve_atcoder_input",
            source_url=source_url,
            public_test_cases=[],
            hidden_test_cases=[],
        )
