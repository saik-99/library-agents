"""
The coordinator: a LangGraph StateGraph wiring the six specialist agents
together.

Flow:

    planner -> search_agent -> fundamentals_analyst -> category_finder
        -> writer -> reviewer -> (loop back to writer if not approved,
                                   else END)

The reviewer<->writer loop is capped by MAX_REVISIONS (see config.py and
reviewer.py) so the graph always terminates.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from library_agents.agents.category_finder import category_finder_node
from library_agents.agents.fundamentals_analyst import fundamentals_analyst_node
from library_agents.agents.planner import planner_node
from library_agents.agents.reviewer import reviewer_node
from library_agents.agents.search_agent import search_agent_node
from library_agents.agents.writer import writer_node
from library_agents.state import LibraryState


def _route_after_review(state: LibraryState) -> str:
    review = state.get("review", {})
    return END if review.get("approved") else "writer"


def build_graph():
    graph = StateGraph(LibraryState)

    graph.add_node("planner", planner_node)
    graph.add_node("search_agent", search_agent_node)
    graph.add_node("fundamentals_analyst", fundamentals_analyst_node)
    graph.add_node("category_finder", category_finder_node)
    graph.add_node("writer", writer_node)
    graph.add_node("reviewer", reviewer_node)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "search_agent")
    graph.add_edge("search_agent", "fundamentals_analyst")
    graph.add_edge("fundamentals_analyst", "category_finder")
    graph.add_edge("category_finder", "writer")
    graph.add_edge("writer", "reviewer")
    graph.add_conditional_edges("reviewer", _route_after_review, {"writer": "writer", END: END})

    return graph.compile()


# Compiled once at import time; reused across requests.
library_graph = build_graph()


def run_research(request: str) -> LibraryState:
    """Convenience entry point: run the full pipeline for one request."""
    initial_state: LibraryState = {"request": request, "revision_count": 0, "trace": []}
    return library_graph.invoke(initial_state)
