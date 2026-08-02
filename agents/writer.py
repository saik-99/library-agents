"""
Writer agent.

Synthesizes the plan, fundamentals, categories, and sources into the final
written deliverable. If the Reviewer sent it back with feedback, this node
runs again and revises the previous draft instead of starting from scratch.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from library_agents.config import get_llm
from library_agents.state import LibraryState, log_step
from library_agents.utils import format_sources

SYSTEM_PROMPT = """You are the Writer on a library research team. Produce a
clear, well-organized report in Markdown for a library patron or librarian.

Ground every claim in the fundamentals/categories/sources you're given -
never invent facts. Paraphrase source material in your own words; do not
quote more than a short phrase from any single source. Cite sources
inline using [n] matching the numbered source list you're given.

Use the section list from the plan as your headings (add "Sources" as a
final section listing the numbered sources you cited).
"""


def writer_node(state: LibraryState) -> dict:
    llm = get_llm(role="strong", temperature=0.4)

    sections = state.get("plan", {}).get("sections", [
        "Overview", "Key Themes / Fundamentals", "Categories & Comparable Titles", "Recommendation"
    ])

    user_prompt = (
        f"Request: {state['request']}\n\n"
        f"Required sections: {sections}\n\n"
        f"Fundamentals:\n{state.get('fundamentals', {})}\n\n"
        f"Categories:\n{state.get('categories', {})}\n\n"
        f"Numbered sources (cite these as [n]):\n{format_sources(state.get('sources', []))}"
    )

    review = state.get("review")
    if review and not review.get("approved", True):
        user_prompt += (
            f"\n\nThis is a REVISION. Your previous draft was:\n{state.get('draft', '')}\n\n"
            f"Reviewer feedback to address:\n{review.get('feedback', '')}\n"
            f"Specific issues: {review.get('issues', [])}\n\n"
            "Revise the draft to fix these issues. Keep what already works."
        )

    response = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_prompt)])
    draft = response.content if isinstance(response.content, str) else str(response.content)

    revision_count = state.get("revision_count", 0)
    note = "Wrote initial draft" if revision_count == 0 else f"Revised draft (revision {revision_count})"
    return {"draft": draft, **log_step(state, "writer", note)}
