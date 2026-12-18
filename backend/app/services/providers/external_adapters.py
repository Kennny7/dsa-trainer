"""Clean adapter interfaces for optional paid LeetCode sessions and custom private APIs."""

from __future__ import annotations

import httpx

from app.schemas.api_schemas import ProblemDetail, ProblemSummary
from app.services.providers.base_provider import (
    ProblemProviderPlugin,
    map_tags_to_roadmap_topic,
    normalize_difficulty_label,
)


class LeetCodeSessionAdapter(ProblemProviderPlugin):
    """Adapter querying an authenticated LeetCode GraphQL session when credentials are supplied."""

    provider_name = "leetcode_session"
    graphql_endpoint = "https://leetcode.com/graphql"

    def __init__(self, session_key: str, csrf_token: str = "", timeout_seconds: float = 12.0) -> None:
        self._session_key = session_key.strip()
        self._csrf_token = csrf_token.strip()
        self._timeout_seconds = timeout_seconds

    def _build_cookies_and_headers(self) -> tuple[dict[str, str], dict[str, str]]:
        cookies = {"LEETCODE_SESSION": self._session_key}
        headers = {"Content-Type": "application/json", "Referer": "https://leetcode.com"}
        if self._csrf_token:
            cookies["csrftoken"] = self._csrf_token
            headers["x-csrftoken"] = self._csrf_token
        return cookies, headers

    async def list_problems(
        self,
        topic_filter: str | None = None,
        difficulty_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[ProblemSummary], int, list[str]]:
        if not self._session_key:
            return [], 0, ["LeetCode session adapter enabled but LEETCODE_SESSION_KEY is empty."]

        graphql_query = """
        query problemsetQuestionList($skip: Int, $limit: Int) {
          problemsetQuestionList: questionList(skip: $skip, limit: $limit) {
            total: totalNum
            questions: data {
              title
              titleSlug
              difficulty
              acRate
              topicTags { name }
            }
          }
        }
        """
        cookies, headers = self._build_cookies_and_headers()
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as http_client:
                response = await http_client.post(
                    self.graphql_endpoint,
                    headers=headers,
                    cookies=cookies,
                    json={"query": graphql_query, "variables": {"skip": offset, "limit": limit}},
                )
                response.raise_for_status()
                payload = response.json()

            block = payload.get("data", {}).get("problemsetQuestionList") or {}
            total = int(block.get("total", 0))
            summaries: list[ProblemSummary] = []
            for entry in block.get("questions") or []:
                slug = str(entry.get("titleSlug", ""))
                title = str(entry.get("title", slug))
                tags = [str(tag.get("name", "")) for tag in entry.get("topicTags") or []]
                topic = map_tags_to_roadmap_topic(tags, title)
                difficulty = normalize_difficulty_label(entry.get("difficulty"))
                if topic_filter and topic.lower() != topic_filter.lower():
                    continue
                if difficulty_filter and difficulty.lower() != difficulty_filter.lower():
                    continue
                if search_query and search_query.lower() not in title.lower():
                    continue
                ac_rate = entry.get("acRate")
                summaries.append(
                    ProblemSummary(
                        problem_identifier=f"leetcode_session:{slug}",
                        provider_name=self.provider_name,
                        external_id=slug,
                        title=title,
                        difficulty_label=difficulty,
                        topic_category=topic,
                        tags=tags,
                        acceptance_hint=f"{ac_rate:.1f}% AC" if isinstance(ac_rate, (int, float)) else "",
                    )
                )
            return summaries, total, []
        except Exception as provider_error:
            return [], 0, [f"LeetCode session adapter error: {provider_error}"]

    async def fetch_problem_detail(self, external_id: str) -> ProblemDetail | None:
        if not self._session_key:
            return None
        cookies, headers = self._build_cookies_and_headers()
        graphql_query = """
        query questionData($titleSlug: String!) {
          question(titleSlug: $titleSlug) {
            title
            content
            difficulty
            topicTags { name }
            codeSnippets { langSlug code }
          }
        }
        """
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as http_client:
                response = await http_client.post(
                    self.graphql_endpoint,
                    headers=headers,
                    cookies=cookies,
                    json={"query": graphql_query, "variables": {"titleSlug": external_id}},
                )
                response.raise_for_status()
                question_data = response.json().get("data", {}).get("question")
            if not question_data:
                return None
            tags = [str(tag.get("name", "")) for tag in question_data.get("topicTags") or []]
            python_snippet = next(
                (
                    snippet.get("code", "")
                    for snippet in question_data.get("codeSnippets") or []
                    if snippet.get("langSlug") == "python3"
                ),
                "class Solution:\n    def solve(self) -> None:\n        raise NotImplementedError\n",
            )
            return ProblemDetail(
                problem_identifier=f"leetcode_session:{external_id}",
                provider_name=self.provider_name,
                external_id=external_id,
                title=str(question_data.get("title", external_id)),
                difficulty_label=normalize_difficulty_label(question_data.get("difficulty")),
                topic_category=map_tags_to_roadmap_topic(tags, str(question_data.get("title", ""))),
                tags=tags,
                statement_markdown=str(question_data.get("content", "")),
                starter_code=str(python_snippet),
                source_url=f"https://leetcode.com/problems/{external_id}/",
            )
        except Exception:
            return None


class CustomProblemApiAdapter(ProblemProviderPlugin):
    """Generic REST adapter allowing private or paid problem banks to plug into DSA Trainer.

    Expected endpoints:
      - GET {CUSTOM_PROBLEM_API_URL}/problems?topic=&difficulty=&query=&limit=&offset=
      - GET {CUSTOM_PROBLEM_API_URL}/problems/{external_id}
    """

    provider_name = "custom_api"

    def __init__(self, api_base_url: str, api_key: str = "", timeout_seconds: float = 12.0) -> None:
        self._api_base_url = api_base_url.rstrip("/")
        self._api_key = api_key.strip()
        self._timeout_seconds = timeout_seconds

    def _build_headers(self) -> dict[str, str]:
        if self._api_key:
            return {"Authorization": f"Bearer {self._api_key}"}
        return {}

    async def list_problems(
        self,
        topic_filter: str | None = None,
        difficulty_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[ProblemSummary], int, list[str]]:
        if not self._api_base_url:
            return [], 0, ["Custom API provider enabled but CUSTOM_PROBLEM_API_URL is empty."]
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as http_client:
                response = await http_client.get(
                    f"{self._api_base_url}/problems",
                    params={
                        "topic": topic_filter or "",
                        "difficulty": difficulty_filter or "",
                        "query": search_query or "",
                        "limit": limit,
                        "offset": offset,
                    },
                    headers=self._build_headers(),
                )
                response.raise_for_status()
                payload = response.json()
            raw_items = payload.get("problems", payload if isinstance(payload, list) else [])
            summaries = [ProblemSummary.model_validate(item) for item in raw_items]
            return summaries, int(payload.get("total", len(summaries))), []
        except Exception as provider_error:
            return [], 0, [f"Custom Problem API error: {provider_error}"]

    async def fetch_problem_detail(self, external_id: str) -> ProblemDetail | None:
        if not self._api_base_url:
            return None
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as http_client:
                response = await http_client.get(
                    f"{self._api_base_url}/problems/{external_id}",
                    headers=self._build_headers(),
                )
                response.raise_for_status()
                return ProblemDetail.model_validate(response.json())
        except Exception:
            return None
