"""Abstract plugin interface and topic normalization utilities for problem providers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.api_schemas import (
    ALL_DSA_TOPICS,
    DifficultyLabel,
    ProblemDetail,
    ProblemSummary,
)

TOPIC_TAG_KEYWORD_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Dynamic Programming", ("dynamic programming", "dp", "memoization", "knapsack")),
    (
        "Graphs",
        (
            "graph",
            "bfs",
            "dfs",
            "breadth-first",
            "depth-first",
            "topological",
            "dijkstra",
            "union find",
            "shortest path",
            "disjoint",
        ),
    ),
    ("Tries", ("trie", "prefix tree")),
    ("Trees", ("tree", "binary tree", "bst", "segment tree", "fenwick")),
    ("Linked Lists", ("linked list", "doubly-linked")),
    ("Heap / Priority Queue", ("heap", "priority queue")),
    ("Backtracking", ("backtracking", "recursion", "combinatorial")),
    ("Binary Search", ("binary search", "ternary search", "bisect")),
    ("Sliding Window", ("sliding window", "two-pointer window")),
    ("Two Pointers", ("two pointers", "two-pointers")),
    ("Stack", ("stack", "monotonic stack", "queue")),
    ("Greedy", ("greedy", "interval", "sortings")),
    ("Arrays & Hashing", ("array", "hash", "dictionary", "matrix", "string", "implementation", "math")),
)


def map_tags_to_roadmap_topic(raw_tags: list[str], title_text: str = "") -> str:
    """Map provider-specific tags into the canonical DSA Trainer roadmap taxonomy."""

    combined_tokens = " ".join([*raw_tags, title_text]).lower()
    for roadmap_topic, keyword_tuple in TOPIC_TAG_KEYWORD_MAP:
        if any(keyword in combined_tokens for keyword in keyword_tuple):
            return roadmap_topic
    return ALL_DSA_TOPICS[0]


def normalize_difficulty_label(raw_difficulty: str | int | None) -> DifficultyLabel:
    """Normalize difficulty labels or numeric ratings into Easy / Medium / Hard."""

    if raw_difficulty is None:
        return "Medium"
    if isinstance(raw_difficulty, int):
        if raw_difficulty < 1200:
            return "Easy"
        if raw_difficulty < 1800:
            return "Medium"
        return "Hard"

    cleaned_label = str(raw_difficulty).strip().lower()
    if cleaned_label in {"easy", "1", "a", "b", "abc-a", "abc-b"}:
        return "Easy"
    if cleaned_label in {"hard", "3", "e", "f", "g", "h", "arc", "agc"}:
        return "Hard"
    if cleaned_label.isdigit():
        return normalize_difficulty_label(int(cleaned_label))
    return "Medium"


class ProblemProviderPlugin(ABC):
    """Contract implemented by every external problem source plugin."""

    provider_name: str

    @abstractmethod
    async def list_problems(
        self,
        topic_filter: str | None = None,
        difficulty_filter: str | None = None,
        search_query: str | None = None,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[ProblemSummary], int, list[str]]:
        """Stream normalized problem summaries from the external source.

        Returns `(summaries, total_estimate, notice_messages)`.
        """

    @abstractmethod
    async def fetch_problem_detail(self, external_id: str) -> ProblemDetail | None:
        """Fetch the full problem statement, examples, starter code, and test cases."""
