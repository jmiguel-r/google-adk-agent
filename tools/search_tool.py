"""
search_tool.py — Web search tool for the Research Agent.

Demonstrates OOP: dataclass with validation, callable class, type hints.
"""

from dataclasses import dataclass
from typing import Optional
import urllib.request
import urllib.parse
import json


@dataclass
class SearchResult:
    """Structured output of a single search result."""
    title: str
    url: str
    snippet: str

    def __str__(self) -> str:
        return f"[{self.title}]({self.url})\n{self.snippet}"


@dataclass
class SearchResponse:
    """Aggregated response from the search tool."""
    query: str
    results: list[SearchResult]
    total: int

    def to_text(self) -> str:
        if not self.results:
            return f"No results found for: {self.query}"
        lines = [f"Search results for '{self.query}':\n"]
        for i, r in enumerate(self.results, 1):
            lines.append(f"{i}. {r}")
        return "\n\n".join(lines)


class WebSearchTool:
    """
    Callable search tool using DuckDuckGo Instant Answer API.

    Designed to be registered as an ADK tool via @tool decorator pattern.
    Falls back to a mock response if the network is unavailable.
    """

    BASE_URL = "https://api.duckduckgo.com/"
    MAX_RESULTS = 5

    def __init__(self, max_results: int = MAX_RESULTS) -> None:
        self.max_results = max_results

    def __call__(self, query: str) -> str:
        """
        Search the web for `query` and return a formatted string of results.

        Args:
            query: The search query string.

        Returns:
            A human-readable summary of top search results.
        """
        response = self._fetch(query)
        return response.to_text()

    def _fetch(self, query: str) -> SearchResponse:
        params = urllib.parse.urlencode({
            "q": query,
            "format": "json",
            "no_html": "1",
            "skip_disambig": "1",
        })
        url = f"{self.BASE_URL}?{params}"
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode())
            results = self._parse(data)
        except Exception:
            # Fallback: return a structured mock so the agent can still run
            results = self._mock_results(query)

        return SearchResponse(query=query, results=results, total=len(results))

    def _parse(self, data: dict) -> list[SearchResult]:
        results: list[SearchResult] = []

        # Abstract (top answer)
        if data.get("Abstract"):
            results.append(SearchResult(
                title=data.get("Heading", "Abstract"),
                url=data.get("AbstractURL", ""),
                snippet=data["Abstract"],
            ))

        # Related topics
        for topic in data.get("RelatedTopics", []):
            if len(results) >= self.max_results:
                break
            if "Text" in topic and "FirstURL" in topic:
                results.append(SearchResult(
                    title=topic["Text"][:60],
                    url=topic["FirstURL"],
                    snippet=topic["Text"],
                ))

        return results

    def _mock_results(self, query: str) -> list[SearchResult]:
        """Offline fallback so tests and demos work without network."""
        return [
            SearchResult(
                title=f"Mock result for '{query}'",
                url="https://example.com",
                snippet=(
                    f"This is a simulated result for the query '{query}'. "
                    "In production, replace with a real search API key."
                ),
            )
        ]
