"""
Fundamentals Analyst agent.

Reads the gathered sources and extracts the "core facts" of the book/topic:
author, publication info, summary, themes, target audience, notable context.
This is the factual backbone the Writer will build on.
"""
from __future__ import annotations

from library_agents.config import get_llm
from library_agents.state import LibraryState, log_step
from library_agents.utils import call_json, format_sources

SYSTEM_PROMPT = """You are the Fundamentals Analyst on a library research team.
Using ONLY the provided sources, extract the core facts as JSON:

{
  "title": "...",
  "author": "...",
  "publication_info": "publisher, year, edition if known",
  "summary": "2-4 sentence neutral summary in your own words",
  "key_themes": ["..."],
  "target_audience": "...",
  "notable_context": "awards, controversies, cultural impact, etc. if relevant",
  "confidence": "high | medium | low - how well the sources actually support this"
}

Rules:
- Do not invent facts that aren't supported by the sources; if something is unknown, say "unknown".
- Never quote sources verbatim for more than a few words - always paraphrase.
- Reply with ONLY the JSON object.
"""


def fundamentals_analyst_node(state: LibraryState) -> dict:
    llm = get_llm(role="fast", temperature=0.2)
    user_prompt = (
        f"Request: {state['request']}\n\n"
        f"Plan objective: {state.get('plan', {}).get('objective', '')}\n\n"
        f"Sources:\n{format_sources(state.get('sources', []))}"
    )
    fundamentals = call_json(llm, SYSTEM_PROMPT, user_prompt)
    return {
        "fundamentals": fundamentals,
        **log_step(state, "fundamentals_analyst", "Extracted core facts from sources"),
    }
