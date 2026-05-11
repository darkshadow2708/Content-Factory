"""Tavily web search wrapper used by Trend Hunter and Fact Checker."""
from __future__ import annotations

from typing import Any

from ..config import settings
from ..utils.logging import get_logger

log = get_logger(__name__)


def search(query: str, *, max_results: int = 5, depth: str = "basic") -> list[dict[str, Any]]:
    """Returns a list of {title, url, content} dicts."""
    if settings.dry_run or not settings.tavily_api_key:
        log.warning("[search] dry-run / missing TAVILY_API_KEY → returning mock results")
        return [
            {
                "title": f"[mock] result {i} for {query}",
                "url": f"https://example.com/{i}",
                "content": f"Mock content about {query}.",
            }
            for i in range(max_results)
        ]

    from tavily import TavilyClient  # lazy import

    client = TavilyClient(api_key=settings.tavily_api_key)
    res = client.search(query=query, max_results=max_results, search_depth=depth)
    out = []
    for r in res.get("results", []):
        out.append({"title": r.get("title", ""), "url": r.get("url", ""), "content": r.get("content", "")})
    return out
