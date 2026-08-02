"""
Thin wrapper around Tavily so the search agent has one place to call.
"""
from __future__ import annotations

from typing import List

from langchain_tavily import TavilySearch

from library_agents.config import SEARCH_RESULTS_PER_QUERY, get_tavily_api_key
from library_agents.state import SearchHit


def run_tavily_search(query: str, max_results: int = SEARCH_RESULTS_PER_QUERY) -> List[SearchHit]:
    """Run a single Tavily search and normalize the results."""
    key = get_tavily_api_key()
    if not key or not key.strip() or key.strip() == '""':
        raise RuntimeError(
            "TAVILY_API_KEY is not set. Copy .env.example to .env and fill it in."
        )

    clean_key = key.strip().strip('"').strip("'")
    tool = TavilySearch(max_results=max_results, tavily_api_key=clean_key)
    raw = tool.invoke({"query": query})

    # langchain-tavily returns either a dict with "results" or a raw list
    # depending on version; handle both defensively.
    items = raw.get("results", raw) if isinstance(raw, dict) else raw

    hits: List[SearchHit] = []
    for item in items or []:
        hits.append(
            SearchHit(
                title=item.get("title", ""),
                url=item.get("url", ""),
                content=(item.get("content", "") or "")[:1500],
                score=item.get("score", 0.0),
            )
        )
    return hits
