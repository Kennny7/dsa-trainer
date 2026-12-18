"""Codeforces Public API optional problem provider plugin."""

from __future__ import annotations

import httpx

from app.schemas.api_schemas import ProblemDetail, ProblemSummary
from app.services.providers.base_provider import (
    ProblemProviderPlugin,
    map_tags_to_roadmap_topic,
    normalize_difficulty_label,
)


class CodeforcesPublicProvider(ProblemProviderPlugin):
    """Fetches algorithmic problems from Codeforces Public API filtered by rating and tags."""

    provider_name = "codeforces"

    def __init__(
        self,
        base_url: str = "https://codeforces.com/api",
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
                response = await http_client.get(f"{self._base_url}/problemset.problems")
                response.raise_for_status()
                payload = response.json()

            if payload.get("status") != "OK":
                return [], 0, ["Codeforces API returned a non-OK status."]

            raw_problems = payload.get("result", {}).get("problems", [])
            filtered_summaries: list[ProblemSummary] = []
            normalized_query = (search_query or "").strip().lower()

            for problem_entry in raw_problems:
                contest_id = problem_entry.get("contestId")
                problem_index = problem_entry.get("index")
                title = str(problem_entry.get("name", "")).strip()
                if not contest_id or not problem_index or not title:
                    continue
                if normalized_query and normalized_query not in title.lower():
                    continue
                tags = [str(tag) for tag in problem_entry.get("tags", [])]
                topic = map_tags_to_roadmap_topic(tags, title)
                difficulty = normalize_difficulty_label(problem_entry.get("rating"))
                if topic_filter and topic.lower() != topic_filter.lower():
                    continue
                if difficulty_filter and difficulty.lower() != difficulty_filter.lower():
                    continue
                external_id = f"{contest_id}/{problem_index}"
                rating_label = (
                    f"Rating {problem_entry['rating']}" if problem_entry.get("rating") else ""
                )
                filtered_summaries.append(
                    ProblemSummary(
                        problem_identifier=f"codeforces:{external_id}",
                        provider_name=self.provider_name,
                        external_id=external_id,
                        title=f"{title} (CF {contest_id}{problem_index})",
                        difficulty_label=difficulty,
                        topic_category=topic,
                        tags=tags,
                        acceptance_hint=rating_label,
                    )
                )

            paged = filtered_summaries[offset : offset + limit]
            return paged, len(filtered_summaries), []
        except Exception as provider_error:
            return [], 0, [f"Codeforces API unreachable: {provider_error}"]

    async def fetch_problem_detail(self, external_id: str) -> ProblemDetail | None:
        if "/" not in external_id:
            return None
        contest_id, problem_index = external_id.split("/", 1)
        source_url = f"https://codeforces.com/problemset/problem/{contest_id}/{problem_index}"
        return ProblemDetail(
            problem_identifier=f"codeforces:{external_id}",
            provider_name=self.provider_name,
            external_id=external_id,
            title=f"Codeforces Problem {contest_id}{problem_index}",
            difficulty_label="Medium",
            topic_category="Arrays & Hashing",
            tags=["codeforces", "competitive-programming"],
            statement_markdown=(
                f"This problem is sourced from the **Codeforces Public API**.\n\n"
                f"Read the complete official problem statement, sample I/O, and constraints at:\n"
                f"{source_url}\n\n"
                "Implement your Python 3.12 solution below using clean typed helpers and "
                "standard input parsing (`sys.stdin.read`)."
            ),
            constraints=["Verify time and memory limits directly on Codeforces."],
            starter_code=(
                "import sys\n\n\n"
                "def solve_codeforces_input(raw_input: str) -> str:\n"
                "    tokens = raw_input.split()\n"
                "    if not tokens:\n"
                "        return ''\n"
                "    raise NotImplementedError('Implement solution logic here')\n\n\n"
                "if __name__ == '__main__':\n"
                "    print(solve_codeforces_input(sys.stdin.read()))\n"
            ),
            entry_function_name="solve_codeforces_input",
            source_url=source_url,
            public_test_cases=[],
            hidden_test_cases=[],
        )
