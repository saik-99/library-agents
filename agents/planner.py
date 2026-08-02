"""
Planner agent.

Turns the user's raw request (a book title, author, topic, or reading
request) into a structured plan: what to search for, who the audience is,
and what sections the final deliverable needs.
"""
from __future__ import annotations

from library_agents.config import get_llm
from library_agents.state import LibraryState, log_step
from library_agents.utils import call_json

SYSTEM_PROMPT = """You are the Planning Agent for a library research team.
Given a user's request about a book, author, or reading topic, produce a
research plan as JSON with this exact shape:

{
  "objective": "one sentence describing what the final deliverable should achieve",
  "audience": "who this is for (e.g. general reader, student, librarian)",
  "depth": "brief | standard | deep",
  "sections": ["list", "of", "section", "titles", "the", "final", "report", "needs"],
  "search_queries": ["3 to 6 short, specific web search queries that will gather the needed facts"]
}

Rules:
- search_queries must be concrete and searchable (include the book/author/topic name in each).
- sections should always include something like "Overview", "Key Themes / Fundamentals",
  "Categories & Comparable Titles", and "Recommendation" unless the request clearly wants
  something narrower.
- Reply with ONLY the JSON object, nothing else.
"""


def planner_node(state: LibraryState) -> dict:
    llm = get_llm(role="fast", temperature=0.2)
    plan = call_json(llm, SYSTEM_PROMPT, f"User request:\n{state['request']}")
    return {"plan": plan, **log_step(state, "planner", f"Created plan with {len(plan.get('search_queries', []))} search queries")}
