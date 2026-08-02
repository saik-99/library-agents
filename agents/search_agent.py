"""
Search agent.

Executes the planner's search queries against Tavily, then does a light
"reflection" pass: if the LLM thinks coverage is thin, it proposes 1-2 more
queries and runs those too. This is the only agent that touches the network
search tool - every other agent reasons over what this agent found.
"""
from __future__ import annotations

from library_agents.config import get_llm
from library_agents.state import LibraryState, SearchHit, log_step
from library_agents.tools.tavily_tool import run_tavily_search
from library_agents.utils import call_json, format_sources

REFLECT_SYSTEM_PROMPT = """You are the Search Agent's reflection step for a library
research team. You'll be shown the research objective and the search results
gathered so far. Decide whether more searching is needed.

Reply with ONLY JSON:
{
  "sufficient": true/false,
  "followup_queries": ["0 to 2 additional specific search queries, only if sufficient is false"]
}
"""


def _dedupe(hits: list[SearchHit]) -> list[SearchHit]:
    seen = set()
    deduped = []
    for h in hits:
        url = h.get("url")
        if url and url not in seen:
            seen.add(url)
            deduped.append(h)
    return deduped


def search_agent_node(state: LibraryState) -> dict:
    plan = state.get("plan", {})
    queries = plan.get("search_queries") or [state["request"]]

    batches = []
    all_hits: list[SearchHit] = []
    for q in queries:
        hits = run_tavily_search(q)
        batches.append({"query": q, "results": hits})
        all_hits.extend(hits)

    all_hits = _dedupe(all_hits)

    # Reflection round: ask the LLM if coverage looks thin, run up to 2 more queries.
    llm = get_llm(role="fast", temperature=0.0)
    reflection = call_json(
        llm,
        REFLECT_SYSTEM_PROMPT,
        f"Objective: {plan.get('objective', state['request'])}\n\n"
        f"Results so far:\n{format_sources(all_hits)}",
    )

    if not reflection.get("sufficient", True):
        for q in reflection.get("followup_queries", [])[:2]:
            hits = run_tavily_search(q)
            batches.append({"query": q, "results": hits})
            all_hits.extend(hits)
        all_hits = _dedupe(all_hits)

    return {
        "search_batches": batches,
        "sources": all_hits,
        **log_step(state, "search_agent", f"Gathered {len(all_hits)} unique sources across {len(batches)} queries"),
    }
