"""
Book Categories Finder agent.

Classifies the book/topic the way a librarian would: genre, subject tags,
reading level, and comparable ("read-alike") titles.
"""
from __future__ import annotations

from library_agents.config import get_llm
from library_agents.state import LibraryState, log_step
from library_agents.utils import call_json, format_sources

SYSTEM_PROMPT = """You are the Book Categories Finder on a library research team.
Using the fundamentals and sources provided, classify the work as JSON:

{
  "primary_genre": "...",
  "subgenres": ["..."],
  "subject_tags": ["BISAC/keyword-style subject tags"],
  "reading_level": "e.g. adult, YA, middle-grade, academic",
  "shelf_suggestion": "a plain-language library section, e.g. 'Nonfiction > History > World'",
  "comparable_titles": ["2-5 read-alike book titles with author, if you can identify genuinely similar ones"]
}

Rules:
- Base classification on the fundamentals and sources given, not assumptions.
- If sources don't support a confident comparable-titles list, return fewer entries rather than guessing wildly.
- Reply with ONLY the JSON object.
"""


def category_finder_node(state: LibraryState) -> dict:
    llm = get_llm(role="fast", temperature=0.3)
    user_prompt = (
        f"Fundamentals:\n{state.get('fundamentals', {})}\n\n"
        f"Sources:\n{format_sources(state.get('sources', []))}"
    )
    categories = call_json(llm, SYSTEM_PROMPT, user_prompt)
    return {
        "categories": categories,
        **log_step(state, "category_finder", f"Classified as {categories.get('primary_genre', 'unknown genre')}"),
    }
